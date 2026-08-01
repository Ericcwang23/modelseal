"""Fingerprint computation: turn collected probe results into a comparable fingerprint.

A fingerprint is a dict of {cell_id: {answer: probability}}.
Jensen-Shannon divergence is used to compare two fingerprints.
"""

import math
from collections import Counter
from dataclasses import dataclass, field
from typing import Optional

from .collector import ProbeResult


@dataclass
class Fingerprint:
    """A model fingerprint: probability distributions per probe cell."""
    model_name: str
    cells: dict[str, dict[str, float]]  # {cell_id: {answer: probability}}
    sample_counts: dict[str, int] = field(default_factory=dict)  # {cell_id: count}
    metadata: dict = field(default_factory=dict)

    def get_cell_distribution(self, cell_id: str) -> dict[str, float]:
        return self.cells.get(cell_id, {})

    def to_dict(self) -> dict:
        return {
            "model_name": self.model_name,
            "cells": self.cells,
            "sample_counts": self.sample_counts,
            "metadata": self.metadata,
        }

    @classmethod
    def from_dict(cls, d: dict) -> "Fingerprint":
        return cls(
            model_name=d["model_name"],
            cells=d["cells"],
            sample_counts=d.get("sample_counts", {}),
            metadata=d.get("metadata", {}),
        )


def build_fingerprint(
    model_name: str,
    results: dict[str, list[ProbeResult]],
    metadata: Optional[dict] = None,
) -> Fingerprint:
    """Build a fingerprint from collected probe results.

    For each cell, compute the probability distribution of normalized answers.
    """
    cells = {}
    sample_counts = {}

    for cell_id, cell_results in results.items():
        # Filter out None normalized answers
        answers = [r.normalized_answer for r in cell_results if r.normalized_answer is not None]
        sample_counts[cell_id] = len(answers)

        if not answers:
            cells[cell_id] = {}
            continue

        counter = Counter(answers)
        total = len(answers)
        cells[cell_id] = {ans: count / total for ans, count in counter.items()}

    return Fingerprint(
        model_name=model_name,
        cells=cells,
        sample_counts=sample_counts,
        metadata=metadata or {},
    )


def _js_divergence(p: dict[str, float], q: dict[str, float]) -> float:
    """Compute Jensen-Shannon divergence between two distributions.

    JSD(P||Q) = 0.5 * KL(P||M) + 0.5 * KL(Q||M)
    where M = 0.5*(P+Q)

    Returns value in [0, 1] (using natural log, divided by ln(2) for base-2).
    """
    # Get union of keys
    keys = set(p.keys()) | set(q.keys())

    if not keys:
        return 0.0

    # Build aligned vectors with 0 for missing keys
    p_vec = [p.get(k, 0.0) for k in keys]
    q_vec = [q.get(k, 0.0) for k in keys]

    # M = 0.5 * (P + Q)
    m_vec = [0.5 * (p + q) for p, q in zip(p_vec, q_vec)]

    def kl_divergence(p_vals, m_vals):
        """KL(P||M) with natural log."""
        total = 0.0
        for pi, mi in zip(p_vals, m_vals):
            if pi > 0 and mi > 0:
                total += pi * math.log(pi / mi)
        return total

    jsd = 0.5 * kl_divergence(p_vec, m_vec) + 0.5 * kl_divergence(q_vec, m_vec)

    # Normalize to [0, 1] by dividing by ln(2) (max JSD in natural log)
    return min(jsd / math.log(2), 1.0)


def compare_fingerprints(fp1: Fingerprint, fp2: Fingerprint) -> dict:
    """Compare two fingerprints cell by cell.

    Returns:
        {
            "per_cell_jsd": {cell_id: jsd_value},
            "mean_jsd": float,
            "median_jsd": float,
            "max_jsd": float,
            "min_jsd": float,
        }
    """
    per_cell = {}
    all_cell_ids = set(fp1.cells.keys()) | set(fp2.cells.keys())

    for cell_id in all_cell_ids:
        dist1 = fp1.get_cell_distribution(cell_id)
        dist2 = fp2.get_cell_distribution(cell_id)
        per_cell[cell_id] = _js_divergence(dist1, dist2)

    values = list(per_cell.values())
    if not values:
        return {"per_cell_jsd": {}, "mean_jsd": 0.0, "median_jsd": 0.0, "max_jsd": 0.0, "min_jsd": 0.0}

    sorted_vals = sorted(values)
    n = len(sorted_vals)
    median = sorted_vals[n // 2] if n % 2 == 1 else (sorted_vals[n // 2 - 1] + sorted_vals[n // 2]) / 2

    return {
        "per_cell_jsd": per_cell,
        "mean_jsd": sum(values) / len(values),
        "median_jsd": median,
        "max_jsd": max(values),
        "min_jsd": min(values),
    }
