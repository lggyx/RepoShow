"""errors 模块测试：状态码映射与建议文案。"""

from __future__ import annotations

import pytest

from reposhow.errors import (
    GitHubAPIError,
    OutlineValidationError,
    RepoShowError,
    github_error_for_status,
)


@pytest.mark.parametrize("status", [404, 401, 403, 500])
def test_github_error_for_status_has_suggestion(status: int):
    err = github_error_for_status(status, "detail")
    assert isinstance(err, GitHubAPIError)
    assert err.status == status
    assert err.message
    assert err.suggestion  # 每类错误都有重试建议


def test_404_message_mentions_token_for_private_repo():
    err = github_error_for_status(404, "Not Found")
    assert "私有仓库" in err.suggestion


def test_display_contains_message_and_suggestion():
    err = RepoShowError("出错了", "请重试")
    text = err.display()
    assert "出错了" in text
    assert "请重试" in text


def test_outline_validation_error_lists_problems():
    err = OutlineValidationError(["第 1 章缺少 slides", "标题为空"])
    assert "schema" in err.message
    assert "第 1 章缺少 slides" in err.message
    assert err.problems == ["第 1 章缺少 slides", "标题为空"]
