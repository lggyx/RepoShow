"""reposhow init：初始化/校验 .env，检查 GITHUB_TOKEN 与 LLM 渠道连通性。

替代原 env-manager 交互式配置：
- .env 不存在时写入带注释的模板；已存在时只补缺失键（绝不覆盖已有值）；
- GITHUB_TOKEN（可选）: 调 GitHub /rate_limit 实测有效性；
- OPENAI_*: 校验必备项，并 GET {base_url}/models 实测渠道连通性；
- 所有输出脱敏，绝无密钥明文。
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib import error, request

from .config import Settings, mask
from .errors import RepoShowError

ENV_TEMPLATE = """# ============================================
# RepoShow 环境变量配置（由 reposhow init 生成）
# ============================================

# GitHub API Token（可选但推荐）
# 获取地址: https://github.com/settings/tokens
# 权限要求: public_repo（公开仓库）或 repo（私有仓库）
GITHUB_TOKEN=""

# ---- LLM 渠道（OpenAI 兼容接口，用于生成 PPT 大纲）----

# API Key（必需）
OPENAI_API_KEY=""

# OpenAI 兼容接口地址（可选，默认 https://api.openai.com/v1，渠道可配）
# OPENAI_BASE_URL="https://api.openai.com/v1"

# 模型名称（必需，例如 gpt-4o-mini / deepseek-chat / qwen-plus 等）
OPENAI_MODEL=""

# 请求超时秒数（可选，默认 90）
# OPENAI_TIMEOUT="90"
"""

# 已存在 .env 时需要确保出现的键（缺失则补注释行，不覆盖）
COMMENT_HINTS = {
    "GITHUB_TOKEN": '# GITHUB_TOKEN="',
    "OPENAI_API_KEY": '# OPENAI_API_KEY="',
    "OPENAI_BASE_URL": '# OPENAI_BASE_URL="https://api.openai.com/v1"',
    "OPENAI_MODEL": '# OPENAI_MODEL="',
    "OPENAI_TIMEOUT": '# OPENAI_TIMEOUT="90"',
}

CHECK_TIMEOUT = 15.0


@dataclass
class CheckResult:
    """单项检查结果。"""

    name: str
    status: str      # pass / warn / fail
    detail: str
    suggestion: str = ""

    @property
    def icon(self) -> str:
        return {"pass": "✅", "warn": "⚠️ ", "fail": "❌"}[self.status]


def http_get_json(url: str, headers: dict[str, str], timeout: float) -> tuple[int, Any]:
    """网络 seam：GET JSON，返回 (status_code, data)；4xx/5xx 也不抛异常。

    连接层异常（DNS/超时/拒绝）转 RepoShowError，由调用方归入 warn/fail。
    测试可整体替换本函数打桩。
    """
    try:
        req = request.Request(url, headers=headers, method="GET")
        with request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            status = resp.status
    except error.HTTPError as exc:
        status = exc.code
        try:
            raw = exc.read().decode("utf-8", errors="replace")
        except Exception:  # noqa: BLE001
            raw = ""
    except (error.URLError, TimeoutError, OSError) as exc:
        raise RepoShowError(
            f"网络请求失败: {getattr(exc, 'reason', exc)}",
            "请检查网络或代理设置后重试。",
        ) from exc
    try:
        data = json.loads(raw) if raw else None
    except json.JSONDecodeError:
        data = None
    return status, data


def ensure_env_file(env_path: Path, force: bool = False) -> tuple[Path, bool]:
    """确保 .env 存在；返回 (路径, 是否新建)。force=True 时不覆盖已有值，仅返回现状。"""
    if env_path.exists() and not force:
        return env_path, False
    if env_path.exists() and force:
        raise RepoShowError(
            ".env 已存在",
            "为避免覆盖已配置的密钥，init 不会覆盖现有文件；请手动编辑或删除后重试。",
        )
    env_path.write_text(ENV_TEMPLATE, encoding="utf-8")
    return env_path, True


def merge_missing_keys(env_path: Path) -> list[str]:
    """已存在的 .env 里补齐缺失键的注释模板行；返回补齐的键名。

    幂等：已存在（含注释形式 # KEY=）的键不会重复补充。
    """
    text = env_path.read_text(encoding="utf-8")
    missing = [
        key
        for key in COMMENT_HINTS
        if not re.search(rf"^#?\s*{key}\s*=", text, re.MULTILINE)
    ]
    if missing:
        lines = ["", "# 由 reposhow init 补充的缺失配置项（填入值后去掉行首 #）"]
        for key in missing:
            if key == "OPENAI_BASE_URL":
                lines.append('# OPENAI_BASE_URL="https://api.openai.com/v1"')
            elif key == "OPENAI_TIMEOUT":
                lines.append('# OPENAI_TIMEOUT="90"')
            else:
                lines.append(f'# {key}=""')
        env_path.write_text(text.rstrip("\n") + "\n" + "\n".join(lines) + "\n", encoding="utf-8")
    return missing


# ---------------------------------------------------------------------------
# 连通性检查
# ---------------------------------------------------------------------------


def check_github_token(token: str) -> CheckResult:
    """实测 GITHUB_TOKEN（可选配置）。"""
    if not token:
        return CheckResult(
            "GITHUB_TOKEN", "warn", "未配置（公开仓库仍可分析，限 60 次/小时）",
            "建议配置以提升限额到 5000 次/小时。",
        )
    if len(token) < 10:
        return CheckResult(
            "GITHUB_TOKEN", "fail", f"格式可疑（长度 {len(token)}）",
            "请检查是否复制完整，Token 形如 ghp_... / github_pat_...。",
        )
    status, data = http_get_json(
        "https://api.github.com/rate_limit",
        headers={"Authorization": f"Bearer {token}", "User-Agent": "reposhow", "Accept": "application/vnd.github+json"},
        timeout=CHECK_TIMEOUT,
    )
    if status == 200 and isinstance(data, dict):
        core = (data.get("resources") or {}).get("core") or {}
        return CheckResult(
            "GITHUB_TOKEN", "pass",
            f"有效（剩余 {core.get('remaining', '?')}/{core.get('limit', '?')} 次核心配额）",
        )
    if status == 401:
        return CheckResult(
            "GITHUB_TOKEN", "fail", "无效或已过期（HTTP 401）",
            "请到 https://github.com/settings/tokens 重新生成并更新 .env。",
        )
    return CheckResult(
        "GITHUB_TOKEN", "warn", f"无法验证（HTTP {status}）",
        "请检查网络/代理后重试。",
    )


def check_llm_channel(settings: Settings) -> CheckResult:
    """校验 OPENAI_* 必备项并实测 /models 连通性。"""
    missing = settings.llm_missing()
    if missing:
        return CheckResult(
            "LLM 渠道", "fail", "缺少配置: " + ", ".join(missing),
            "请在 .env 中填写 OPENAI_API_KEY 与 OPENAI_MODEL。",
        )
    status, data = http_get_json(
        f"{settings.openai_base_url}/models",
        headers={"Authorization": f"Bearer {settings.openai_api_key}", "User-Agent": "reposhow"},
        timeout=CHECK_TIMEOUT,
    )
    if status == 200:
        model_ids = []
        if isinstance(data, dict):
            for item in (data.get("data") or [])[:100]:
                if isinstance(item, dict) and item.get("id"):
                    model_ids.append(str(item["id"]))
        hint = ""
        if settings.openai_model not in model_ids and model_ids:
            hint = f"；注意: {settings.openai_model} 不在该渠道模型列表前 {len(model_ids)} 项中，请确认拼写"
        return CheckResult("LLM 渠道", "pass", f"连通（HTTP 200，{len(model_ids)} 个模型可用）{hint}")
    if status in (401, 403):
        return CheckResult(
            "LLM 渠道", "fail", f"鉴权失败（HTTP {status}）",
            "请检查 OPENAI_API_KEY 是否正确、是否具备权限。",
        )
    if status == 404:
        return CheckResult(
            "LLM 渠道", "fail", f"接口不存在（HTTP 404，{settings.openai_base_url}/models）",
            "请检查 OPENAI_BASE_URL（通常以 /v1 结尾）。",
        )
    return CheckResult(
        "LLM 渠道", "warn", f"无法验证（HTTP {status}）",
        "请检查网络/代理后重试；generate 时仍可尝试。",
    )


# ---------------------------------------------------------------------------
# 命令实现
# ---------------------------------------------------------------------------


def _print_results(results: list[CheckResult]) -> bool:
    all_ok = True
    for result in results:
        print(f"{result.icon} {result.name}: {result.detail}")
        if result.suggestion:
            print(f"   建议: {result.suggestion}")
        if result.status == "fail":
            all_ok = False
    return all_ok


def cmd_init(args: argparse.Namespace) -> int:
    target_dir = Path(args.dir) if args.dir else Path.cwd()
    env_path = target_dir / ".env"

    if not args.check_only:
        env_path, created = ensure_env_file(env_path)
        if created:
            print(f"✅ 已创建 .env 模板: {env_path}")
        else:
            merged = merge_missing_keys(env_path)
            if merged:
                print(f"✅ 已在现有 .env 中补充缺失配置项模板: {', '.join(merged)}")
            else:
                print(f".env 已存在且配置项齐全: {env_path}")

    settings = Settings.load(env_file=env_path)
    print()
    print(f"配置概览（已脱敏）:\n{settings.summary()}")
    print()

    results = [
        check_github_token(settings.github_token),
        check_llm_channel(settings),
    ]
    print("连通性检查:")
    all_ok = _print_results(results)

    print()
    if all_ok:
        print("环境就绪，可以运行: reposhow generate owner/repo")
        return 0
    print("部分检查未通过，请按上方建议修正 .env 后重新运行 reposhow init。")
    return 1
