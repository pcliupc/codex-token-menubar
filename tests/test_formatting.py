from __future__ import annotations

from codex_token_menubar.formatting import (
    format_percentage,
    format_refresh_timestamp,
    format_token_count,
)


def test_format_token_count_uses_chinese_abbreviations():
    assert format_token_count(9500) == "9,500"
    assert format_token_count(456471710) == "4.6 亿"
    assert format_token_count(45647110) == "4564.7 万"


def test_format_percentage_keeps_two_decimals():
    assert format_percentage(0.6049) == "60.49%"
    assert format_percentage(0.0) == "0.00%"


def test_format_refresh_timestamp_uses_local_readable_text():
    assert format_refresh_timestamp("2026-06-05T11:20:41+00:00") == "2026-06-05 19:20"
    assert format_refresh_timestamp(None) == "--"
