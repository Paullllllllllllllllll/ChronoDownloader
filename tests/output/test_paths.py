"""Work-folder and object naming: the names on disk."""

from __future__ import annotations

import hashlib
import unicodedata
from pathlib import Path

import pytest

from chronodownloader.output.paths import (
    PROVIDER_SLUGS,
    object_path,
    provider_slug,
    sanitize_filename,
    staging_dir,
    to_snake_case,
    work_folder_name,
)
from chronodownloader.providers.base import FileKind, StagedFile, page_item
from chronodownloader.providers.bne import chunk_item
from chronodownloader.settings import PROVIDER_KEYS, Naming

STEM = "e_0001_the_art_of_cooking"


def staged(name: str, kind: FileKind, item: str) -> StagedFile:
    return StagedFile(name, kind, item, 10, "", "")


def final(name: str, kind: FileKind, item: str, provider: str = "mdz") -> str:
    return object_path(staged(name, kind, item), work_stem=STEM, provider=provider)


class TestToSnakeCase:
    @pytest.mark.parametrize(
        ("value", "expected"),
        [
            ("HelloWorld", "helloworld"),
            ("Hello, World!", "hello_world"),
            ("Entry0001", "entry_0001"),
            ("E0001Test", "e_0001_test"),
            ("_foo@_bar_", "foo_bar"),
            (None, ""),
            ("Straße", "strasse"),
            ("Kogebog for Bønder", "kogebog_for_bonder"),
            ("Encyclopædia", "encyclopaedia"),
            ("Kucharz doskonały", "kucharz_doskonaly"),
        ],
    )
    def test_values(self, value: str | None, expected: str) -> None:
        assert to_snake_case(value) == expected

    def test_nfc_and_nfd_agree(self) -> None:
        nfc = unicodedata.normalize("NFC", "Küche")
        nfd = unicodedata.normalize("NFD", "Küche")
        assert nfc != nfd
        assert to_snake_case(nfc) == to_snake_case(nfd) == "kuche"


class TestSanitizeFilename:
    @pytest.mark.parametrize(
        ("value", "expected"),
        [
            ("archive.tar.gz", "archive.tar.gz"),
            ("document.pdf?token=1", "document_pdftoken=1"),
            ("", "_untitled_"),
            ('<>:"/\\|?*', "_untitled_"),
            ("foo  bar   baz.txt", "foo_bar_baz.txt"),
            ("Mr. Smith's Voyage, vol. 2.pdf", "Mr_Smith's_Voyage,_vol_2.pdf"),
            ("report. ", "report"),
            (".pdf", "pdf"),
            ("con", "_con_"),
            ("lpt3.pdf", "_lpt3_.pdf"),
        ],
    )
    def test_values(self, value: str, expected: str) -> None:
        assert sanitize_filename(value) == expected

    def test_removes_illegal_characters(self) -> None:
        result = sanitize_filename('file<>:"|?*.txt')
        assert result.endswith(".txt")
        assert not set('<>:"/\\|?*') & set(result)

    def test_max_length(self) -> None:
        assert len(sanitize_filename("a" * 200 + ".pdf", max_base_len=50)) <= 54

    def test_long_tail_after_a_dot_is_truncated(self) -> None:
        assert len(sanitize_filename("x." + "y" * 300, max_base_len=50)) == 50


class TestProviderSlug:
    def test_slugs(self) -> None:
        assert provider_slug("internet_archive") == "ia"
        assert provider_slug("bnf_gallica") == "gallica"
        assert provider_slug("mdz") == "mdz"

    def test_every_provider_key_has_a_slug(self) -> None:
        assert set(PROVIDER_SLUGS) == set(PROVIDER_KEYS)

    @pytest.mark.parametrize(
        ("key", "message"),
        [("gallica", "bnf_gallica"), ("custom_provider", "unknown provider")],
    )
    def test_a_key_without_a_slug_is_refused(self, key: str, message: str) -> None:
        with pytest.raises(ValueError, match=message):
            provider_slug(key)


class TestWorkFolderName:
    def test_entry_id_and_title(self) -> None:
        assert work_folder_name("E0001", "The Art of Cooking") == STEM

    def test_without_entry_id(self) -> None:
        assert work_folder_name(None, "The Art of Cooking") == "the_art_of_cooking"

    def test_missing_title(self) -> None:
        assert work_folder_name("E0001", "") == "e_0001_untitled"
        assert work_folder_name("E0001", None) == "e_0001_untitled"
        assert work_folder_name(None, None) == "untitled"

    def test_long_title_is_cut_to_the_slug_limit(self) -> None:
        assert work_folder_name("E0001", "A" * 100) == "e_0001_" + "a" * 80
        short = Naming(title_slug_max_len=20)
        assert work_folder_name("E0001", "A" * 100, naming=short) == (
            "e_0001_" + "a" * 20
        )

    def test_creator_and_year_only_when_enabled(self) -> None:
        both = Naming(include_creator_in_work_dir=True, include_year_in_work_dir=True)
        args = ("E0001", "Le Cuisinier françois")
        assert work_folder_name(*args, creator="La Varenne", year=1651) == (
            "e_0001_le_cuisinier_francois"
        )
        assert work_folder_name(
            *args, creator="La Varenne", year=1651, naming=both
        ) == ("e_0001_le_cuisinier_francois_la_varenne_1651")
        assert work_folder_name(*args, year="1651", naming=both) == (
            "e_0001_le_cuisinier_francois_1651"
        )

    def test_reserved_name_is_guarded(self) -> None:
        assert work_folder_name(None, "CON") == "_con_"

    def test_non_latin_title_gets_a_stable_digest(self) -> None:
        title = "Домострой"
        first = work_folder_name("W0001", title)
        digest = hashlib.sha1(title.encode()).hexdigest()[:8]
        assert first == f"w_0001_t_{digest}"
        assert first != work_folder_name("W0001", "食譜")
        nfd = unicodedata.normalize("NFD", title)
        assert nfd != title
        assert work_folder_name("W0001", nfd) == first


class TestPageImages:
    def test_page_number_is_the_sequence(self) -> None:
        name = object_path(
            staged("p00003.jpg", "image", page_item(3)),
            work_stem="my_work",
            provider="mdz",
        )
        assert name == "objects/my_work_mdz_image_003.jpg"

    def test_extension_comes_from_the_staged_name(self) -> None:
        assert final("p01234.tif", "image", "p01234", "bnf_gallica") == (
            f"objects/{STEM}_gallica_image_1234.tif"
        )

    def test_rejects_an_image_that_is_not_a_page(self) -> None:
        with pytest.raises(ValueError, match="page item"):
            final("cover.jpg", "image", "cover")


class TestRenderings:
    def test_single_rendering_has_no_suffix(self) -> None:
        name = final("rendering.pdf", "pdf", "rendering", "internet_archive")
        assert name == f"objects/{STEM}_ia.pdf"

    def test_sbb_files_are_numbered_by_index(self) -> None:
        names = [
            final(f"rendering_{i:05d}.pdf", "pdf", f"rendering_{i:05d}", "sbb_digital")
            for i in (1, 2, 12)
        ]
        assert names == [
            f"objects/{STEM}_sbb.pdf",
            f"objects/{STEM}_sbb_2.pdf",
            f"objects/{STEM}_sbb_12.pdf",
        ]

    def test_bne_ranges_are_numbered_by_range(self) -> None:
        items = [chunk_item(1, 25), chunk_item(26, 50), chunk_item(51, 60)]
        names = [final(f"{item}.pdf", "pdf", item, "bne") for item in items]
        assert names == [
            f"objects/{STEM}_bne.pdf",
            f"objects/{STEM}_bne_2.pdf",
            f"objects/{STEM}_bne_3.pdf",
        ]

    @pytest.mark.parametrize("item", ["rendering_00000", "rendering_p00000_00025", "x"])
    def test_rejects_other_items(self, item: str) -> None:
        with pytest.raises(ValueError, match="rendering item"):
            final(f"{item}.pdf", "pdf", item)


class TestMetadata:
    @pytest.mark.parametrize(
        ("item", "provider", "expected"),
        [
            ("manifest", "mdz", f"{STEM}_mdz_manifest.json"),
            ("Search Meta", "europeana", f"{STEM}_europeana_search_meta.json"),
        ],
    )
    def test_named_by_item(self, item: str, provider: str, expected: str) -> None:
        name = f"metadata/{item}.json"
        assert final(name, "metadata", item, provider) == f"metadata/{expected}"

    def test_long_stem_keeps_the_item(self) -> None:
        stem = work_folder_name("E0001", "word " * 40)
        names = {
            object_path(
                staged(f"metadata/{item}.json", "metadata", item),
                work_stem=stem,
                provider="loc",
            )
            for item in ("item", "manifest")
        }
        assert len(names) == 2
        for name in names:
            base = name.removeprefix("metadata/").rsplit("_", 1)[0]
            assert len(base) <= 100

    def test_rejects_an_empty_item(self) -> None:
        with pytest.raises(ValueError, match="item name"):
            final("metadata/_.json", "metadata", "_")


class TestLongTitles:
    @pytest.mark.parametrize(
        ("stem", "cut"),
        [("a" * 60, "a" * 50), ("a" * 49 + "_bcd", "a" * 49)],
        ids=["cut-to-fifty", "trailing-underscore"],
    )
    def test_the_object_stem_is_cut(self, stem: str, cut: str) -> None:
        name = object_path(
            staged("p00001.jpg", "image", "p00001"), work_stem=stem, provider="mdz"
        )
        assert name == f"objects/{cut}_mdz_image_001.jpg"


class TestStagedFileChecks:
    def test_rejects_a_name_without_extension(self) -> None:
        with pytest.raises(ValueError, match="extension"):
            final("p00001", "image", "p00001")


class TestStagingDir:
    def test_staging_dir_per_generation(self, tmp_path: Path) -> None:
        assert staging_dir(tmp_path, 3) == tmp_path / "objects" / ".staging" / "3"

    def test_staging_dir_rejects_a_negative_generation(self, tmp_path: Path) -> None:
        with pytest.raises(ValueError, match="generation"):
            staging_dir(tmp_path, -1)
