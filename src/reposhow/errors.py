"""统一错误类型：所有面向用户的错误都携带友好的「建议」信息。

CLI 层捕获 RepoShowError 后打印「错误 + 建议」，保证：
- 仓库不存在 / 私有仓无权限 / 速率限制
- LLM 未配置 / 超时 / 响应不合法
- 大纲 schema 校验失败
- 渲染失败
均有友好输出与重试建议。
"""

from __future__ import annotations


class RepoShowError(Exception):
    """RepoShow 基础错误：message 给用户看，suggestion 给出重试建议。"""

    suggestion: str = ""

    def __init__(self, message: str, suggestion: str = "") -> None:
        super().__init__(message)
        self.message = message
        self.suggestion = suggestion

    def display(self) -> str:
        text = f"错误: {self.message}"
        if self.suggestion:
            text += f"\n建议: {self.suggestion}"
        return text


# ---------------------------------------------------------------------------
# 配置相关
# ---------------------------------------------------------------------------


class ConfigError(RepoShowError):
    """配置缺失或格式不正确（.env / 环境变量）。"""


# ---------------------------------------------------------------------------
# GitHub 相关
# ---------------------------------------------------------------------------


class GitHubAPIError(RepoShowError):
    """GitHub API 请求失败（网络 / 限流 / 权限等）。"""

    def __init__(
        self,
        message: str,
        suggestion: str = "",
        status: int | None = None,
    ) -> None:
        super().__init__(message, suggestion)
        self.status = status


def github_error_for_status(status: int, detail: str) -> GitHubAPIError:
    """把 GitHub HTTP 状态码映射为带建议的友好错误。"""
    if status == 404:
        return GitHubAPIError(
            f"仓库不存在或无权访问（{detail}）",
            "请检查 owner/repo 拼写；若为私有仓库，请在 .env 中配置具备 repo 权限的 "
            "GITHUB_TOKEN（运行 reposhow init 可校验）。",
            status=404,
        )
    if status == 401:
        return GitHubAPIError(
            "GITHUB_TOKEN 无效或已过期",
            "请到 https://github.com/settings/tokens 重新生成 Token，并更新 .env。",
            status=401,
        )
    if status == 403:
        return GitHubAPIError(
            "GitHub API 速率限制或资源不可访问",
            "请稍后重试；若未配置 GITHUB_TOKEN（60 次/小时），建议配置后重试（5000 次/小时）。",
            status=403,
        )
    if status == 422:
        return GitHubAPIError(
            f"GitHub 拒绝了请求（{detail}）",
            "请检查参数（分支名 / 文件路径）是否正确。",
            status=422,
        )
    return GitHubAPIError(
        f"GitHub API 返回 HTTP {status}: {detail}",
        "请稍后重试；若持续失败请检查网络或代理设置。",
        status=status,
    )


def llm_error_for_status(status: int, detail: str) -> "LLMError":
    """把 LLM 渠道 HTTP 状态码映射为带建议的友好错误（绝不包含密钥）。"""
    detail = detail[:200]
    if status in (401, 403):
        return LLMError(
            f"LLM 渠道鉴权失败（HTTP {status}）",
            "请检查 .env 中 OPENAI_API_KEY 是否正确、是否具备该模型权限。",
        )
    if status == 404:
        return LLMError(
            "LLM 接口路径不存在（HTTP 404）",
            "请检查 OPENAI_BASE_URL 是否正确（通常以 /v1 结尾），以及 OPENAI_MODEL 是否为有效模型名。",
        )
    if status == 429:
        return LLMError(
            "LLM 渠道速率限制（HTTP 429）",
            "请稍后重试，或更换渠道 / 模型。",
        )
    if status >= 500:
        return LLMError(
            f"LLM 渠道服务端错误（HTTP {status}）",
            "上游服务暂时不可用，请稍后重试。",
        )
    return LLMError(
        f"LLM 渠道返回 HTTP {status}: {detail}",
        "请检查渠道配置后重试。",
    )


# ---------------------------------------------------------------------------
# LLM 相关
# ---------------------------------------------------------------------------


class LLMError(RepoShowError):
    """LLM 渠道错误基类。"""


class LLMConfigError(LLMError):
    """OPENAI_* 配置缺失或不完整。"""

    def __init__(self, message: str = "LLM 渠道未配置") -> None:
        super().__init__(
            message,
            "请在 .env 中配置 OPENAI_API_KEY / OPENAI_MODEL（可选 OPENAI_BASE_URL 指定 "
            "OpenAI 兼容渠道），或运行 reposhow init 生成模板并校验连通性。",
        )


class LLMTimeoutError(LLMError):
    """LLM 请求超时。"""

    def __init__(self, timeout: float) -> None:
        super().__init__(
            f"LLM 请求超时（{timeout:.0f} 秒）",
            "可通过 .env 中 OPENAI_TIMEOUT 调大超时；或检查网络/代理后重试。",
        )


class LLMResponseError(LLMError):
    """LLM 响应不是合法 JSON 或结构异常。"""


# ---------------------------------------------------------------------------
# 大纲 schema 校验
# ---------------------------------------------------------------------------


class OutlineValidationError(RepoShowError):
    """大纲 JSON 不满足 schema 约束。"""

    def __init__(self, problems: list[str]) -> None:
        detail = "\n  - ".join(problems)
        super().__init__(
            "LLM 生成的大纲不满足 schema 要求：\n  - " + detail,
            "已自动携带错误反馈重试一次；若仍失败，请更换 OPENAI_MODEL（选择指令遵循更好的模型）后重试。",
        )
        self.problems = problems


# ---------------------------------------------------------------------------
# 渲染相关
# ---------------------------------------------------------------------------


class RenderError(RepoShowError):
    """PPTX 渲染失败。"""


class ThemeError(RenderError):
    """未知主题名称。"""

    def __init__(self, theme: str, known: list[str]) -> None:
        super().__init__(
            f"未知主题: {theme}",
            f"可选主题: {', '.join(known)}。",
        )
