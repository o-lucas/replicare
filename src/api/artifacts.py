"""Compatibility facade for the runtime model.

The model is built directly from ``data/dvry/censo_cells.parquet`` and
``data/dvry/tic_cells.parquet`` at runtime.  This module keeps the first
API slice imports stable.
"""

from __future__ import annotations

from .model import (
    ESCOLARIDADES,
    IDADES,
    INDICADOR_HABILIDADES,
    INDICADORES_BINARIOS,
    RENDAS,
    SEXOS,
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
    "ESCOLARIDADES",
    "IDADES",
    "INDICADORES_BINARIOS",
    "INDICADOR_HABILIDADES",
    "RENDAS",
    "SEXOS",
    "Artifacts",
    "discover_artifacts_dir",
    "estimate",
    "load_artifacts",
    "metadata",
]
