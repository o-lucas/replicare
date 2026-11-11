"""Runtime model for Replicare.

The data pipeline materializes only ``censo_cells`` and ``tic_cells``.
Pools, fallback, target cells, local rates and posteriors are built here
at runtime, directly from those query-ready tables.
"""

from __future__ import annotations

import heapq
import math
import random
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path

import duckdb

from .stats import beta_interval, beta_moments

REGIOES = ("N", "NE", "SE", "S", "CO")
SEXOS = ("M", "F")
IDADES = ("18-29", "30-44", "45-59", "60+")
RENDAS = ("ate_1", "1_3", "mais_3")
ESCOLARIDADES = ("Baixa", "Media", "Alta")

RENDA_LABEL = {"ate_1": "ATE_1SM", "1_3": "1_3SM", "mais_3": "MAIS_3SM"}
CENSO_REGIAO = {"1": "N", "2": "NE", "3": "SE", "4": "S", "5": "CO"}

INDICADORES_BINARIOS = (
    "usa_internet",
    "comprou_online",
    "usou_pix",
    "domicilio_conectado",
    "exclusivo_celular",
)
INDICADOR_HABILIDADES = "habilidades_digitais"
INDICATOR_SW = {
    "usa_internet": "sw_f1",
    "comprou_online": "sw_f2",
    "usou_pix": "sw_f3",
    "domicilio_conectado": "sw_f4",
    "exclusivo_celular": "sw_f5",
}

K_SHRINKAGE = 8.0
EXPANSAO_N = 1000
EPS = 1.0e-9

UF_SIGLA = {
    "11": "RO",
    "12": "AC",
    "13": "AM",
    "14": "RR",
    "15": "PA",
    "16": "AP",
    "17": "TO",
    "21": "MA",
    "22": "PI",
    "23": "CE",
    "24": "RN",
    "25": "PB",
    "26": "PE",
    "27": "AL",
    "28": "SE",
    "29": "BA",
    "31": "MG",
    "32": "ES",
    "33": "RJ",
    "35": "SP",
    "41": "PR",
    "42": "SC",
    "43": "RS",
    "50": "MS",
    "51": "MT",
    "52": "GO",
    "53": "DF",
}


def _normalize_ufs(uf):
    """Return a set of uppercase UF codes, or None for all Brazil."""
    if uf is None:
        return None
    if isinstance(uf, (list, tuple, set)):
        codes = {str(x).strip().upper() for x in uf if str(x).strip()}
    else:
        text = str(uf).strip()
        if not text:
            return None
        codes = {part.strip().upper() for part in text.split(",") if part.strip()}
    return codes or None


def discover_model_dir() -> Path:
    root = Path(__file__).resolve().parents[2]
    return root / "data" / "dvry"


def _lit(value: str | Path) -> str:
    return "'" + str(value).replace("'", "''") + "'"


def _rows(con: duckdb.DuckDBPyConnection, path: Path) -> list[dict]:
    cur = con.execute(f"SELECT * FROM read_parquet({_lit(path)})")
    names = [d[0] for d in cur.description]
    return [dict(zip(names, row, strict=False)) for row in cur.fetchall()]


@dataclass
class TicCell:
    n: int
    sw: float
    sw2: float
    sw_f1: float
    sw_f2: float
    sw_f3: float
    sw_f4: float
    sw_f5: float
    sw_f6: float

    @property
    def n_eff(self) -> float:
        return (self.sw * self.sw / self.sw2) if self.sw2 > 0 else 0.0

    def p(self, indicator: str) -> float:
        return (getattr(self, INDICATOR_SW[indicator]) / self.sw) if self.sw else 0.0

    @property
    def media_habilidades(self) -> float:
        return (self.sw_f6 / self.sw) if self.sw else 0.0


class TicCellSet:
    def __init__(self, rows: list[dict]):
        self.cells: dict[tuple[str, str, str, str, str], TicCell] = {}
        self._agg_cache: dict[
            tuple[str, str, tuple[str, ...], tuple[str, ...], tuple[str, ...]],
            TicCell,
        ] = {}
        for r in rows:
            self.cells[(r["regiao_tic"], r["sexo"], r["idade"], r["renda"], r["escolaridade"])] = TicCell(
                int(r["n"]),
                float(r["sw"]),
                float(r["sw2"]),
                float(r["sw_f1"] or 0),
                float(r["sw_f2"] or 0),
                float(r["sw_f3"] or 0),
                float(r["sw_f4"] or 0),
                float(r["sw_f5"] or 0),
                float(r["sw_f6"] or 0),
            )

    def agg(
        self,
        regiao: str,
        sexo: str,
        idades: tuple[str, ...],
        rendas: tuple[str, ...],
        escs: tuple[str, ...],
    ) -> TicCell:
        key = (regiao, sexo, idades, rendas, escs)
        cached = self._agg_cache.get(key)
        if cached is not None:
            return cached
        values = [0.0] * 8
        n = 0
        for idade in idades:
            for renda in rendas:
                for esc in escs:
                    c = self.cells.get((regiao, sexo, idade, renda, esc))
                    if not c:
                        continue
                    n += c.n
                    for i, value in enumerate(
                        (
                            c.sw,
                            c.sw2,
                            c.sw_f1,
                            c.sw_f2,
                            c.sw_f3,
                            c.sw_f4,
                            c.sw_f5,
                            c.sw_f6,
                        )
                    ):
                        values[i] += value
        cell = TicCell(n, *values)
        self._agg_cache[key] = cell
        return cell


def school_options(esc: str) -> list[tuple[str, tuple[str, ...], str]]:
    if esc == "Alta":
        return [
            ("escolaridade_adjacente", ("Media", "Alta"), "Media+Alta"),
            ("todas_escolaridades", ESCOLARIDADES, "Todas"),
        ]
    if esc == "Media":
        return [
            ("escolaridade_adjacente", ("Baixa", "Media"), "Baixa+Media"),
            ("escolaridade_adjacente", ("Media", "Alta"), "Media+Alta"),
            ("todas_escolaridades", ESCOLARIDADES, "Todas"),
        ]
    return [
        ("escolaridade_adjacente", ("Baixa", "Media"), "Baixa+Media"),
        ("todas_escolaridades", ESCOLARIDADES, "Todas"),
    ]


def income_options(renda: str) -> list[tuple[str, tuple[str, ...], str]]:
    if renda == "ate_1":
        return [
            ("renda_adjacente", ("ate_1", "1_3"), "ate_1+1_3"),
            ("todas_rendas", RENDAS, "Todas"),
        ]
    if renda == "mais_3":
        return [
            ("renda_adjacente", ("1_3", "mais_3"), "1_3+mais_3"),
            ("todas_rendas", RENDAS, "Todas"),
        ]
    return [("renda_adjacente", ("1_3", "ate_1"), "1_3+ate_1"), ("todas_rendas", RENDAS, "Todas")]


def age_options(idade: str) -> list[tuple[str, tuple[str, ...]]]:
    if idade == "18-29":
        return [("idade_adjacente_1", ("30-44",))]
    if idade == "30-44":
        return [("idade_adjacente_1", ("18-29",)), ("idade_adjacente_2", ("45-59",))]
    if idade == "45-59":
        return [("idade_adjacente_1", ("30-44",)), ("idade_adjacente_2", ("60+",))]
    return [("idade_adjacente_1", ("45-59",))]


def confidence_level(
    n_cells_insufficient: int,
    n_eff_min: float,
    n_eff_pond: float,
    fallback_pop_rate: float,
) -> str:
    """Semáforo de 3 cores da v0.2-MVP."""
    if n_cells_insufficient > 0 or n_eff_min < 5.0 or fallback_pop_rate > 0.35:
        return "vermelho"
    if n_eff_pond < 15.0 or fallback_pop_rate > 0.15:
        return "amarelo"
    return "verde"


def _wilson_interval(successes: float, n: int, z: float = 1.96) -> tuple[float, float]:
    if n <= 0:
        return (0.0, 0.0)
    p = max(0.0, min(1.0, successes / n))
    denom = 1.0 + (z * z) / n
    center = (p + (z * z) / (2.0 * n)) / denom
    margin = z * math.sqrt((p * (1.0 - p) + (z * z) / (4.0 * n)) / n) / denom
    return (max(0.0, center - margin), min(1.0, center + margin))


def _renda_group(label: str) -> tuple[str, ...]:
    if label == "Todas":
        return RENDAS
    return tuple(part for part in label.split("+") if part)


def _esc_group(label: str) -> tuple[str, ...]:
    if label == "Todas":
        return ESCOLARIDADES
    return tuple(part for part in label.split("+") if part)


@dataclass
class Resolution:
    pool_id: str
    n: int
    n_eff: float
    n_raw: int
    n_eff_raw: float
    resolucao: str
    pool_esc: str
    pool_idade: str
    pool_renda: str
    nivel_fallback_escolaridade: str
    nivel_fallback_renda: str
    nivel_fallback_idade: str
    proxy_escolaridade: bool
    escolaridade_expandida: bool


def resolve_pool(tic: TicCellSet, regiao: str, sexo: str, idade: str, renda: str, esc: str) -> Resolution:
    exact = tic.agg(regiao, sexo, (idade,), (renda,), (esc,))
    exact_pass = exact.n >= 10 and exact.n_eff >= 5.0
    if exact_pass:
        return Resolution(
            f"{regiao}|{sexo}|{idade}|{renda}|{esc}",
            exact.n,
            exact.n_eff,
            exact.n,
            exact.n_eff,
            "ok",
            esc,
            idade,
            renda,
            "nenhum",
            "nenhum",
            "nenhum",
            False,
            False,
        )

    for level, escs, label in school_options(esc):
        c = tic.agg(regiao, sexo, (idade,), (renda,), escs)
        if c.n >= 10 and c.n_eff >= 5.0:
            return Resolution(
                f"{regiao}|{sexo}|{idade}|{renda}|{label}",
                c.n,
                c.n_eff,
                exact.n,
                exact.n_eff,
                "fallback",
                label,
                idade,
                renda,
                level,
                "nenhum",
                "nenhum",
                esc == "Alta",
                True,
            )

    for level, rendas, label in income_options(renda):
        c = tic.agg(regiao, sexo, (idade,), rendas, ESCOLARIDADES)
        if c.n >= 10 and c.n_eff >= 5.0:
            return Resolution(
                f"{regiao}|{sexo}|{idade}|{label}|Todas",
                c.n,
                c.n_eff,
                exact.n,
                exact.n_eff,
                "fallback",
                "Todas",
                idade,
                label,
                "todas_escolaridades",
                level,
                "nenhum",
                esc == "Alta",
                True,
            )

    for level, idades in age_options(idade):
        c = tic.agg(regiao, sexo, idades, RENDAS, ESCOLARIDADES)
        if c.n >= 10 and c.n_eff >= 5.0:
            return Resolution(
                f"{regiao}|{sexo}|{idades[0]}|Todas|Todas",
                c.n,
                c.n_eff,
                exact.n,
                exact.n_eff,
                "fallback",
                "Todas",
                idades[0],
                "Todas",
                "todas_escolaridades",
                "todas_rendas",
                level,
                esc == "Alta",
                True,
            )

    last = age_options(idade)[-1][1]
    c = tic.agg(regiao, sexo, last, RENDAS, ESCOLARIDADES)
    return Resolution(
        f"{regiao}|{sexo}|{last[0]}|Todas|Todas",
        c.n,
        c.n_eff,
        exact.n,
        exact.n_eff,
        "insuficiente",
        "Todas",
        last[0],
        "Todas",
        "todas_escolaridades",
        "todas_rendas",
        "insuficiente",
        esc == "Alta",
        True,
    )


def _target_id(uf: str, sexo: str, idade: str, renda: str, esc: str) -> str:
    return f"{uf}_{sexo}_{idade.replace('-', '_')}_{esc.upper()}_{RENDA_LABEL[renda]}"


def _build_data(censo_rows: list[dict], tic: TicCellSet):
    censo = {
        (r["cod_uf"], r["sexo"], r["idade"], r["renda"], r["escolaridade"]): float(r["w_censo"]) for r in censo_rows
    }
    uf_regiao = {r["cod_uf"]: CENSO_REGIAO[r["cod_regiao"]] for r in censo_rows}

    pools: list[dict] = []
    for regiao in REGIOES:
        for sexo in SEXOS:
            for idade in IDADES:
                for renda in RENDAS:
                    for esc in ESCOLARIDADES:
                        c = tic.agg(regiao, sexo, (idade,), (renda,), (esc,))
                        passa = c.n >= 10 and c.n_eff >= 5.0
                        pools.append(
                            {
                                "pool_id": f"{regiao}|{sexo}|{idade}|{renda}|{esc}",
                                "regiao_tic": regiao,
                                "sexo": sexo,
                                "idade": idade,
                                "renda_sm": renda,
                                "escolaridade_pool": esc,
                                "n": c.n,
                                "n_eff": c.n_eff,
                                "n_eff_raw": c.n_eff,
                                "passa_gate": passa,
                                "precisa_fallback": not passa,
                                "area_match": "not_applicable",
                            }
                        )

    targets: list[dict] = []
    catalog: dict[str, dict] = {
        p["pool_id"]: {
            "pool_id": p["pool_id"],
            "regiao_tic": p["regiao_tic"],
            "sexo": p["sexo"],
            "idade": p["idade"],
            "renda_sm": p["renda_sm"],
            "escolaridade_pool": p["escolaridade_pool"],
            "n": p["n"],
            "n_eff": p["n_eff"],
            "is_exact": True,
            "passa_gate": p["passa_gate"],
        }
        for p in pools
    }

    for cod_uf, uf in sorted(UF_SIGLA.items()):
        regiao = uf_regiao.get(cod_uf)
        if not regiao:
            continue
        for sexo in SEXOS:
            for idade in IDADES:
                for renda in RENDAS:
                    for esc in ESCOLARIDADES:
                        res = resolve_pool(tic, regiao, sexo, idade, renda, esc)
                        if res.pool_id not in catalog:
                            _, _, pool_idade, pool_renda, pool_esc = res.pool_id.split("|")
                            c = tic.agg(
                                regiao,
                                sexo,
                                (pool_idade,),
                                _renda_group(pool_renda),
                                _esc_group(pool_esc),
                            )
                            catalog[res.pool_id] = {
                                "pool_id": res.pool_id,
                                "regiao_tic": regiao,
                                "sexo": sexo,
                                "idade": pool_idade,
                                "renda_sm": pool_renda,
                                "escolaridade_pool": pool_esc,
                                "n": c.n,
                                "n_eff": c.n_eff,
                                "is_exact": False,
                                "passa_gate": c.n >= 10 and c.n_eff >= 5.0,
                            }
                        targets.append(
                            {
                                "target_cell_id": _target_id(uf, sexo, idade, renda, esc),
                                "uf_censo": uf,
                                "uf_codigo": cod_uf,
                                "regiao_tic": regiao,
                                "pool_id": res.pool_id,
                                "sexo": sexo,
                                "idade": idade,
                                "renda_sm": renda,
                                "escolaridade_solicitada": esc,
                                "escolaridade_pool": res.pool_esc,
                                "w_censo": censo.get((cod_uf, sexo, idade, renda, esc), 0.0),
                                "n": res.n,
                                "n_eff": res.n_eff,
                                "n_eff_raw": res.n_eff_raw,
                                "passa_gate": res.resolucao != "insuficiente" and res.n >= 10 and res.n_eff >= 5.0,
                                "proxy_escolaridade_usado": res.proxy_escolaridade,
                                "escolaridade_expandida": res.escolaridade_expandida,
                                "nivel_fallback_escolaridade": res.nivel_fallback_escolaridade,
                                "nivel_fallback_renda": res.nivel_fallback_renda,
                                "nivel_fallback_idade": res.nivel_fallback_idade,
                                "area_match": "not_applicable",
                                "resolucao": res.resolucao,
                                "censo_peso_fallback": None,
                            }
                        )
    return pools, list(catalog.values()), targets


def _build_pool_indicators(tic: TicCellSet, targets: list[dict]) -> list[dict]:
    pool_ids = sorted({t["pool_id"] for t in targets})
    rows: list[dict] = []
    for pool_id in pool_ids:
        regiao, sexo, idade, renda_label, esc_label = pool_id.split("|")
        local = tic.agg(regiao, sexo, (idade,), _renda_group(renda_label), _esc_group(esc_label))
        prior = tic.agg(regiao, sexo, (idade,), RENDAS, ESCOLARIDADES)
        row: dict = {
            "pool_id": pool_id,
            "n": local.n,
            "n_eff": local.n_eff,
            "media_habilidades": local.media_habilidades,
        }
        for indicator in INDICADORES_BINARIOS:
            p_local = min(max(local.p(indicator), EPS), 1.0 - EPS)
            p_prior = min(max(prior.p(indicator), EPS), 1.0 - EPS)
            alpha = K_SHRINKAGE * p_prior + local.n_eff * p_local
            beta = K_SHRINKAGE * (1.0 - p_prior) + local.n_eff * (1.0 - p_local)
            mean, var = beta_moments(alpha, beta)
            lo, hi = beta_interval(alpha, beta)
            row[f"p_{indicator}"] = p_local
            row[f"prior_{indicator}"] = p_prior
            row[f"post_{indicator}"] = mean
            row[f"ic_low_{indicator}"] = lo
            row[f"ic_high_{indicator}"] = hi
            row[f"var_post_{indicator}"] = var
        rows.append(row)
    return rows


@dataclass
class Model:
    pools: list[dict]
    catalog: list[dict]
    targets: list[dict]
    pool_indicators: list[dict]
    donors: list[dict]

    def __post_init__(self):
        self.pool_index = {r["pool_id"]: r for r in self.pool_indicators}
        self.exact_donors: dict[str, list[dict]] = defaultdict(list)
        for d in self.donors:
            self.exact_donors[d["pool_exato"]].append(d)
        self._donor_cache: dict[str, list[dict]] = {}
        active = {r["pool_id"] for r in self.targets}
        self.available_by_pool = {pool_id: len(self.donors_for_pool(pool_id)) for pool_id in active}
        self._tic_recorte_cache: dict[tuple[str, ...], tuple[int, float]] = {}

    def donors_for_pool(self, pool_id: str) -> list[dict]:
        if pool_id in self._donor_cache:
            return self._donor_cache[pool_id]
        regiao, sexo, idade, renda_label, esc_label = pool_id.split("|")
        out: list[dict] = []
        for renda in _renda_group(renda_label):
            for esc in _esc_group(esc_label):
                key = f"{regiao}|{sexo}|{idade}|{renda}|{esc}"
                out.extend(self.exact_donors.get(key, []))
        self._donor_cache[pool_id] = out
        return out

    def expand_personas(
        self,
        uf=None,
        idade=None,
        renda=None,
        escolaridade=None,
        sexo=None,
        n: int = EXPANSAO_N,
        seed: str | int = "replicare",
    ) -> dict:
        """Sample N descriptive personas from Censo cells x TIC donor vectors.

        This is a descriptive expansion: it does not call the LLM and does not
        alter the 12-persona reading batch.
        """
        rows = self.select_cells(uf, idade, renda, escolaridade, sexo)
        if not rows:
            raise ValueError("Nenhuma célula encontrada para a expansão.")
        cell_weights = [max(float(r["w_censo"]), 0.0) for r in rows]
        if sum(cell_weights) <= 0:
            cell_weights = [1.0] * len(rows)
        rng = random.Random(f"{seed}|expansao-v1")
        sampled_cells = rng.choices(rows, weights=cell_weights, k=n)

        pool_data: dict[str, tuple[list[dict], list[float]]] = {}
        for row in rows:
            pool_id = row["pool_id"]
            if pool_id in pool_data:
                continue
            donors = self.donors_for_pool(pool_id)
            weights = [max(float(d["peso_amostral"]), 0.0) for d in donors]
            if donors and sum(weights) <= 0:
                weights = [1.0] * len(donors)
            pool_data[pool_id] = (donors, weights)

        idade_counts: Counter[str] = Counter()
        renda_counts: Counter[str] = Counter()
        escolaridade_counts: Counter[str] = Counter()
        sexo_counts: Counter[str] = Counter()
        feature_sums: Counter[str] = Counter()
        features = ("f1", "f2", "f3", "f4", "f5", "f6")
        used = 0
        for cell in sampled_cells:
            donors, weights = pool_data.get(cell["pool_id"], ([], []))
            if not donors:
                continue
            donor = rng.choices(donors, weights=weights, k=1)[0]
            used += 1
            idade_counts[str(cell["idade"])] += 1
            renda_counts[str(cell["renda_sm"])] += 1
            escolaridade_counts[str(cell["escolaridade_solicitada"])] += 1
            sexo_counts[str(cell["sexo"])] += 1
            for feature in features:
                feature_sums[feature] += float(donor.get(feature, 0.0) or 0.0)

        digital = {
            "usa_internet": feature_sums["f1"] / used if used else 0.0,
            "comprou_online": feature_sums["f2"] / used if used else 0.0,
            "usou_pix": feature_sums["f3"] / used if used else 0.0,
            "domicilio_conectado": feature_sums["f4"] / used if used else 0.0,
            "exclusivo_celular": feature_sums["f5"] / used if used else 0.0,
            "habilidades_digitais": feature_sums["f6"] / used if used else 0.0,
        }
        digital_interval = {}
        for key, feature in (
            ("usa_internet", "f1"),
            ("comprou_online", "f2"),
            ("usou_pix", "f3"),
            ("domicilio_conectado", "f4"),
            ("exclusivo_celular", "f5"),
            ("habilidades_digitais", "f6"),
        ):
            low, high = _wilson_interval(feature_sums[feature], used)
            digital_interval[key] = {"low": low, "high": high}
        return {
            "n": used,
            "n_solicitado": n,
            "metodo": "amostragem ponderada Censo × TIC",
            "distribuicao": {
                "idade": dict(idade_counts),
                "renda_sm": dict(renda_counts),
                "escolaridade": dict(escolaridade_counts),
                "sexo": dict(sexo_counts),
            },
            "digital": digital,
            "digital_interval": digital_interval,
        }

    def tic_recorte_counts(self, rows: list[dict]) -> tuple[int, float]:
        """Unique TIC donor records and represented people for the selected pools."""
        pool_ids = tuple(sorted({r["pool_id"] for r in rows}))
        cached = self._tic_recorte_cache.get(pool_ids)
        if cached is not None:
            return cached
        unique: dict[int, dict] = {}
        for pool_id in pool_ids:
            for donor in self.donors_for_pool(pool_id):
                unique[int(donor["doador_id"])] = donor
        result = (
            len(unique),
            sum(float(donor["peso_amostral"]) for donor in unique.values()),
        )
        self._tic_recorte_cache[pool_ids] = result
        return result

    def select_donors(
        self,
        uf: str,
        idade: str | None = None,
        renda: str | None = None,
        escolaridade: str | None = None,
        sexo: str | None = None,
        seed: str | int = "replicare",
        total: int = 12,
    ) -> dict:
        rows = self.select_cells(uf, idade, renda, escolaridade, sexo)
        if not rows:
            raise ValueError("Nenhuma célula encontrada.")
        alloc = allocate_llm_seats(rows, total=total, available=self.available_by_pool)
        weights_by_pool: dict[str, float] = defaultdict(float)
        for r in rows:
            weights_by_pool[r["pool_id"]] += float(r["w_censo"])
        total_pool_weight = sum(weights_by_pool.values()) or 1.0
        selected: list[dict] = []
        for pool_id, seats in sorted(alloc["seats"].items()):
            pool_donors = self.donors_for_pool(pool_id)
            picked = _weighted_sample_without_replacement(pool_donors, seats, f"{seed}|{pool_id}|v1")
            total_weight = sum(float(d["peso_amostral"]) for d in pool_donors) or 1.0
            pool_weight = weights_by_pool[pool_id] / total_pool_weight
            for d in picked:
                selected.append(
                    {
                        **d,
                        "pool_id": pool_id,
                        "pool_weight": pool_weight,
                        "peso_original": float(d["peso_amostral"]),
                        "peso_mistura": pool_weight,
                        "peso_persona": pool_weight / max(len(picked), 1),
                        "peso_sorteio": float(d["peso_amostral"]) / total_weight,
                    }
                )
        selected.sort(key=lambda d: (d["pool_id"], int(d["doador_id"])))
        for i, d in enumerate(selected, start=1):
            d["persona_id"] = f"P{i:02d}"
        return {
            "uf": uf,
            "seed": str(seed),
            "seats": alloc["seats"],
            "coverage_mass": alloc["coverage_mass"],
            "m_eff": len(selected),
            "donors": selected,
        }

    def select_cells(self, uf=None, idade=None, renda=None, escolaridade=None, sexo=None):
        ufs = _normalize_ufs(uf)
        out = []
        for r in self.targets:
            if ufs and r["uf_censo"] not in ufs:
                continue
            if idade and r["idade"] != idade:
                continue
            if renda and r["renda_sm"] != renda:
                continue
            if escolaridade and r["escolaridade_solicitada"] != escolaridade:
                continue
            if sexo and r["sexo"] != sexo:
                continue
            out.append(r)
        return out

    def metadata(self, uf=None, idade=None, renda=None, escolaridade=None, sexo=None):
        rows = self.select_cells(uf, idade, renda, escolaridade, sexo)
        if not rows:
            raise ValueError("Nenhuma célula encontrada para o recorte.")
        total_w = sum(float(r["w_censo"]) for r in rows)
        if total_w <= 0:
            raise ValueError("Recorte sem peso de Censo.")
        tic_registros, tic_populacao = self.tic_recorte_counts(rows)
        norm = [(r, float(r["w_censo"]) / total_w) for r in rows]
        n_total = len(rows)
        n_ok = sum(1 for r in rows if r["resolucao"] == "ok")
        n_fallback = sum(1 for r in rows if r["resolucao"] == "fallback")
        n_insufficient = sum(1 for r in rows if r["resolucao"] == "insuficiente")
        n_eff_pond = sum(w * float(r["n_eff"]) for r, w in norm)
        n_eff_min = min(float(r["n_eff"]) for r, _ in norm)
        fallback_pop = sum(w for r, w in norm if r["resolucao"] != "ok")
        proxy_pop = sum(w for r, w in norm if r["proxy_escolaridade_usado"])
        school_pop = sum(w for r, w in norm if r["escolaridade_expandida"])
        alloc = allocate_llm_seats(rows, available=self.available_by_pool)
        confidence = confidence_level(
            n_insufficient,
            n_eff_min,
            n_eff_pond,
            fallback_pop,
        )
        ufs = _normalize_ufs(uf)
        if ufs is None:
            uf_label = "Brasil"
            region_label = "Todas"
        elif len(ufs) == 1:
            uf_label = next(iter(ufs))
            region_label = rows[0]["regiao_tic"]
        else:
            uf_label = ", ".join(sorted(ufs))
            regions = {r["regiao_tic"] for r in rows}
            region_label = "Múltiplas" if len(regions) > 1 else (next(iter(regions)) if regions else "Todas")
        return {
            "fonte_demografica": "Censo 2022",
            "uf_demografica": uf_label,
            "fonte_digital": "TIC 2025",
            "regiao_digital": region_label,
            "resolucao_geografica_digital": "regiao",
            "n_cells_total": n_total,
            "populacao_censo_18mais": total_w,
            "tic_registros_elegiveis": tic_registros,
            "tic_populacao_representada": tic_populacao,
            "n_cells_ok": n_ok,
            "n_cells_fallback": n_fallback,
            "n_cells_insufficient": n_insufficient,
            "n_eff_min": n_eff_min,
            "n_eff_pond": n_eff_pond,
            "fallback_pop_rate": fallback_pop,
            "fallback_cell_rate": (n_fallback + n_insufficient) / n_total,
            "proxy_escolaridade_rate": proxy_pop,
            "school_fallback_rate": school_pop,
            "llm_coverage_mass": alloc["coverage_mass"],
            "llm_coverage_status": "ok" if alloc["coverage_mass"] >= 0.80 else "baixa",
            "llm_m_eff": sum(alloc["seats"].values()),
            "llm_seats": alloc["seats"],
            "confianca_global": confidence,
            "ui_badges": [
                f"Demografia: Censo 2022 ({uf_label}) · Comportamento digital: TIC 2025 ({region_label})",
                f"{fallback_pop:.0%} da população simulada em fallback · proxy Alta {proxy_pop:.0%}",
                f"Cobertura do lote LLM: {alloc['coverage_mass']:.0%} da massa do recorte",
            ],
        }

    def estimate(self, uf, indicator, idade=None, renda=None, escolaridade=None, sexo=None):
        rows = self.select_cells(uf, idade, renda, escolaridade, sexo)
        if not rows:
            raise ValueError("Nenhuma célula encontrada.")
        total_w = sum(float(r["w_censo"]) for r in rows)
        p_hat = 0.0
        groups: dict[str, list[tuple[float, float]]] = defaultdict(list)
        for r in rows:
            pool = self.pool_index[r["pool_id"]]
            if indicator == INDICADOR_HABILIDADES:
                value = float(pool["media_habilidades"])
                var = 0.0
            else:
                value = float(pool[f"post_{indicator}"])
                var = float(pool[f"var_post_{indicator}"])
            weight = float(r["w_censo"]) / total_w
            p_hat += weight * value
            groups[r["pool_id"]].append((weight, var))
        variance = 0.0
        for parts in groups.values():
            w_pool = sum(w for w, _ in parts)
            var_pool = sum(w * v for w, v in parts) / w_pool if w_pool else 0.0
            variance += w_pool * w_pool * var_pool
        se = math.sqrt(max(variance, 0.0))
        return {
            "uf": uf,
            "indicador": indicator,
            "p_hat": p_hat,
            "ic_low": max(0.0, p_hat - 1.96 * se),
            "ic_high": min(1.0, p_hat + 1.96 * se),
            "n_cells": len(rows),
            "n_eff_pond": self.metadata(uf, idade, renda, escolaridade, sexo)["n_eff_pond"],
        }


def _weighted_sample_without_replacement(donors: list[dict], k: int, seed: str | int) -> list[dict]:
    if k <= 0 or not donors:
        return []
    if k >= len(donors):
        return list(donors)
    rng = random.Random(seed)
    total_weight = sum(max(float(d["peso_amostral"]), 0.0) for d in donors)
    if total_weight <= 0:
        return []
    heap: list[tuple[float, int, dict]] = []
    for d in donors:
        weight = float(d["peso_amostral"]) / total_weight
        if weight <= 0:
            continue
        u = rng.random()
        if u <= 0.0:
            u = 1e-12
        key = u ** (1.0 / weight)
        item = (key, int(d["doador_id"]), d)
        if len(heap) < k:
            heapq.heappush(heap, item)
        elif item > heap[0]:
            heapq.heapreplace(heap, item)
    chosen = [item[2] for item in sorted(heap, key=lambda x: (-x[0], x[1]))]
    return chosen


def _largest_remainder(weights: dict[str, float], total: int, initial: dict[str, int]) -> dict[str, int]:
    seats = dict(initial)
    remaining = total - sum(seats.values())
    pools = sorted(weights)
    while remaining > 0 and pools:

        def score(p: str):
            quota = max(0.0, total * weights[p] - seats.get(p, 0))
            return (quota - math.floor(quota), quota, weights[p], p)

        chosen = max(pools, key=score)
        seats[chosen] = seats.get(chosen, 0) + 1
        remaining -= 1
    return seats


def allocate_llm_seats(rows: list[dict], total: int = 12, available: dict[str, int] | None = None) -> dict:
    weights: dict[str, float] = defaultdict(float)
    for r in rows:
        weights[r["pool_id"]] += float(r["w_censo"])
    total_w = sum(weights.values())
    if total_w <= 0:
        return {"seats": {}, "coverage_mass": 0.0, "n_pools": 0}
    weights = {p: w / total_w for p, w in weights.items()}
    available = available or {p: total for p in weights}

    # Start from the 1-seat rule for pools >= 5%, capped by availability.
    seats: dict[str, int] = {}
    m = sum(1 for w in weights.values() if w >= 0.05)
    if m <= total:
        for p, w in weights.items():
            if w >= 0.05 and available.get(p, 0) > 0:
                seats[p] = 1
    remaining = total - sum(seats.values())
    while remaining > 0:
        candidates = [p for p in weights if seats.get(p, 0) < available.get(p, 0)]
        if not candidates:
            break

        def score(p: str):
            quota = max(0.0, total * weights[p] - seats.get(p, 0))
            return (quota - math.floor(quota), quota, weights[p], p)

        chosen = max(candidates, key=score)
        seats[chosen] = seats.get(chosen, 0) + 1
        remaining -= 1
    return {
        "seats": seats,
        "coverage_mass": sum(weights[p] for p in seats),
        "n_pools": len(weights),
    }


def load_model(output_dir: str | Path | None = None) -> Model:
    out = Path(output_dir) if output_dir else discover_model_dir()
    con = duckdb.connect()
    try:
        censo_rows = _rows(con, out / "censo_cells.parquet")
        tic_rows = _rows(con, out / "tic_cells.parquet")
        donor_rows = _rows(con, out / "tic_doadores_18m.parquet")
    finally:
        con.close()
    tic = TicCellSet(tic_rows)
    pools, catalog, targets = _build_data(censo_rows, tic)
    indicators = _build_pool_indicators(tic, targets)
    return Model(pools, catalog, targets, indicators, donor_rows)


# Compatibility aliases for the first API slice.
def metadata(model: Model, uf=None, **kwargs):
    return model.metadata(uf=uf, **kwargs)


def estimate(model: Model, uf="BR", indicator=None, indicador=None, **kwargs):
    indicator = indicator or indicador
    if indicator is None:
        raise ValueError("indicador é obrigatório")
    return model.estimate(uf=uf, indicator=indicator, **kwargs)
