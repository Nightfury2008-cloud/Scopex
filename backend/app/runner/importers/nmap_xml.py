from __future__ import annotations

import hashlib
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field

from defusedxml import ElementTree as DefusedET
from defusedxml.common import DefusedXmlException

from app.runner.base import FindingDraft

MAX_HOSTS = 2000
MAX_PORTS_PER_HOST = 2000
MAX_TOTAL_PORTS = 20000


class ImportError_(Exception):
    pass


@dataclass
class ParsedImport:
    normalized: dict
    findings: list[FindingDraft] = field(default_factory=list)
    summary: str = ""


def _text(value: str | None) -> str:
    return (value or "").replace("\x00", "")[:500]


def parse_nmap_xml(data: bytes) -> ParsedImport:
    if not data.strip():
        raise ImportError_("File is empty.")
    try:
        root = DefusedET.fromstring(data)
    except DefusedXmlException as exc:
        raise ImportError_(f"Unsafe XML declaration or entity rejected: {exc}") from exc
    except (ET.ParseError, UnicodeError, ValueError) as exc:
        raise ImportError_(f"Malformed Nmap XML: {exc}") from exc
    if root.tag != "nmaprun":
        raise ImportError_("Not a valid Nmap XML file (missing <nmaprun> root).")

    host_elements = root.findall("host")
    if len(host_elements) > MAX_HOSTS:
        raise ImportError_(f"Too many hosts ({len(host_elements)} > limit {MAX_HOSTS}).")

    hosts: list[dict] = []
    findings: list[FindingDraft] = []
    total_ports = 0
    for host in host_elements:
        status_el = host.find("status")
        state = _text(status_el.get("state") if status_el is not None else "unknown")
        if state != "up":
            continue
        address = ""
        for addr in host.findall("address"):
            if addr.get("addrtype") in {"ipv4", "ipv6"}:
                address = _text(addr.get("addr"))
                break
        hostnames = [_text(h.get("name")) for h in host.findall("hostnames/hostname")]
        ports: list[dict] = []
        port_elements = host.findall("ports/port")
        if len(port_elements) > MAX_PORTS_PER_HOST:
            raise ImportError_(
                f"Too many ports for one host ({len(port_elements)} > limit {MAX_PORTS_PER_HOST})."
            )
        for port_el in port_elements:
            total_ports += 1
            if total_ports > MAX_TOTAL_PORTS:
                raise ImportError_(f"Too many total ports (> {MAX_TOTAL_PORTS}).")
            state_el = port_el.find("state")
            port_state = _text(state_el.get("state") if state_el is not None else "unknown")
            service_el = port_el.find("service")
            service = {
                "name": _text(service_el.get("name") if service_el is not None else ""),
                "product": _text(service_el.get("product") if service_el is not None else ""),
                "version": _text(service_el.get("version") if service_el is not None else ""),
            }
            try:
                port_number = int(port_el.get("portid", "0") or 0)
            except (TypeError, ValueError) as exc:
                raise ImportError_("Nmap port contains an invalid portid.") from exc
            if not 0 < port_number < 65536:
                raise ImportError_(f"Nmap port out of range: {port_number}")
            protocol = _text(port_el.get("protocol")) or "unknown"
            ports.append(
                {
                    "port": port_number,
                    "protocol": protocol,
                    "state": port_state,
                    "service": service,
                }
            )
            if port_state == "open":
                service_desc = " ".join(
                    part for part in (service["product"], service["version"]) if part
                )
                description = (
                    f"Imported from Nmap XML: {address}:{port_number}/{protocol} was reported open"
                )
                if service_desc:
                    description += f" ({service_desc})"
                description += ". This is an imported observation, not a SCOPEX-verified finding."
                findings.append(
                    FindingDraft(
                        title=f"Open {protocol} port {port_number} ({service['name'] or 'unknown'})",
                        category="Imported network observation",
                        severity="info",
                        confidence="confirmed",
                        classification="observation",
                        description=description,
                        remediation=(
                            "Review whether this service should be exposed and confirm it is "
                            "patched and access-controlled."
                        ),
                        target=address or "unknown",
                        dedupe_key="nmap-"
                        + hashlib.sha256(
                            f"{address}:{port_number}:{protocol}".encode()
                        ).hexdigest()[:16],
                    )
                )
        hosts.append({"address": address, "hostnames": hostnames, "ports": ports})

    normalized = {
        "source": "nmap_xml",
        "hosts": hosts,
        "host_count": len(hosts),
        "open_port_count": sum(1 for h in hosts for p in h["ports"] if p["state"] == "open"),
    }
    summary = f"Nmap import: {len(hosts)} host(s) with {normalized['open_port_count']} open port(s)"
    return ParsedImport(normalized=normalized, findings=findings, summary=summary)
