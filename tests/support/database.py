"""Reads of the tool's databases for assertions."""

from __future__ import annotations

import sqlite3
from collections.abc import Sequence
from contextlib import closing
from pathlib import Path
from typing import Any

from chronodownloader.output.store import (
    DATABASE_NAME,
    FileRow,
    PageLabel,
    read_files_by_work,
    read_page_labels_by_work,
)


def _rows(path: Path, sql: str, params: Sequence[Any] = ()) -> list[dict[str, Any]]:
    uri = f"{path.resolve().as_uri()}?mode=ro"
    with closing(sqlite3.connect(uri, uri=True, timeout=30)) as connection:
        cursor = connection.execute(sql, tuple(params))
        names = [column[0] for column in cursor.description]
        return [dict(zip(names, row, strict=True)) for row in cursor.fetchall()]


def table_names(path: Path) -> list[str]:
    """Return the names of the tables in the database at *path*, sorted."""
    return sorted(
        row["name"]
        for row in _rows(path, "SELECT name FROM sqlite_master WHERE type = 'table'")
        if not row["name"].startswith("sqlite_")
    )


def read_rows(
    path: Path, table: str, *, order_by: Sequence[str] = ("rowid",)
) -> list[dict[str, Any]]:
    """Return the rows of *table* as dicts, ordered by *order_by*."""
    order = ", ".join(order_by)
    return _rows(path, f"SELECT * FROM {table} ORDER BY {order}")  # noqa: S608


def _of_work(root: Path, sql: str, entry_id: str | None) -> list[dict[str, Any]]:
    path = root / DATABASE_NAME
    if not path.is_file():
        return []
    if entry_id is None:
        return _rows(path, sql.format(where=""))
    return _rows(path, sql.format(where="WHERE entry_id = ?"), (entry_id,))


def read_work_candidates(
    root: Path, entry_id: str | None = None
) -> list[dict[str, Any]]:
    """Return the ``work_candidates`` rows by id, of one work if named."""
    sql = "SELECT * FROM work_candidates {where} ORDER BY candidate_id"
    return _of_work(root, sql, entry_id)


def read_gate_checks(root: Path, entry_id: str | None = None) -> list[dict[str, Any]]:
    """Return the ``gate_checks`` rows, of one work if named."""
    sql = "SELECT * FROM gate_checks {where} ORDER BY entry_id, provider, source_id"
    return _of_work(root, sql, entry_id)


def read_files(root: Path, entry_id: str) -> list[FileRow]:
    """Return the recorded files of a work by path."""
    return read_files_by_work(root, [entry_id]).get(entry_id, [])


def read_page_labels(root: Path, entry_id: str) -> list[PageLabel]:
    """Return the page labels of a work by page index."""
    return read_page_labels_by_work(root, [entry_id]).get(entry_id, [])
