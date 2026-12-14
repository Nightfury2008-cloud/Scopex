from __future__ import annotations

import uvicorn

from app.config import settings


def main() -> None:
    if settings.host not in {"127.0.0.1", "::1", "localhost"}:
        raise SystemExit("SCOPEX must bind to a loopback host.")
    uvicorn.run(
        "app.main:app",
        host=settings.host,
        port=settings.port,
        reload=False,
        proxy_headers=False,
    )


if __name__ == "__main__":
    main()
