"""Exact weighted PAM over the finite f1..f6 profile space."""

from __future__ import annotations

from collections import defaultdict
from typing import Any

from .model import Model


def profile_key(donor: dict) -> tuple[int, int, int, int, int, int]:
    """f1..f5 binary plus f6 quantized to 0..12."""
    return (
        int(donor["f1"]),
        int(donor["f2"]),
        int(donor["f3"]),
        int(donor["f4"]),
        int(donor["f5"]),
        round(float(donor["f6"]) * 12),
    )


def profile_dict(key: tuple[int, int, int, int, int, int]) -> dict[str, float | int]:
    return {
        "f1": key[0],
        "f2": key[1],
        "f3": key[2],
        "f4": key[3],
        "f5": key[4],
        "f6": key[5] / 12.0,
    }


def manhattan(a: tuple[int, ...], b: tuple[int, ...]) -> float:
    # f1..f5 are 0/1 and f6 is already 0..1 in steps of 1/12.
    return sum(abs(x - y) for x, y in zip(a[:5], b[:5], strict=False)) + abs(a[5] - b[5]) / 12.0


def _distance_matrix(profiles: list[dict]) -> list[list[float]]:
    keys = [p["key"] for p in profiles]
    return [[manhattan(a, b) for b in keys] for a in keys]


def _cost(medoid_indices: list[int], profiles: list[dict], distances: list[list[float]]) -> float:
    total = 0.0
    for i, profile in enumerate(profiles):
        total += profile["weight"] * min(distances[i][j] for j in medoid_indices)
    return total


def pam(profiles: list[dict], k: int = 4) -> list[int]:
    """Exact weighted PAM; returns indices of medoid profiles."""
    if not profiles:
        return []
    if k >= len(profiles):
        return list(range(len(profiles)))
    distances = _distance_matrix(profiles)
    n = len(profiles)

    # BUILD: first medoid minimizes weighted total distance; add greedily.
    first = min(
        range(n),
        key=lambda j: (
            sum(p["weight"] * distances[i][j] for i, p in enumerate(profiles)),
            profiles[j]["key"],
        ),
    )
    medoids = [first]
    while len(medoids) < k:
        candidates = [j for j in range(n) if j not in medoids]
        chosen = min(
            candidates,
            key=lambda j: (_cost([*medoids, j], profiles, distances), profiles[j]["key"]),
        )
        medoids.append(chosen)

    # SWAP until no improvement.
    current = _cost(medoids, profiles, distances)
    for _ in range(30):
        best_cost = current
        best_medoids = medoids
        for pos in range(k):
            for candidate in range(n):
                if candidate in medoids:
                    continue
                trial = list(medoids)
                trial[pos] = candidate
                value = _cost(trial, profiles, distances)
                if value < best_cost - 1e-12:
                    best_cost = value
                    best_medoids = trial
        if best_cost >= current - 1e-12:
            break
        medoids = best_medoids
        current = best_cost
    return sorted(medoids, key=lambda i: profiles[i]["key"])


def select_medoids(
    model: Model,
    uf: str,
    idade: str | None = None,
    renda: str | None = None,
    escolaridade: str | None = None,
    sexo: str | None = None,
    k: int = 4,
) -> dict[str, Any]:
    """Select K medoids from all eligible donors in the active recorte.

    Donor weight is W_pool × peso_sorteio. Donors appearing in more than one
    pool are deduplicated by doador_id and their weights are summed.
    """
    rows = model.select_cells(uf, idade, renda, escolaridade, sexo)
    if not rows:
        raise ValueError("Nenhuma célula encontrada.")
    pool_weights: dict[str, float] = defaultdict(float)
    for row in rows:
        pool_weights[row["pool_id"]] += float(row["w_censo"])
    total_pool_weight = sum(pool_weights.values()) or 1.0

    donors: dict[int, dict] = {}
    for pool_id, raw_weight in pool_weights.items():
        pool_donors = model.donors_for_pool(pool_id)
        total = sum(float(d["peso_amostral"]) for d in pool_donors) or 1.0
        w_pool = raw_weight / total_pool_weight
        for donor in pool_donors:
            weight = w_pool * float(donor["peso_amostral"]) / total
            did = int(donor["doador_id"])
            if did not in donors:
                donors[did] = {**donor, "medoid_weight": weight, "pool_id": pool_id}
            else:
                donors[did]["medoid_weight"] += weight

    by_profile: dict[tuple[int, int, int, int, int, int], dict] = {}
    for donor in donors.values():
        key = profile_key(donor)
        if key not in by_profile:
            by_profile[key] = {
                "key": key,
                "weight": 0.0,
                "donors": [],
            }
        item = by_profile[key]
        item["weight"] += donor["medoid_weight"]
        item["donors"].append(donor)

    profiles = sorted(by_profile.values(), key=lambda p: p["key"])
    medoid_indices = pam(profiles, k=k)
    medoids = []
    for i, index in enumerate(medoid_indices, start=1):
        profile = profiles[index]
        representative = max(
            profile["donors"],
            key=lambda d: (float(d["peso_amostral"]), -int(d["doador_id"])),
        )
        medoids.append(
            {
                "medoid_id": f"M{i:02d}",
                "profile": profile_dict(profile["key"]),
                "weight": profile["weight"],
                "doador": representative,
            }
        )
    return {
        "medoids": medoids,
        "n_profiles": len(profiles),
        "n_donors": len(donors),
    }
