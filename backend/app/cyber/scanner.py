from typing import Optional

import httpx
from pydantic import BaseModel


class ScannerConfig(BaseModel):
    id: str
    name: str
    scanner_type: str  # "zap" or "openvas"
    base_url: str
    api_key: Optional[str] = None
    is_active: bool = True


class SecurityAlert(BaseModel):
    source: str = ""
    name: str
    risk: str  # High/Medium/Low/Informational
    confidence: Optional[str] = None
    description: Optional[str] = None
    url: Optional[str] = None
    solution: Optional[str] = None
    cwe: Optional[str] = None
    evidence: Optional[str] = None


class ZAPScanner:
    def __init__(self, config: ScannerConfig):
        self.config = config
        self.api_key = config.api_key or ""
        base = config.base_url.rstrip("/")
        self.base_url = base
        self.client = httpx.AsyncClient(timeout=httpx.Timeout(300.0))

    async def _get(self, endpoint: str, params: dict | None = None) -> dict:
        if params is None:
            params = {}
        if self.api_key:
            params["apikey"] = self.api_key
        resp = await self.client.get(f"{self.base_url}{endpoint}", params=params)
        resp.raise_for_status()
        return resp.json()

    async def _post(self, endpoint: str, params: dict | None = None) -> dict:
        if params is None:
            params = {}
        if self.api_key:
            params["apikey"] = self.api_key
        resp = await self.client.post(f"{self.base_url}{endpoint}", params=params)
        resp.raise_for_status()
        return resp.json()

    async def start_spider(self, target_url: str) -> str:
        data = await self._post("/JSON/spider/action/scan/", {"url": target_url})
        return str(data.get("scan", ""))

    async def spider_status(self, scan_id: str) -> int:
        data = await self._get("/JSON/spider/view/status/", {"scanId": scan_id})
        return int(data.get("status", 0))

    async def active_scan(self, target_url: str) -> str:
        data = await self._post("/JSON/ascan/action/scan/", {"url": target_url})
        return str(data.get("scan", ""))

    async def active_scan_status(self, scan_id: str) -> int:
        data = await self._get("/JSON/ascan/view/status/", {"scanId": scan_id})
        return int(data.get("status", 0))

    async def get_alerts(self, base_url: str) -> list[SecurityAlert]:
        data = await self._get("/JSON/core/view/alerts/", {"baseurl": base_url})
        raw = data.get("alerts", [])
        return self.normalize_alerts(raw)

    def normalize_alerts(self, raw: list) -> list[SecurityAlert]:
        result = []
        for alert in raw:
            result.append(SecurityAlert(
                source="ZAP",
                name=alert.get("alert", ""),
                risk=alert.get("risk", "Informational"),
                confidence=alert.get("confidence", ""),
                description=alert.get("description", ""),
                url=alert.get("url", ""),
                solution=alert.get("solution", ""),
                cwe=str(alert.get("cweid", "")),
                evidence=alert.get("evidence", ""),
            ))
        return result

    async def test_connection(self) -> bool:
        try:
            resp = await self.client.get(f"{self.base_url}/JSON/core/view/version/", params={"apikey": self.api_key} if self.api_key else {})
            resp.raise_for_status()
            return True
        except Exception:
            return False

    async def close(self):
        await self.client.aclose()


class OpenVASScanner:
    def __init__(self, config: ScannerConfig):
        self.config = config

    async def test_connection(self) -> bool:
        return False

    async def close(self):
        pass


def get_scanner_instance(scanner_type: str, config: ScannerConfig):
    if scanner_type == "zap":
        return ZAPScanner(config)
    elif scanner_type == "openvas":
        return OpenVASScanner(config)
    raise ValueError(f"Unknown scanner type: {scanner_type}")
