import unittest
from dataclasses import dataclass
from pathlib import Path
import sys


sys.path.insert(0, str(Path(__file__).parents[1] / "skills" / "graces-da-mowang" / "scripts"))

from feishu_docs import (  # noqa: E402
    DuplicateWeeklyDocument,
    FeishuApiError,
    FeishuDocsClient,
    HttpResponse,
    PermissionDenied,
    Unauthorized,
    markdown_to_blocks,
)


@dataclass
class RecordedRequest:
    method: str
    url: str
    headers: dict
    json_body: dict | None
    params: dict | None


class RecordingTransport:
    def __init__(self, responses):
        self.responses = list(responses)
        self.requests = []

    def request(self, method, url, *, headers=None, json_body=None, params=None, timeout=20):
        self.requests.append(RecordedRequest(method, url, headers or {}, json_body, params))
        return self.responses.pop(0)


def response(status=200, body=None):
    return HttpResponse(status=status, body=body if body is not None else {"code": 0, "data": {}})


def ok_token_response(token="tenant-token"):
    return response(body={"code": 0, "tenant_access_token": token, "expire": 7200})


def folder_response(files, has_more=False, page_token=""):
    return response(body={"code": 0, "data": {"files": files, "has_more": has_more, "next_page_token": page_token}})


def blocks_response(document_id, children):
    return response(body={"code": 0, "data": {"items": [{"block_id": document_id, "children": children}]}})


def create_flow_responses():
    return [
        ok_token_response(),
        folder_response([]),
        response(body={"code": 0, "data": {"document": {"document_id": "doc-new"}}}),
        response(),
        blocks_response("doc-new", ["block-heading", "block-text"]),
    ]


def update_flow_responses():
    return [
        ok_token_response(),
        folder_response([{"name": "weekly-title", "token": "doc-existing", "type": "docx"}]),
        blocks_response("doc-existing", ["old-1", "old-2"]),
        response(),
        response(),
        blocks_response("doc-existing", ["block-heading", "block-text"]),
    ]


def duplicate_flow_responses():
    return [
        ok_token_response(),
        folder_response([
            {"name": "weekly-title", "token": "doc-one", "type": "docx"},
            {"name": "weekly-title", "token": "doc-two", "type": "docx"},
        ]),
    ]


class FeishuDocsTests(unittest.TestCase):
    def test_markdown_to_blocks_preserves_headings_bullets_and_links(self):
        blocks = markdown_to_blocks("## 事实\n- 来源：[原帖](https://example.com/note)\n")
        self.assertEqual([block["block_type"] for block in blocks], [4, 12])
        link_run = blocks[1]["bullet"]["elements"][1]["text_run"]
        self.assertEqual(link_run["text_element_style"]["link"]["url"], "https://example.com/note")

    def test_markdown_to_blocks_maps_supported_line_types(self):
        blocks = markdown_to_blocks("# 一\n### 三\n1. 第一项\n---\n普通 [链接](https://example.com)\n")
        self.assertEqual([block["block_type"] for block in blocks], [3, 5, 13, 22, 2])
        self.assertEqual(blocks[2]["ordered"]["elements"][0]["text_run"]["content"], "第一项")
        self.assertEqual(blocks[4]["text"]["elements"][1]["text_run"]["text_element_style"]["link"]["url"], "https://example.com")

    def test_authentication_posts_secret_only_in_json_body(self):
        transport = RecordingTransport([ok_token_response("tenant-token")])
        client = FeishuDocsClient("app-id", "app-secret", transport=transport, sleep=lambda _: None)
        client.authenticate()
        request = transport.requests[0]
        self.assertTrue(request.url.endswith("/auth/v3/tenant_access_token/internal"))
        self.assertEqual(request.json_body, {"app_id": "app-id", "app_secret": "app-secret"})
        self.assertNotIn("app-secret", repr(client))

    def test_non_success_errors_are_normalized_without_secret(self):
        transport = RecordingTransport([
            response(status=500, body={"code": 999, "msg": "broken"}),
            response(status=500, body={"code": 999, "msg": "broken"}),
            response(status=500, body={"code": 999, "msg": "broken"}),
        ])
        client = FeishuDocsClient("app-id", "app-secret", transport=transport, sleep=lambda _: None)
        with self.assertRaises(FeishuApiError) as raised:
            client.authenticate()
        self.assertNotIn("app-secret", str(raised.exception))

    def test_upsert_creates_when_exact_title_is_absent(self):
        client = FeishuDocsClient("app-id", "app-secret", transport=RecordingTransport(create_flow_responses()), sleep=lambda _: None)
        result = client.upsert_markdown("folder", "weekly-title", "## 事实\n内容")
        self.assertEqual(result.action, "created")
        self.assertEqual(result.document_id, "doc-new")

    def test_upsert_ignores_same_named_non_docx_folder_entry(self):
        responses = create_flow_responses()
        responses[1] = folder_response([{"name": "weekly-title", "token": "folder-entry", "type": "folder"}])
        client = FeishuDocsClient("app-id", "app-secret", transport=RecordingTransport(responses), sleep=lambda _: None)
        result = client.upsert_markdown("folder", "weekly-title", "## 事实\n内容")
        self.assertEqual(result.action, "created")
        self.assertEqual(result.document_id, "doc-new")

    def test_upsert_replaces_children_when_exact_title_exists(self):
        transport = RecordingTransport(update_flow_responses())
        client = FeishuDocsClient("app-id", "app-secret", transport=transport, sleep=lambda _: None)
        result = client.upsert_markdown("folder", "weekly-title", "## 事实\n新内容")
        self.assertEqual(result.action, "updated")
        self.assertTrue(any("batch_delete" in request.url for request in transport.requests))
        delete_request = next(request for request in transport.requests if "batch_delete" in request.url)
        self.assertEqual(delete_request.json_body, {"start_index": 0, "end_index": 2})

    def test_upsert_stops_when_duplicate_titles_exist(self):
        client = FeishuDocsClient("app-id", "app-secret", transport=RecordingTransport(duplicate_flow_responses()), sleep=lambda _: None)
        with self.assertRaises(DuplicateWeeklyDocument):
            client.upsert_markdown("folder", "weekly-title", "content")

    def test_upsert_sends_children_in_chunks_of_fifty(self):
        markdown = "\n".join(f"line {number}" for number in range(51))
        responses = [
            ok_token_response(), folder_response([]),
            response(body={"code": 0, "data": {"document": {"document_id": "doc-new"}}}),
            response(), response(), blocks_response("doc-new", ["block"] * 51),
        ]
        transport = RecordingTransport(responses)
        client = FeishuDocsClient("app-id", "app-secret", transport=transport, sleep=lambda _: None)
        client.upsert_markdown("folder", "weekly-title", markdown)
        child_requests = [request for request in transport.requests if request.url.endswith("/children")]
        self.assertEqual([len(request.json_body["children"]) for request in child_requests], [50, 1])

    def test_folder_listing_follows_pagination_before_matching_title(self):
        responses = [
            ok_token_response(),
            folder_response([], has_more=True, page_token="next-page"),
            folder_response([{"name": "weekly-title", "token": "doc-existing", "type": "docx"}]),
            blocks_response("doc-existing", []), response(), blocks_response("doc-existing", ["new"]),
        ]
        transport = RecordingTransport(responses)
        client = FeishuDocsClient("app-id", "app-secret", transport=transport, sleep=lambda _: None)
        result = client.upsert_markdown("folder", "weekly-title", "content")
        self.assertEqual(result.action, "updated")
        list_requests = [request for request in transport.requests if request.url.endswith("/drive/v1/files")]
        self.assertEqual(list_requests[1].params["page_token"], "next-page")

    def test_429_is_retried_at_most_three_total_attempts(self):
        transport = RecordingTransport([ok_token_response(), response(status=429), response(status=429), response(status=429), response(status=429)])
        client = FeishuDocsClient("app-id", "app-secret", transport=transport, sleep=lambda _: None)
        with self.assertRaises(FeishuApiError):
            client.preflight("folder")
        attempts = [request for request in transport.requests if request.url.endswith("/drive/v1/files")]
        self.assertEqual(len(attempts), 3)

    def test_5xx_is_retried_at_most_three_total_attempts(self):
        transport = RecordingTransport([ok_token_response(), response(status=502), response(status=502), response(status=502), response(status=502)])
        client = FeishuDocsClient("app-id", "app-secret", transport=transport, sleep=lambda _: None)
        with self.assertRaises(FeishuApiError):
            client.preflight("folder")
        attempts = [request for request in transport.requests if request.url.endswith("/drive/v1/files")]
        self.assertEqual(len(attempts), 3)

    def test_403_is_never_retried(self):
        transport = RecordingTransport([ok_token_response(), response(status=403)])
        client = FeishuDocsClient("app-id", "app-secret", transport=transport, sleep=lambda _: None)
        with self.assertRaises(PermissionDenied):
            client.preflight("folder")
        attempts = [request for request in transport.requests if request.url.endswith("/drive/v1/files")]
        self.assertEqual(len(attempts), 1)

    def test_one_401_causes_one_reauthentication_before_stopping(self):
        transport = RecordingTransport([ok_token_response("first"), response(status=401), ok_token_response("second"), response(status=401)])
        client = FeishuDocsClient("app-id", "app-secret", transport=transport, sleep=lambda _: None)
        with self.assertRaises(Unauthorized):
            client.preflight("folder")
        auth_attempts = [request for request in transport.requests if request.url.endswith("/tenant_access_token/internal")]
        file_attempts = [request for request in transport.requests if request.url.endswith("/drive/v1/files")]
        self.assertEqual(len(auth_attempts), 2)
        self.assertEqual(len(file_attempts), 2)

    def test_retry_budget_spans_429_and_one_401_refresh(self):
        transport = RecordingTransport([
            ok_token_response("first"),
            response(status=429),
            response(status=401),
            ok_token_response("second"),
            response(status=429),
            response(status=429),
        ])
        client = FeishuDocsClient("app-id", "app-secret", transport=transport, sleep=lambda _: None)
        with self.assertRaises(FeishuApiError):
            client.preflight("folder")
        auth_attempts = [request for request in transport.requests if request.url.endswith("/tenant_access_token/internal")]
        file_attempts = [request for request in transport.requests if request.url.endswith("/drive/v1/files")]
        self.assertEqual(len(auth_attempts), 2)
        self.assertEqual(len(file_attempts), 3)


if __name__ == "__main__":
    unittest.main()
