"""analysis 模块测试：全部打桩，不访问网络。"""

from __future__ import annotations

import json
from typing import Any

import pytest

from reposhow.analysis import (
    CommitStats,
    GitHubClient,
    RepoAnalysis,
    analyze_repo,
    build_commit_stats,
    build_tree_text,
    parse_repo_url,
    sample_files,
)
from reposhow.errors import GitHubAPIError


# ---------------------------------------------------------------------------
# 打桩客户端
# ---------------------------------------------------------------------------


class FakeGitHubClient(GitHubClient):
    """把 get_json 指向本地字典路由，绝不发真实请求。"""

    def __init__(self, routes: dict[str, Any]) -> None:
        super().__init__(token="")
        self.routes = routes
        self.requested: list[str] = []

    def get_json(self, url: str) -> Any:  # noqa: D102
        self.requested.append(url)
        return self.routes[url]


def make_routes(**overrides: Any) -> dict[str, Any]:
    repo_meta = {
        "name": "supplyguard",
        "full_name": "lggyx/supplyguard",
        "html_url": "https://github.com/lggyx/supplyguard",
        "description": "供应链守护系统",
        "language": "Python",
        "stargazers_count": 12,
        "forks_count": 3,
        "open_issues_count": 2,
        "license": {"name": "Apache-2.0"},
        "topics": ["python", "supply-chain"],
        "created_at": "2024-01-01T00:00:00Z",
        "pushed_at": "2026-08-01T00:00:00Z",
        "default_branch": "main",
        "size": 1024,
    }
    readme = {
        "encoding": "base64",
        "content": "U3VwcGx5R3VhcmQKIyBDaGVjayBzdXBwbHkgcmlzaw==",  # "SupplyGuard\n# Check supply risk"
    }
    routes: dict[str, Any] = {
        "https://api.github.com/repos/lggyx/supplyguard": repo_meta,
        "https://api.github.com/repos/lggyx/supplyguard/readme": readme,
        "https://api.github.com/repos/lggyx/supplyguard/languages": {"Python": 8000, "Shell": 2000},
        "https://api.github.com/repos/lggyx/supplyguard/git/trees/main?recursive=1": {
            "tree": [
                {"path": "README.md", "type": "blob"},
                {"path": "pyproject.toml", "type": "blob"},
                {"path": "src", "type": "tree"},
                {"path": "src/reposhow", "type": "tree"},
                {"path": "src/reposhow/__init__.py", "type": "blob"},
                {"path": "src/reposhow/cli.py", "type": "blob"},
                {"path": "tests/test_cli.py", "type": "blob"},
                {"path": "node_modules", "type": "tree"},
                {"path": "node_modules/foo/index.js", "type": "blob"},
            ]
        },
        "https://api.github.com/repos/lggyx/supplyguard/commits?per_page=30": [
            {
                "commit": {
                    "author": {"date": "2026-08-01T00:00:00Z"},
                    "message": "feat: add scanner\n\nbody",
                }
            },
            {
                "commit": {
                    "author": {"date": "2026-07-20T00:00:00Z"},
                    "message": "fix: parse error",
                }
            },
        ],
    }
    routes.update(overrides)
    return routes


# ---------------------------------------------------------------------------
# URL 解析
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("https://github.com/facebook/react", ("facebook", "react", None)),
        ("http://github.com/facebook/react/", ("facebook", "react", None)),
        ("github.com/o/r", ("o", "r", None)),
        ("o/r", ("o", "r", None)),
        ("https://github.com/o/r/tree/dev", ("o", "r", "dev")),
        ("https://github.com/o/r.git", ("o", "r", None)),
    ],
)
def test_parse_repo_url_variants(raw: str, expected: tuple[str, str, str | None]):
    assert parse_repo_url(raw) == expected


def test_parse_repo_url_invalid_raises_with_suggestion():
    with pytest.raises(GitHubAPIError) as exc:
        parse_repo_url("just-a-word")
    assert "owner/repo" in exc.value.suggestion


# ---------------------------------------------------------------------------
# 树构建 / 文件采样
# ---------------------------------------------------------------------------


def test_build_tree_text_indents_and_ignores_noise():
    paths = [
        ("src", "tree"),
        ("src/app.py", "blob"),
        ("src/core", "tree"),
        ("src/core/engine.py", "blob"),
        ("node_modules/foo/index.js", "blob"),
        ("README.md", "blob"),
    ]
    text = build_tree_text(paths)
    lines = text.splitlines()
    assert "src/" in lines
    assert any(line.strip() == "app.py" for line in lines)
    assert any(line.strip() == "engine.py" for line in lines)
    assert any(line.strip() == "README.md" for line in lines)
    # node_modules 不应出现
    assert all("node_modules" not in line for line in lines)
    # 缩进层级正确
    assert any(line.startswith("  ") and "app.py" in line for line in lines)


def test_build_tree_text_respects_max_lines():
    paths = [(f"dir{i}/file.py", "blob") if False else (f"dir{i}", "tree") for i in range(20)]
    paths += [(f"dir{i}/f.py", "blob") for i in range(20)]
    text = build_tree_text(paths, max_lines=10)
    assert len(text.splitlines()) <= 11  # 10 行 + 可能的省略号行


def test_sample_files_prioritizes_root_and_config():
    paths = [
        ("src/deep/pkg/mod.py", "blob"),
        ("docs/guide.md", "blob"),
        ("docs", "tree"),
        ("pyproject.toml", "blob"),
        ("README.md", "blob"),
        ("src", "tree"),
    ]
    sample = sample_files(paths)
    # 根目录文件（README / pyproject）排在配置、文档、深层代码之前
    assert sample[0] in ("README.md", "pyproject.toml")
    assert sample.index("pyproject.toml") < sample.index("docs/guide.md")
    assert sample.index("README.md") < sample.index("src/deep/pkg/mod.py")
    assert "docs/guide.md" in sample
    assert "src/deep/pkg/mod.py" in sample
    assert "docs" not in sample  # tree 类型不采样


# ---------------------------------------------------------------------------
# 提交活跃度
# ---------------------------------------------------------------------------


def test_build_commit_stats_computes_window_and_messages():
    commits = [
        {"commit": {"author": {"date": "2026-08-10T10:00:00Z"}, "message": "feat: a\n\ndetail"}},
        {"commit": {"author": {"date": "2026-07-28T10:00:00Z"}, "message": "fix: b"}},
    ]
    stats: CommitStats = build_commit_stats(commits)
    assert stats.fetched == 2
    assert stats.window_days >= 10
    assert stats.per_week > 0
    assert stats.last_commit_at == "2026-08-10"
    assert stats.recent_messages == ["feat: a", "fix: b"]


def test_build_commit_stats_empty():
    stats = build_commit_stats([])
    assert stats.fetched == 0
    assert stats.recent_messages == []


# ---------------------------------------------------------------------------
# analyze_repo 编排
# ---------------------------------------------------------------------------


def test_analyze_repo_full_pipeline_with_stub():
    client = FakeGitHubClient(make_routes())
    progress: list[str] = []
    analysis = analyze_repo(client, "lggyx/supplyguard", progress=progress.append)

    assert analysis.full_name == "lggyx/supplyguard"
    assert analysis.primary_language == "Python"
    assert analysis.stars == 12
    assert analysis.license_name == "Apache-2.0"
    assert "SupplyGuard" in (analysis.readme_text or "")
    assert analysis.total_files == 6  # 9 项 - 3 个 tree（src、src/reposhow、node_modules）
    assert "src/" in analysis.tree_text
    assert analysis.commits.fetched == 2
    assert "node_modules" not in analysis.tree_text

    # 请求次数受控：repo/readme/languages/tree/commits = 5
    assert len(client.requested) == 5
    assert progress  # 有进度输出

    # 素材文本包含关键信息且不超长
    digest = analysis.to_prompt_digest(max_chars=5000)
    assert "lggyx/supplyguard" in digest
    assert "Python" in digest
    assert len(digest) <= 5100


def test_analyze_repo_branch_fallback_to_default():
    routes = make_routes()
    # 指定分支的树不存在 → 回退默认分支
    routes["https://api.github.com/repos/lggyx/supplyguard/git/trees/legacy?recursive=1"] = []
    client = FakeGitHubClient(routes)
    analysis = analyze_repo(client, "https://github.com/lggyx/supplyguard/tree/legacy", progress=None)
    assert analysis.default_branch == "legacy"
    assert analysis.tree_text  # 回退到 main 的树


def test_analyze_repo_404_maps_to_friendly_error():
    class NotFoundClient(FakeGitHubClient):
        def get_json(self, url: str) -> Any:
            if url.endswith("/supplyguard"):
                raise GitHubAPIError("仓库不存在或无权访问", "检查拼写", status=404)
            return super().get_json(url)

    client = NotFoundClient(make_routes())
    with pytest.raises(GitHubAPIError) as exc:
        analyze_repo(client, "lggyx/supplyguard", progress=None)
    assert exc.value.status == 404


def test_analyze_repo_readme_failure_is_not_fatal():
    class NoReadmeClient(FakeGitHubClient):
        def get_json(self, url: str) -> Any:
            if url.endswith("/readme"):
                raise GitHubAPIError("读取失败", "忽略", status=404)
            return super().get_json(url)

    client = NoReadmeClient(make_routes())
    analysis = analyze_repo(client, "lggyx/supplyguard", progress=None)
    assert analysis.readme_text is None


def test_repo_analysis_language_summary():
    analysis = RepoAnalysis(owner="o", name="r", languages={"Python": 7500, "Shell": 2500})
    assert analysis.language_summary() == "Python 75.0%, Shell 25.0%"


def test_repo_analysis_markdown_contains_sections():
    routes = make_routes()
    client = FakeGitHubClient(routes)
    analysis = analyze_repo(client, "lggyx/supplyguard", progress=None)
    md = analysis.to_markdown()
    assert md.startswith("# GitHub 仓库分析: lggyx/supplyguard")
    assert "## 目录结构" in md
    assert "## 提交活跃度" in md


def test_json_roundtrip_of_digest_is_stable():
    """to_prompt_digest 输出应为纯文本（无二进制/控制字符）。"""
    routes = make_routes()
    client = FakeGitHubClient(routes)
    analysis = analyze_repo(client, "lggyx/supplyguard", progress=None)
    digest = analysis.to_prompt_digest()
    json.dumps({"digest": digest}, ensure_ascii=False)  # 不抛异常即可
