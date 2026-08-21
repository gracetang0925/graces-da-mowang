# Task 2 report — Feishu document writer

## Implementation

Added a standard-library-only Feishu Docx client and its offline unittest suite.

- `markdown_to_blocks` converts headings 1–3, bullets, ordered items, dividers, paragraphs, and inline Markdown links to Docx block payloads.
- `FeishuDocsClient` obtains a tenant token, paginates folders, detects exact-title duplicates, creates or replaces document children, writes child blocks in chunks of at most 50, and verifies the resulting direct-child count.
- The injected `Transport` and `sleep` dependencies keep all tests offline. `UrllibTransport` is available for the future CLI integration without reading credentials itself.
- Authentication and API failures normalize to the requested exceptions. Exception messages and `repr(client)` do not include the app secret or request payloads. 429/5xx retry at most three total attempts, 403 never retries, and a 401 triggers one token refresh before a final unauthorized failure.

## TDD evidence

RED, before production code existed:

```text
python3 -m unittest tests.test_feishu_docs -v
ModuleNotFoundError: No module named 'feishu_docs'
```

GREEN, focused suite after implementation:

```text
python3 -m unittest tests.test_feishu_docs -v
Ran 13 tests
OK
```

The retry-cap tests were strengthened during self-review to use persistent responses and assert exactly three calls, so a fourth retry cannot satisfy the test.

## Verification and self-review

- `python3 -m unittest tests.test_feishu_docs -v`
- `python3 -m unittest discover -s tests -p 'test_*.py' -v`
- `python3 -m py_compile skills/graces-da-mowang/scripts/feishu_docs.py`
- `git diff --check`

Reviewed the public APIs against Task 2: only the listed Feishu routes are used; create/update/duplicate semantics use exact titles; deletion uses `[0, current_child_count)`; all child writes are bounded to 50; response errors do not surface secrets.

## Concerns

The client deliberately supports only the rendered weekly-report Markdown subset, not general Markdown. The future CLI must inject `UrllibTransport` explicitly and supply credentials from its approved configuration path; this module neither reads credentials nor makes requests unless its transport is called.

## Fix round 1

The retry budget now counts every original API-operation attempt, including the response that triggers its single allowed 401 refresh. Authentication is still counted separately. This prevents a `429 -> 401 -> 429 -> 429` sequence from issuing a fourth original request.

RED before the retry-budget fix:

```text
python3 -m unittest tests.test_feishu_docs.FeishuDocsTests.test_retry_budget_spans_429_and_one_401_refresh -v
FAIL: AssertionError: 4 != 3
Ran 1 test
FAILED (failures=1)
```

GREEN after the fix:

```text
python3 -m unittest tests.test_feishu_docs.FeishuDocsTests.test_retry_budget_spans_429_and_one_401_refresh -v
Ran 1 test
OK

python3 -m unittest tests.test_feishu_docs -v
Ran 14 tests
OK
```
