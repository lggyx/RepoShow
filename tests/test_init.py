"""init 命令测试：.env 生成/合并、连通性检查（打桩）、脱敏与退出码。"""

from __future__ import annotations

import json
from typing import Any

import pytest

import reposhow.init_cmd as init_mod
from reposhow.cli import main
from reposhow.config import Settings
from reposhow.errors import RepoShowError
from reposhow.init_cmd import (
    check_github_token,
    check_llm_channel,
    ensure_env_file,
    merge_missing_keys,
)


@pytest.fixture(autouse=True)
def clean_env(monkeypatch: pytest.MonkeyPatch, tmp_path):
    """隔离真实 .env 与环境变量，并把 cwd 设为 tmp_path。"""
    for key in ("GITHUB_TOKEN", "OPENAI_API_KEY", "OPENAI_MODEL", "OPENAI_BASE_URL"):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.chdir(tmp_path)
    yield


# ---------------------------------------------------------------------------
# ensure_env_file / merge_missing_keys
# ---------------------------------------------------------------------------


def test_ensure_env_file_creates_template(tmp_path):
    path, created = ensure_env_file(tmp_path / ".env")
    assert created
    text = path.read_text(encoding="utf-8")
    assert 'GITHUB_TOKEN=""' in text
    assert 'OPENAI_API_KEY=""' in text
    assert 'OPENAI_MODEL=""' in text


def test_ensure_env_file_never_overwrites(tmp_path):
    env = tmp_path / ".env"
    env.write_text('OPENAI_API_KEY="sk-existing"\n', encoding="utf-8")
    path, created = ensure_env_file(env)
    assert not created
    assert "sk-existing" in path.read_text(encoding="utf-8")


def test_merge_missing_keys_appends_only_missing(tmp_path):
    env = tmp_path / ".env"
    env.write_text('OPENAI_API_KEY="sk-keep"\nGITHUB_TOKEN="ghp_keep"\n', encoding="utf-8")
    missing = merge_missing_keys(env)
    text = env.read_text(encoding="utf-8")
    assert set(missing) == {"OPENAI_BASE_URL", "OPENAI_MODEL", "OPENAI_TIMEOUT"}
    assert "sk-keep" in text and "ghp_keep" in text  # 原值保留
    assert '# OPENAI_MODEL=""' in text
    # 再次运行不重复补充
    assert merge_missing_keys(env) == []


# ---------------------------------------------------------------------------
# 连通性检查（打桩 http_get_json）
# ---------------------------------------------------------------------------


def stub_http(monkeypatch: pytest.MonkeyPatch, handler):
    monkeypatch.setattr(init_mod, "http_get_json", handler)


def test_check_github_token_valid(monkeypatch):
    stub_http(monkeypatch, lambda url, headers, timeout: (
        200, {"resources": {"core": {"remaining": 4990, "limit": 5000}}},
    ))
    result = check_github_token("ghp_abcdefghijklmn")
    assert result.status == "pass"
    assert "4990/5000" in result.detail
    assert "ghp_abcdefghijklmn" not in result.detail  # 脱敏


def test_check_github_token_invalid_401(monkeypatch):
    stub_http(monkeypatch, lambda url, headers, timeout: (401, {"message": "Bad credentials"}))
    result = check_github_token("ghp_badbadbadbad")
    assert result.status == "fail"
    assert "重新生成" in result.suggestion


def test_check_github_token_missing_is_warn():
    result = check_github_token("")
    assert result.status == "warn"
    assert "60 次/小时" in result.detail


def test_check_llm_channel_ok_with_model_hint(monkeypatch):
    stub_http(monkeypatch, lambda url, headers, timeout: (
        200, {"data": [{"id": "gpt-4o-mini"}, {"id": "gpt-4o"}]},
    ))
    settings = Settings(openai_api_key="sk-x", openai_model="gpt-4o-mini")
    result = check_llm_channel(settings)
    assert result.status == "pass"
    assert "2 个模型" in result.detail


def test_check_llm_channel_missing_config():
    result = check_llm_channel(Settings())
    assert result.status == "fail"
    assert "OPENAI_API_KEY" in result.detail


def test_check_llm_channel_auth_failure(monkeypatch):
    stub_http(monkeypatch, lambda url, headers, timeout: (401, None))
    result = check_llm_channel(Settings(openai_api_key="sk-x", openai_model="m"))
    assert result.status == "fail"
    assert "鉴权" in result.detail


def test_check_llm_channel_bad_base_url(monkeypatch):
    stub_http(monkeypatch, lambda url, headers, timeout: (404, None))
    settings = Settings(openai_api_key="sk-x", openai_model="m", openai_base_url="https://x.com")
    result = check_llm_channel(settings)
    assert result.status == "fail"
    assert "OPENAI_BASE_URL" in result.suggestion


def test_http_get_json_network_failure_raises(monkeypatch):
    from urllib import error as urlerror

    def fake_urlopen(req, timeout: float = 0):
        raise urlerror.URLError(reason="connection refused")

    import reposhow.init_cmd as mod

    monkeypatch.setattr(mod.request, "urlopen", fake_urlopen)
    with pytest.raises(RepoShowError):
        mod.http_get_json("https://x/v1/models", {}, 5)


# ---------------------------------------------------------------------------
# cmd_init 端到端（CLI）
# ---------------------------------------------------------------------------


def test_init_creates_env_and_reports(monkeypatch, tmp_path, capsys):
    stub_http(monkeypatch, lambda url, headers, timeout: (
        200, {"resources": {"core": {"remaining": 100, "limit": 5000}}},
    ) if "api.github.com" in url else (200, {"data": []}))
    code = main(["init"])
    assert code == 1  # 模板中 OPENAI_* 为空 → LLM 渠道 fail
    err_out = capsys.readouterr()
    assert (tmp_path / ".env").is_file()
    assert "已创建 .env" in err_out.out
    assert "缺少配置: OPENAI_API_KEY, OPENAI_MODEL" in err_out.out
    assert "sk-" not in err_out.out + err_out.err


def test_init_with_configured_env_passes(monkeypatch, tmp_path, capsys):
    (tmp_path / ".env").write_text(
        'GITHUB_TOKEN="ghp_abcdefghijklmn"\nOPENAI_API_KEY="sk-abcdefghijklmn"\nOPENAI_MODEL="stub-model"\n',
        encoding="utf-8",
    )
    stub_http(monkeypatch, lambda url, headers, timeout: (
        200, {"resources": {"core": {"remaining": 100, "limit": 5000}}},
    ) if "api.github.com" in url else (200, {"data": [{"id": "stub-model"}]}))
    code = main(["init"])
    out = capsys.readouterr().out
    assert code == 0
    assert "环境就绪" in out
    assert "连通（HTTP 200" in out
    # 绝不出现明文密钥
    assert "sk-abcdefghijklmn" not in out
    assert "ghp_abcdefghijklmn" not in out


def test_init_check_only_does_not_write(monkeypatch, tmp_path, capsys):
    stub_http(monkeypatch, lambda url, headers, timeout: (401, None))
    code = main(["init", "--check-only"])
    assert code == 1
    assert not (tmp_path / ".env").is_file()


def test_init_never_prints_token_values(monkeypatch, tmp_path, capsys):
    (tmp_path / ".env").write_text('GITHUB_TOKEN="ghp_supersecretvalue123"\n', encoding="utf-8")
    stub_http(monkeypatch, lambda url, headers, timeout: (
        200, {"resources": {"core": {"remaining": 1, "limit": 5000}}},
    ) if "api.github.com" in url else (401, None))
    main(["init"])
    captured = capsys.readouterr()
    all_text = captured.out + captured.err
    assert "supersecret" not in all_text
    assert "ghp_..." in all_text  # 仅脱敏形式


def test_init_json_values_in_env_are_parsed(monkeypatch, tmp_path, capsys):
    (tmp_path / ".env").write_text(
        'OPENAI_API_KEY="sk-abcdefghijklmnop"\nOPENAI_MODEL="m"\n',
        encoding="utf-8",
    )
    seen: dict[str, Any] = {}

    def handler(url, headers, timeout):
        seen["url"] = url
        seen["auth"] = headers.get("Authorization")
        return 200, {"data": [{"id": "m"}]}

    stub_http(monkeypatch, handler)
    code = main(["init"])
    assert code == 0
    assert seen["url"] == "https://api.openai.com/v1/models"
    assert seen["auth"].startswith("Bearer ")
