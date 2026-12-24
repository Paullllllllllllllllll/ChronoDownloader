"""The text score: stored values of the jev_eval fixture and its parts."""

from __future__ import annotations

import pytest

from chronodownloader.matching.fuzzy import (
    MAX_YEAR_PENALTY,
    YEAR_PENALTY_PER_YEAR,
    YEAR_TOLERANCE,
    candidate_year,
    creator_score,
    normalize_text,
    score,
    title_score,
    token_set_ratio,
    year_penalty,
)
from chronodownloader.providers._query import parse_year
from chronodownloader.providers.base import SearchQuery, SearchRecord

from .jev_fixture import pairs, query, record


def _record(
    title: str = "Le Cuisinier francois",
    *,
    creators: tuple[str, ...] = (),
    date: str | None = None,
    year: int | None = None,
    item_url: str | None = None,
    iiif_manifest: str | None = None,
) -> SearchRecord:
    return SearchRecord(
        provider="p1",
        source_id="s1",
        title=title,
        creators=creators,
        date=date,
        year=year,
        item_url=item_url,
        iiif_manifest=iiif_manifest,
    )


HARVEST_YEAR_TOLERANCE = 2
"""The tolerance the fixture's ``year_penalty_if_year_given`` was made with."""


class TestFixtureScores:
    """Every stored score is recomputed from the pair's fields."""

    def test_every_pair_reproduces_its_stored_scores(self) -> None:
        mismatches = []
        for pair in pairs():
            stored = pair["text_score"]["cd_scores"]
            got = score(query(pair, with_year=False), record(pair))
            computed = {
                "score": got.title,
                "creator_score": got.creator,
                "creator_bonus": got.creator_bonus,
                "boost": got.boost,
                "year_penalty": got.year_penalty,
                "total": got.total,
            }
            expected = {key: stored[key] for key in computed}
            if computed != expected:
                mismatches.append((pair["pair_id"], computed, expected))
        assert len(pairs()) == 294
        assert mismatches == []

    def test_every_pair_reproduces_its_year_penalty(self) -> None:
        mismatches = [
            pair["pair_id"]
            for pair in pairs()
            if year_penalty(
                pair["work"]["year"],
                candidate_year(record(pair)),
                tolerance=HARVEST_YEAR_TOLERANCE,
            )
            != pair["text_score"]["year_penalty_if_year_given"]
        ]
        assert mismatches == []

    def test_candidate_years_agree_with_the_stored_ones(self) -> None:
        for pair in pairs():
            assert (
                parse_year(pair["candidate"]["date"])
                == (pair["candidate"]["candidate_year"])
            )


@pytest.mark.parametrize(
    ("text", "normalized"),
    [
        ("  Hello,\tWorld!\n", "hello world"),
        ("Café Résumé", "cafe resume"),
        (None, ""),
        ("!@#$%^&*()", ""),
        ("Bønder Straße", "bonder strasse"),
        ("Encyclopædia Œuvres doskonały", "encyclopaedia oeuvres doskonaly"),
        ("Подарокъ / Le Cadeau", "подарокъ le cadeau"),
        ("Подарокъ хозяйкамъ 1861", "подарокъ хозяикамъ 1861"),
        ("Μαγειρική τέχνη τόμος 2", "μαγειρικη τεχνη τομος 2"),
    ],
)
def test_normalize_text(text: str | None, normalized: str) -> None:
    assert normalize_text(text) == normalized


def test_token_set_ratio() -> None:
    assert token_set_ratio("hello world", "world hello") == 100
    assert token_set_ratio("abc def", "xyz uvw") < 50
    assert token_set_ratio("", "hello world") == 0
    assert token_set_ratio("hello world", "") == 0


def test_a_short_title_is_a_perfect_match_for_its_full_imprint() -> None:
    short = "Le cuisinier françois"
    full = f"{short}, enseignant la maniere de bien apprester toutes sortes de viandes"
    assert title_score(short, full) == 100
    assert title_score(full, short) == 100
    assert title_score("Le Cuisinier francois", "A Treatise on Naval Gunnery") < 35


def test_creator_score() -> None:
    assert creator_score("John Smith", ["Jane Doe", "John Smith"]) == 100
    assert 50 <= creator_score("John Smith", ["J. Smith"]) <= 100
    assert creator_score("John Smith", ["Jane Doe", "Bob Jones"]) < 50
    assert creator_score("Auguste Escoffier", ["Escoffier, Auguste"]) == 100
    assert creator_score(None, ["John Smith"]) == 0
    assert creator_score("John Smith", []) == 0


class TestScore:
    def test_creator_is_a_bonus_never_a_penalty(self) -> None:
        q = SearchQuery("Ancient Recipes", "Jane Doe")
        with_creator = score(q, _record("Ancient Recipes", creators=("Jane Doe",)))
        without = score(q, _record("Ancient Recipes"))
        assert with_creator.title == without.title
        assert with_creator.total > without.total
        assert without.total >= without.title
        assert with_creator.creator_bonus == pytest.approx(20.0)

    def test_titleless_record_scores_zero(self) -> None:
        for title in ("Almanach", "Analecta", "Manual de arte"):
            assert 35 <= title_score(title, "N/A") <= 36
            assert score(SearchQuery(title), _record("")).title == 0.0

    def test_boost_for_manifest_and_item_url(self) -> None:
        got = score(
            SearchQuery("Le Cuisinier francois"),
            _record(item_url="https://x/i", iiif_manifest="https://x/m"),
        )
        assert got.boost == 3.5
        assert got.total == pytest.approx(103.5)

    def test_dormant_without_a_query_year(self) -> None:
        got = score(SearchQuery("Le Cuisinier francois"), _record(date="2019"))
        assert got.year_penalty == 0.0
        assert got.candidate_year == 2019
        assert got.total == pytest.approx(got.title + got.creator_bonus + got.boost)

    def test_penalty_is_subtracted_from_the_total(self) -> None:
        got = score(
            SearchQuery("Le Cuisinier francois", year=1651), _record(date="2019")
        )
        assert got.year_penalty == MAX_YEAR_PENALTY
        assert got.title == 100.0
        assert got.total == pytest.approx(
            got.title + got.creator_bonus + got.boost - MAX_YEAR_PENALTY
        )

    def test_record_year_wins_over_the_date(self) -> None:
        rec = _record(date="1651", year=1700)
        assert candidate_year(rec) == 1700
        assert candidate_year(_record(date="[ca. 1890]")) == 1890
        assert candidate_year(_record(date="s.d.")) is None


class TestYearPenalty:
    def test_boundary_is_inclusive(self) -> None:
        assert year_penalty(1650, 1660, tolerance=10) == 0.0
        assert year_penalty(1650, 1661, tolerance=10) == pytest.approx(
            YEAR_PENALTY_PER_YEAR
        )

    def test_grows_with_distance_beyond_the_window(self) -> None:
        penalties = [
            year_penalty(1650, 1650 + d, tolerance=10) for d in (11, 20, 30, 40)
        ]
        assert penalties == sorted(penalties)
        assert penalties[0] < penalties[-1]
        assert year_penalty(1650, 1670, tolerance=10) == pytest.approx(
            10 * YEAR_PENALTY_PER_YEAR
        )

    def test_is_capped(self) -> None:
        assert year_penalty(1651, 2019, tolerance=10) == MAX_YEAR_PENALTY
        assert year_penalty(1651, 2100, tolerance=10) == MAX_YEAR_PENALTY
        span = int(MAX_YEAR_PENALTY / YEAR_PENALTY_PER_YEAR)
        assert year_penalty(1650, 1650 + 10 + span - 1, tolerance=10) < MAX_YEAR_PENALTY
        assert year_penalty(1650, 1650 + 10 + span, tolerance=10) == MAX_YEAR_PENALTY

    def test_is_symmetric(self) -> None:
        assert year_penalty(1650, 1600, tolerance=5) == year_penalty(
            1650, 1700, tolerance=5
        )

    def test_zero_and_negative_tolerance(self) -> None:
        for tolerance in (0, -5):
            assert year_penalty(1651, 1651, tolerance=tolerance) == 0.0
            assert year_penalty(1651, 1652, tolerance=tolerance) == pytest.approx(
                YEAR_PENALTY_PER_YEAR
            )

    def test_default_tolerance_is_the_code_constant(self) -> None:
        assert year_penalty(1651, 1651 + YEAR_TOLERANCE) == 0.0
        assert year_penalty(1651, 1652 + YEAR_TOLERANCE) == YEAR_PENALTY_PER_YEAR

    @pytest.mark.parametrize(
        ("query_year", "date"), [(None, "2019"), (1651, None), (1651, "S. XVIII")]
    )
    def test_fails_open(self, query_year: int | None, date: str | None) -> None:
        got = score(
            SearchQuery("Le Cuisinier francois", year=query_year), _record(date=date)
        )
        assert got.year_penalty == 0.0
