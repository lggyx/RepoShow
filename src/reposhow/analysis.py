"""GitHub 仓库分析：为大纲生成收集素材（README / 目录树 / 语言构成 / commits 活跃度）。

数据来源全部走 GitHub REST API（延续 github-repo-decon 的思路，但改为
返回结构化数据供 LLM 组装 prompt 使用）：
- GET /repos/{owner}/{repo}              仓库元信息
- GET /repos/{owner}/{repo}/readme       README 原文
- GET /repos/{owner}/{repo}/languages    语言构成（字节）
- GET /repos/{owner}/{repo}/git/trees/{branch}?recursive=1   目录树（一次请求）
- GET /repos/{owner}/{repo}/commits?per_page=30              提交活跃度

网络层统一走 :meth:`GitHubClient.get_json`（带超时），测试通过替换该方法打桩。
"""

from __future__ import annotations

import json
import sys
from dataclasses import dataclass, field
from pathlib import PurePosixPath
from typing import Any, Callable
from urllib import error, request

from .errors import GitHubAPIError, github_error_for_status

API_ROOT = "https://api.github.com"
REQUEST_TIMEOUT = 60

PROGRESS_SINK = Callable[[str], None]

# 目录树里直接忽略的噪音目录
IGNORED_DIRS = {
    ".git", "node_modules", "__pycache__", ".venv", "venv", "dist",
    "build", ".idea", ".vscode", ".pytest_cache", "target", "vendor",
}

CODE_EXTENSIONS = {
    ".py", ".js", ".ts", ".tsx", ".jsx", ".java", ".kt", ".scala", ".go",
    ".rs", ".c", ".cpp", ".h", ".hpp", ".rb", ".php", ".swift", ".dart",
    ".vue", ".svelte", ".cs", ".m", ".mm",
}
CONFIG_FILES = {
    "package.json", "requirements.txt", "pyproject.toml", "setup.py",
    "Cargo.toml", "go.mod", "pom.xml", "build.gradle", "Dockerfile",
    "docker-compose.yml", "Makefile", "CMakeLists.txt", "tsconfig.json",
    "Gemfile", "composer.json", "uv.lock", "package-lock.json", "yarn.lock",
}
DOC_FILES_PREFIX = ("readme", "changelog", "contributing", "docs/")


@dataclass
class CommitStats:
    """提交活跃度统计（基于最近 N 条提交）。"""

    fetched: int = 0                 # 拉取到的提交数
    window_days: int = 0             # 覆盖的时间窗口（天）
    per_week: float = 0.0            # 平均每周提交数
    last_commit_at: str = ""         # 最近一次提交日期（YYYY-MM-DD）
    recent_messages: list[str] = field(default_factory=list)  # 最近提交首行（≤10）


@dataclass
class RepoAnalysis:
    """一次仓库分析的结构化结果。"""

    owner: str
    name: str
    description: str = ""
    url: str = ""
    primary_language: str = ""
    languages: dict[str, int] = field(default_factory=dict)  # 字节数
    stars: int = 0
    forks: int = 0
    open_issues: int = 0
    license_name: str = ""
    topics: list[str] = field(default_factory=list)
    created_at: str = ""
    pushed_at: str = ""
    default_branch: str = "main"
    size_kb: int = 0
    tree_text: str = ""              # 缩进目录树文本
    files_sample: list[str] = field(default_factory=list)  # 采样文件路径
    total_files: int = 0
    readme_text: str | None = None
    commits: CommitStats = field(default_factory=CommitStats)

    # -- 派生信息 -----------------------------------------------------------

    @property
    def full_name(self) -> str:
        return f"{self.owner}/{self.name}"

    def language_summary(self) -> str:
        """语言构成摘要，如 "Python 85.2%, Shell 14.8%"。"""
        total = sum(self.languages.values())
        if total <= 0:
            return self.primary_language or "未知"
        ranked = sorted(self.languages.items(), key=lambda kv: -kv[1])
        parts = [
            f"{lang} {size / total * 100:.1f}%"
            for lang, size in ranked[:5]
        ]
        return ", ".join(parts)

    def to_prompt_digest(self, max_chars: int = 5000) -> str:
        """压缩为喂给 LLM 的素材文本（有上限，防止 token 爆炸）。"""
        lines: list[str] = [
            f"仓库: {self.full_name} ({self.url})",
            f"描述: {self.description or '（无描述）'}",
            f"主语言: {self.primary_language or '未知'}",
            f"语言构成: {self.language_summary()}",
            f"Stars: {self.stars} | Forks: {self.forks} | Open Issues: {self.open_issues}",
            f"License: {self.license_name or '未声明'}",
            f"创建: {self.created_at[:10] or '未知'} | 最近推送: {self.pushed_at[:10] or '未知'}",
            f"默认分支: {self.default_branch} | 仓库大小: {self.size_kb} KB",
            f"文件总数: {self.total_files}",
        ]
        if self.topics:
            lines.append(f"Topics: {', '.join(self.topics)}")
        lines.append("")
        lines.append("目录结构（截断）:")
        lines.append(self.tree_text or "（空）")
        if self.files_sample:
            lines.append("")
            lines.append("关键文件采样:")
            lines.extend(f"  - {p}" for p in self.files_sample[:40])
        if self.commits.fetched:
            c = self.commits
            lines.append("")
            lines.append(
                f"提交活跃度: 最近 {c.window_days} 天共 {c.fetched} 次提交"
                f"（约 {c.per_week:.1f} 次/周），最近一次 {c.last_commit_at or '未知'}"
            )
            if c.recent_messages:
                lines.append("最近提交主题:")
                lines.extend(f"  - {m}" for m in c.recent_messages)
        if self.readme_text:
            lines.append("")
            lines.append("README 节选:")
            lines.append(self.readme_text[:2000])

        text = "\n".join(lines)
        if len(text) > max_chars:
            text = text[:max_chars] + "\n...(已截断)"
        return text

    def to_dict(self) -> dict[str, Any]:
        """结构化输出（reposhow analyze --json）。"""
        return {
            "owner": self.owner,
            "name": self.name,
            "full_name": self.full_name,
            "description": self.description,
            "url": self.url,
            "primary_language": self.primary_language,
            "language_summary": self.language_summary(),
            "languages": dict(self.languages),
            "stars": self.stars,
            "forks": self.forks,
            "open_issues": self.open_issues,
            "license_name": self.license_name,
            "topics": list(self.topics),
            "created_at": self.created_at,
            "pushed_at": self.pushed_at,
            "default_branch": self.default_branch,
            "size_kb": self.size_kb,
            "total_files": self.total_files,
            "tree_text": self.tree_text,
            "files_sample": list(self.files_sample),
            "commits": {
                "fetched": self.commits.fetched,
                "window_days": self.commits.window_days,
                "per_week": round(self.commits.per_week, 2),
                "last_commit_at": self.commits.last_commit_at,
                "recent_messages": list(self.commits.recent_messages),
            },
            "readme_excerpt": (self.readme_text or "")[:1200],
            "prompt_digest": self.to_prompt_digest(),
        }

    def to_markdown(self) -> str:
        """分析结果的人类可读报告（reposhow analyze 子命令输出）。"""
        lines = [
            f"# GitHub 仓库分析: {self.full_name}",
            "",
            f"- **描述**: {self.description or '（无描述）'}",
            f"- **语言构成**: {self.language_summary()}",
            f"- **Stars**: {self.stars} | **Forks**: {self.forks} | **Open Issues**: {self.open_issues}",
            f"- **License**: {self.license_name or '未声明'}",
            f"- **Topics**: {', '.join(self.topics) if self.topics else '无'}",
            f"- **创建**: {self.created_at[:10] or '未知'} | **最近推送**: {self.pushed_at[:10] or '未知'}",
            f"- **默认分支**: {self.default_branch} | **大小**: {self.size_kb} KB",
            f"- **文件总数**: {self.total_files}",
            "",
            "## 目录结构（截断）",
            "",
            "```",
            self.tree_text or "（空）",
            "```",
        ]
        if self.commits.fetched:
            c = self.commits
            lines += [
                "",
                "## 提交活跃度",
                "",
                f"- 最近 {c.window_days} 天 {c.fetched} 次提交（约 {c.per_week:.1f} 次/周）",
                f"- 最近一次提交: {c.last_commit_at or '未知'}",
            ]
            if c.recent_messages:
                lines.append("- 最近提交主题:")
                lines += [f"  - {m}" for m in c.recent_messages]
        if self.readme_text:
            lines += ["", "## README 节选", "", "```", self.readme_text[:1200], "```"]
        return "\n".join(lines)


# ---------------------------------------------------------------------------
# GitHub 客户端
# ---------------------------------------------------------------------------


class GitHubClient:
    """极简 GitHub REST 客户端（stdlib urllib，带超时，Token 可选）。"""

    def __init__(self, token: str = "", timeout: int = REQUEST_TIMEOUT) -> None:
        self.token = (token or "").strip()
        self.timeout = timeout

    def get_json(self, url: str) -> Any:
        """GET 一个 JSON 端点。错误统一映射为 GitHubAPIError（带建议）。"""
        headers = {
            "Accept": "application/vnd.github+json",
            "User-Agent": "reposhow",
            "X-GitHub-Api-Version": "2022-11-28",
        }
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"

        req = request.Request(url, headers=headers, method="GET")
        try:
            with request.urlopen(req, timeout=self.timeout) as resp:
                raw = resp.read().decode("utf-8", errors="replace")
        except error.HTTPError as exc:
            try:
                detail = exc.read().decode("utf-8", errors="replace")
            except Exception:  # fp 为空等情况下兜底
                detail = str(getattr(exc, "msg", exc))
            try:
                message = json.loads(detail).get("message", detail)
            except json.JSONDecodeError:
                message = detail
            raise github_error_for_status(exc.code, str(message)[:200]) from exc
        except error.URLError as exc:
            raise GitHubAPIError(
                f"GitHub 请求失败: {exc.reason}",
                "请检查网络或代理设置后重试。",
            ) from exc
        except TimeoutError as exc:
            raise GitHubAPIError(
                f"GitHub 请求超时（{self.timeout}s）",
                "请检查网络后重试。",
            ) from exc

        try:
            return json.loads(raw)
        except json.JSONDecodeError as exc:
            raise GitHubAPIError(
                "GitHub 返回了非法 JSON 响应",
                "请稍后重试；若持续出现请检查代理。",
            ) from exc

    # -- 各端点 ---------------------------------------------------------------

    def get_repo(self, owner: str, repo: str) -> dict[str, Any]:
        data = self.get_json(f"{API_ROOT}/repos/{owner}/{repo}")
        if not isinstance(data, dict):
            raise GitHubAPIError("仓库元信息响应格式异常", "请稍后重试。")
        return data

    def get_readme(self, owner: str, repo: str) -> str | None:
        """读取 README；失败（404 等）返回 None，不视为致命错误。"""
        try:
            data = self.get_json(f"{API_ROOT}/repos/{owner}/{repo}/readme")
        except GitHubAPIError:
            return None
        if not isinstance(data, dict):
            return None
        import base64

        content = data.get("content") or ""
        if data.get("encoding") == "base64" and content:
            try:
                return base64.b64decode(content).decode("utf-8", errors="replace")
            except Exception:
                return None
        return content or None

    def get_languages(self, owner: str, repo: str) -> dict[str, int]:
        data = self.get_json(f"{API_ROOT}/repos/{owner}/{repo}/languages")
        if not isinstance(data, dict):
            return {}
        return {str(k): int(v) for k, v in data.items()}

    def get_tree_paths(self, owner: str, repo: str, branch: str) -> list[dict[str, Any]]:
        """获取完整文件树（recursive），失败时返回空列表（不致命）。"""
        try:
            data = self.get_json(
                f"{API_ROOT}/repos/{owner}/{repo}/git/trees/{branch}?recursive=1"
            )
        except GitHubAPIError:
            return []
        if not isinstance(data, dict):
            return []
        return [item for item in data.get("tree", []) if isinstance(item, dict)]

    def get_recent_commits(self, owner: str, repo: str, per_page: int = 30) -> list[dict[str, Any]]:
        """获取最近提交；失败时返回空列表（不致命）。"""
        try:
            data = self.get_json(
                f"{API_ROOT}/repos/{owner}/{repo}/commits?per_page={per_page}"
            )
        except GitHubAPIError:
            return []
        if not isinstance(data, list):
            return []
        return [item for item in data if isinstance(item, dict)]


# ---------------------------------------------------------------------------
# URL 解析与编排
# ---------------------------------------------------------------------------


def parse_repo_url(repo_url: str) -> tuple[str, str, str | None]:
    """解析仓库标识，返回 (owner, repo, branch|None)。

    支持: https://github.com/o/r、github.com/o/r、o/r、以及 /tree/branch 后缀。
    """
    text = repo_url.strip().rstrip("/")
    for prefix in ("https://github.com/", "http://github.com/", "github.com/", "git@github.com:"):
        if text.startswith(prefix):
            text = text[len(prefix):]
            break
    parts = [p for p in text.split("/") if p]
    if len(parts) < 2:
        raise GitHubAPIError(
            f"无法解析仓库地址: {repo_url}",
            "请使用 owner/repo 或完整的 https://github.com/owner/repo 链接。",
        )
    owner, repo = parts[0], parts[1]
    repo = repo[:-4] if repo.endswith(".git") else repo
    branch = parts[3] if len(parts) >= 4 and parts[2] == "tree" else None
    return owner, repo, branch


def _stderr_progress(message: str) -> None:
    print(message, file=sys.stderr)


def build_tree_text(
    paths: list[tuple[str, str]],
    max_depth: int = 3,
    max_lines: int = 48,
) -> str:
    """从 (path, type) 列表构建缩进目录树文本。"""
    lines: list[str] = []
    seen: set[str] = set()

    def walk(dir_path: str, depth: int) -> None:
        if depth >= max_depth or len(lines) >= max_lines:
            return
        children: list[tuple[str, str]] = []
        prefix = "" if not dir_path else dir_path + "/"
        for path, item_type in paths:
            if not path.startswith(prefix) or path in seen:
                continue
            rest = path[len(prefix):]
            if "/" not in rest:
                children.append((path, item_type))
        dirs = sorted(p for p, t in children if t == "tree")
        files = sorted(p for p, t in children if t != "tree")
        for d in dirs:
            if len(lines) >= max_lines:
                lines.append("  " * depth + "...")
                return
            name = PurePosixPath(d).name
            if name in IGNORED_DIRS:
                continue
            seen.add(d)
            lines.append("  " * depth + name + "/")
            walk(d, depth + 1)
        for f in files:
            if len(lines) >= max_lines:
                lines.append("  " * depth + "...")
                return
            name = PurePosixPath(f).name
            seen.add(f)
            lines.append("  " * depth + name)

    walk("", 0)
    return "\n".join(lines)


def sample_files(paths: list[tuple[str, str]], limit: int = 60) -> list[str]:
    """采样有信息量的文件路径：根目录文件、配置、文档、代码，忽略噪音目录。"""
    root_files: list[str] = []
    config_like: list[str] = []
    doc_like: list[str] = []
    code_like: list[str] = []

    for path, item_type in paths:
        if item_type == "tree":
            continue
        name = PurePosixPath(path).name.lower()
        depth = path.count("/")
        if any(part in IGNORED_DIRS for part in path.split("/")):
            continue
        if depth == 0:
            root_files.append(path)
        elif name.endswith(tuple(CONFIG_FILES)) or name in CONFIG_FILES or name.startswith("."):
            config_like.append(path)
        elif name.startswith(DOC_FILES_PREFIX) or path.startswith("docs/") or "/docs/" in path:
            doc_like.append(path)
        elif PurePosixPath(path).suffix in CODE_EXTENSIONS:
            code_like.append(path)

    ordered = root_files + config_like + doc_like + code_like
    seen: set[str] = set()
    result: list[str] = []
    for p in ordered:
        if p not in seen:
            seen.add(p)
            result.append(p)
        if len(result) >= limit:
            break
    return result


def build_commit_stats(commits: list[dict[str, Any]]) -> CommitStats:
    """从提交列表计算活跃度统计。"""
    dates: list[str] = []
    messages: list[str] = []
    for item in commits:
        commit = item.get("commit") or {}
        author = commit.get("author") or {}
        date = str(author.get("date") or "")
        if date:
            dates.append(date)
        message = str(commit.get("message") or "").strip()
        first_line = message.splitlines()[0][:60] if message else ""
        if first_line:
            messages.append(first_line)

    stats = CommitStats()
    stats.fetched = len(dates)
    if not dates:
        return stats

    from datetime import datetime, timezone

    def parse(date_text: str) -> datetime | None:
        try:
            return datetime.fromisoformat(date_text.replace("Z", "+00:00"))
        except ValueError:
            return None

    parsed = [d for d in (parse(x) for x in dates) if d is not None]
    if parsed:
        newest = max(parsed)
        oldest = min(parsed)
        stats.window_days = max((newest - oldest).days + 1, 1)
        stats.per_week = stats.fetched * 7 / stats.window_days
        stats.last_commit_at = newest.astimezone(timezone.utc).strftime("%Y-%m-%d")
    stats.recent_messages = messages[:10]
    return stats


def analyze_repo(
    client: GitHubClient,
    repo_url: str,
    branch: str | None = None,
    progress: PROGRESS_SINK | None = _stderr_progress,
) -> RepoAnalysis:
    """分析一个 GitHub 仓库，返回结构化结果（5 次以内的 API 请求）。"""

    def report(message: str) -> None:
        if progress is not None:
            progress(message)

    owner, repo, url_branch = parse_repo_url(repo_url)
    report(f"正在分析 {owner}/{repo} ...")

    repo_data = client.get_repo(owner, repo)
    default_branch = str(repo_data.get("default_branch") or "main")
    resolved_branch = branch or url_branch or default_branch
    report(f"已获取仓库元信息（分支: {resolved_branch}）")

    license_info = repo_data.get("license")
    analysis = RepoAnalysis(
        owner=owner,
        name=repo,
        description=str(repo_data.get("description") or ""),
        url=str(repo_data.get("html_url") or f"https://github.com/{owner}/{repo}"),
        primary_language=str(repo_data.get("language") or ""),
        stars=int(repo_data.get("stargazers_count") or 0),
        forks=int(repo_data.get("forks_count") or 0),
        open_issues=int(repo_data.get("open_issues_count") or 0),
        license_name=str((license_info or {}).get("name") or "") if license_info else "",
        topics=[str(t) for t in (repo_data.get("topics") or [])],
        created_at=str(repo_data.get("created_at") or ""),
        pushed_at=str(repo_data.get("pushed_at") or ""),
        default_branch=resolved_branch,
        size_kb=int(repo_data.get("size") or 0),
    )

    report("正在获取 README ...")
    analysis.readme_text = client.get_readme(owner, repo)

    report("正在获取语言构成 ...")
    analysis.languages = client.get_languages(owner, repo)
    if not analysis.primary_language and analysis.languages:
        analysis.primary_language = max(analysis.languages, key=lambda k: analysis.languages[k])

    report("正在获取目录树 ...")
    tree_items = client.get_tree_paths(owner, repo, resolved_branch)
    if not tree_items and resolved_branch != default_branch:
        tree_items = client.get_tree_paths(owner, repo, default_branch)
    paths = [(str(item.get("path") or ""), str(item.get("type") or "blob")) for item in tree_items]
    analysis.total_files = sum(1 for _, t in paths if t != "tree")
    analysis.tree_text = build_tree_text(paths)
    analysis.files_sample = sample_files(paths)

    report("正在获取提交活跃度 ...")
    analysis.commits = build_commit_stats(client.get_recent_commits(owner, repo))

    report(f"分析完成: {analysis.full_name}（{analysis.total_files} 个文件）")
    return analysis
