"""Data-quality gate for the Replicare spike."""
from __future__ import annotations

import json
from pathlib import Path

from api.model import load_model
from .build import DataPaths, discover_paths

def gate_report(paths: DataPaths | None = None) -> dict:
    paths = paths or discover_paths()
    art = load_model(paths.output_dir)
    nonempty = [p for p in art.pools if int(p["n"]) > 0]
    exact_pass = [p for p in nonempty if p["passa_gate"]]
    exact_fail = [p for p in nonempty if not p["passa_gate"]]
    nat = art.metadata(uf=None)
    errors = []
    if len(nonempty) == 0:
        errors.append("sem pools não vazios")
    coverage = len(exact_pass) / len(nonempty) if nonempty else 0.0
    fallback_rate = len(exact_fail) / len(nonempty) if nonempty else 0.0
    criteria = {
        "1_cobertura": {
            "status": "pass" if coverage >= 0.75 else "fail",
            "value": coverage,
            "detail": f"{len(exact_pass)}/{len(nonempty)}",
        },
        "2_fallback": {
            "status": "pass" if fallback_rate <= 0.25 else "fail",
            "value": fallback_rate,
            "detail": f"{len(exact_fail)}/{len(nonempty)}",
        },
        "3_proxy_alta": {
            "status": "pass" if nat["proxy_escolaridade_rate"] <= 0.10 else "fail",
            "value": nat["proxy_escolaridade_rate"],
            "detail": "proxy Alta only; school_fallback_rate e' diagnóstico",
        },
        "4_json_llm": {
            "status": "runtime",
            "detail": "validado por chamada; ver chamadas_llm e schema Pydantic",
        },
        "5_estabilidade_llm": {
            "status": "runtime",
            "detail": "avaliado por simulação em agregacao.gate_5",
        },
        "5b_contaminacao_lote": {
            "status": "runtime",
            "detail": "requer audit_medoids=true",
        },
        "6_ui": {
            "status": "runtime",
            "detail": "src/web; validação final com provedor real pendente",
        },
        "7_divergencia": {
            "status": "not_published",
            "detail": "relatório Censo × TIC ainda não publicado",
        },
    }
    overall = "aprovado" if all(
        c.get("status") == "pass"
        for c in criteria.values()
    ) else "nao_aprovado"
    report = {
        "overall": overall,
        "criteria": criteria,
        "national_metadata": nat,
        "errors": errors,
    }
    (paths.output_dir / "gate_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return report
