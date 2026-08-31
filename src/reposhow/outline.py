"""两段式链路第一段：仓库分析素材 -> LLM -> 结构化大纲（pydantic schema 校验）。

- OpenAI 兼容接口（OPENAI_BASE_URL / OPENAI_API_KEY / OPENAI_MODEL，渠道可配）；
- 大纲 JSON 通过 pydantic 严格校验，不合法时自动携带错误反馈重试一次；
- schema 校验失败 / LLM 超时等均有带建议的友好错误（见 errors.py）。
"""

from __future__ import annotations

import json
from typing import Any, Callable
from urllib import error, request

from pydantic import BaseModel, Field, ValidationError, field_validator

from .analysis import RepoAnalysis
from .errors import (
    LLMConfigError,
    LLMError,
    LLMResponseError,
    LLMTimeoutError,
    OutlineValidationError,
    llm_error_for_status,
)

MAX_CHAPTERS = 12
MAX_SLIDES_PER_CHAPTER = 10
MAX_BULLETS = 8

OUTLINE_SYSTEM_PROMPT = """你是一位资深技术布道师，擅长把开源仓库讲成清晰动人的技术分享。
你会收到一个 GitHub 仓库的分析素材，请输出一份 PPT 大纲。

输出要求（必须严格遵守）:
1. 只输出一个 JSON 对象，不要输出任何解释、前后缀或 Markdown 代码块；
2. JSON 顶层字段:
   - "title": 演示文稿主标题（string，≤60 字）
   - "subtitle": 副标题（string，可为空）
   - "audience": 目标受众描述（string）
   - "style": 演示风格描述（string）
   - "chapters": 章节数组，每章包含:
     - "title": 章节标题（string，≤40 字）
     - "summary": 一句话章节摘要（string，≤80 字）
     - "slides": 该章的页面数组，每页包含:
       - "title": 页面标题（string，≤40 字）
       - "bullets": 要点数组（string 数组，3-5 条，每条 ≤40 字）
       - "notes": 演讲备注（string，1-2 句，口语化）
3. 章节数 3-5 章，每章 2-4 页；全文总页数不超过 {max_slides} 页；
4. 所有文本使用简体中文（专有名词/代码除外）；
5. 内容必须基于素材中的真实信息，禁止编造数据；要点具体、有信息量，避免空话。
"""


# ---------------------------------------------------------------------------
# 大纲 schema
# ---------------------------------------------------------------------------


class SlideOutline(BaseModel):
    """单页大纲。"""

    title: str
    bullets: list[str] = Field(default_factory=list)
    notes: str = ""

    @field_validator("title")
    @classmethod
    def _title_not_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("页面标题不能为空")
        if len(value) > 120:
            raise ValueError("页面标题过长（>120 字符）")
        return value

    @field_validator("bullets")
    @classmethod
    def _bullets_clean(cls, value: list[str]) -> list[str]:
        cleaned = [b.strip() for b in value if b and b.strip()]
        if len(cleaned) > MAX_BULLETS:
            raise ValueError(f"要点数量超过 {MAX_BULLETS} 条")
        for bullet in cleaned:
            if len(bullet) > 200:
                raise ValueError("单条要点过长（>200 字符）")
        return cleaned

    @field_validator("notes")
    @classmethod
    def _notes_clean(cls, value: str) -> str:
        return value.strip()


class ChapterOutline(BaseModel):
    """章节大纲。"""

    title: str
    summary: str = ""
    slides: list[SlideOutline] = Field(min_length=1, max_length=MAX_SLIDES_PER_CHAPTER)

    @field_validator("title")
    @classmethod
    def _title_not_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("章节标题不能为空")
        if len(value) > 120:
            raise ValueError("章节标题过长（>120 字符）")
        return value

    @field_validator("summary")
    @classmethod
    def _summary_clean(cls, value: str) -> str:
        return value.strip()


class Outline(BaseModel):
    """一份完整的 PPT 大纲。"""

    title: str
    subtitle: str = ""
    audience: str = ""
    style: str = ""
    chapters: list[ChapterOutline] = Field(min_length=1, max_length=MAX_CHAPTERS)

    @field_validator("title")
    @classmethod
    def _title_not_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("主标题不能为空")
        if len(value) > 200:
            raise ValueError("主标题过长（>200 字符）")
        return value

    @field_validator("subtitle", "audience", "style")
    @classmethod
    def _strip(cls, value: str) -> str:
        return value.strip()

    @property
    def slide_count(self) -> int:
        """内容页总数（不含封面/章节页/结束页）。"""
        return sum(len(ch.slides) for ch in self.chapters)


def validate_outline_payload(payload: Any) -> Outline:
    """校验 LLM 输出的原始 dict；失败时抛出列出全部问题的 OutlineValidationError。"""
    try:
        return Outline.model_validate(payload)
    except ValidationError as exc:
        problems: list[str] = []
        for err in exc.errors():
            path = ".".join(str(p) for p in err.get("loc", ()) if p != "__root__")
            location = f"（位于 {path}）" if path else ""
            problems.append(f"{err.get('msg', '字段不合法')}{location}")
        raise OutlineValidationError(problems) from exc


# ---------------------------------------------------------------------------
# JSON 提取
# ---------------------------------------------------------------------------


def extract_json_object(text: str) -> dict[str, Any]:
    """从 LLM 输出文本中提取 JSON 对象（容忍代码块包裹与前后缀文本）。"""
    if not text or not text.strip():
        raise LLMResponseError("LLM 返回了空内容", "请稍后重试；若持续出现请更换 OPENAI_MODEL。")

    cleaned = text.strip()
    # 去掉 Markdown 代码块围栏
    if "```" in cleaned:
        parts = cleaned.split("```")
        # 取第一个非空片段（```json ... ``` 的内容）
        for part in parts[1:] if cleaned.startswith("```") else parts:
            candidate = part.strip()
            if candidate.startswith("json"):
                candidate = candidate[4:].strip()
            if candidate.startswith("{"):
                cleaned = candidate
                break

    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start != -1 and end > start:
        cleaned = cleaned[start : end + 1]

    try:
        data = json.loads(cleaned)
    except json.JSONDecodeError as exc:
        raise LLMResponseError(
            "LLM 返回的内容不是合法 JSON",
            "已内置重试机制；若持续出现，请更换 OPENAI_MODEL（选择指令遵循更好的模型）。",
        ) from exc

    if not isinstance(data, dict):
        raise LLMResponseError(
            "LLM 返回的 JSON 不是对象",
            "请更换 OPENAI_MODEL 后重试。",
        )
    return data


# ---------------------------------------------------------------------------
# prompt 组装
# ---------------------------------------------------------------------------


def build_messages(
    analysis: RepoAnalysis,
    style: str = "技术分享",
    audience: str = "开发者",
    max_slides: int = 12,
) -> list[dict[str, str]]:
    """组装 LLM 对话消息（system 契约 + user 素材与要求）。"""
    system = OUTLINE_SYSTEM_PROMPT.format(max_slides=max_slides)
    user_lines = [
        "请根据以下仓库分析素材生成 PPT 大纲 JSON。",
        "",
        f"== 仓库素材 ==",
        analysis.to_prompt_digest(),
        "",
        "== 本次要求 ==",
        f"- 演示风格: {style}",
        f"- 目标受众: {audience}",
        f"- 总页数上限: {max_slides}",
        "- 大纲结构: 封面自我介绍之外的 3-5 个章节，突出项目定位、架构设计、核心功能与适用场景",
    ]
    return [
        {"role": "system", "content": system},
        {"role": "user", "content": "\n".join(user_lines)},
    ]


def build_repair_messages(
    messages: list[dict[str, str]],
    bad_output: str,
    problems: list[str],
) -> list[dict[str, str]]:
    """schema 校验失败后的修复轮消息：附上原输出与问题清单。"""
    problem_list = "\n".join(f"- {p}" for p in problems)
    feedback = (
        "你上一次输出的 JSON 未通过校验，问题如下:\n"
        f"{problem_list}\n\n"
        "你上一次的输出:\n"
        f"{bad_output[:4000]}\n\n"
        "请严格按 system 中的 schema 重新输出完整的 JSON（只输出 JSON，不要解释）。"
    )
    return messages + [
        {"role": "assistant", "content": bad_output[:4000]},
        {"role": "user", "content": feedback},
    ]


# ---------------------------------------------------------------------------
# LLM 客户端（OpenAI 兼容）
# ---------------------------------------------------------------------------


def http_post_json(url: str, payload: dict[str, Any], headers: dict[str, str], timeout: float) -> dict[str, Any]:
    """网络 seam：POST JSON 并解析响应。测试可整体替换/打桩。"""
    body = json.dumps(payload).encode("utf-8")
    req = request.Request(url, data=body, headers=headers, method="POST")
    try:
        with request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
    except error.HTTPError as exc:
        try:
            detail = exc.read().decode("utf-8", errors="replace")[:300]
        except Exception:  # fp 为空等情况下兜底
            detail = str(getattr(exc, "msg", exc))
        raise llm_error_for_status(exc.code, detail) from exc
    except error.URLError as exc:
        reason = str(getattr(exc, "reason", exc))
        if "timed out" in reason.lower() or "timeout" in reason.lower():
            raise LLMTimeoutError(timeout) from exc
        raise LLMError(
            f"LLM 渠道连接失败: {reason}",
            "请检查网络/代理，以及 OPENAI_BASE_URL 是否正确。",
        ) from exc
    except TimeoutError as exc:
        raise LLMTimeoutError(timeout) from exc

    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise LLMResponseError("LLM 渠道返回了非法 JSON 响应", "请稍后重试或更换渠道。") from exc
    if not isinstance(data, dict):
        raise LLMResponseError("LLM 渠道响应格式异常", "请稍后重试或更换渠道。")
    return data


class LLMClient:
    """OpenAI 兼容 chat completions 客户端。"""

    def __init__(
        self,
        base_url: str,
        api_key: str,
        model: str,
        timeout: float = 90.0,
    ) -> None:
        self.base_url = (base_url or "").rstrip("/")
        self.api_key = api_key
        self.model = model
        self.timeout = timeout

    def _endpoint(self) -> str:
        if self.base_url.endswith("/chat/completions"):
            return self.base_url
        return f"{self.base_url}/chat/completions"

    def chat(self, messages: list[dict[str, str]], temperature: float = 0.4) -> str:
        """发起一次 chat 请求，返回 assistant 文本。错误信息绝不包含密钥。"""
        if not self.api_key or not self.model:
            raise LLMConfigError()

        data = http_post_json(
            self._endpoint(),
            {
                "model": self.model,
                "messages": messages,
                "temperature": temperature,
                "stream": False,
            },
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self.api_key}",
            },
            timeout=self.timeout,
        )

        choices = data.get("choices") or []
        if not choices or not isinstance(choices[0], dict):
            raise LLMResponseError(
                f"LLM 响应缺少 choices（model={self.model}）",
                "请确认 OPENAI_MODEL 是否为该渠道的有效模型名。",
            )
        message = choices[0].get("message") or {}
        content = message.get("content")
        if not isinstance(content, str) or not content.strip():
            raise LLMResponseError(
                "LLM 响应内容为空",
                "请稍后重试；若持续出现请更换 OPENAI_MODEL。",
            )
        return content

    def complete_json(self, messages: list[dict[str, str]], temperature: float = 0.4) -> dict[str, Any]:
        """chat + JSON 提取。"""
        return extract_json_object(self.chat(messages, temperature=temperature))


def build_llm_client(settings: Any) -> LLMClient:
    """从 Settings 构造 LLMClient（缺失配置抛 LLMConfigError）。"""
    settings.require_llm()
    return LLMClient(
        base_url=settings.openai_base_url,
        api_key=settings.openai_api_key,
        model=settings.openai_model,
        timeout=settings.openai_timeout,
    )


# ---------------------------------------------------------------------------
# 大纲生成（含一次修复重试）
# ---------------------------------------------------------------------------


def generate_outline(
    client: LLMClient,
    analysis: RepoAnalysis,
    style: str = "技术分享",
    audience: str = "开发者",
    max_slides: int = 12,
    max_attempts: int = 2,
    on_attempt: Callable[[int, str], None] | None = None,
) -> Outline:
    """生成并校验大纲；JSON 解析失败或 schema 不合法时携带错误反馈自动重试。"""
    base_messages = build_messages(analysis, style=style, audience=audience, max_slides=max_slides)
    last_problems: list[str] = []
    last_text = ""
    last_error: Exception | None = None

    for attempt in range(1, max_attempts + 1):
        if on_attempt is not None:
            on_attempt(attempt, "repair" if last_error else "initial")
        messages = (
            build_repair_messages(base_messages, last_text, last_problems)
            if last_error
            else base_messages
        )
        text = client.chat(messages)
        last_text = text
        try:
            payload = extract_json_object(text)
            return validate_outline_payload(payload)
        except OutlineValidationError as exc:
            last_problems = exc.problems
            last_error = exc
        except LLMResponseError as exc:
            last_problems = [f"输出不是合法 JSON（{exc.message}）"]
            last_error = exc

    assert last_error is not None
    if isinstance(last_error, OutlineValidationError):
        raise last_error
    raise LLMResponseError(
        f"多次尝试后 LLM 输出仍无法解析: {last_error.message}",
        last_error.suggestion,
    )


__all__ = [
    "Outline",
    "ChapterOutline",
    "SlideOutline",
    "validate_outline_payload",
    "extract_json_object",
    "build_messages",
    "build_repair_messages",
    "LLMClient",
    "LLMError",
    "generate_outline",
    "build_llm_client",
]
