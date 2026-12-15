"""Thin async client for the DayLock REST API. The backend owns all business rules."""

from typing import Any

import httpx

from daylock_mcp.config import Settings

class DayLockApiError(Exception):
    """Raised when the backend answers with an error (or can't be reached)."""

    def __init__(self, status_code: int, detail: str) -> None:
        super().__init__(f"DayLock API {status_code}: {detail}")
        self.status_code = status_code
        self.detail = detail

def _drop_none(data: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in data.items() if v is not None}

def _error_detail(response: httpx.Response) -> str:
    """Pull FastAPI's `detail` out of an error response."""
    try:
        body = response.json()
    except ValueError:
        return response.text or response.reason_phrase
    detail = body.get("detail", body) if isinstance(body, dict) else body
    if isinstance(detail, list):  # 422 validation errors: [{loc, msg}, ...]
        return "; ".join(
            f"{'.'.join(str(p) for p in err.get('loc', [])[1:])}: {err.get('msg')}" for err in detail
        )
    return str(detail)

class DayLockApi:
    def __init__(self, client: httpx.AsyncClient) -> None:
        self._client = client

    @classmethod
    def from_settings(cls, settings: Settings) -> "DayLockApi":
        client = httpx.AsyncClient(base_url=settings.api_url, timeout=settings.timeout_seconds)
        return cls(client)

    async def aclose(self) -> None:
        await self._client.aclose()

    async def _request(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        json: dict[str, Any] | None = None,
    ) -> Any:
        try:
            response = await self._client.request(
                method, path, params=_drop_none(params or {}), json=json
            )
        except httpx.RequestError as exc:
            raise DayLockApiError(503, f"Cannot reach DayLock API at {self._client.base_url}: {exc}") from exc
        if response.is_error:
            raise DayLockApiError(response.status_code, _error_detail(response))
        if response.status_code == 204:
            return None
        return response.json()

    # ---- tasks ----
    # GET /api/tasks?date=&status=...
    async def list_tasks(
        self,
        date: str | None = None,
        year: int | None = None,
        month: int | None = None,
        status: str | None = None,
    ) -> list[dict[str, Any]]:
        return await self._request(
            "GET", "/api/tasks", params={"date": date, "year": year, "month": month, "status": status}
        )

    async def get_task(self, task_id: int) -> dict[str, Any]:
        return await self._request("GET", f"/api/tasks/{task_id}")

    async def create_task(
        self, title: str, date: str, description: str = "", status: str = "pending"
    ) -> dict[str, Any]:
        body = {"title": title, "date": date, "description": description, "status": status}
        return await self._request("POST", "/api/tasks", json=body)

    async def update_task(self, task_id: int, **fields: Any) -> dict[str, Any]:
        return await self._request("PUT", f"/api/tasks/{task_id}", json=_drop_none(fields))

    async def delete_task(self, task_id: int) -> None:
        await self._request("DELETE", f"/api/tasks/{task_id}")

    # ---- calendar / history ----
    async def get_calendar(self, year: int, month: int) -> dict[str, Any]:
        return await self._request("GET", f"/api/calendar/{year}/{month}")

    async def get_history(
        self,
        action: str | None = None,
        to_status: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> dict[str, Any]:
        params = {"action": action, "to_status": to_status, "limit": limit, "offset": offset}
        return await self._request("GET", "/api/history", params=params)

    async def get_tracker_summary(self, today: str | None = None) -> dict[str, Any]:
        return await self._request("GET", "/api/history/summary", params={"today": today})