from __future__ import annotations

from pathlib import Path

from codex_token_menubar.parser import (
    extract_session_id,
    find_latest_task_started,
    iter_token_events,
    parse_timestamp,
)


FIXTURES = Path(__file__).parent / "fixtures"


def test_parser_extracts_last_token_usage_events():
    path = FIXTURES / "session_a-018f3b9a-7d1c-7b62-8a9d-1234567890ab.jsonl"

    events = list(iter_token_events(path))

    assert [event.usage.total_tokens for event in events] == [15, 9, 6]
    assert [event.usage.input_tokens for event in events] == [10, 7, 5]
    assert events[0].session_id == "018f3b9a-7d1c-7b62-8a9d-1234567890ab"


def test_parser_combines_output_and_reasoning_output():
    path = FIXTURES / "session_b-018f3b9a-8e2d-7c73-9bad-abcdef123456.jsonl"

    [event] = list(iter_token_events(path))

    assert event.usage.output_tokens == 10
    assert event.usage.cached_input_tokens == 5
    assert event.usage.total_tokens == 35


def test_parser_skips_non_token_events_and_bad_lines():
    path = FIXTURES / "session_a-018f3b9a-7d1c-7b62-8a9d-1234567890ab.jsonl"

    events = list(iter_token_events(path))

    assert len(events) == 3
    assert all(event.source_path == path for event in events)


def test_parser_can_find_latest_task_started_boundary():
    path = FIXTURES / "session_a-018f3b9a-7d1c-7b62-8a9d-1234567890ab.jsonl"

    boundary = find_latest_task_started(path)

    assert boundary == parse_timestamp("2026-06-05T10:00:00Z")
    assert extract_session_id(path) == "018f3b9a-7d1c-7b62-8a9d-1234567890ab"
