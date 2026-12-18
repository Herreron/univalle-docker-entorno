"""
Modelo cliente REST de StressLab (MVC).
Comunica con http://127.0.0.1:<STRESS_PORT>/api/... sin depender de UI.
"""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from typing import Any


class StressApiModel:
    def __init__(self, stress_port: str = "3001") -> None:
        self.stress_port = stress_port
        self.base_url = f"http://127.0.0.1:{stress_port}"

    def fetch_metrics(self, timeout: float = 2.5) -> dict[str, Any] | None:
        url = f"{self.base_url}/api/metrics"
        try:
            with urllib.request.urlopen(url, timeout=timeout) as resp:
                if resp.status == 200:
                    return json.loads(resp.read().decode("utf-8", errors="replace"))
        except Exception:
            return None
        return None

    def post_json(
        self, path: str, payload: dict[str, Any] | None = None, timeout: float = 15.0
    ) -> tuple[int, str, str]:
        """
        Ejecuta POST contra StressLab.
        Devuelve (http_status, comando_equivalente_curl, cuerpo_formateado).
        """
        url = f"{self.base_url}{path}"
        body_bytes = json.dumps(payload).encode("utf-8") if payload is not None else b""
        body_flag = f" -d '{json.dumps(payload)}'" if payload is not None else ""
        curl_cmd = f"curl -X POST http://localhost:{self.stress_port}{path}{body_flag}"

        req = urllib.request.Request(
            url=url,
            data=body_bytes,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw = resp.read().decode("utf-8", errors="replace")
                return resp.status, curl_cmd, self._pretty_json(raw)
        except urllib.error.HTTPError as http_err:
            err_body = http_err.read().decode("utf-8", errors="replace")
            return http_err.code, curl_cmd, self._pretty_json(err_body)

    @staticmethod
    def _pretty_json(raw: str) -> str:
        try:
            parsed = json.loads(raw)
            return json.dumps(parsed, indent=2, ensure_ascii=False)
        except Exception:
            return raw
