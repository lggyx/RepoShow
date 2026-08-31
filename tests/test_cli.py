"""CLI 测试：generate 全链路（打桩 LLM）、错误处理、输出不含密钥。"""

from __future__ import annotations

import json
from typing import Any

import pytest

import reposhow.cli as cli_mod
from reposhow.analysis import RepoAnalysis
from reposhow.cli import main
from reposhow.errors import GitHubAPIError, LLMConfigError, OutlineValidationError
from reposhow.outline import LLMClient, Outline, SlideOutline, ChapterOutline


def make_outline() -> Outline:
    return Outline(
        title="演示项目",
        subtitle="副标题",
        style="技术分享",
        audience="开发者",
        chapters=[
            ChapterOutline(title="章节", summary="摘要",
                           slides=[SlideOutline(title="页", bullets=["要点"], notes="备注")]),
        ],
    )


def make_analysis() -> RepoAnalysis:
    return RepoAnalysis(owner="lggyx", name="demo", description="d",
                        url="https://github.com/lggyx/demo", primary_language="Python")


class Env:
    """统一打桩环境。"""

    def __init__(self, monkeypatch: pytest.MonkeyPatch, tmp_path, outline: Outline | None = None):
        self.analysis = make_analysis()
        self.outline = outline or make_outline()
        self.settings_error: Exception | None = None
        self.analyze_error: Exception | None = None
        self.outline_error: Exception | None = None
        self.llm_calls = 0
        self.tmp_path = tmp_path

        def fake_analyze(client, repo_url, branch=None, progress=None):
            if self.analyze_error:
                raise self.analyze_error
            return self.analysis

        def fake_build_llm(settings):
            if self.settings_error:
                raise self.settings_error

            class FakeLLM(LLMClient):
                def chat(self, messages, temperature=0.4):
                    self.llm_calls += 1
                    return json.dumps(self._outline.model_dump(), ensure_ascii=False)

            fake = FakeLLM("http://x/v1", "sk-test", "m")
            fake._outline = self.outline
            return fake

        def fake_generate(llm, analysis, **kwargs):
            if self.outline_error:
                raise self.outline_error
            return llm._outline

        monkeypatch.setattr(cli_mod, "analyze_repo", fake_analyze)
        monkeypatch.setattr(cli_mod, "build_llm_client", fake_build_llm)
        monkeypatch.setattr(cli_mod, "generate_outline", fake_generate)

    def argv(self, tmp_path, **overrides) -> list[str]:
        argv = ["generate", "lggyx/demo", "-o", str(tmp_path / "out")]
        argv += overrides.pop("extra", [])
        return argv


@pytest.fixture(autouse=True)
def clean_env(monkeypatch: pytest.MonkeyPatch):
    """清掉可能存在的真实配置，保证打桩路径稳定。"""
    for key in ("GITHUB_TOKEN", "OPENAI_API_KEY", "OPENAI_MODEL", "OPENAI_BASE_URL"):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setattr(
        cli_mod.Settings, "load",
        classmethod(lambda cls, env_file=None, cwd=None: cls(
            github_token="stub-token",
            openai_api_key="sk-stub",
            openai_model="stub-model",
        )),
    )
    yield


# ---------------------------------------------------------------------------
# 成功路径
# ---------------------------------------------------------------------------


def test_generate_end_to_end_with_stubs(monkeypatch, tmp_path, capsys):
    env = Env(monkeypatch, tmp_path)
    code = main(env.argv(tmp_path))
    assert code == 0
    out = capsys.readouterr()
    pptx_path = tmp_path / "out" / "demo-minimal.pptx"
    outline_path = tmp_path / "out" / "demo-outline.json"
    assert str(pptx_path.resolve()) in out.out
    assert pptx_path.is_file()
    assert outline_path.is_file()
    saved = json.loads(outline_path.read_text(encoding="utf-8"))
    assert saved["title"] == "演示项目"
    # 进度在 stderr，且不含密钥
    assert "sk-test" not in out.err + out.out


def test_generate_supports_marp_markdown_output(monkeypatch, tmp_path, capsys, monkeypatch_fixture=None):
    env = Env(monkeypatch, tmp_path)
    code = main(env.argv(tmp_path, extra=["--format", "marp"]))
    assert code == 0
    md = tmp_path / "out" / "demo-marp.md"
    assert md.is_file()
    assert "marp: true" in md.read_text(encoding="utf-8")


def test_generate_all_themes_accepted(monkeypatch, tmp_path):
    Env(monkeypatch, tmp_path)
    for theme in ("minimal", "dark", "academic"):
        assert main(["generate", "lggyx/demo", "-o", str(tmp_path / theme), "--theme", theme]) == 0


# ---------------------------------------------------------------------------
# 错误处理（任务 B.2：友好输出 + 重试建议）
# ---------------------------------------------------------------------------


def test_generate_missing_llm_config_suggests_init(monkeypatch, tmp_path, capsys):
    # 覆盖 autouse 打桩：让 load 返回空配置，触发 require_llm 失败路径
    monkeypatch.setattr(
        cli_mod.Settings, "load",
        classmethod(lambda cls, env_file=None, cwd=None: cls()),
    )
    env = Env(monkeypatch, tmp_path)
    code = main(env.argv(tmp_path))
    assert code == 1
    err = capsys.readouterr().err
    assert "reposhow init" in err
    assert "OPENAI_API_KEY" in err


def test_generate_repo_not_found_friendly(monkeypatch, tmp_path, capsys):
    env = Env(monkeypatch, tmp_path)
    env.analyze_error = GitHubAPIError(
        "仓库不存在或无权访问", "请检查 owner/repo 拼写；若为私有仓库，请配置 GITHUB_TOKEN。", status=404,
    )
    code = main(env.argv(tmp_path))
    assert code == 1
    err = capsys.readouterr().err
    assert "仓库不存在" in err
    assert "建议:" in err


def test_generate_outline_invalid_friendly(monkeypatch, tmp_path, capsys):
    env = Env(monkeypatch, tmp_path)
    env.outline_error = OutlineValidationError(["主标题不能为空"])
    code = main(env.argv(tmp_path))
    assert code == 1
    err = capsys.readouterr().err
    assert "schema" in err
    assert "OPENAI_MODEL" in err  # 重试建议


def test_generate_unexpected_error_friendly(monkeypatch, tmp_path, capsys):
    env = Env(monkeypatch, tmp_path)
    env.outline_error = RuntimeError("boom")
    code = main(env.argv(tmp_path))
    assert code == 1
    err = capsys.readouterr().err
    assert "未预期的异常" in err
    assert "Traceback" not in err  # 默认不打印堆栈


def test_generate_debug_prints_traceback(monkeypatch, tmp_path, capsys):
    env = Env(monkeypatch, tmp_path)
    env.outline_error = RuntimeError("boom")
    code = main(env.argv(tmp_path, extra=["--debug"]))
    assert code == 1
    assert "Traceback" in capsys.readouterr().err


# ---------------------------------------------------------------------------
# analyze 子命令
# ---------------------------------------------------------------------------


def test_analyze_prints_markdown(monkeypatch, tmp_path, capsys):
    Env(monkeypatch, tmp_path)
    code = main(["analyze", "lggyx/demo"])
    assert code == 0
    out = capsys.readouterr().out
    assert out.startswith("# GitHub 仓库分析: lggyx/demo")


def test_analyze_json_output(monkeypatch, tmp_path, capsys):
    Env(monkeypatch, tmp_path)
    code = main(["analyze", "lggyx/demo", "--json"])
    assert code == 0
    data = json.loads(capsys.readouterr().out)
    assert data["full_name"] == "lggyx/demo"
    assert "prompt_digest" in data
    assert "commits" in data


def test_analyze_saves_to_file(monkeypatch, tmp_path, capsys):
    Env(monkeypatch, tmp_path)
    target = tmp_path / "report.md"
    code = main(["analyze", "lggyx/demo", "-o", str(target)])
    assert code == 0
    assert target.is_file()
    assert "分析报告已保存" in capsys.readouterr().out


# ---------------------------------------------------------------------------
# parser
# ---------------------------------------------------------------------------


def test_invalid_theme_rejected_by_parser(capsys):
    with pytest.raises(SystemExit) as exc:
        main(["generate", "lggyx/demo", "--theme", "nord"])
    assert exc.value.code == 2  # argparse 错误码


def test_unknown_command_rejected():
    with pytest.raises(SystemExit):
        main(["frobnicate"])


def test_version_flag(capsys):
    with pytest.raises(SystemExit) as exc:
        main(["--version"])
    assert exc.value.code == 0
    assert "reposhow" in capsys.readouterr().out
