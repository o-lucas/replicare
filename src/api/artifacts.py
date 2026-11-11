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
    Model as Artifacts,
    RENDAS,
    SEXOS,
    discover_model_dir as discover_artifacts_dir,
    estimate,
    load_model as load_artifacts,
    metadata,
)

__all__ = [
    "Artifacts",
    "ESCOLARIDADES",
    "IDADES",
    "INDICADOR_HABILIDADES",
    "INDICADORES_BINARIOS",
    "RENDAS",
    "SEXOS",
    "discover_artifacts_dir",
    "estimate",
    "load_artifacts",
    "metadata",
]
