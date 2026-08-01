"""Probe collector: send prompts to an LLM endpoint and collect single-token answers.

Supports any OpenAI-compatible API (base_url + api_key + model_name).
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
    raw_answer: str
    normalized_answer: Optional[str]
    timestamp: float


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
    max_concurrent: int = 5  # concurrent requests
    max_retries: int = 3     # retries on 429 / transient errors
    retry_base_delay: float = 1.0  # base delay in seconds for exponential backoff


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
    headers = {
        "Authorization": f"Bearer {config.api_key}",
        "Content-Type": "application/json",
    }

    last_error = None
    for attempt in range(config.max_retries + 1):
        try:
            resp = await client.post(url, json=payload, headers=headers, timeout=config.timeout)

            # Retry on 429 or 5xx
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
            return raw, normalized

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

    return "", None


async def collect_fingerprint(
    config: CollectionConfig,
    cells: Optional[list[ProbeCell]] = None,
    on_progress: Optional[callable] = None,
) -> dict[str, list[ProbeResult]]:
    """Collect a full fingerprint from an LLM endpoint.

    Returns dict of {cell_id: [ProbeResult, ...]}.
    """
    if cells is None:
        cells = get_all_cells()

    total = len(cells) * config.samples_per_cell
    progress = CollectionProgress(total=total)
    start_time = time.time()

    results: dict[str, list[ProbeResult]] = {c.cell_id: [] for c in cells}
    semaphore = asyncio.Semaphore(config.max_concurrent)

    async with httpx.AsyncClient() as client:
        async def run_sample(cell: ProbeCell, sample_idx: int):
            async with semaphore:
                progress.current_cell = cell.cell_id
                raw, normalized = await send_single_probe(client, config, cell)
                result = ProbeResult(
                    cell_id=cell.cell_id,
                    probe_type=cell.probe_type.value,
                    language=cell.language.value,
                    raw_answer=raw,
                    normalized_answer=normalized,
                    timestamp=time.time(),
                )
                results[cell.cell_id].append(result)
                if raw:
                    progress.completed += 1
                else:
                    progress.failed += 1
                progress.elapsed_seconds = time.time() - start_time
                if on_progress:
                    on_progress(progress)

        tasks = []
        for cell in cells:
            for i in range(config.samples_per_cell):
                tasks.append(run_sample(cell, i))

        await asyncio.gather(*tasks)

    return results


def collect_fingerprint_sync(
    config: CollectionConfig,
    cells: Optional[list[ProbeCell]] = None,
    on_progress: Optional[callable] = None,
) -> dict[str, list[ProbeResult]]:
    """Synchronous wrapper for collect_fingerprint."""
    return asyncio.run(collect_fingerprint(config, cells, on_progress))
