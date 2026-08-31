"""config 模块测试：.env 解析、查找、脱敏、LLM 配置校验。"""

from __future__ import annotations

from pathlib import Path

import pytest

from reposhow.config import Settings, find_env_file, mask, parse_env_text
from reposhow.errors import LLMConfigError


def test_parse_env_text_basic_and_quotes():
    text = """
# 注释
GITHUB_TOKEN="ghp_abc123"
OPENAI_MODEL='gpt-4o-mini'
EMPTY=
BAD_LINE
OPENAI_BASE_URL = https://example.com/v1
"""
    data = parse_env_text(text)
    assert data["GITHUB_TOKEN"] == "ghp_abc123"
    assert data["OPENAI_MODEL"] == "gpt-4o-mini"
    assert data["EMPTY"] == ""
    assert data["OPENAI_BASE_URL"] == "https://example.com/v1"
    assert "BAD_LINE" not in data


def test_mask_never_reveals_full_secret():
    assert mask("ghp_1234567890abcdef") == "ghp_...cdef"
    assert mask("short") == "***"
    assert mask(None) == "未设置"
    assert mask("") == "未设置"


def test_find_env_file_walks_up(tmp_path: Path):
    (tmp_path / ".env").write_text('OPENAI_MODEL="m1"\n', encoding="utf-8")
    nested = tmp_path / "a" / "b"
    nested.mkdir(parents=True)
    found = find_env_file(nested)
    assert found == tmp_path / ".env"


def test_settings_load_precedence_env_over_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    env_file = tmp_path / ".env"
    env_file.write_text(
        'OPENAI_MODEL="file-model"\nOPENAI_API_KEY="file-key"\nGITHUB_TOKEN="file-token"\n',
        encoding="utf-8",
    )
    monkeypatch.setenv("OPENAI_MODEL", "env-model")

    settings = Settings.load(env_file=env_file)
    assert settings.openai_model == "env-model"  # 环境变量优先
    assert settings.openai_api_key == "file-key"  # 文件兜底
    assert settings.github_token == "file-token"
    assert settings.openai_base_url == "https://api.openai.com/v1"  # 默认值


def test_settings_base_url_trailing_slash_stripped(tmp_path: Path):
    env_file = tmp_path / ".env"
    env_file.write_text('OPENAI_BASE_URL="https://api.deepseek.com/v1/"\n', encoding="utf-8")
    settings = Settings.load(env_file=env_file)
    assert settings.openai_base_url == "https://api.deepseek.com/v1"


def test_require_llm_raises_with_suggestion(tmp_path: Path):
    settings = Settings.load(env_file=tmp_path / "missing.env")
    with pytest.raises(LLMConfigError) as exc:
        settings.require_llm()
    assert "OPENAI_API_KEY" in exc.value.message
    assert "reposhow init" in exc.value.suggestion
    # 错误信息中不能包含任何密钥明文
    assert "sk-" not in exc.value.message


def test_require_llm_passes_when_configured(tmp_path: Path):
    env_file = tmp_path / ".env"
    env_file.write_text(
        'OPENAI_API_KEY="sk-test"\nOPENAI_MODEL="test-model"\n',
        encoding="utf-8",
    )
    Settings.load(env_file=env_file).require_llm()


def test_summary_masks_tokens(tmp_path: Path):
    env_file = tmp_path / ".env"
    env_file.write_text('GITHUB_TOKEN="ghp_supersecretvalue"\n', encoding="utf-8")
    text = Settings.load(env_file=env_file).summary()
    assert "supersecret" not in text
    assert "ghp_..." in text
