"""配置加载：.env 文件 + 环境变量，统一读取，绝不把明文密钥写入日志。"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from .errors import LLMConfigError

ENV_KEYS = (
    "GITHUB_TOKEN",
    "OPENAI_API_KEY",
    "OPENAI_BASE_URL",
    "OPENAI_MODEL",
    "OPENAI_TIMEOUT",
)

DEFAULT_OPENAI_BASE_URL = "https://api.openai.com/v1"
DEFAULT_OPENAI_TIMEOUT = 90.0


def parse_env_text(text: str) -> dict[str, str]:
    """解析 .env 文本，返回键值对（去掉引号，忽略注释与空行）。"""
    result: dict[str, str] = {}
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
            value = value[1:-1]
        if key:
            result[key] = value
    return result


def load_env_file(path: Path) -> dict[str, str]:
    if not path.is_file():
        return {}
    return parse_env_text(path.read_text(encoding="utf-8"))


def find_env_file(start: Path | None = None) -> Path | None:
    """从 start（默认 cwd）向上查找 .env 文件。"""
    current = (start or Path.cwd()).resolve()
    for _ in range(8):
        candidate = current / ".env"
        if candidate.is_file():
            return candidate
        if current.parent == current:
            break
        current = current.parent
    return None


def mask(secret: str | None) -> str:
    """脱敏显示：前 4 位...后 4 位。"""
    if not secret:
        return "未设置"
    if len(secret) <= 8:
        return "***"
    return f"{secret[:4]}...{secret[-4:]}"


@dataclass
class Settings:
    """运行时配置：优先环境变量，其次 .env 文件。"""

    github_token: str = ""
    openai_api_key: str = ""
    openai_base_url: str = DEFAULT_OPENAI_BASE_URL
    openai_model: str = ""
    openai_timeout: float = DEFAULT_OPENAI_TIMEOUT
    env_file: Path | None = None

    @classmethod
    def load(cls, env_file: Path | None = None, cwd: Path | None = None) -> "Settings":
        """加载配置。

        优先级：进程环境变量 > .env 文件 > 默认值。
        未显式指定 env_file 时，从 cwd 向上查找 .env。
        """
        file_values: dict[str, str] = {}
        resolved: Path | None = env_file
        if resolved is None:
            resolved = find_env_file(cwd)
        if resolved is not None and resolved.is_file():
            file_values = load_env_file(resolved)

        def get(key: str) -> str:
            return os.environ.get(key) or file_values.get(key, "")

        timeout_raw = get("OPENAI_TIMEOUT")
        try:
            timeout = float(timeout_raw) if timeout_raw else DEFAULT_OPENAI_TIMEOUT
        except ValueError:
            timeout = DEFAULT_OPENAI_TIMEOUT

        return cls(
            github_token=get("GITHUB_TOKEN").strip(),
            openai_api_key=get("OPENAI_API_KEY").strip(),
            openai_base_url=(get("OPENAI_BASE_URL").strip() or DEFAULT_OPENAI_BASE_URL).rstrip("/"),
            openai_model=get("OPENAI_MODEL").strip(),
            openai_timeout=timeout,
            env_file=resolved,
        )

    # -- 校验 ----------------------------------------------------------------

    def llm_missing(self) -> list[str]:
        """返回缺失的 LLM 配置项名称。"""
        return [
            name
            for name, value in (
                ("OPENAI_API_KEY", self.openai_api_key),
                ("OPENAI_MODEL", self.openai_model),
            )
            if not value
        ]

    def require_llm(self) -> None:
        """校验 LLM 渠道配置，缺失时抛出带建议的 LLMConfigError。"""
        missing = self.llm_missing()
        if missing:
            raise LLMConfigError("LLM 渠道配置不完整，缺少: " + ", ".join(missing))

    def summary(self) -> str:
        """脱敏后的配置概览（用于 init/check 输出，绝不包含明文密钥）。"""
        lines = [
            f"GITHUB_TOKEN    = {mask(self.github_token)}",
            f"OPENAI_API_KEY  = {mask(self.openai_api_key)}",
            f"OPENAI_BASE_URL = {self.openai_base_url}",
            f"OPENAI_MODEL    = {self.openai_model or '未设置'}",
            f"OPENAI_TIMEOUT  = {self.openai_timeout:.0f}s",
            f".env 文件       = {self.env_file if self.env_file else '未找到'}",
        ]
        return "\n".join(lines)
