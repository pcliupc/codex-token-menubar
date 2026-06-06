from __future__ import annotations

import json
import os
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

from codex_token_menubar.cli import main


SESSION_ID = "018f3b9a-7d1c-7b62-8a9d-1234567890ab"


def test_cli_refresh(tmp_path, monkeypatch, capsys):
    _write_live_session(tmp_path, monkeypatch)

    exit_code = main(["refresh", "--format", "json"])

    captured = capsys.readouterr()
    payload = json.loads(captured.out)
    assert exit_code == 0
    assert payload["files_scanned"] == 1
    assert payload["events_inserted"] == 1


def test_cli_summary_json_supports_all_periods(tmp_path, monkeypatch, capsys):
    _write_live_session(tmp_path, monkeypatch)
    assert main(["refresh", "--format", "json"]) == 0
    capsys.readouterr()

    for period in ("today", "week", "month", "cumulative"):
        exit_code = main(["summary", "--period", period, "--format", "json"])
        payload = json.loads(capsys.readouterr().out)
        assert exit_code == 0
        assert payload["total_tokens"] == 15


def test_cli_summary_table_output(tmp_path, monkeypatch, capsys):
    _write_live_session(tmp_path, monkeypatch)
    assert main(["refresh", "--format", "json"]) == 0
    capsys.readouterr()

    exit_code = main(["summary", "--period", "today", "--format", "table"])

    output = capsys.readouterr().out
    assert exit_code == 0
    assert "总量" in output
    assert "15" in output


def test_cli_doctor_reports_status(tmp_path, monkeypatch, capsys):
    codex_home = _write_live_session(tmp_path, monkeypatch)
    assert main(["refresh", "--format", "json"]) == 0
    capsys.readouterr()

    exit_code = main(["doctor", "--format", "json"])

    payload = json.loads(capsys.readouterr().out)
    assert exit_code == 0
    assert payload["codex_home_exists"] is True
    assert payload["database_path"].endswith("token_usage.db")
    assert payload["indexed_session_count"] == 1
    assert payload["codex_home"] == str(codex_home)


def test_python_module_invocation_emits_output(tmp_path, monkeypatch, capsys):
    codex_home = _write_live_session(tmp_path, monkeypatch)
    env = os.environ.copy()
    env["CODEX_HOME"] = str(codex_home)
    env["PYTHONPATH"] = str(Path(__file__).resolve().parents[1] / "src")

    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "codex_token_menubar.cli",
            "refresh",
            "--format",
            "json",
        ],
        check=True,
        capture_output=True,
        text=True,
        env=env,
    )

    payload = json.loads(result.stdout)
    assert payload["files_scanned"] == 1


def _write_live_session(tmp_path: Path, monkeypatch) -> Path:
    codex_home = tmp_path / ".codex"
    monkeypatch.setenv("CODEX_HOME", str(codex_home))
    timestamp = datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    session_path = (
        codex_home / "sessions" / "2026" / "06" / "05" / f"session-{SESSION_ID}.jsonl"
    )
    session_path.parent.mkdir(parents=True, exist_ok=True)
    session_path.write_text(
        "\n".join(
            [
                json.dumps(
                    {
                        "timestamp": timestamp,
                        "payload": {
                            "type": "token_count",
                            "info": {
                                "last_token_usage": {
                                    "input_tokens": 10,
                                    "cached_input_tokens": 2,
                                    "output_tokens": 3,
                                    "total_tokens": 15,
                                },
                                "total_token_usage": {
                                    "input_tokens": 10,
                                    "cached_input_tokens": 2,
                                    "output_tokens": 3,
                                    "total_tokens": 15,
                                },
                            },
                        },
                    }
                )
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    return codex_home
