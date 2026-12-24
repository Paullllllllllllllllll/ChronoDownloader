"""Typed reads of the settings schema."""

from __future__ import annotations

import math
from pathlib import Path

import pytest

from chronodownloader.options.settings_loader import SettingsError
from chronodownloader.options.settings_schema import Reader


@pytest.mark.parametrize("value", [math.nan, math.inf])
def test_a_number_must_be_finite(value: float) -> None:
    reader = Reader("settings.yaml", Path("."))
    with pytest.raises(SettingsError, match="network.timeout_s: must be a finite"):
        reader.number({"timeout_s": value}, "timeout_s", 30.0, "network.")
