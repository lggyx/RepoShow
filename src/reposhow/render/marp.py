"""可选 Marp 输出：自动检测 node 环境，缺省跳过（本就是设计行为）。

- `to_marp_markdown`: 大纲 -> Marp Markdown（含演讲备注注释），永远可用；
- `try_export_html`: 仅当检测到 node/marp 时才尝试导出 HTML，否则返回 None 并给出跳过原因。
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

from ..outline import Outline
from .themes import Theme, get_theme

MARP_TIMEOUT = 120


def detect_node() -> bool:
    """是否安装了 node。"""
    return shutil.which("node") is not None


def detect_marp() -> list[str] | None:
    """返回可用的 Marp CLI 启动命令（列表）或 None。检测过程绝不抛异常。"""
    if shutil.which("marp"):
        return ["marp"]
    npx = shutil.which("npx")
    if detect_node() and npx:
        # npx --no-install 只在本地已安装时可用，不会联网下载。
        # Windows 上 npx 是 .cmd shim，子进程启动可能直接失败，视为不可用。
        try:
            probe = subprocess.run(  # noqa: S603
                [npx, "--no-install", "@marp-team/marp-cli", "--version"],
                capture_output=True, text=True, timeout=30,
            )
        except (OSError, subprocess.SubprocessError):
            return None
        if probe.returncode == 0:
            return [npx, "--no-install", "@marp-team/marp-cli"]
    return None


def to_marp_markdown(outline: Outline, theme_key: str = "minimal") -> str:
    """大纲 -> Marp Markdown（分页用 ---，演讲备注用 HTML 注释）。"""
    theme: Theme = get_theme(theme_key)
    lines = [
        "---",
        f'marp: true',
        f'theme: default',
        'paginate: true',
        f'# {outline.title}',
        "---",
        "",
    ]
    lines.append(f"# {outline.title}")
    if outline.subtitle:
        lines.append(f"### {outline.subtitle}")
    lines.append("")

    for number, chapter in enumerate(outline.chapters, start=1):
        lines += ["---", "", f"## {number}. {chapter.title}", ""]
        if chapter.summary:
            lines += [chapter.summary, ""]
        for slide_data in chapter.slides:
            lines += ["---", "", f"### {slide_data.title}", ""]
            for bullet in slide_data.bullets:
                lines.append(f"- {bullet}")
            if slide_data.notes:
                lines += ["", f"<!-- 演讲备注: {slide_data.notes} -->"]
            lines.append("")

    lines += ["---", "", "# 谢谢观看", "", f"<!-- 主题风格: {theme.name} -->", ""]
    return "\n".join(lines)


def try_export_html(markdown_path: Path) -> tuple[Path | None, str]:
    """尝试把 Marp Markdown 导出为 HTML。

    返回 (html_path, message)；未检测到 node/marp 时返回 (None, 跳过原因)。
    """
    command = detect_marp()
    if command is None:
        return None, (
            "未检测到 node/marp-cli 环境，已跳过 Marp HTML 导出（自动检测缺省跳过）。"
            "如需 HTML 版本请安装 node 并执行: npm i -g @marp-team/marp-cli"
        )

    html_path = markdown_path.with_suffix(".html")
    try:
        result = subprocess.run(  # noqa: S603
            command + [str(markdown_path), "-o", str(html_path)],
            capture_output=True, text=True, timeout=MARP_TIMEOUT,
        )
    except subprocess.TimeoutExpired:
        return None, f"Marp 导出超时（{MARP_TIMEOUT}s），已跳过；Markdown 文件仍可手动转换。"
    except OSError as exc:
        return None, f"Marp 启动失败（{exc}），已跳过；Markdown 文件仍可手动转换。"
    if result.returncode != 0:
        return None, f"Marp 导出失败: {(result.stderr or result.stdout).strip()[:200]}"
    if html_path.is_file():
        return html_path, "Marp HTML 导出成功。"
    return None, "Marp 未产出 HTML 文件，已跳过。"
