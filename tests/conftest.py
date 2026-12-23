"""Shared fixtures: small dataframes with the kinds of mess real files have."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


@pytest.fixture
def messy_df() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "id": [f"R{i:03d}" for i in range(1, 13)],
            "group": ["Alpha", "Beta", "Alpha ", "beta", "Gamma", None,
                      "Alpha", "Beta", "Gamma", "Alpha", "Beta", "Gamma"],
            "amount": [10.0, 12.5, 11.0, None, 300.0, 9.5, 10.5, 13.0, 12.0, 11.5, 10.0, -4.0],
            "band": ["1-10", "11-20", "1-10", "21-30", "11-20", "1-10",
                     "21-30", "11-20", "1-10", "11-20", "21-30", "1-10"],
            "when": ["2025-01-05", "2025-01-06", "2025-02-01", "2025-02-11", "2025-03-01",
                     "2025-03-15", "2025-04-01", "2025-04-20", "2025-05-05", "2025-05-30",
                     "2025-06-01", "2025-06-15"],
            "tags": ["a;b", "b", "a", "c;d", "b;c", "", "a;b;c", "d", "a", "c", "b", "a;d"],
            "notes": ["ok", "unknown", "N/A", "", "late", "ok", "ok", "-", "late", "ok", "ok", "ok"],
        }
    )


@pytest.fixture
def numeric_df() -> pd.DataFrame:
    rng = np.random.default_rng(3)
    return pd.DataFrame(
        {
            "x": rng.normal(50, 10, 200),
            "y": rng.normal(20, 4, 200),
            "kind": rng.choice(["a", "b", "c"], 200),
        }
    )
