"""Help of the console script and of every command at a narrow width."""

from __future__ import annotations

import re

import pytest

from chronodownloader import __main__ as entry
from chronodownloader.spec import COMMANDS


def _help(capsys: pytest.CaptureFixture[str], *argv: str) -> str:
    with pytest.raises(SystemExit) as exc:
        entry.main([*argv, "--help"])
    assert exc.value.code == 0
    return capsys.readouterr().out


def test_the_bare_command_prints_help_and_exits_0(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert entry.main([]) == 0
    bare = capsys.readouterr().out
    assert "usage: chronodownloader" in bare
    for command in COMMANDS:
        assert re.search(rf"^    {command}\b", bare, re.MULTILINE), command
    assert _help(capsys) == bare


@pytest.mark.parametrize("command", COMMANDS)
def test_help_fits_the_width_and_never_splits_a_flag(
    command: str,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setenv("COLUMNS", "80")
    out = _help(capsys, command)
    for line in out.splitlines():
        assert len(line) <= 80, line
        assert not re.search(r"[\w-]-$", line), line
