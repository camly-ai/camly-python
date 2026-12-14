"""The Camly API client. Standard library only: no dependency to install.

Every method returns the API's JSON as plain dicts, exactly as documented at
https://platform.camly.ai/docs. Anything not wrapped here is one ``camly.request(...)`` away.
"""

from __future__ import annotations

import base64
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Dict, Iterable, Optional, Union

DEFAULT_BASE_URL = "https://api.camly.ai"
Image = Union[str, os.PathLike, bytes]


class CamlyError(Exception):
    """An error answer from the API: ``status``, ``type``, ``code``, ``message``, ``request_id``."""

    def __init__(self, status: int, error: Dict[str, Any]):
        self.status = status
        self.type = error.get("type")
        self.code = error.get("code")
        self.message = error.get("message") or f"HTTP {status}"
        self.request_id = error.get("request_id")
        super().__init__(f"{self.status} {self.code}: {self.message}")


def _b64(image: Image) -> str:
    """A path, or raw bytes, as base64 text."""
    data = image if isinstance(image, (bytes, bytearray)) else Path(image).read_bytes()
    return base64.b64encode(data).decode()


def _clean(d: Dict[str, Any]) -> Dict[str, Any]:
    return {k: v for k, v in d.items() if v is not None}


class _Resource:
    def __init__(self, client: "Camly"):
        self._c = client


class Runs(_Resource):
    def create(self, *, config: Optional[dict] = None, agent: Optional[str] = None, version: Optional[int] = None,
               image: Optional[Image] = None, images: Optional[Iterable[Image]] = None,
               reference_image: Optional[Image] = None, camera: Optional[str] = None,
               at: Optional[str] = None, idempotency_key: Optional[str] = None, **extra: Any) -> dict:
        """Run one check: an inline ``config`` or a saved ``agent``, on a picture, a burst or a camera.

        ``idempotency_key``: send the same key when you retry, and the check is never charged twice.
        """
        body = _clean({"config": config, "agent": agent, "version": version, "camera": camera, "at": at,
                       "image": _b64(image) if image is not None else None,
                       "images": [_b64(i) for i in images] if images is not None else None,
                       "reference_image": _b64(reference_image) if reference_image is not None else None,
                       **extra})
        headers = {"Idempotency-Key": idempotency_key} if idempotency_key else None
        return self._c.request("POST", "/v1/runs", json=body, headers=headers)

    def list(self, **params: Any) -> dict:
        return self._c.request("GET", "/v1/runs", params=params)

    def get(self, run_id: str) -> dict:
        return self._c.request("GET", f"/v1/runs/{run_id}")


class Agents(_Resource):
    def create(self, name: str, config: dict, **extra: Any) -> dict:
        return self._c.request("POST", "/v1/agents", json={"name": name, "config": config, **extra})

    def list(self, **params: Any) -> dict:
        return self._c.request("GET", "/v1/agents", params=params)

    def get(self, agent_id: str) -> dict:
        return self._c.request("GET", f"/v1/agents/{agent_id}")

    def add_version(self, agent_id: str, config: dict, **extra: Any) -> dict:
        return self._c.request("POST", f"/v1/agents/{agent_id}/versions", json={"config": config, **extra})


class Cameras(_Resource):
    def create(self, name: str, **fields: Any) -> dict:
        """``source`` defaults to a push camera: you send its pictures with ``send_frame``."""
        return self._c.request("POST", "/v1/cameras", json={"name": name, **fields})

    def list(self, **params: Any) -> dict:
        return self._c.request("GET", "/v1/cameras", params=params)

    def get(self, camera_id: str) -> dict:
        return self._c.request("GET", f"/v1/cameras/{camera_id}")

    def update(self, camera_id: str, **fields: Any) -> dict:
        return self._c.request("PATCH", f"/v1/cameras/{camera_id}", json=fields)

    def delete(self, camera_id: str) -> dict:
        return self._c.request("DELETE", f"/v1/cameras/{camera_id}")

    def send_frame(self, camera_id: str, image: Image, trigger: str = "schedule") -> dict:
        """Push one picture; the camera's monitors check it. ``trigger``: schedule or motion."""
        return self._c.request("POST", f"/v1/cameras/{camera_id}/frames",
                               json={"image": _b64(image), "trigger": trigger})

    def lookback(self, camera_id: str, start: str, end: str, **fields: Any) -> dict:
        """Search the camera's archive between two ISO times (``config`` or ``agent`` says what to find)."""
        return self._c.request("POST", f"/v1/cameras/{camera_id}/lookback",
                               json={"from": start, "to": end, **fields})

    def upload_url(self, camera_id: str) -> dict:
        """A URL the camera itself can post pictures to, without an API key."""
        return self._c.request("POST", f"/v1/cameras/{camera_id}/upload-url")


class Monitors(_Resource):
    def create(self, name: str, camera: str, agent: str, **fields: Any) -> dict:
        return self._c.request("POST", "/v1/monitors", json={"name": name, "camera": camera, "agent": agent, **fields})

    def list(self, **params: Any) -> dict:
        return self._c.request("GET", "/v1/monitors", params=params)

    def get(self, monitor_id: str) -> dict:
        return self._c.request("GET", f"/v1/monitors/{monitor_id}")

    def update(self, monitor_id: str, **fields: Any) -> dict:
        return self._c.request("PATCH", f"/v1/monitors/{monitor_id}", json=fields)

    def delete(self, monitor_id: str) -> dict:
        return self._c.request("DELETE", f"/v1/monitors/{monitor_id}")

    def pause(self, monitor_id: str) -> dict:
        return self._c.request("POST", f"/v1/monitors/{monitor_id}/pause")

    def resume(self, monitor_id: str) -> dict:
        return self._c.request("POST", f"/v1/monitors/{monitor_id}/resume")


class Incidents(_Resource):
    def list(self, **params: Any) -> dict:
        """Filters: status, monitor, camera, limit, before."""
        return self._c.request("GET", "/v1/incidents", params=params)

    def get(self, incident_id: str) -> dict:
        return self._c.request("GET", f"/v1/incidents/{incident_id}")

    def evidence(self, incident_id: str) -> bytes:
        """The evidence picture (JPEG bytes)."""
        return self._c.request("GET", f"/v1/incidents/{incident_id}/evidence", raw=True)


class Lookbacks(_Resource):
    def list(self, **params: Any) -> dict:
        return self._c.request("GET", "/v1/lookbacks", params=params)

    def get(self, lookback_id: str) -> dict:
        return self._c.request("GET", f"/v1/lookbacks/{lookback_id}")

    def wait(self, lookback_id: str, timeout: float = 300, every: float = 3) -> dict:
        """Poll until the look-back has finished (or ``timeout`` seconds pass)."""
        deadline = time.monotonic() + timeout
        while True:
            lb = self.get(lookback_id)
            if lb.get("status") not in ("queued", "running", "pending") or time.monotonic() > deadline:
                return lb
            time.sleep(every)

    def picture(self, lookback_id: str) -> bytes:
        return self._c.request("GET", f"/v1/lookbacks/{lookback_id}/picture", raw=True)


class WebhookEndpoints(_Resource):
    def create(self, url: str, **fields: Any) -> dict:
        return self._c.request("POST", "/v1/webhook-endpoints", json={"url": url, **fields})

    def list(self) -> dict:
        return self._c.request("GET", "/v1/webhook-endpoints")

    def delete(self, endpoint_id: str) -> dict:
        return self._c.request("DELETE", f"/v1/webhook-endpoints/{endpoint_id}")


class Camly:
    """Client for https://api.camly.ai. The key comes from ``api_key`` or ``CAMLY_API_KEY``."""

    def __init__(self, api_key: Optional[str] = None, base_url: Optional[str] = None,
                 timeout: float = 60, max_retries: int = 2):
        self.api_key = api_key or os.environ.get("CAMLY_API_KEY")
        if not self.api_key:
            raise ValueError("No API key: pass api_key=... or set CAMLY_API_KEY (create one at platform.camly.ai).")
        self.base_url = (base_url or os.environ.get("CAMLY_BASE_URL") or DEFAULT_BASE_URL).rstrip("/")
        self.timeout = timeout
        self.max_retries = max_retries
        self.runs = Runs(self)
        self.agents = Agents(self)
        self.cameras = Cameras(self)
        self.monitors = Monitors(self)
        self.incidents = Incidents(self)
        self.lookbacks = Lookbacks(self)
        self.webhook_endpoints = WebhookEndpoints(self)

    # ------------------------------------------------------------ shortcuts

    def check(self, image: Image, question: str, *, type: str = "event",
              idempotency_key: Optional[str] = None, **config: Any) -> dict:
        """One question about one picture. ``type``: event (yes/no), detect, measure, tracker, read."""
        return self.runs.create(config={"type": type, "question": question, **config}, image=image,
                                idempotency_key=idempotency_key)

    def detect(self, image: Image, classes: Union[list, str] = "auto") -> dict:
        return self.runs.create(config={"type": "detect", "classes": classes}, image=image)

    def read(self, image: Image, question: str, expect: Optional[str] = None) -> dict:
        return self.runs.create(config=_clean({"type": "read", "question": question, "expect": expect}), image=image)

    def chat(self, messages: list, *, image: Optional[Image] = None, incidents: Optional[dict] = None,
             language: str = "en") -> dict:
        """Talk about a picture or your incidents. Send the whole history each time; nothing is stored."""
        body = _clean({"messages": messages, "image": _b64(image) if image is not None else None,
                       "incidents": incidents, "language": language, "stream": False})
        return self.request("POST", "/v1/chat", json=body)

    def balance(self) -> dict:
        return self.request("GET", "/v1/balance")

    # ------------------------------------------------------------ transport

    def request(self, method: str, path: str, *, json: Any = None, params: Optional[dict] = None,
                raw: bool = False, headers: Optional[Dict[str, str]] = None) -> Any:
        """Any endpoint. Retries rate limits and server errors (``max_retries`` times)."""
        url = self.base_url + path
        if params:
            url += "?" + urllib.parse.urlencode(_clean(params))
        data = None if json is None else _json_dumps(json)
        headers = {"Authorization": f"Bearer {self.api_key}", "Accept": "application/json",
                   "User-Agent": "camly-python/0.1.0", **(headers or {})}
        if data is not None:
            headers["Content-Type"] = "application/json"
        attempt = 0
        while True:
            req = urllib.request.Request(url, data=data, headers=headers, method=method)
            try:
                with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                    body = resp.read()
                    if raw:
                        return body
                    return _json_loads(body) if body else {}
            except urllib.error.HTTPError as e:
                body = e.read()
                retry = e.code == 429 or e.code >= 500
                if retry and attempt < self.max_retries:
                    attempt += 1
                    time.sleep(_retry_after(e.headers.get("Retry-After"), attempt))
                    continue
                try:
                    err = _json_loads(body).get("error", {})
                except ValueError:
                    err = {"message": body.decode(errors="replace")[:300]}
                raise CamlyError(e.code, err) from None


def _retry_after(header: Optional[str], attempt: int) -> float:
    try:
        return min(float(header), 30.0)
    except (TypeError, ValueError):
        return min(2.0 ** attempt, 30.0)


def _json_dumps(obj: Any) -> bytes:
    return json.dumps(obj).encode()


def _json_loads(data: bytes) -> Any:
    return json.loads(data)
