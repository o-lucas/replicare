"""Compatibility facade for the runtime model.

The model is built directly from ``data/dvry/censo_cells.parquet`` and
``data/dvry/tic_cells.parquet`` at runtime. This module keeps the first
API slice imports stable.
"""

from __future__ import annotations

from .model import (
    AGE_BANDS,
    BINARY_INDICATORS,
    EDUCATION_LEVELS,
    INCOME_BANDS,
    SEXES,
    SKILLS_INDICATOR,
    estimate,
    metadata,
)
from .model import (
    Model as Artifacts,
)
from .model import (
    discover_model_dir as discover_artifacts_dir,
)
from .model import (
    load_model as load_artifacts,
)

__all__ = [
    "AGE_BANDS",
    "BINARY_INDICATORS",
    "EDUCATION_LEVELS",
    "INCOME_BANDS",
    "SEXES",
    "SKILLS_INDICATOR",
    "Artifacts",
    "discover_artifacts_dir",
    "estimate",
    "load_artifacts",
    "metadata",
]
