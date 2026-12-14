from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from typing import Any

from app.runner.base import FindingDraft

MAX_RESULTS = 5000
MAX_RUNS = 50


class SarifImportError(Exception):
    pass


@dataclass
class ParsedSarif:
    normalized: dict
    findings: list[FindingDraft] = field(default_factory=list)
    summary: str = ""


LEVEL_TO_SEVERITY = {
    "error": "high",
    "warning": "medium",
    "note": "low",
    "none": "info",
}


def _str(value: Any, limit: int = 500) -> str:
    if value is None:
        return ""
    return str(value).replace("\x00", "")[:limit]


def parse_sarif(data: bytes) -> ParsedSarif:
    if not data.strip():
        raise SarifImportError("File is empty.")
    try:
        doc: Any = json.loads(data)
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise SarifImportError(f"Malformed SARIF JSON: {exc}") from exc
    if not isinstance(doc, dict):
        raise SarifImportError("SARIF document must be a JSON object.")
    runs = doc.get("runs")
    if not isinstance(runs, list):
        raise SarifImportError("SARIF document is missing a 'runs' array.")
    if not runs:
        raise SarifImportError("SARIF document has no runs.")
    if len(runs) > MAX_RUNS:
        raise SarifImportError(f"Too many SARIF runs ({len(runs)} > {MAX_RUNS}).")

    normalized_runs: list[dict] = []
    findings: list[FindingDraft] = []
    total_results = 0

    for run in runs:
        if not isinstance(run, dict):
            raise SarifImportError("Every SARIF run must be an object.")
        tool = run.get("tool", {})
        driver = tool.get("driver", {}) if isinstance(tool, dict) else {}
        tool_name = _str(driver.get("name", "unknown-tool") if isinstance(driver, dict) else "")
        tool_name = tool_name or "unknown-tool"
        rule_map: dict[str, dict] = {}
        rules = driver.get("rules", []) if isinstance(driver, dict) else []
        if rules is not None and not isinstance(rules, list):
            raise SarifImportError("SARIF tool driver rules must be an array.")
        if isinstance(rules, list):
            for rule in rules:
                if isinstance(rule, dict) and isinstance(rule.get("id"), str):
                    rule_map[rule["id"]] = rule
        results = run.get("results", [])
        if results is None:
            results = []
        if not isinstance(results, list):
            raise SarifImportError("SARIF run results must be an array.")
        run_results: list[dict] = []
        for result in results:
            if not isinstance(result, dict):
                raise SarifImportError("Every SARIF result must be an object.")
            total_results += 1
            if total_results > MAX_RESULTS:
                raise SarifImportError(f"Too many SARIF results (> {MAX_RESULTS}).")
            rule_id = _str(result.get("ruleId", ""), 200)
            level = _str(result.get("level", "warning"), 20).lower()
            if level not in LEVEL_TO_SEVERITY:
                level = "warning"
            message = result.get("message", {})
            if isinstance(message, dict):
                text = _str(message.get("text", ""), 4000)
            else:
                text = _str(message, 4000)
            locations = result.get("locations", [])
            uri = ""
            line: int | None = None
            if locations is not None and not isinstance(locations, list):
                raise SarifImportError("SARIF locations must be an array.")
            if isinstance(locations, list) and locations:
                loc = locations[0]
                if isinstance(loc, dict):
                    physical = loc.get("physicalLocation", {})
                    if isinstance(physical, dict):
                        artifact = physical.get("artifactLocation", {})
                        if isinstance(artifact, dict):
                            uri = _str(artifact.get("uri", ""))
                        region = physical.get("region", {})
                        if isinstance(region, dict) and isinstance(region.get("startLine"), int):
                            line = region["startLine"]
            severity = LEVEL_TO_SEVERITY[level]
            rule = rule_map.get(rule_id, {})
            rule_name = _str(rule.get("name", ""), 200) if isinstance(rule, dict) else ""
            target = uri or "unknown"
            run_results.append(
                {
                    "rule_id": rule_id,
                    "rule_name": rule_name,
                    "level": level,
                    "severity": severity,
                    "message": text,
                    "uri": uri,
                    "line": line,
                }
            )
            title = rule_name or rule_id or "Imported SARIF finding"
            findings.append(
                FindingDraft(
                    title=f"[{tool_name}] {title}"[:300],
                    category="Imported static analysis",
                    severity=severity,
                    confidence="likely",
                    classification="observation",
                    description=(
                        f"Imported from SARIF via {tool_name}. Rule: {rule_id}. "
                        f"Location: {uri}" + (f":{line}" if line else "") + f". Message: {text}"
                    ),
                    remediation=(
                        "Review the source rule and remediate per the originating tool's guidance."
                    ),
                    target=target[:500],
                    dedupe_key="sarif-"
                    + hashlib.sha256(
                        f"{tool_name}|{rule_id}|{uri}|{line}|{text}".encode()
                    ).hexdigest()[:16],
                )
            )
        normalized_runs.append(
            {"tool": tool_name, "results": run_results, "result_count": len(run_results)}
        )

    normalized = {
        "source": "sarif",
        "runs": normalized_runs,
        "total_results": total_results,
    }
    summary = f"SARIF import: {total_results} result(s) across {len(normalized_runs)} run(s)"
    return ParsedSarif(normalized=normalized, findings=findings, summary=summary)
