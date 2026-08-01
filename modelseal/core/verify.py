"""Verification protocol: decide if an endpoint matches its claimed model.

Based on the biometric-style verification from Bruckner (2026).
Uses JSD threshold: if JSD between endpoint fingerprint and reference
is below threshold, the endpoint is verified as genuine.
"""

from dataclasses import dataclass
from enum import Enum
from typing import Optional

from .fingerprint import Fingerprint, compare_fingerprints


class Verdict(str, Enum):
    MATCH = "match"          # Endpoint matches claimed model
    MISMATCH = "mismatch"    # Endpoint does NOT match claimed model
    INCONCLUSIVE = "inconclusive"  # Not enough data to decide


@dataclass
class VerificationResult:
    """Result of a verification check."""
    verdict: Verdict
    claimed_model: str
    matched_model: Optional[str]
    jsd: float
    jsd_per_cell: dict[str, float]
    threshold: float
    confidence: float  # 0.0 to 1.0
    samples_collected: int
    details: dict = None

    def to_dict(self) -> dict:
        return {
            "verdict": self.verdict.value,
            "claimed_model": self.claimed_model,
            "matched_model": self.matched_model,
            "jsd": self.jsd,
            "jsd_per_cell": self.jsd_per_cell,
            "threshold": self.threshold,
            "confidence": self.confidence,
            "samples_collected": self.samples_collected,
            "details": self.details or {},
        }


# Default thresholds from the paper:
# - Same-model split-half JSD median: 0.075
# - Different-model JSD median: 0.489
# - Full 40-cell EER = 7.3% at threshold ~0.15
# - 8-cell EER = 10.6% at threshold ~0.18
DEFAULT_THRESHOLD_40CELL = 0.15
DEFAULT_THRESHOLD_8CELL = 0.18
DEFAULT_MIN_SAMPLES = 20  # Minimum samples per cell for reliable verification


def verify_endpoint(
    endpoint_fingerprint: Fingerprint,
    reference_fingerprints: list[Fingerprint],
    claimed_model: str,
    threshold: float = DEFAULT_THRESHOLD_40CELL,
    min_samples: int = DEFAULT_MIN_SAMPLES,
) -> VerificationResult:
    """Verify if an endpoint is running its claimed model.

    Args:
        endpoint_fingerprint: Fingerprint collected from the endpoint
        reference_fingerprints: List of known reference fingerprints
        claimed_model: The model name the endpoint claims to be
        threshold: JSD threshold below which = match
        min_samples: Minimum samples per cell for conclusive verdict

    Returns:
        VerificationResult with verdict and details
    """
    # Find the reference fingerprint for the claimed model
    claimed_ref = None
    best_match = None
    best_jsd = float("inf")
    all_results = []

    for ref in reference_fingerprints:
        comparison = compare_fingerprints(endpoint_fingerprint, ref)
        jsd = comparison["median_jsd"]
        all_results.append({
            "model": ref.model_name,
            "jsd": jsd,
            "comparison": comparison,
        })

        if ref.model_name == claimed_model:
            claimed_ref = ref

        if jsd < best_jsd:
            best_jsd = jsd
            best_match = ref

    # Check sample count
    total_samples = sum(endpoint_fingerprint.sample_counts.values())
    avg_samples = total_samples / max(len(endpoint_fingerprint.sample_counts), 1)

    # Get JSD to claimed model
    if claimed_ref:
        claimed_comparison = compare_fingerprints(endpoint_fingerprint, claimed_ref)
        claimed_jsd = claimed_comparison["median_jsd"]
        claimed_per_cell = claimed_comparison["per_cell_jsd"]
    else:
        claimed_jsd = best_jsd
        claimed_per_cell = all_results[0]["comparison"]["per_cell_jsd"] if all_results else {}

    # Determine verdict
    if avg_samples < min_samples:
        verdict = Verdict.INCONCLUSIVE
    elif claimed_jsd <= threshold:
        verdict = Verdict.MATCH
    else:
        verdict = Verdict.MISMATCH

    # Compute confidence (inverse of how close JSD is to threshold)
    if verdict == Verdict.INCONCLUSIVE:
        confidence = 0.0
    else:
        # Confidence = how far from threshold, scaled
        distance = abs(claimed_jsd - threshold)
        confidence = min(1.0, distance / threshold)

    return VerificationResult(
        verdict=verdict,
        claimed_model=claimed_model,
        matched_model=best_match.model_name if best_match else None,
        jsd=claimed_jsd,
        jsd_per_cell=claimed_per_cell,
        threshold=threshold,
        confidence=confidence,
        samples_collected=total_samples,
        details={
            "avg_samples_per_cell": avg_samples,
            "all_comparisons": [
                {"model": r["model"], "jsd": r["jsd"]}
                for r in sorted(all_results, key=lambda x: x["jsd"])
            ],
        },
    )
