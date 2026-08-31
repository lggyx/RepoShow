"""RepoShow 命令行入口。

子命令:
- generate: 仓库 -> 分析 -> LLM 大纲 -> PPTX 渲染（两段式全链路）
- analyze:  仅生成仓库分析报告
- init:     初始化/校验 .env（检查 GITHUB_TOKEN 与 LLM 渠道连通性）

约定: 进度信息输出到 stderr，结果输出到 stdout；任何输出都不包含密钥明文。
"""

from __future__ import annotations

import argparse
import json
import sys
import traceback
from pathlib import Path

from . import __version__
from .analysis import GitHubClient, analyze_repo
from .config import Settings
from .errors import RepoShowError
from .init_cmd import cmd_init
from .outline import build_llm_client, generate_outline
from .render import DEFAULT_THEME, THEMES, render_outline, to_marp_markdown, try_export_html


def _progress(message: str) -> None:
    print(message, file=sys.stderr, flush=True)


def _default_output_dir() -> Path:
    return Path("output")


def _safe_repo_name(analysis_name: str) -> str:
    return "".join(ch if ch.isalnum() or ch in "-_." else "_" for ch in analysis_name) or "repo"


# ---------------------------------------------------------------------------
# generate
# ---------------------------------------------------------------------------


def cmd_generate(args: argparse.Namespace) -> int:
    settings = Settings.load(env_file=Path(args.env_file) if args.env_file else None)
    settings.require_llm()  # 缺配置 -> LLMConfigError（带 init 建议）

    github = GitHubClient(token=args.token or settings.github_token)
    analysis = analyze_repo(github, args.repo_url, branch=args.branch, progress=_progress)

    llm = build_llm_client(settings)
    _progress(f"正在调用 LLM（{settings.openai_model}）生成大纲 ...")

    def on_attempt(attempt: int, kind: str) -> None:
        suffix = "（上次输出未通过校验，已携带错误反馈重试）" if kind == "repair" else ""
        _progress(f"大纲生成第 {attempt} 次尝试{suffix}")

    outline = generate_outline(
        llm,
        analysis,
        style=args.style,
        audience=args.audience,
        max_slides=args.max_slides,
        on_attempt=on_attempt,
    )
    _progress(
        f"大纲完成: {len(outline.chapters)} 章 / {outline.slide_count} 个内容页"
    )

    output_dir = Path(args.output) if args.output else _default_output_dir()
    output_dir.mkdir(parents=True, exist_ok=True)
    stem = _safe_repo_name(analysis.name)
    theme_key = args.theme

    # 保存大纲 JSON（可人工修订后重渲染）
    outline_path = output_dir / f"{stem}-outline.json"
    outline_path.write_text(
        json.dumps(outline.model_dump(), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    result = render_outline(outline, theme_key, output_dir / f"{stem}-{theme_key}.pptx")

    print(f"PPTX 已生成: {result.path.resolve()}")
    print(f"大纲 JSON:   {outline_path.resolve()}")
    print(f"共 {result.slide_count} 页（含封面/章节页/结束页），主题: {THEMES[theme_key].name}")

    if args.format in ("marp", "both"):
        md_path = output_dir / f"{stem}-marp.md"
        md_path.write_text(to_marp_markdown(outline, theme_key), encoding="utf-8")
        print(f"Marp Markdown: {md_path.resolve()}")
        html_path, message = try_export_html(md_path)
        if html_path is not None:
            print(f"Marp HTML:     {html_path.resolve()}")
        else:
            print(message, file=sys.stderr)

    return 0


# ---------------------------------------------------------------------------
# analyze
# ---------------------------------------------------------------------------


def cmd_analyze(args: argparse.Namespace) -> int:
    settings = Settings.load(env_file=Path(args.env_file) if args.env_file else None)
    github = GitHubClient(token=args.token or settings.github_token)
    analysis = analyze_repo(github, args.repo_url, branch=args.branch, progress=_progress)

    if args.json:
        output = json.dumps(analysis.to_dict(), ensure_ascii=False, indent=2)
    else:
        output = analysis.to_markdown()

    if args.output:
        path = Path(args.output)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(output, encoding="utf-8")
        print(f"分析报告已保存到: {path.resolve()}")
    else:
        print(output)
    return 0


# ---------------------------------------------------------------------------
# parser
# ---------------------------------------------------------------------------


def build_parser() -> argparse.ArgumentParser:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--debug", action="store_true", default=argparse.SUPPRESS,
                        help="未预期异常时打印完整堆栈")

    parser = argparse.ArgumentParser(
        prog="reposhow",
        description="将 GitHub 仓库转化为 PPT 演示文稿（LLM 大纲 + python-pptx 渲染）",
        parents=[common],
    )
    parser.add_argument("--version", action="version", version=f"reposhow {__version__}")
    subparsers = parser.add_subparsers(dest="command", required=True)

    generate = subparsers.add_parser("generate", help="生成 PPT（全链路）", parents=[common])
    generate.add_argument("repo_url", help="GitHub 仓库（owner/repo 或完整 URL）")
    generate.add_argument(
        "--theme", default=DEFAULT_THEME, choices=sorted(THEMES),
        help=f"主题模板（默认 {DEFAULT_THEME}）",
    )
    generate.add_argument("--style", default="技术分享", help="演示风格（传给 LLM）")
    generate.add_argument("--audience", default="开发者", help="目标受众（传给 LLM）")
    generate.add_argument("--max-slides", type=int, default=12, help="内容页数上限（默认 12）")
    generate.add_argument("--format", choices=["pptx", "marp", "both"], default="pptx",
                          help="输出格式（marp 需要 node 环境，缺省自动跳过）")
    generate.add_argument("-o", "--output", help="输出目录（默认 ./output）")
    generate.add_argument("--branch", help="指定分支（默认自动检测）")
    generate.add_argument("--token", help="覆盖 GITHUB_TOKEN（默认读 .env / 环境变量）")
    generate.add_argument("--env-file", help="指定 .env 文件路径")
    generate.set_defaults(func=cmd_generate)

    analyze = subparsers.add_parser("analyze", help="生成仓库分析报告", parents=[common])
    analyze.add_argument("repo_url", help="GitHub 仓库（owner/repo 或完整 URL）")
    analyze.add_argument("--json", action="store_true", help="输出 prompt 素材文本（JSON 转义）")
    analyze.add_argument("-o", "--output", help="保存到文件（默认 stdout）")
    analyze.add_argument("--branch", help="指定分支")
    analyze.add_argument("--token", help="覆盖 GITHUB_TOKEN")
    analyze.add_argument("--env-file", help="指定 .env 文件路径")
    analyze.set_defaults(func=cmd_analyze)

    init = subparsers.add_parser(
        "init",
        help="初始化 .env 并校验 GITHUB_TOKEN 与 LLM 渠道连通性",
        parents=[common],
    )
    init.add_argument("--dir", help="项目目录（默认当前目录）")
    init.add_argument("--check-only", action="store_true", help="只检查，不写入/修改 .env")
    init.set_defaults(func=cmd_init)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        return int(args.func(args))
    except RepoShowError as exc:
        print(exc.display(), file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("\n已取消。", file=sys.stderr)
        return 130
    except Exception as exc:  # 未预期错误也要有友好输出
        if getattr(args, "debug", False):
            traceback.print_exc()
        print(
            f"错误: 发生未预期的异常: {type(exc).__name__}: {exc}\n"
            "建议: 使用 --debug 查看完整堆栈；若持续出现请附带该信息提交 issue。",
            file=sys.stderr,
        )
        return 1


if __name__ == "__main__":
    sys.exit(main())
