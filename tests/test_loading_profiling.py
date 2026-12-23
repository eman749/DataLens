"""Loading and type inference: the foundation everything else trusts."""

from __future__ import annotations

import io

import pandas as pd
import pytest

from src import loading, profiling


def test_csv_bytes_are_read_with_delimiter_and_types():
    payload = b"a,b,c\n1,x,2025-01-01\n2,y,2025-01-02\n"
    loaded = loading.load_uploaded("t.csv", payload)
    assert loaded.df.shape == (2, 3)
    assert list(loaded.df.columns) == ["a", "b", "c"]


def test_semicolon_csv_is_detected():
    payload = b"name;score\nAli;5\nMona;7\n"
    loaded = loading.load_uploaded("t.csv", payload)
    assert list(loaded.df.columns) == ["name", "score"]


def test_duplicate_and_blank_columns_are_handled():
    payload = b"a,a,\n1,2,\n3,4,\n"
    loaded = loading.load_uploaded("t.csv", payload)
    assert list(loaded.df.columns) == ["a", "a.1"]


def test_empty_file_raises():
    with pytest.raises(loading.LoadError):
        loading.load_uploaded("t.csv", b"   \n")


def test_excel_roundtrip_with_extra_sheets(tmp_path):
    path = tmp_path / "book.xlsx"
    with pd.ExcelWriter(path, engine="xlsxwriter") as writer:
        pd.DataFrame({"a": [1, 2], "b": ["x", "y"]}).to_excel(writer, sheet_name="Data", index=False)
        pd.DataFrame({"note": ["ignore me"]}).to_excel(writer, sheet_name="Notes", index=False)
    loaded = loading.load_path(str(path), sheet="Data")
    assert loaded.df.shape == (2, 2)
    assert set(loaded.sheet_names) == {"Data", "Notes"}


def test_kind_inference_covers_the_hard_cases():
    frame = pd.DataFrame(
        {
            "numbers": ["1", "2", "3", "4"],
            "money": ["$1,200", "$980", "$1,050", "$1,300"],
            "bands": ["1-10", "11-20", "21-30", "1-10"],
            "dates": ["2025-01-01", "2025-02-01", "2025-03-01", "2025-04-01"],
            "categories": ["a", "b", "a", "c"],
            "free_text": [f"a long free-text comment number {i} with extra words" for i in range(80)] + ["x"] * 0,
            "flags": [True, False, True, True] + [True] * 76,
            "categories": ["a", "b", "a", "c"] + ["a", "b"] * 38,
            "bands": ["1-10", "11-20", "21-30", "1-10"] + ["11-20"] * 76,
            "numbers": ["1", "2", "3", "4"] + ["5"] * 76,
            "money": ["$1,200", "$980", "$1,050", "$1,300"] + ["$1,100"] * 76,
            "dates": ["2025-01-01", "2025-02-01", "2025-03-01", "2025-04-01"] + ["2025-05-01"] * 76,
        }
    )
    kinds = {c.name: c.kind for c in profiling.profile_dataset(frame).columns}
    assert kinds["numbers"] == profiling.NUMERIC
    assert kinds["money"] == profiling.NUMERIC
    assert kinds["bands"] == profiling.CATEGORICAL   # a range is a category, not a number
    assert kinds["dates"] == profiling.DATETIME
    assert kinds["categories"] == profiling.CATEGORICAL
    assert kinds["free_text"] == profiling.TEXT
    assert kinds["flags"] == profiling.BOOLEAN


def test_number_extraction_rejects_ranges_and_prose():
    from src.profiling import _clean_number_token

    assert _clean_number_token("$1,234.50") == 1234.5
    assert _clean_number_token("< 1") == 1.0
    assert _clean_number_token("12 years") == 12.0
    assert _clean_number_token("25-34 years old") is None
    assert _clean_number_token("100 to 499 employees") is None
    assert _clean_number_token("unknown") is None


def test_identifier_detection():
    frame = pd.DataFrame({"customer_id": [f"C{i}" for i in range(50)], "v": range(50)})
    profile = profiling.profile_dataset(frame)
    assert profile.by_name("customer_id").is_identifier


def test_multivalue_delimiter_is_detected_but_commas_are_not():
    frame = pd.DataFrame(
        {"tags": ["a;b", "b;c", "a;c", "a;b;c"] * 5,
         "roles": ["Developer, full-stack", "Developer, back-end"] * 10}
    )
    profile = profiling.profile_dataset(frame)
    assert profile.by_name("tags").delimiter == ";"
    assert profile.by_name("roles").delimiter is None
