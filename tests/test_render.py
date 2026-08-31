"""render 模块测试：三套主题渲染 smoke（读回校验页数与标题）、结构约定、Marp。

遵循任务 B.3：pptx 生成 smoke 读回校验页数与标题；LLM 不参与渲染，无需打桩网络。
"""

from __future__ import annotations

import pytest
from pptx import Presentation
from pptx.util import Inches

from reposhow.errors import ThemeError
from reposhow.outline import Outline, SlideOutline, ChapterOutline
from reposhow.render import (
    KIND_CHAPTER,
    KIND_CLOSING,
    KIND_COVER,
    KIND_CONTENT,
    THEMES,
    count_physical_slides,
    get_theme,
    read_structure,
    render_outline,
    to_marp_markdown,
)


def make_outline() -> Outline:
    return Outline(
        title="示例项目介绍",
        subtitle="开源两段式链路",
        audience="开发者",
        style="技术分享",
        chapters=[
            ChapterOutline(
                title="第一章 背景",
                summary="为什么做",
                slides=[
                    SlideOutline(
                        title="痛点",
                        bullets=["依赖风险多", "审计成本高", "缺少自动化"],
                        notes="先讲行业痛点。",
                    ),
                    SlideOutline(title="方案", bullets=["扫描", "画像"], notes="总体思路。"),
                ],
            ),
            ChapterOutline(
                title="第二章 架构",
                summary="怎么实现",
                slides=[
                    SlideOutline(title="模块划分", bullets=["扫描器", "规则引擎", "报告"], notes=""),
                ],
            ),
        ],
    )


# ---------------------------------------------------------------------------
# 主题
# ---------------------------------------------------------------------------


def test_three_builtin_themes_exist():
    assert set(THEMES) == {"minimal", "dark", "academic"}
    assert get_theme("minimal").name == "极简白"
    assert get_theme("dark").name == "深色科技"
    assert get_theme("academic").name == "学术风"


def test_unknown_theme_friendly_error():
    with pytest.raises(ThemeError) as exc:
        get_theme("nord")
    assert "minimal" in exc.value.suggestion


# ---------------------------------------------------------------------------
# 渲染 smoke（读回校验页数与标题）
# ---------------------------------------------------------------------------


def test_render_and_read_back_structure(tmp_path):
    outline = make_outline()
    out = tmp_path / "out" / "demo.pptx"
    result = render_outline(outline, "minimal", out)

    assert out.is_file() and out.stat().st_size > 0
    assert result.slide_count == count_physical_slides(outline)
    # 物理: 封面1 + (章节页1+2) + (章节页1+1) + 结束1 = 7
    assert result.slide_count == 7

    infos = read_structure(out)
    assert len(infos) == 7
    assert [i.kind for i in infos] == [
        KIND_COVER, KIND_CHAPTER, KIND_CONTENT, KIND_CONTENT,
        KIND_CHAPTER, KIND_CONTENT, KIND_CLOSING,
    ]
    assert infos[0].title == "示例项目介绍"
    assert infos[1].title == "第一章 背景"
    assert infos[2].title == "痛点"
    assert infos[4].title == "第二章 架构"
    # 要点数读回
    assert infos[2].bullet_count == 3
    # 演讲备注读回
    assert infos[2].notes == "先讲行业痛点。"
    assert infos[1].notes == "为什么做"  # 章节页备注 = 摘要


def test_rendered_file_opens_and_is_16_9(tmp_path):
    out = tmp_path / "s.pptx"
    render_outline(make_outline(), "dark", out)
    prs = Presentation(str(out))
    assert prs.slide_width == Inches(13.333)
    assert prs.slide_height == Inches(7.5)


def test_render_all_three_themes(tmp_path):
    outline = make_outline()
    for theme_key in THEMES:
        out = tmp_path / f"{theme_key}.pptx"
        result = render_outline(outline, theme_key, out)
        infos = read_structure(out)
        assert result.slide_count == 7
        assert all(i.title for i in infos)  # 每页都有标题


def test_themes_are_visually_distinct(tmp_path):
    """三套主题背景色必须互不相同（读回背景填充色验证）。"""
    outline = make_outline()
    colors = set()
    for theme_key in THEMES:
        out = tmp_path / f"{theme_key}.pptx"
        render_outline(outline, theme_key, out)
        prs = Presentation(str(out))
        fill = prs.slides[2].background.fill
        colors.add(str(fill.fore_color.rgb))
    assert len(colors) == 3


def test_content_slide_page_numbers_present(tmp_path):
    out = tmp_path / "p.pptx"
    render_outline(make_outline(), "minimal", out)
    prs = Presentation(str(out))
    content = prs.slides[2]  # 第一个内容页
    pagenum = [s for s in content.shapes if s.name == "reposhow-pagenum"]
    assert len(pagenum) == 1
    assert "3 / 7" in pagenum[0].text_frame.text


def test_chinese_font_set_for_east_asian(tmp_path):
    """中文字体需写入 a:ea，否则 PowerPoint 里中文回退默认字体。"""
    out = tmp_path / "font.pptx"
    render_outline(make_outline(), "minimal", out)
    prs = Presentation(str(out))
    title_shape = next(s for s in prs.slides[0].shapes if s.name == "reposhow-title")
    run = title_shape.text_frame.paragraphs[0].runs[0]
    rPr = run.font._rPr
    from pptx.oxml.ns import qn

    ea = rPr.find(qn("a:ea"))
    assert ea is not None
    assert ea.get("typeface") == "微软雅黑"


def test_render_overwrites_existing_file(tmp_path):
    out = tmp_path / "x.pptx"
    render_outline(make_outline(), "minimal", out)
    first_size = out.stat().st_size
    render_outline(make_outline(), "dark", out)
    assert out.stat().st_size > 0
    assert first_size > 0


def test_render_empty_bullets_slide(tmp_path):
    outline = Outline(
        title="T",
        chapters=[ChapterOutline(title="C", slides=[SlideOutline(title="只有标题")])],
    )
    out = tmp_path / "e.pptx"
    render_outline(outline, "minimal", out)
    infos = read_structure(out)
    assert infos[2].kind == KIND_CONTENT
    assert infos[2].bullet_count == 0


# ---------------------------------------------------------------------------
# Marp（可选输出，缺省跳过）
# ---------------------------------------------------------------------------


def test_marp_markdown_structure():
    md = to_marp_markdown(make_outline(), "dark")
    assert md.startswith("---")
    assert "marp: true" in md
    assert "paginate: true" in md
    assert "# 示例项目介绍" in md
    assert "## 1. 第一章 背景" in md
    assert "### 痛点" in md
    assert "- 依赖风险多" in md
    assert "<!-- 演讲备注: 先讲行业痛点。 -->" in md
    assert "# 谢谢观看" in md


def test_marp_markdown_writes_file(tmp_path):
    md_path = tmp_path / "m.md"
    md_path.write_text(to_marp_markdown(make_outline(), "academic"), encoding="utf-8")
    assert md_path.read_text(encoding="utf-8").startswith("---")


def test_marp_export_skips_gracefully_without_cli(tmp_path, monkeypatch):
    import reposhow.render.marp as marp_mod

    md_path = tmp_path / "m.md"
    md_path.write_text(to_marp_markdown(make_outline()), encoding="utf-8")

    monkeypatch.setattr(marp_mod, "detect_marp", lambda: None)
    html_path, message = marp_mod.try_export_html(md_path)
    assert html_path is None
    assert "跳过" in message


def test_marp_detect_functions_safe():
    """检测函数不应抛异常（结果取决于环境）。"""
    result = marp_safe()
    assert isinstance(result, bool)


def marp_safe() -> bool:
    from reposhow.render import detect_node

    return detect_node()
