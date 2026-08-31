"""outline 模块测试：schema 校验、JSON 提取、prompt 组装、LLM 客户端（打桩）、重试。"""

from __future__ import annotations

import json
from typing import Any

import pytest

from reposhow.analysis import RepoAnalysis
from reposhow.errors import (
    LLMConfigError,
    LLMError,
    LLMResponseError,
    LLMTimeoutError,
    OutlineValidationError,
    llm_error_for_status,
)
from reposhow.outline import (
    LLMClient,
    Outline,
    build_messages,
    build_repair_messages,
    extract_json_object,
    generate_outline,
    http_post_json,
    validate_outline_payload,
)


VALID_OUTLINE: dict[str, Any] = {
    "title": "SupplyGuard 项目介绍",
    "subtitle": "守护供应链安全",
    "audience": "开发者",
    "style": "技术分享",
    "chapters": [
        {
            "title": "项目背景",
            "summary": "为什么要做这个项目",
            "slides": [
                {
                    "title": "痛点",
                    "bullets": ["依赖投毒频发", "审计成本高"],
                    "notes": "先抛出行业痛点。",
                },
                {
                    "title": "解决方案",
                    "bullets": ["静态扫描", "依赖画像"],
                    "notes": "介绍总体思路。",
                },
            ],
        },
        {
            "title": "架构设计",
            "summary": "核心架构",
            "slides": [
                {
                    "title": "模块划分",
                    "bullets": ["扫描器", "规则引擎", "报告"],
                    "notes": "逐个模块展开。",
                },
            ],
        },
    ],
}


def make_analysis() -> RepoAnalysis:
    return RepoAnalysis(
        owner="lggyx",
        name="supplyguard",
        description="供应链守护系统",
        url="https://github.com/lggyx/supplyguard",
        primary_language="Rust",
        languages={"Rust": 9150, "JavaScript": 390},
        stars=12,
        topics=["supply-chain"],
        tree_text="src/\n  main.rs",
        files_sample=["README.md", "Cargo.toml"],
        readme_text="# SupplyGuard\n检查供应链风险",
        commits=__import__("reposhow.analysis", fromlist=["CommitStats"]).CommitStats(
            fetched=30, window_days=14, per_week=15.0, last_commit_at="2026-08-20",
            recent_messages=["feat: scanner"],
        ),
    )


# ---------------------------------------------------------------------------
# schema 校验
# ---------------------------------------------------------------------------


def test_valid_outline_parses():
    outline = validate_outline_payload(VALID_OUTLINE)
    assert isinstance(outline, Outline)
    assert outline.title == "SupplyGuard 项目介绍"
    assert outline.slide_count == 3
    assert outline.chapters[0].slides[0].bullets == ["依赖投毒频发", "审计成本高"]


def test_outline_model_parse_from_raw_model():
    outline = Outline.model_validate(VALID_OUTLINE)
    assert outline.slide_count == 3


@pytest.mark.parametrize(
    "mutation, problem_fragment",
    [
        ({"title": "   "}, "主标题"),
        ({"chapters": []}, "chapters"),
        ({"chapters": [{"title": "章", "slides": []}]}, "slides"),
    ],
)
def test_invalid_outline_raises_with_problems(mutation: dict, problem_fragment: str):
    import copy

    payload = copy.deepcopy(VALID_OUTLINE)
    payload.update(mutation)
    with pytest.raises(OutlineValidationError) as exc:
        validate_outline_payload(payload)
    assert exc.value.problems  # 有问题清单
    assert any(problem_fragment in p for p in exc.value.problems)


def test_blank_slide_title_rejected():
    import copy

    payload = copy.deepcopy(VALID_OUTLINE)
    payload["chapters"][0]["slides"][0]["title"] = "  "
    with pytest.raises(OutlineValidationError):
        validate_outline_payload(payload)


def test_too_many_bullets_rejected():
    import copy

    payload = copy.deepcopy(VALID_OUTLINE)
    payload["chapters"][0]["slides"][0]["bullets"] = [f"要点{i}" for i in range(10)]
    with pytest.raises(OutlineValidationError) as exc:
        validate_outline_payload(payload)
    assert any("要点数量" in p for p in exc.value.problems)


def test_extra_fields_ignored_and_empty_bullets_dropped():
    payload = dict(VALID_OUTLINE)
    payload["unexpected_top"] = "x"
    payload["chapters"] = [dict(VALID_OUTLINE["chapters"][0])]
    payload["chapters"][0]["slides"] = [
        {"title": "页面", "bullets": ["", "  ", "有效要点"], "notes": " ok "}
    ]
    outline = validate_outline_payload(payload)
    assert outline.chapters[0].slides[0].bullets == ["有效要点"]
    assert outline.chapters[0].slides[0].notes == "ok"


# ---------------------------------------------------------------------------
# JSON 提取
# ---------------------------------------------------------------------------


def test_extract_json_plain():
    assert extract_json_object('{"a": 1}') == {"a": 1}


def test_extract_json_in_fence():
    text = "```json\n" + json.dumps(VALID_OUTLINE, ensure_ascii=False) + "\n```"
    assert extract_json_object(text)["title"] == VALID_OUTLINE["title"]


def test_extract_json_with_surrounding_text():
    text = "好的，以下是大纲：\n{\"a\": {\"b\": 2}}\n希望有帮助"
    assert extract_json_object(text) == {"a": {"b": 2}}


def test_extract_json_invalid_raises_friendly():
    with pytest.raises(LLMResponseError):
        extract_json_object("这不是 JSON")
    with pytest.raises(LLMResponseError):
        extract_json_object("")
    with pytest.raises(LLMResponseError):
        extract_json_object("[1,2,3]")  # 不是对象


# ---------------------------------------------------------------------------
# prompt 组装
# ---------------------------------------------------------------------------


def test_build_messages_contains_digest_and_requirements():
    analysis = make_analysis()
    messages = build_messages(analysis, style="项目汇报", audience="投资人", max_slides=10)
    assert messages[0]["role"] == "system"
    assert messages[1]["role"] == "user"
    system, user = messages[0]["content"], messages[1]["content"]
    assert "只输出一个 JSON 对象" in system
    assert '"chapters"' in system
    assert "10" in system  # 页数上限写入 system
    assert "lggyx/supplyguard" in user
    assert "Rust" in user
    assert "项目汇报" in user
    assert "投资人" in user
    assert "feat: scanner" in user  # 提交活跃度进入素材


def test_build_repair_messages_includes_problems():
    base = build_messages(make_analysis())
    repair = build_repair_messages(base, '{"title": ""}', ["主标题不能为空"])
    assert len(repair) == 4
    assert repair[-1]["role"] == "user"
    assert "主标题不能为空" in repair[-1]["content"]
    assert repair[-2]["role"] == "assistant"


# ---------------------------------------------------------------------------
# LLM 客户端（打桩 http_post_json）
# ---------------------------------------------------------------------------


class FakeResp:
    def __init__(self, payload: dict[str, Any]) -> None:
        self._payload = payload

    def __enter__(self) -> "FakeResp":
        return self

    def __exit__(self, *args: object) -> None:
        return None

    def read(self) -> bytes:
        return json.dumps(self._payload).encode("utf-8")


def chat_payload(content: str) -> dict[str, Any]:
    return {"choices": [{"message": {"role": "assistant", "content": content}}]}


def stub_client(monkeypatch: pytest.MonkeyPatch, responder) -> LLMClient:
    """responder(url, payload) -> FakeResp；用于捕获请求参数。"""
    captured: dict[str, Any] = {}

    def fake_urlopen(req, timeout: float = 0):
        import json as jsonlib

        captured["url"] = req.full_url
        captured["headers"] = dict(req.header_items())
        captured["payload"] = jsonlib.loads(req.data.decode("utf-8"))
        captured["timeout"] = timeout
        return responder(captured["url"], captured["payload"])

    import reposhow.outline as outline_mod

    monkeypatch.setattr(outline_mod.request, "urlopen", fake_urlopen)
    client = LLMClient(
        base_url="https://api.example.com/v1",
        api_key="sk-test-123456",
        model="test-model",
        timeout=30,
    )
    client.captured = captured  # type: ignore[attr-defined]
    return client


def test_chat_posts_to_chat_completions_endpoint(monkeypatch: pytest.MonkeyPatch):
    client = stub_client(monkeypatch, lambda url, payload: FakeResp(chat_payload("hi")))
    out = client.chat([{"role": "user", "content": "hello"}])
    assert out == "hi"
    cap = client.captured  # type: ignore[attr-defined]
    assert cap["url"] == "https://api.example.com/v1/chat/completions"
    assert cap["payload"]["model"] == "test-model"
    assert cap["payload"]["messages"][0]["content"] == "hello"
    assert cap["payload"]["stream"] is False
    # 鉴权头存在，且错误路径之外不打印密钥
    assert cap["headers"].get("Authorization") == "Bearer sk-test-123456"


def test_chat_extracts_json_via_complete_json(monkeypatch: pytest.MonkeyPatch):
    content = "```json\n{" + '"title": "T", "chapters": []}' + "\n```"
    client = stub_client(monkeypatch, lambda url, payload: FakeResp(chat_payload(content)))
    data = client.complete_json([{"role": "user", "content": "x"}])
    assert data == {"title": "T", "chapters": []}


def test_chat_missing_config_raises_config_error(monkeypatch: pytest.MonkeyPatch):
    client = LLMClient(base_url="https://x/v1", api_key="", model="m")
    with pytest.raises(LLMConfigError):
        client.chat([{"role": "user", "content": "x"}])


def test_http_error_maps_to_llm_error(monkeypatch: pytest.MonkeyPatch):
    from urllib import error as urlerror

    def fake_urlopen(req, timeout: float = 0):
        raise urlerror.HTTPError(req.full_url, 401, "Unauthorized", {}, None)  # type: ignore[arg-type]

    import reposhow.outline as outline_mod

    monkeypatch.setattr(outline_mod.request, "urlopen", fake_urlopen)
    client = LLMClient(base_url="https://x/v1", api_key="sk-x", model="m")
    with pytest.raises(LLMError) as exc:
        client.chat([{"role": "user", "content": "x"}])
    assert "鉴权" in exc.value.message
    assert "OPENAI_API_KEY" in exc.value.suggestion
    # 错误信息不包含密钥明文
    assert "sk-x" not in exc.value.display()


def test_timeout_maps_to_llm_timeout_error(monkeypatch: pytest.MonkeyPatch):
    from urllib import error as urlerror

    def fake_urlopen(req, timeout: float = 0):
        raise urlerror.URLError(reason="timed out")

    import reposhow.outline as outline_mod

    monkeypatch.setattr(outline_mod.request, "urlopen", fake_urlopen)
    client = LLMClient(base_url="https://x/v1", api_key="sk-x", model="m", timeout=5)
    with pytest.raises(LLMTimeoutError) as exc:
        client.chat([{"role": "user", "content": "x"}])
    assert "5 秒" in exc.value.message


def test_bad_shape_response_raises_response_error(monkeypatch: pytest.MonkeyPatch):
    client = stub_client(monkeypatch, lambda url, payload: FakeResp({"error": "no choices"}))
    with pytest.raises(LLMResponseError):
        client.chat([{"role": "user", "content": "x"}])


@pytest.mark.parametrize(
    ("status", "fragment"),
    [(401, "鉴权"), (404, "OPENAI_BASE_URL"), (429, "速率限制"), (503, "服务端错误")],
)
def test_llm_error_for_status_suggestions(status: int, fragment: str):
    err = llm_error_for_status(status, "detail")
    assert isinstance(err, LLMError)
    assert fragment in err.suggestion or fragment in err.message


# ---------------------------------------------------------------------------
# generate_outline 重试编排
# ---------------------------------------------------------------------------


class ScriptedLLM:
    """按脚本依次返回内容的假 LLM 客户端。"""

    def __init__(self, responses: list[str]) -> None:
        self.responses = list(responses)
        self.calls: list[list[dict[str, str]]] = []

    def chat(self, messages, temperature: float = 0.4) -> str:  # noqa: ARG002
        self.calls.append(messages)
        return self.responses.pop(0)


def test_generate_outline_success_first_attempt():
    analysis = make_analysis()
    llm = ScriptedLLM([json.dumps(VALID_OUTLINE, ensure_ascii=False)])
    outline = generate_outline(llm, analysis)
    assert outline.title == VALID_OUTLINE["title"]
    assert len(llm.calls) == 1


def test_generate_outline_repairs_after_schema_failure():
    analysis = make_analysis()
    bad = json.dumps({"title": "", "chapters": []}, ensure_ascii=False)
    good = json.dumps(VALID_OUTLINE, ensure_ascii=False)
    llm = ScriptedLLM([bad, good])
    outline = generate_outline(llm, analysis)
    assert outline.title == VALID_OUTLINE["title"]
    assert len(llm.calls) == 2
    # 第二次请求包含修复反馈
    assert "主标题" in llm.calls[1][-1]["content"]


def test_generate_outline_repairs_after_json_parse_failure():
    analysis = make_analysis()
    good = json.dumps(VALID_OUTLINE, ensure_ascii=False)
    llm = ScriptedLLM(["抱歉我不会输出 JSON", good])
    outline = generate_outline(llm, analysis)
    assert outline.slide_count == 3
    assert len(llm.calls) == 2


def test_generate_outline_exhausts_attempts():
    analysis = make_analysis()
    bad = json.dumps({"title": "", "chapters": []}, ensure_ascii=False)
    llm = ScriptedLLM([bad, bad])
    with pytest.raises(OutlineValidationError):
        generate_outline(llm, analysis, max_attempts=2)
    assert len(llm.calls) == 2


def test_generate_outline_on_attempt_callback():
    analysis = make_analysis()
    llm = ScriptedLLM([json.dumps(VALID_OUTLINE, ensure_ascii=False)])
    events: list[tuple[int, str]] = []
    generate_outline(llm, analysis, on_attempt=lambda n, kind: events.append((n, kind)))
    assert events == [(1, "initial")]
