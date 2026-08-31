"""主题模板：内置三套风格（极简白 / 深色科技 / 学术风）。"""

from __future__ import annotations

from dataclasses import dataclass

from pptx.dml.color import RGBColor

from ..errors import ThemeError


@dataclass(frozen=True)
class Theme:
    """一套可渲染的视觉主题。"""

    key: str
    name: str                 # 中文展示名
    background: RGBColor      # 内容页背景
    divider_background: RGBColor  # 封面/章节页背景
    title_color: RGBColor
    body_color: RGBColor
    accent_color: RGBColor
    muted_color: RGBColor
    title_font: str
    body_font: str


# 微软雅黑在 Windows 上普遍可用，作为中文默认字体
_YH = "微软雅黑"

THEMES: dict[str, Theme] = {
    # 极简白：白底、近黑文字、单一蓝色强调
    "minimal": Theme(
        key="minimal",
        name="极简白",
        background=RGBColor(0xFF, 0xFF, 0xFF),
        divider_background=RGBColor(0xF5, 0xF7, 0xFA),
        title_color=RGBColor(0x1F, 0x29, 0x37),
        body_color=RGBColor(0x37, 0x41, 0x51),
        accent_color=RGBColor(0x25, 0x63, 0xEB),
        muted_color=RGBColor(0x9C, 0xA3, 0xAF),
        title_font=_YH,
        body_font=_YH,
    ),
    # 深色科技：深海军蓝底、浅色文字、青色强调
    "dark": Theme(
        key="dark",
        name="深色科技",
        background=RGBColor(0x0B, 0x12, 0x20),
        divider_background=RGBColor(0x10, 0x1A, 0x2E),
        title_color=RGBColor(0xF9, 0xFA, 0xFB),
        body_color=RGBColor(0xD1, 0xD5, 0xDB),
        accent_color=RGBColor(0x22, 0xD3, 0xEE),
        muted_color=RGBColor(0x6B, 0x72, 0x80),
        title_font=_YH,
        body_font=_YH,
    ),
    # 学术风：米白纸感底、藏青标题、深红强调、宋体正文
    "academic": Theme(
        key="academic",
        name="学术风",
        background=RGBColor(0xFD, 0xFB, 0xF6),
        divider_background=RGBColor(0xF3, 0xEE, 0xE3),
        title_color=RGBColor(0x1E, 0x3A, 0x5F),
        body_color=RGBColor(0x2D, 0x37, 0x48),
        accent_color=RGBColor(0x8C, 0x1D, 0x18),
        muted_color=RGBColor(0x71, 0x80, 0x96),
        title_font="黑体",
        body_font="宋体",
    ),
}

DEFAULT_THEME = "minimal"


def get_theme(key: str) -> Theme:
    """按名称取主题；未知主题抛出带可选项的 ThemeError。"""
    theme = THEMES.get(key)
    if theme is None:
        raise ThemeError(key, sorted(THEMES))
    return theme
