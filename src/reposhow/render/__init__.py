"""渲染子包：python-pptx 主题渲染 + 可选 Marp 导出。"""

from .marp import detect_marp, detect_node, to_marp_markdown, try_export_html
from .pptx_renderer import (
    KIND_CHAPTER,
    KIND_CLOSING,
    KIND_COVER,
    KIND_CONTENT,
    RenderResult,
    SlideInfo,
    count_physical_slides,
    read_structure,
    render_outline,
)
from .themes import DEFAULT_THEME, THEMES, Theme, get_theme

__all__ = [
    "render_outline",
    "read_structure",
    "count_physical_slides",
    "RenderResult",
    "SlideInfo",
    "KIND_COVER",
    "KIND_CHAPTER",
    "KIND_CONTENT",
    "KIND_CLOSING",
    "Theme",
    "THEMES",
    "DEFAULT_THEME",
    "get_theme",
    "to_marp_markdown",
    "try_export_html",
    "detect_node",
    "detect_marp",
]
