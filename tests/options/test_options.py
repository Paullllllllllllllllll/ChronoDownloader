"""Option tables: parser generation, round trip, resolution."""

from __future__ import annotations

from pathlib import Path

import pytest

from chronodownloader.options.options import (
    Kind,
    Option,
    OptionError,
    OptionTable,
    Resolved,
    Source,
)


def _positive(value: str) -> int:
    parsed = int(value)
    if parsed <= 0:
        raise ValueError("must be > 0")
    return parsed


def _table() -> OptionTable:
    return OptionTable(
        [
            Option("path", "--path", "input path", type=Path, target="io.path"),
            Option(
                "out",
                "--out",
                "output folder",
                type=Path,
                exclusive="where",
                target="io.out",
            ),
            Option(
                "beside", "--beside", "beside input", kind=Kind.FLAG, exclusive="where"
            ),
            Option(
                "formats",
                "--formats",
                "formats",
                kind=Kind.LIST,
                choices=("a", "b", "c"),
                default=("a", "b", "c"),
                target="io.formats",
            ),
            Option(
                "summarize",
                "--summarize",
                "summarize",
                kind=Kind.SWITCH,
                default=True,
                target="io.summarize",
            ),
            Option("provider", "--provider", "provider", choices=("x", "y")),
            Option(
                "workers",
                "--workers",
                "workers",
                type=_positive,
                default=4,
                target="run.workers",
            ),
            Option("dry", "--dry", "dry run", kind=Kind.FLAG, default=False),
            Option("config", "--config", "config file", type=Path, settable=False),
        ]
    )


def test_parse_converts_values() -> None:
    assert _table().parse([]) == {}
    values = _table().parse(
        ["--path", "a.pdf", "--formats", "c, a", "--no-summarize", "--workers", "3"]
    )
    assert values == {
        "path": Path("a.pdf"),
        "formats": ("a", "c"),
        "summarize": False,
        "workers": 3,
    }


@pytest.mark.parametrize(
    "argv",
    [
        ["--workers", "0"],
        ["--formats", "a,z"],
        ["--provider", "z"],
        ["--out", "d", "--beside"],
    ],
)
def test_invalid_arguments_exit_with_status_2(argv: list[str]) -> None:
    with pytest.raises(SystemExit) as info:
        _table().parse(argv)
    assert info.value.code == 2


@pytest.mark.parametrize(
    "values",
    [
        {"formats": ("b",), "summarize": True, "dry": True},
        {"formats": (), "summarize": False},
        {"out": Path("out dir"), "config": Path("c.yaml"), "workers": 7},
        {"beside": True, "provider": "y", "path": Path("in.pdf")},
    ],
)
def test_to_argv_round_trips(values: dict[str, object]) -> None:
    table = _table()
    assert table.parse(table.to_argv(values)) == values


def test_a_repeated_list_option_accumulates_in_both_spellings() -> None:
    argv = ["--formats", "c", "--formats=a,c"]
    assert _table().parse(argv) == {"formats": ("a", "c")}


def test_a_value_that_begins_with_a_dash_round_trips() -> None:
    table = _table()
    argv = table.to_argv({"path": Path("-x")})
    assert len(argv) == 1
    assert table.parse(argv) == {"path": Path("-x")}


def test_to_argv_skips_a_false_flag_and_rejects_unknown_names() -> None:
    assert _table().to_argv({"dry": False}) == []
    with pytest.raises(OptionError):
        _table().to_argv({"nope": 1})


def test_resolve_precedence_and_sources() -> None:
    resolved = _table().resolve({"workers": 2}, {"workers": 9, "summarize": False})
    assert resolved["workers"] == Resolved(2, Source.FLAG)
    assert resolved["summarize"] == Resolved(False, Source.SETTINGS)
    assert resolved["formats"] == Resolved(("a", "b", "c"), Source.DEFAULT)


def test_exclusive_options_keep_only_the_highest_level() -> None:
    resolved = _table().resolve({"beside": True}, {"out": Path("x")})
    assert resolved["out"] == Resolved(None, Source.FLAG)
    assert resolved["beside"] == Resolved(True, Source.FLAG)
    kept = _table().resolve({"out": Path("y")}, {})
    assert kept["out"] == Resolved(Path("y"), Source.FLAG)


def test_check_defaults_converts_native_values() -> None:
    checked = _table().check_defaults(
        {"workers": 5, "formats": ["b", "a"], "path": "in.pdf", "summarize": False}
    )
    assert checked == {
        "workers": 5,
        "formats": ("a", "b"),
        "path": Path("in.pdf"),
        "summarize": False,
    }


@pytest.mark.parametrize(
    "raw",
    [
        {"unknown": 1},
        {"config": "c.yaml"},
        {"workers": -1},
        {"workers": True},
        {"summarize": "yes"},
        {"formats": "a,z"},
        {"out": "d", "beside": True},
    ],
)
def test_check_defaults_rejects_invalid_blocks(raw: dict[str, object]) -> None:
    with pytest.raises(OptionError):
        _table().check_defaults(raw)


def test_by_targets_returns_values_and_sources() -> None:
    table = _table()
    values, sources = table.by_targets(table.resolve({"workers": 2}))
    assert values["run.workers"] == 2
    assert sources["run.workers"] is Source.FLAG
    assert sources["io.formats"] is Source.DEFAULT
    assert "dry" not in values


HYPHENATED = (
    "--summary-max-output-tokens",
    "summary-docx",
    "--transcription-reasoning-effort",
    "summary-md",
)


def _hyphen_table() -> OptionTable:
    return OptionTable(
        [
            Option(
                "summary_max_output_tokens",
                "--summary-max-output-tokens",
                "cap on the tokens of each summary reply; overrides "
                "--transcription-reasoning-effort budgets and applies to "
                "summary-docx and summary-md alike when --summary-max-output-tokens "
                "is given twice",
                type=int,
                group="model",
            ),
            Option(
                "formats",
                "--formats",
                "outputs to write next to the transcription",
                kind=Kind.LIST,
                choices=("summary-md", "summary-docx", "sqlite"),
                default=("summary-md", "summary-docx", "sqlite"),
                group="outputs",
            ),
        ],
        group_titles={"model": "Model", "outputs": "Outputs"},
    )


EPILOG = (
    "Examples:\n"
    "  tool run --input a.pdf --formats summary-md,summary-docx\n"
    "      --summary-max-output-tokens 4000\n"
    "\n"
    "A long closing paragraph that mentions --summary-max-output-tokens and "
    "summary-docx so that it needs to wrap at every tested width."
)


def test_help_never_breaks_words_at_hyphens(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("COLUMNS", "60")
    help_text = _hyphen_table().build_parser(prog="tool", epilog=EPILOG).format_help()
    lines = help_text.splitlines()

    assert all(not line.rstrip().endswith("-") for line in lines)
    words = {word.strip(",;:()") for line in lines for word in line.split()}
    assert set(HYPHENATED) <= words
    assert "  tool run --input a.pdf --formats summary-md,summary-docx" in lines
    assert "      --summary-max-output-tokens 4000" in lines
    assert "Examples:" in lines
    closing = lines.index("Examples:") + 4
    assert lines[closing - 1] == ""
    assert lines[closing].startswith("A long closing paragraph")


@pytest.mark.parametrize(
    "options",
    [
        [Option("a", "--a", "a"), Option("a", "--b", "b")],
        [Option("a", "--a", "a"), Option("b", "--a", "b")],
        [Option("a", "-a", "a")],
    ],
)
def test_invalid_tables_are_rejected(options: list[Option]) -> None:
    with pytest.raises(OptionError):
        OptionTable(options)
