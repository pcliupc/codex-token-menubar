from __future__ import annotations

from datetime import UTC, datetime


def format_token_count(value: int) -> str:
    if value >= 100_000_000:
        return f"{value / 100_000_000:.1f} 亿"
    if value >= 10_000:
        return f"{value / 10_000:.1f} 万"
    return f"{value:,}"


def format_percentage(value: float) -> str:
    return f"{value:.2%}"


def format_refresh_timestamp(value: str | None) -> str:
    if not value:
        return "--"
    refresh_time = datetime.fromisoformat(value)
    local_time = refresh_time.astimezone(datetime.now(UTC).astimezone().tzinfo or UTC)
    return local_time.strftime("%Y-%m-%d %H:%M")
