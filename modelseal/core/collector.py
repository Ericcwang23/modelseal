"""Probe collector: send prompts to an LLM endpoint and collect single-token answers.

Supports any OpenAI-compatible API (base_url + api_key + model_name).
Supports resume: continue a partially-completed collection from existing results.
"""

import asyncio
import logging
import random
import time
from dataclasses import dataclass, field
from typing import Optional

import httpx

from .probes import (
    ProbeCell, ProbeType, Language,
    get_all_cells, get_cell,
    DEFAULT_SAMPLES_PER_CELL, DEFAULT_TEMPERATURE, DEFAULT_MAX_TOKENS,
)
from .normalize import normalize_answer

logger = logging.getLogger("modelseal.collector")


@dataclass
class ProbeResult:
    """Result of a single probe sample."""
    cell_id: str
    probe_type: str
    language: str
    sample_idx: int
    raw_answer: str
    normalized_answer: Optional[str]
    timestamp: float
    tokens: int = 0


@dataclass
class CollectionConfig:
    """Configuration for a probe collection run."""
    base_url: str
    api_key: str
    model_name: str
    samples_per_cell: int = DEFAULT_SAMPLES_PER_CELL
    temperature: float = DEFAULT_TEMPERATURE
    max_tokens: int = DEFAULT_MAX_TOKENS
    timeout: float = 30.0
    max_concurrent: int = 3
    max_retries: int = 3
    retry_base_delay: float = 1.0
    reasoning_effort: Optional[str] = None  # "none" disables reasoning


@dataclass
class CollectionProgress:
    """Progress tracking for UI updates."""
    total: int = 0
    completed: int = 0
    failed: int = 0
    current_cell: str = ""
    elapsed_seconds: float = 0.0


async def send_single_probe(
    client: httpx.AsyncClient,
    config: CollectionConfig,
    cell: ProbeCell,
) -> tuple[str, str]:
    """Send a single probe request, return (raw_answer, normalized_answer).

    Returns ("", None) on failure after retries exhausted.
    Retries on 429 and transient network errors with exponential backoff.
    """
    url = f"{config.base_url.rstrip('/')}/chat/completions"
    payload = {
        "model": config.model_name,
        "messages": [
            {"role": "system", "content": cell.system_prompt},
            {"role": "user", "content": cell.prompt},
        ],
        "temperature": config.temperature,
        "max_tokens": config.max_tokens,
    }
    if config.reasoning_effort:
        payload["reasoning_effort"] = config.reasoning_effort
    headers = {
        "Authorization": f"Bearer {config.api_key}",
        "Content-Type": "application/json",
    }

    last_error = None
    for attempt in range(config.max_retries + 1):
        try:
            resp = await client.post(url, json=payload, headers=headers, timeout=config.timeout)

            if resp.status_code == 429 or resp.status_code >= 500:
                retry_after = resp.headers.get("retry-after")
                if retry_after:
                    try:
                        delay = float(retry_after)
                    except ValueError:
                        delay = config.retry_base_delay * (2 ** attempt)
                else:
                    delay = config.retry_base_delay * (2 ** attempt) + random.uniform(0, 0.5)
                logger.info(
                    "Cell %s got %d, retry %d/%d after %.1fs",
                    cell.cell_id, resp.status_code, attempt + 1, config.max_retries, delay,
                )
                await asyncio.sleep(delay)
                continue

            resp.raise_for_status()
            data = resp.json()
            raw = data["choices"][0]["message"]["content"].strip()
            normalized = normalize_answer(raw, cell.probe_type.value, cell.language.value)
            usage = data.get("usage", {})
            tokens = usage.get("total_tokens", 0)
            return raw, normalized, tokens

        except (httpx.RequestError, httpx.HTTPStatusError) as e:
            last_error = e
            if attempt < config.max_retries:
                delay = config.retry_base_delay * (2 ** attempt) + random.uniform(0, 0.5)
                logger.info(
                    "Cell %s error: %s, retry %d/%d after %.1fs",
                    cell.cell_id, e, attempt + 1, config.max_retries, delay,
                )
                await asyncio.sleep(delay)
            else:
                logger.warning("Probe failed for cell=%s after %d retries: %s", cell.cell_id, config.max_retries, e)

    return "", None, 0


def _build_existing_index(
    existing: dict[str, list[ProbeResult]],
) -> dict[str, set[int]]:
    """Build a set of already-collected sample indices per cell."""
    idx: dict[str, set[int]] = {}
    for cell_id, results in existing.items():
        idx[cell_id] = {r.sample_idx for r in results}
    return idx


async def collect_fingerprint(
    config: CollectionConfig,
    cells: Optional[list[ProbeCell]] = None,
    on_progress: Optional[callable] = None,
    on_sample: Optional[callable] = None,
    existing_results: Optional[dict[str, list[ProbeResult]]] = None,
) -> dict[str, list[ProbeResult]]:
    """Collect a full fingerprint from an LLM endpoint.

    Params:
        existing_results: prior partial results (list of ProbeResult per cell_id).
            If provided, skip already-collected (cell_id, sample_idx) pairs and
            only collect the remaining samples. The returned dict includes both
            prior and new results.
        on_sample: callback(sample_idx, ProbeResult) invoked after each completed
            probe (new or existing). Use for incremental persistence.

    Returns dict of {cell_id: [ProbeResult, ...]}.
    """
    if cells is None:
        cells = get_all_cells()

    # Initialize results with existing data
    results: dict[str, list[ProbeResult]] = {c.cell_id: [] for c in cells}
    if existing_results:
        for cell_id, prior in existing_results.items():
            if cell_id in results:
                results[cell_id] = list(prior)

    existing_idx = _build_existing_index(results)

    # Count remaining work
    remaining = 0
    for cell in cells:
        done = len(existing_idx.get(cell.cell_id, set()))
        remaining += max(0, config.samples_per_cell - done)

    total = remaining + sum(len(v) for v in results.values())
    progress = CollectionProgress(total=total)
    progress.completed = sum(1 for v in results.values() for r in v if r.raw_answer)
    progress.failed = sum(1 for v in results.values() for r in v if not r.raw_answer)
    start_time = time.time()

    logger.info(
        "Collection: %d existing samples, %d remaining to collect",
        sum(len(v) for v in results.values()),
        remaining,
    )

    if remaining == 0:
        logger.info("Collection already complete, nothing to do.")
        return results

    semaphore = asyncio.Semaphore(config.max_concurrent)

    async with httpx.AsyncClient() as client:
        async def run_sample(cell: ProbeCell, sample_idx: int):
            # Skip if already collected
            if sample_idx in existing_idx.get(cell.cell_id, set()):
                return

            async with semaphore:
                progress.current_cell = cell.cell_id
                try:
                    raw, normalized, tokens = await send_single_probe(client, config, cell)
                except Exception as e:
                    # Probe failed after all retries — record as empty result
                    raw = ""
                    normalized = None
                    tokens = 0
                    progress.failed += 1
                    progress.elapsed_seconds = time.time() - start_time
                    if on_progress:
                        on_progress(progress)
                    if on_sample:
                        # Send a failed-sample event so frontend knows
                        result = ProbeResult(
                            cell_id=cell.cell_id,
                            probe_type=cell.probe_type.value,
                            language=cell.language.value,
                            sample_idx=sample_idx,
                            raw_answer="",
                            normalized_answer=None,
                            timestamp=time.time(),
                        )
                        on_sample(sample_idx, result)
                    return

                result = ProbeResult(
                    cell_id=cell.cell_id,
                    probe_type=cell.probe_type.value,
                    language=cell.language.value,
                    sample_idx=sample_idx,
                    raw_answer=raw,
                    normalized_answer=normalized,
                    timestamp=time.time(),
                    tokens=tokens,
                )
                results[cell.cell_id].append(result)
                if raw:
                    progress.completed += 1
                else:
                    progress.failed += 1
                progress.elapsed_seconds = time.time() - start_time
                if on_progress:
                    on_progress(progress)
                if on_sample:
                    on_sample(sample_idx, result)

        tasks = []
        for cell in cells:
            for i in range(config.samples_per_cell):
                tasks.append(run_sample(cell, i))

        await asyncio.gather(*tasks, return_exceptions=True)

    return results


def collect_fingerprint_sync(
    config: CollectionConfig,
    cells: Optional[list[ProbeCell]] = None,
    on_progress: Optional[callable] = None,
    existing_results: Optional[dict[str, list[ProbeResult]]] = None,
) -> dict[str, list[ProbeResult]]:
    """Synchronous wrapper for collect_fingerprint."""
    return asyncio.run(collect_fingerprint(config, cells, on_progress, existing_results=existing_results))
