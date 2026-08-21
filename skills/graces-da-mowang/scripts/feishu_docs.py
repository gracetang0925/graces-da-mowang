"""Small, dependency-free Feishu Docx writer for weekly reports."""

from __future__ import annotations

from dataclasses import dataclass
import json
import re
from typing import Callable, Protocol
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


API_ROOT = "https://open.feishu.cn/open-apis"
MAX_ATTEMPTS = 3
BLOCK_CHUNK_SIZE = 50


@dataclass
class HttpResponse:
    """Transport response used by the client and its offline tests."""

    status: int
    body: dict[str, object]


class Transport(Protocol):
    def request(
        self,
        method: str,
        url: str,
        *,
        headers: dict[str, str] | None = None,
        json_body: dict[str, object] | None = None,
        params: dict[str, object] | None = None,
        timeout: int = 20,
    ) -> HttpResponse: ...


class UrllibTransport:
    """Standard-library HTTP transport; tests can inject a deterministic one."""

    def request(self, method, url, *, headers=None, json_body=None, params=None, timeout=20):
        if params:
            from urllib.parse import urlencode
            url = f"{url}?{urlencode(params)}"
        data = None if json_body is None else json.dumps(json_body).encode("utf-8")
        request_headers = dict(headers or {})
        if data is not None:
            request_headers.setdefault("Content-Type", "application/json; charset=utf-8")
        request = Request(url, data=data, headers=request_headers, method=method)
        try:
            with urlopen(request, timeout=timeout) as result:  # nosec B310 - Feishu URL is fixed by client calls
                raw = result.read().decode("utf-8")
                return HttpResponse(result.status, json.loads(raw) if raw else {})
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise FeishuApiError("Feishu response was malformed") from exc
        except HTTPError as exc:
            raw = exc.read().decode("utf-8", errors="replace")
            try:
                body = json.loads(raw) if raw else {}
            except json.JSONDecodeError:
                body = {}
            return HttpResponse(exc.code, body if isinstance(body, dict) else {})
        except (URLError, OSError) as exc:
            raise FeishuApiError("Feishu transport failure") from exc


class FeishuApiError(RuntimeError):
    pass


class Unauthorized(FeishuApiError):
    pass


class PermissionDenied(FeishuApiError):
    pass


class DuplicateWeeklyDocument(FeishuApiError):
    pass


@dataclass(frozen=True)
class UpsertResult:
    action: str
    document_id: str


_LINK = re.compile(r"\[([^\]]+)\]\((https?://[^\s)]+)\)")
_HEADING = re.compile(r"^(#{1,3})\s+(.+?)\s*$")
_BULLET = re.compile(r"^\s*[-*+]\s+(.+?)\s*$")
_ORDERED = re.compile(r"^\s*\d+[.)]\s+(.+?)\s*$")
_DIVIDER = re.compile(r"^\s*(?:---+|\*\*\*+)\s*$")


def _elements(text: str) -> list[dict[str, object]]:
    elements: list[dict[str, object]] = []
    cursor = 0
    for match in _LINK.finditer(text):
        if match.start() > cursor:
            elements.append({"text_run": {"content": text[cursor:match.start()], "text_element_style": {}}})
        elements.append({"text_run": {"content": match.group(1), "text_element_style": {"link": {"url": match.group(2)}}}})
        cursor = match.end()
    if cursor < len(text) or not elements:
        elements.append({"text_run": {"content": text[cursor:], "text_element_style": {}}})
    return elements


def markdown_to_blocks(markdown: str) -> list[dict[str, object]]:
    """Convert the plain-Markdown weekly report subset to Docx child blocks."""
    blocks: list[dict[str, object]] = []
    for raw_line in markdown.splitlines():
        if not raw_line.strip():
            continue
        if _DIVIDER.match(raw_line):
            blocks.append({"block_type": 22, "divider": {}})
            continue
        heading = _HEADING.match(raw_line)
        if heading:
            level = len(heading.group(1))
            key = f"heading{level}"
            blocks.append({"block_type": level + 2, key: {"elements": _elements(heading.group(2))}})
            continue
        bullet = _BULLET.match(raw_line)
        if bullet:
            blocks.append({"block_type": 12, "bullet": {"elements": _elements(bullet.group(1))}})
            continue
        ordered = _ORDERED.match(raw_line)
        if ordered:
            blocks.append({"block_type": 13, "ordered": {"elements": _elements(ordered.group(1))}})
            continue
        blocks.append({"block_type": 2, "text": {"elements": _elements(raw_line)}})
    return blocks


class FeishuDocsClient:
    def __init__(self, app_id: str, app_secret: str, *, transport: Transport, sleep: Callable[[float], None]):
        self._app_id = app_id
        self._app_secret = app_secret
        self._transport = transport
        self._sleep = sleep
        self._tenant_access_token: str | None = None

    def __repr__(self) -> str:
        return f"FeishuDocsClient(app_id={self._app_id!r}, transport={type(self._transport).__name__})"

    def authenticate(self) -> None:
        response = self._send(
            "POST",
            "/auth/v3/tenant_access_token/internal",
            json_body={"app_id": self._app_id, "app_secret": self._app_secret},
            with_auth=False,
        )
        token = response.get("tenant_access_token")
        if not isinstance(token, str) or not token:
            raise FeishuApiError("Feishu authentication response missing tenant token")
        self._tenant_access_token = token

    def preflight(self, folder_token: str) -> None:
        self._list_folder(folder_token)

    def upsert_markdown(self, folder_token: str, title: str, markdown: str) -> UpsertResult:
        matches = [
            file for file in self._list_folder(folder_token)
            if file.get("name") == title and file.get("type") == "docx"
        ]
        if len(matches) > 1:
            raise DuplicateWeeklyDocument("multiple Feishu files have the requested weekly title")
        blocks = markdown_to_blocks(markdown)
        if not matches:
            document_id = self._create_document(folder_token, title)
            self._append_children(document_id, blocks)
            self._verify_children(document_id, len(blocks))
            return UpsertResult("created", document_id)
        document_id = self._document_id(matches[0])
        old_child_count = self._child_count(document_id)
        if old_child_count:
            self._delete_children(document_id, old_child_count)
        self._append_children(document_id, blocks)
        self._verify_children(document_id, len(blocks))
        return UpsertResult("updated", document_id)

    def _send(self, method, path, *, json_body=None, params=None, with_auth=True) -> dict[str, object]:
        reauthenticated = False
        operation_attempts = 0
        request_attempts = 0
        while True:
            if with_auth and self._tenant_access_token is None:
                self.authenticate()
            headers = {"Authorization": f"Bearer {self._tenant_access_token}"} if with_auth else {}
            response = self._transport.request(
                method,
                API_ROOT + path,
                headers=headers,
                json_body=json_body,
                params=params,
                timeout=20,
            )
            request_attempts += 1
            if with_auth:
                operation_attempts += 1
            status = response.status
            body = response.body if isinstance(response.body, dict) else {}
            if 200 <= status < 300 and body.get("code", 0) == 0:
                return body
            if with_auth and status == 401 and not reauthenticated and operation_attempts < MAX_ATTEMPTS:
                reauthenticated = True
                self._tenant_access_token = None
                self.authenticate()
                continue
            if status == 403:
                raise PermissionDenied("Feishu request was denied")
            if status == 401:
                raise Unauthorized("Feishu authentication was rejected")
            attempts = operation_attempts if with_auth else request_attempts
            if (status == 429 or status >= 500) and attempts < MAX_ATTEMPTS:
                self._sleep(float(attempts))
                continue
            raise FeishuApiError(f"Feishu API request failed with status {status}")

    def _list_folder(self, folder_token: str) -> list[dict[str, object]]:
        files: list[dict[str, object]] = []
        page_token: str | None = None
        while True:
            params: dict[str, object] = {"folder_token": folder_token, "page_size": 200}
            if page_token:
                params["page_token"] = page_token
            body = self._send("GET", "/drive/v1/files", params=params)
            data = _data(body)
            page_files = data.get("files", [])
            if not isinstance(page_files, list) or any(not isinstance(item, dict) for item in page_files):
                raise FeishuApiError("Feishu folder listing response was malformed")
            files.extend(page_files)
            if not data.get("has_more"):
                return files
            next_token = data.get("next_page_token")
            if not isinstance(next_token, str) or not next_token:
                raise FeishuApiError("Feishu folder pagination response was malformed")
            page_token = next_token

    def _create_document(self, folder_token: str, title: str) -> str:
        body = self._send("POST", "/docx/v1/documents", json_body={"folder_token": folder_token, "title": title})
        document = _data(body).get("document")
        if not isinstance(document, dict):
            raise FeishuApiError("Feishu document creation response was malformed")
        return self._document_id(document)

    def _delete_children(self, document_id: str, count: int) -> None:
        self._send(
            "DELETE",
            f"/docx/v1/documents/{document_id}/blocks/{document_id}/children/batch_delete",
            json_body={"start_index": 0, "end_index": count},
        )

    def _append_children(self, document_id: str, blocks: list[dict[str, object]]) -> None:
        for start in range(0, len(blocks), BLOCK_CHUNK_SIZE):
            self._send(
                "POST",
                f"/docx/v1/documents/{document_id}/blocks/{document_id}/children",
                json_body={"children": blocks[start:start + BLOCK_CHUNK_SIZE]},
            )

    def _child_count(self, document_id: str) -> int:
        body = self._send("GET", f"/docx/v1/documents/{document_id}/blocks")
        items = _data(body).get("items")
        if not isinstance(items, list):
            raise FeishuApiError("Feishu blocks response was malformed")
        for item in items:
            if isinstance(item, dict) and item.get("block_id") == document_id:
                children = item.get("children", [])
                if isinstance(children, list):
                    return len(children)
                break
        raise FeishuApiError("Feishu document root block was not returned")

    def _verify_children(self, document_id: str, expected: int) -> None:
        if self._child_count(document_id) != expected:
            raise FeishuApiError("Feishu document block verification failed")

    @staticmethod
    def _document_id(file: dict[str, object]) -> str:
        for key in ("document_id", "token"):
            value = file.get(key)
            if isinstance(value, str) and value:
                return value
        raise FeishuApiError("Feishu document response was missing an identifier")


def _data(body: dict[str, object]) -> dict[str, object]:
    data = body.get("data")
    if not isinstance(data, dict):
        raise FeishuApiError("Feishu API response was malformed")
    return data
