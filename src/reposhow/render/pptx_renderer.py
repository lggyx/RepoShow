"""python-pptx 渲染器：把大纲渲染为 .pptx（16:9）。

版式约定：
- 封面页:  主标题 + 副标题 + RepoShow 署名
- 章节页:  章节序号 + 章节标题 + 摘要
- 内容页:  页标题 + 要点列表 + 演讲备注 + 页码
- 结束页:  致谢
所有文本框使用固定 shape 命名（reposhow-*），供读回校验与测试使用。
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from pathlib import Path

from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Emu, Inches, Pt

from ..errors import RenderError
from ..outline import ChapterOutline, Outline, SlideOutline
from .themes import Theme, get_theme

SLIDE_WIDTH = Inches(13.333)
SLIDE_HEIGHT = Inches(7.5)

# shape 命名（读回校验依赖）
NAME_TITLE = "reposhow-title"
NAME_BODY = "reposhow-body"
NAME_NOTES_MARKER = "reposhow-kind"
NAME_PAGENUM = "reposhow-pagenum"

KIND_COVER = "cover"
KIND_CHAPTER = "chapter"
KIND_CONTENT = "content"
KIND_CLOSING = "closing"


@dataclass
class RenderResult:
    """渲染结果。"""

    path: Path
    slide_count: int      # 物理页数（含封面/章节页/结束页）
    theme: str


@dataclass
class SlideInfo:
    """读回得到的单页结构信息。"""

    index: int            # 从 1 开始
    kind: str
    title: str
    notes: str
    bullet_count: int


def _set_run(run, text: str, *, font: str, size: Pt, bold: bool, color) -> None:
    """写入 run 并同时设置西文与中文字体（python-pptx 默认只设西文）。"""
    run.text = text
    run.font.name = font
    run.font.size = size
    run.font.bold = bold
    run.font.color.rgb = color
    r_pr = run.font._rPr
    for tag in ("a:ea", "a:cs"):
        el = r_pr.find(qn(tag))
        if el is None:
            el = r_pr.makeelement(qn(tag), {})
            r_pr.append(el)
        el.set("typeface", font)


def _add_textbox(slide, name: str, left: Emu, top: Emu, width: Emu, height: Emu):
    box = slide.shapes.add_textbox(left, top, width, height)
    box.name = name
    tf = box.text_frame
    tf.word_wrap = True
    return box, tf


def _fill_background(slide, theme: Theme, color) -> None:
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = color


def _add_rect(slide, left: Emu, top: Emu, width: Emu, height: Emu, color):
    shape = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, left, top, width, height)
    shape.fill.solid()
    shape.fill.fore_color.rgb = color
    shape.line.fill.background()
    shape.shadow.inherit = False
    return shape


def _set_kind(slide, kind: str) -> None:
    """用一个移出画布的文本框标记页面类型，供读回校验（不可见）。"""
    box, tf = _add_textbox(
        slide, NAME_NOTES_MARKER, Inches(-0.6), Inches(-0.6), Inches(0.5), Inches(0.2)
    )
    tf.text = kind


def _set_notes(slide, notes: str) -> None:
    if notes:
        slide.notes_slide.notes_text_frame.text = notes


def _add_page_number(slide, theme: Theme, current: int, total: int) -> None:
    box, tf = _add_textbox(
        slide, NAME_PAGENUM,
        SLIDE_WIDTH - Inches(1.3), SLIDE_HEIGHT - Inches(0.55),
        Inches(1.0), Inches(0.4),
    )
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.RIGHT
    _set_run(
        p.add_run(), f"{current} / {total}",
        font=theme.body_font, size=Pt(12), bold=False, color=theme.muted_color,
    )


# ---------------------------------------------------------------------------
# 各版式
# ---------------------------------------------------------------------------


def _render_cover(prs: Presentation, outline: Outline, theme: Theme) -> None:
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _fill_background(slide, theme, theme.divider_background)
    _set_kind(slide, KIND_COVER)

    # 左侧竖向强调条
    _add_rect(slide, Inches(1.0), Inches(2.55), Inches(0.12), Inches(2.0), theme.accent_color)

    box, tf = _add_textbox(slide, NAME_TITLE, Inches(1.45), Inches(2.5), Inches(10.5), Inches(1.5))
    _set_run(
        tf.paragraphs[0].add_run(), outline.title,
        font=theme.title_font, size=Pt(40), bold=True, color=theme.title_color,
    )

    subtitle = outline.subtitle or f"{outline.style or '项目介绍'} · {outline.audience or ''}".strip(" ·")
    box, tf = _add_textbox(slide, NAME_BODY, Inches(1.45), Inches(3.75), Inches(10.5), Inches(0.8))
    _set_run(
        tf.paragraphs[0].add_run(), subtitle,
        font=theme.body_font, size=Pt(20), bold=False, color=theme.muted_color,
    )

    box, tf = _add_textbox(slide, "reposhow-footer", Inches(1.45), Inches(6.6), Inches(10.5), Inches(0.5))
    _set_run(
        tf.paragraphs[0].add_run(), f"RepoShow · {date.today().isoformat()}",
        font=theme.body_font, size=Pt(12), bold=False, color=theme.muted_color,
    )

    _set_notes(slide, f"开场：介绍 {outline.title}。")


def _render_chapter_divider(
    prs: Presentation, outline: Outline, chapter: ChapterOutline,
    number: int, theme: Theme,
) -> None:
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _fill_background(slide, theme, theme.divider_background)
    _set_kind(slide, KIND_CHAPTER)

    box, tf = _add_textbox(slide, "reposhow-chapter-no", Inches(1.0), Inches(2.2), Inches(3.0), Inches(1.4))
    _set_run(
        tf.paragraphs[0].add_run(), f"{number:02d}",
        font=theme.title_font, size=Pt(54), bold=True, color=theme.accent_color,
    )

    box, tf = _add_textbox(slide, NAME_TITLE, Inches(1.0), Inches(3.55), Inches(11.0), Inches(1.0))
    _set_run(
        tf.paragraphs[0].add_run(), chapter.title,
        font=theme.title_font, size=Pt(32), bold=True, color=theme.title_color,
    )

    if chapter.summary:
        box, tf = _add_textbox(slide, NAME_BODY, Inches(1.0), Inches(4.55), Inches(11.0), Inches(0.8))
        _set_run(
            tf.paragraphs[0].add_run(), chapter.summary,
            font=theme.body_font, size=Pt(16), bold=False, color=theme.muted_color,
        )

    _set_notes(slide, chapter.summary or f"进入第 {number} 章：{chapter.title}。")


def _render_content_slide(
    prs: Presentation, slide_data: SlideOutline, theme: Theme,
    page_no: int, total_pages: int,
) -> None:
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _fill_background(slide, theme, theme.background)
    _set_kind(slide, KIND_CONTENT)

    # 顶部标题
    box, tf = _add_textbox(slide, NAME_TITLE, Inches(0.9), Inches(0.55), Inches(11.5), Inches(0.9))
    _set_run(
        tf.paragraphs[0].add_run(), slide_data.title,
        font=theme.title_font, size=Pt(28), bold=True, color=theme.title_color,
    )
    # 标题下强调短条
    _add_rect(slide, Inches(0.95), Inches(1.42), Inches(1.6), Inches(0.07), theme.accent_color)

    # 要点列表
    box, tf = _add_textbox(slide, NAME_BODY, Inches(1.1), Inches(1.95), Inches(11.1), Inches(4.9))
    bullets = slide_data.bullets or [""]
    for i, bullet in enumerate(bullets):
        paragraph = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        paragraph.space_after = Pt(14)
        if bullet:
            _set_run(
                paragraph.add_run(), "• ",
                font=theme.body_font, size=Pt(18), bold=True, color=theme.accent_color,
            )
            _set_run(
                paragraph.add_run(), bullet,
                font=theme.body_font, size=Pt(18), bold=False, color=theme.body_color,
            )

    _add_page_number(slide, theme, page_no, total_pages)
    _set_notes(slide, slide_data.notes)


def _render_closing(prs: Presentation, outline: Outline, theme: Theme) -> None:
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _fill_background(slide, theme, theme.divider_background)
    _set_kind(slide, KIND_CLOSING)

    box, tf = _add_textbox(slide, NAME_TITLE, Inches(1.0), Inches(2.9), Inches(11.3), Inches(1.3))
    paragraph = tf.paragraphs[0]
    paragraph.alignment = PP_ALIGN.CENTER
    _set_run(
        paragraph.add_run(), "谢谢观看",
        font=theme.title_font, size=Pt(44), bold=True, color=theme.title_color,
    )

    box, tf = _add_textbox(slide, NAME_BODY, Inches(1.0), Inches(4.3), Inches(11.3), Inches(0.7))
    paragraph = tf.paragraphs[0]
    paragraph.alignment = PP_ALIGN.CENTER
    _set_run(
        paragraph.add_run(), outline.title,
        font=theme.body_font, size=Pt(16), bold=False, color=theme.muted_color,
    )


# ---------------------------------------------------------------------------
# 入口
# ---------------------------------------------------------------------------


def count_physical_slides(outline: Outline) -> int:
    """物理页数 = 封面 1 + 每章(章节页 1 + 内容页 n) + 结束页 1。"""
    return 1 + sum(1 + len(ch.slides) for ch in outline.chapters) + 1


def render_outline(outline: Outline, theme_key: str, output_path: Path | str) -> RenderResult:
    """把大纲渲染为 .pptx 文件。"""
    theme: Theme = get_theme(theme_key)
    output = Path(output_path)
    try:
        output.parent.mkdir(parents=True, exist_ok=True)

        prs = Presentation()
        prs.slide_width = SLIDE_WIDTH
        prs.slide_height = SLIDE_HEIGHT

        total = count_physical_slides(outline)

        _render_cover(prs, outline, theme)
        page = 1

        for number, chapter in enumerate(outline.chapters, start=1):
            _render_chapter_divider(prs, outline, chapter, number, theme)
            page += 1
            for slide_data in chapter.slides:
                page += 1
                _render_content_slide(prs, slide_data, theme, page, total)

        _render_closing(prs, outline, theme)
        page += 1

        prs.save(str(output))
    except OSError as exc:
        raise RenderError(
            f"无法写入文件: {output}",
            "请检查输出目录权限或磁盘空间后重试。",
        ) from exc
    except Exception as exc:  # python-pptx 内部错误统一转 RenderError
        if isinstance(exc, RenderError):
            raise
        raise RenderError(
            f"PPTX 渲染失败: {exc}",
            "请把该问题连同大纲 JSON 反馈给维护者；可尝试其他主题重试。",
        ) from exc

    return RenderResult(path=output, slide_count=page, theme=theme.key)


def read_structure(pptx_path: Path | str) -> list[SlideInfo]:
    """读回 pptx，提取每页的类型/标题/备注/要点数（供测试与运行时校验）。"""
    prs = Presentation(str(pptx_path))
    infos: list[SlideInfo] = []
    for index, slide in enumerate(prs.slides, start=1):
        kind = KIND_CONTENT
        title = ""
        bullet_count = 0
        for shape in slide.shapes:
            if shape.name == NAME_NOTES_MARKER and shape.has_text_frame:
                kind = shape.text_frame.text.strip() or KIND_CONTENT
            elif shape.name == NAME_TITLE and shape.has_text_frame:
                title = shape.text_frame.text.strip()
            elif shape.name == NAME_BODY and shape.has_text_frame:
                bullet_count = sum(
                    1
                    for paragraph in shape.text_frame.paragraphs
                    if paragraph.text.strip()
                )
        notes = ""
        if slide.has_notes_slide:
            notes = slide.notes_slide.notes_text_frame.text.strip()
        infos.append(
            SlideInfo(index=index, kind=kind, title=title, notes=notes, bullet_count=bullet_count)
        )
    return infos
