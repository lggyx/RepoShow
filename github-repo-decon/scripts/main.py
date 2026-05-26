#!/usr/bin/env python3

import argparse
import base64
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional, List
from urllib import error, request


def load_env_file(env_path: Path) -> None:
    if not env_path.is_file():
        return
    with env_path.open("r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            if "=" not in line:
                continue
            key, _, value = line.partition("=")
            key = key.strip()
            value = value.strip()
            if key and key not in os.environ:
                os.environ[key] = value


SCRIPT_DIR = Path(__file__).resolve().parent
for candidate in [SCRIPT_DIR, SCRIPT_DIR.parent, SCRIPT_DIR.parent.parent]:
    load_env_file(candidate / ".env")


class GitHubAPIError(Exception):
    def __init__(self, message: str, code: Optional[int] = None, status: Optional[int] = None):
        super().__init__(message)
        self.message = message
        self.code = code
        self.status = status


CONFIG_FILE_EXTENSIONS = {
    ".json", ".yaml", ".yml", ".toml", ".ini", ".cfg", ".conf",
    ".xml", ".gradle", ".pom", ".lock", ".env.example", ".env"
}

CONFIG_FILE_NAMES = {
    "package.json", "requirements.txt", "setup.py", "setup.cfg", "pyproject.toml",
    "Cargo.toml", "go.mod", "pom.xml", "build.gradle", "Gemfile",
    "composer.json", "package-lock.json", "yarn.lock", "Pipfile",
    "Dockerfile", "docker-compose.yml", "docker-compose.yaml",
    ".gitignore", "LICENSE", "Makefile", "CMakeLists.txt",
    "tsconfig.json", "vite.config.js", "webpack.config.js",
    ".eslintrc", ".prettierrc", "jest.config.js", "babel.config.js",
    "pytest.ini", "tox.ini", ".coveragerc",
    "README.md", "README.rst", "README.txt",
    "CHANGELOG.md", "CHANGELOG.rst",
    "CONTRIBUTING.md", "CODE_OF_CONDUCT.md",
    "SECURITY.md", "CODEOWNERS",
}

CODE_EXTENSIONS = {
    ".py", ".js", ".ts", ".tsx", ".jsx", ".java", ".kt", ".scala",
    ".go", ".rs", ".c", ".cpp", ".h", ".hpp", ".rb", ".php",
    ".swift", ".dart", ".vue", ".svelte",
}

LANG_MAP = {
    "Python": "Python", "Jupyter Notebook": "Jupyter",
    "JavaScript": "JavaScript", "TypeScript": "TypeScript",
    "Java": "Java", "Kotlin": "Kotlin", "Scala": "Scala",
    "Go": "Go", "Rust": "Rust", "C++": "C++", "C": "C",
    "Ruby": "Ruby", "PHP": "PHP", "Swift": "Swift",
    "Dart": "Dart", "Vue": "Vue", "Svelte": "Svelte",
    "HTML": "HTML", "CSS": "CSS", "Shell": "Shell",
    "Dockerfile": "Docker",
}


def stderr(msg: str) -> None:
    print(msg, file=sys.stderr)


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


class GitHubClient:
    REQUEST_TIMEOUT = 60

    def __init__(self, token: Optional[str] = None):
        self.token = token or os.environ.get("GITHUB_TOKEN", "")
        if not self.token:
            raise GitHubAPIError("未设置 GITHUB_TOKEN")

    def _request(self, method: str, url: str, payload: Optional[Dict[str, Any]] = None) -> Any:
        headers = {
            "Authorization": f"Bearer {self.token}",
            "Accept": "application/vnd.github.v3+json",
            "User-Agent": "github-repo-decon-skill",
        }
        body = None
        if payload is not None:
            body = json.dumps(payload).encode("utf-8")
            headers["Content-Type"] = "application/json"

        req = request.Request(url, data=body, headers=headers, method=method)
        try:
            with request.urlopen(req, timeout=self.REQUEST_TIMEOUT) as resp:
                raw = resp.read().decode("utf-8")
        except error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")
            try:
                body_data = json.loads(detail)
                message = body_data.get("message", detail)
            except json.JSONDecodeError:
                message = detail

            if exc.code == 404:
                raise GitHubAPIError("仓库不存在或无权访问", status=exc.code)
            elif exc.code == 403:
                raise GitHubAPIError("API 速率限制，请稍后重试", status=exc.code)
            raise GitHubAPIError(f"HTTP {exc.code}: {message}", status=exc.code)
        except error.URLError as exc:
            raise GitHubAPIError(f"请求失败: {exc}")

        try:
            return json.loads(raw)
        except json.JSONDecodeError as exc:
            raise GitHubAPIError(f"响应不是合法 JSON: {raw[:200]}")

    def get_repo(self, owner: str, repo: str) -> Dict[str, Any]:
        return self._request("GET", f"https://api.github.com/repos/{owner}/{repo}")

    def get_readme(self, owner: str, repo: str, branch: str = "main") -> Optional[str]:
        try:
            data = self._request("GET", f"https://api.github.com/repos/{owner}/{repo}/readme?ref={branch}")
            if data.get("encoding") == "base64":
                return base64.b64decode(data["content"]).decode("utf-8", errors="replace")
            return data.get("content", "")
        except GitHubAPIError:
            return None

    def get_contents(self, owner: str, repo: str, path: str = "", branch: str = "main") -> List[Dict[str, Any]]:
        data = self._request("GET", f"https://api.github.com/repos/{owner}/{repo}/contents/{path}?ref={branch}")
        if isinstance(data, dict):
            return [data]
        return data

    def get_file_content(self, owner: str, repo: str, file_path: str, branch: str = "main") -> Optional[str]:
        try:
            data = self._request("GET", f"https://api.github.com/repos/{owner}/{repo}/contents/{file_path}?ref={branch}")
            if data.get("encoding") == "base64":
                return base64.b64decode(data["content"]).decode("utf-8", errors="replace")
            return data.get("content", "")
        except GitHubAPIError:
            return None

    def get_languages(self, owner: str, repo: str) -> Dict[str, int]:
        return self._request("GET", f"https://api.github.com/repos/{owner}/{repo}/languages")

    def get_tags(self, owner: str, repo: str) -> List[Dict[str, Any]]:
        try:
            return self._request("GET", f"https://api.github.com/repos/{owner}/{repo}/tags?per_page=10")
        except GitHubAPIError:
            return []


def parse_repo_url(repo_url: str) -> tuple:
    """解析 GitHub 仓库 URL，返回 (owner, repo, branch)"""
    repo_url = repo_url.strip().rstrip("/")
    if repo_url.startswith("https://github.com/"):
        parts = repo_url[len("https://github.com/"):].split("/")
    elif repo_url.startswith("http://github.com/"):
        parts = repo_url[len("http://github.com/"):].split("/")
    elif repo_url.startswith("github.com/"):
        parts = repo_url[len("github.com/"):].split("/")
    else:
        parts = repo_url.split("/")

    if len(parts) < 2:
        raise GitHubAPIError(f"无法解析仓库 URL: {repo_url}")

    owner = parts[0]
    repo = parts[1]
    branch = None

    if len(parts) >= 4 and parts[2] == "tree":
        branch = parts[3]

    return owner, repo, branch


def detect_default_branch(client: GitHubClient, owner: str, repo: str) -> str:
    """自动检测默认分支"""
    try:
        repo_data = client.get_repo(owner, repo)
        return repo_data.get("default_branch", "main")
    except GitHubAPIError:
        return "main"


def analyze_directory(
    client: GitHubClient,
    owner: str,
    repo: str,
    path: str = "",
    branch: str = "main",
    max_depth: int = 3,
    max_files: int = 50,
    current_depth: int = 0,
    collected_files: Optional[List[str]] = None,
) -> tuple:
    """递归分析目录结构，返回 (tree_str, files_list)"""
    if collected_files is None:
        collected_files = []

    if current_depth >= max_depth or len(collected_files) >= max_files:
        return "", collected_files

    try:
        contents = client.get_contents(owner, repo, path, branch)
    except GitHubAPIError:
        return "", collected_files

    if not isinstance(contents, list):
        return "", collected_files

    tree_parts = []
    for item in contents:
        name = item.get("name", "")
        item_type = item.get("type", "file")
        item_path = item.get("path", "")

        if item_type == "dir":
            if name in {".git", "node_modules", "__pycache__", ".venv", "venv", "dist", "build", ".idea", ".vscode"}:
                continue
            indent = "  " * current_depth
            tree_parts.append(f"{indent}📁 {name}/")
            sub_tree, sub_files = analyze_directory(
                client, owner, repo, item_path, branch,
                max_depth, max_files, current_depth + 1, collected_files
            )
            tree_parts.extend(sub_tree)
        else:
            indent = "  " * current_depth
            icon = "📄"
            ext = Path(name).suffix.lower()
            if ext in CONFIG_FILE_EXTENSIONS or name in CONFIG_FILE_NAMES:
                icon = "⚙️"
            elif ext in CODE_EXTENSIONS:
                icon = "📝"
            elif name.lower() in {"readme.md", "readme.rst", "readme.txt"}:
                icon = "📖"

            tree_parts.append(f"{indent}{icon} {name}")
            if item_path not in collected_files:
                collected_files.append(item_path)

    return tree_parts, collected_files


def classify_files(files: List[str]) -> Dict[str, List[str]]:
    """将文件分类"""
    categories = {
        "config": [],
        "code": [],
        "docs": [],
        "data": [],
        "other": [],
    }

    for f in files:
        name = Path(f).name
        ext = Path(f).suffix.lower()

        if name.lower().startswith("readme") or name.lower().startswith("changelog") or name.lower().startswith("contributing"):
            categories["docs"].append(f)
        elif ext in CONFIG_FILE_EXTENSIONS or name in CONFIG_FILE_NAMES:
            categories["config"].append(f)
        elif ext in CODE_EXTENSIONS:
            categories["code"].append(f)
        elif ext in {".csv", ".json", ".yaml", ".yml", ".toml", ".xml", ".sql", ".db"}:
            categories["data"].append(f)
        else:
            categories["other"].append(f)

    return categories


def detect_stack(repo_data: Dict[str, Any], languages: Dict[str, int], files: List[str]) -> str:
    """检测技术栈"""
    primary_lang = repo_data.get("language")
    if not primary_lang and languages:
        primary_lang = max(languages.items(), key=lambda x: x[1])[0]

    stack_parts = []

    if primary_lang:
        display = LANG_MAP.get(primary_lang, primary_lang)
        stack_parts.append(display)

    file_names = {Path(f).name.lower() for f in files}
    file_exts = {Path(f).suffix.lower() for f in files}

    if "package.json" in file_names or ".js" in file_exts or ".ts" in file_exts or ".tsx" in file_exts:
        if "JavaScript" not in stack_parts and "TypeScript" not in stack_parts:
            stack_parts.append("JavaScript/TypeScript")

    if "requirements.txt" in file_names or "pyproject.toml" in file_names or "setup.py" in file_names or ".py" in file_exts:
        if "Python" not in stack_parts:
            stack_parts.append("Python")

    if "go.mod" in file_names or ".go" in file_exts:
        if "Go" not in stack_parts:
            stack_parts.append("Go")

    if "Cargo.toml" in file_names or ".rs" in file_exts:
        if "Rust" not in stack_parts:
            stack_parts.append("Rust")

    if "pom.xml" in file_names or "build.gradle" in file_names or ".java" in file_exts:
        if "Java" not in stack_parts:
            stack_parts.append("Java")

    if "Dockerfile" in file_names or "docker-compose.yml" in file_names or "docker-compose.yaml" in file_names:
        stack_parts.append("Docker")

    if "docker-compose.yml" in file_names or "docker-compose.yaml" in file_names:
        if "Docker Compose" not in stack_parts:
            stack_parts.append("Docker Compose")

    if ".github" in file_names or "workflows" in " ".join(file_names):
        stack_parts.append("GitHub Actions")

    return " / ".join(stack_parts) if stack_parts else "未知"


def truncate_text(text: str, max_len: int = 1000) -> str:
    if len(text) <= max_len:
        return text
    return text[:max_len] + "..."


def generate_report(
    repo_url: str,
    repo_data: Dict[str, Any],
    readme: Optional[str],
    tree_str: str,
    files: List[str],
    deep: bool = False,
) -> str:
    owner = repo_data.get("owner", {}).get("login", "unknown")
    name = repo_data.get("name", "unknown")
    description = repo_data.get("description", "无描述")
    language = repo_data.get("language", "未知")
    stars = repo_data.get("stargazers_count", 0)
    forks = repo_data.get("forks_count", 0)
    license_info = repo_data.get("license")
    license_name = license_info.get("name", "无") if license_info else "无"
    updated_at = repo_data.get("updated_at", "")
    created_at = repo_data.get("created_at", "")
    default_branch = repo_data.get("default_branch", "main")
    size = repo_data.get("size", 0)

    languages = repo_data.get("languages", {})
    classified = classify_files(files)
    stack = detect_stack(repo_data, languages, files)

    report = []
    report.append("# 📦 GitHub 仓库分析报告")
    report.append("")
    report.append(f"**仓库**: [{owner}/{name}]({repo_url})")
    report.append("")
    report.append(f"**描述**: {description}")
    report.append("")
    report.append("## 📋 基本信息")
    report.append("")
    report.append(f"- **语言**: {language}")
    report.append(f"- **技术栈**: {stack}")
    report.append(f"- **Stars**: ⭐ {stars}")
    report.append(f"- **Forks**: 🍴 {forks}")
    report.append(f"- **License**: {license_name}")
    report.append(f"- **大小**: {size} KB")
    report.append(f"- **默认分支**: {default_branch}")
    report.append(f"- **创建时间**: {created_at[:10] if created_at else '未知'}")
    report.append(f"- **最近更新**: {updated_at[:10] if updated_at else '未知'}")
    report.append("")

    if readme:
        report.append("## 📖 README 摘要")
        report.append("")
        report.append("```")
        report.append(truncate_text(readme, 1500))
        report.append("```")
        report.append("")

    report.append("## 📁 目录结构")
    report.append("")
    if tree_str:
        report.append("```")
        report.extend(tree_str)
        report.append("```")
    else:
        report.append("*（根目录为空或无法访问）*")
    report.append("")

    report.append("## ⚙️ 配置文件")
    report.append("")
    if classified["config"]:
        for f in classified["config"][:20]:
            report.append(f"- `{f}`")
    else:
        report.append("*（未识别到明显配置文件）*")
    report.append("")

    report.append("## 📝 核心代码文件")
    report.append("")
    if classified["code"]:
        for f in classified["code"][:20]:
            report.append(f"- `{f}`")
    else:
        report.append("*（未识别到明显代码文件）*")
    report.append("")

    if deep:
        report.append("## 📚 文档文件")
        report.append("")
        if classified["docs"]:
            for f in classified["docs"]:
                report.append(f"- `{f}`")
        else:
            report.append("*（未识别到文档文件）*")
        report.append("")

        report.append("## 🗂️ 数据文件")
        report.append("")
        if classified["data"]:
            for f in classified["data"][:10]:
                report.append(f"- `{f}`")
        else:
            report.append("*（未识别到数据文件）*")
        report.append("")

        if languages:
            report.append("## 🏗️ 语言分布")
            report.append("")
            total = sum(languages.values())
            for lang, bytes_size in sorted(languages.items(), key=lambda x: -x[1]):
                pct = round(bytes_size / total * 100, 1) if total else 0
                display = LANG_MAP.get(lang, lang)
                report.append(f"- **{display}**: {pct}% ({bytes_size} KB)")
            report.append("")

    report.append("## 🧩 架构洞察")
    report.append("")
    insights = []

    if "src/" in tree_str or "lib/" in tree_str:
        insights.append("项目采用 src/ 或 lib/ 目录组织源码")
    if "tests/" in tree_str or "test/" in tree_str or "__tests__" in tree_str:
        insights.append("项目包含测试目录")
    if "docs/" in tree_str:
        insights.append("项目包含独立文档目录")
    if ".github" in tree_str:
        insights.append("项目使用 GitHub Actions CI/CD")
    if "Dockerfile" in files or "docker-compose" in tree_str:
        insights.append("项目提供 Docker 容器化支持")
    if "package.json" in files:
        insights.append("项目为 Node.js/JavaScript 项目，使用 npm/yarn 管理依赖")
    if "requirements.txt" in files or "pyproject.toml" in files:
        insights.append("项目为 Python 项目，使用 pip/poetry 管理依赖")
    if "go.mod" in files:
        insights.append("项目为 Go 项目，使用 Go Modules 管理依赖")
    if "Cargo.toml" in files:
        insights.append("项目为 Rust 项目，使用 Cargo 管理依赖")
    if "pom.xml" in files or "build.gradle" in files:
        insights.append("项目为 Java 项目，使用 Maven/Gradle 管理依赖")
    if "README.md" in files:
        insights.append("项目包含 README 文档")

    if insights:
        for insight in insights:
            report.append(f"- {insight}")
    else:
        report.append("*（未能识别明显架构特征）*")
    report.append("")

    report.append("---")
    report.append(f"*报告生成时间: {utc_now()[:19]}*")

    return "\n".join(report)


def cmd_auth_check(_args: argparse.Namespace) -> int:
    token = os.environ.get("GITHUB_TOKEN", "")
    if not token:
        stderr("错误: 未设置 GITHUB_TOKEN")
        return 1
    print(f"GITHUB_TOKEN=已设置({len(token)}字符)")
    return 0


def build_client(args: argparse.Namespace) -> GitHubClient:
    return GitHubClient(token=args.token)


def cmd_analyze(args: argparse.Namespace) -> int:
    client = build_client(args)
    owner, repo, url_branch = parse_repo_url(args.repo_url)
    branch = url_branch or detect_default_branch(client, owner, repo)

    stderr(f"正在分析 {owner}/{repo} (分支: {branch})...")

    repo_data = client.get_repo(owner, repo)
    stderr("✓ 获取仓库信息")

    readme = client.get_readme(owner, repo, branch)
    stderr("✓ 获取 README")

    max_files = args.max_files if args.max_files else 50
    tree_str, files = analyze_directory(
        client, owner, repo, "", branch,
        max_depth=4, max_files=max_files
    )
    stderr(f"✓ 分析目录结构 (发现 {len(files)} 个文件)")

    if args.focus and args.focus != "all":
        focus = args.focus
        if focus == "code":
            files = [f for f in files if Path(f).suffix.lower() in CODE_EXTENSIONS]
        elif focus == "config":
            files = [f for f in files if Path(f).suffix.lower() in CONFIG_FILE_EXTENSIONS or Path(f).name in CONFIG_FILE_NAMES]
        elif focus == "docs":
            files = [f for f in files if Path(f).name.lower().startswith("readme") or Path(f).name.lower().startswith("doc")]

    report = generate_report(args.repo_url, repo_data, readme, tree_str, files, deep=args.deep)

    if args.output:
        output_path = Path(args.output)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(report, encoding="utf-8")
        print(f"报告已保存到: {output_path}")
    else:
        print(report)

    return 0


def cmd_list_files(args: argparse.Namespace) -> int:
    client = build_client(args)
    owner, repo, url_branch = parse_repo_url(args.repo_url)
    branch = url_branch or detect_default_branch(client, owner, repo)

    path = args.path if args.path else ""
    try:
        contents = client.get_contents(owner, repo, path, branch)
        if isinstance(contents, dict):
            contents = [contents]

        result = []
        for item in contents:
            result.append({
                "name": item.get("name"),
                "type": item.get("type"),
                "path": item.get("path"),
                "size": item.get("size"),
                "url": item.get("html_url"),
            })
        print(json.dumps({"files": result}, ensure_ascii=False, indent=2))
    except GitHubAPIError as exc:
        stderr(f"错误: {exc.message}")
        return 1
    return 0


def cmd_read_file(args: argparse.Namespace) -> int:
    client = build_client(args)
    owner, repo, url_branch = parse_repo_url(args.repo_url)
    branch = url_branch or detect_default_branch(client, owner, repo)

    if not args.path:
        stderr("错误: 需要指定 --path")
        return 1

    content = client.get_file_content(owner, repo, args.path, branch)
    if content is None:
        stderr(f"错误: 无法读取文件 {args.path}")
        return 1

    if args.output:
        output_path = Path(args.output)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(content, encoding="utf-8")
        print(f"文件已保存到: {output_path}")
    else:
        print(content)
    return 0


def add_common_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--token", help="覆盖 GITHUB_TOKEN")


def main() -> int:
    parser = argparse.ArgumentParser(description="GitHub Repository Deconstruction Skill CLI")
    subparsers = parser.add_subparsers(dest="command", required=True)

    auth_check = subparsers.add_parser("auth-check", help="检查环境变量")
    auth_check.set_defaults(func=cmd_auth_check)

    analyze = subparsers.add_parser("analyze", help="分析 GitHub 仓库")
    add_common_args(analyze)
    analyze.add_argument("repo_url", help="GitHub 仓库 URL (支持 https://github.com/owner/repo 或 owner/repo)")
    analyze.add_argument("--branch", help="指定分支（默认自动检测）")
    analyze.add_argument("--deep", action="store_true", help="深度分析模式")
    analyze.add_argument("--focus", choices=["all", "code", "config", "docs"], default="all", help="重点分析领域")
    analyze.add_argument("--output", help="输出文件路径（默认 stdout）")
    analyze.add_argument("--max-files", type=int, default=50, help="最大分析文件数")
    analyze.add_argument("--json", action="store_true", help="JSON 格式输出")
    analyze.set_defaults(func=cmd_analyze)

    list_files = subparsers.add_parser("list-files", help="列出仓库文件")
    add_common_args(list_files)
    list_files.add_argument("repo_url", help="GitHub 仓库 URL")
    list_files.add_argument("--path", help="子目录路径")
    list_files.add_argument("--branch", help="指定分支")
    list_files.set_defaults(func=cmd_list_files)

    read_file = subparsers.add_parser("read-file", help="读取指定文件内容")
    add_common_args(read_file)
    read_file.add_argument("repo_url", help="GitHub 仓库 URL")
    read_file.add_argument("--path", required=True, help="文件路径")
    read_file.add_argument("--branch", help="指定分支")
    read_file.add_argument("--output", help="保存到文件")
    read_file.set_defaults(func=cmd_read_file)

    args = parser.parse_args()
    try:
        return args.func(args)
    except GitHubAPIError as exc:
        stderr(f"错误: {exc.message}")
        return 1
    except FileNotFoundError as exc:
        stderr(f"错误: 找不到文件: {exc}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
