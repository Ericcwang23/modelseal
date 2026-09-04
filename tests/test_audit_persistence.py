"""Regression tests for audit persistence during streamed collection."""
import asyncio
import json
from pathlib import Path

import pytest

from modelseal.api import server


@pytest.fixture
def isolated_data_dir(tmp_path, monkeypatch):
    """Keep audit/session files out of the user's real APPDATA directory."""
    monkeypatch.setattr(server, "get_config_dir", lambda: tmp_path / "ModelSeal")
    return tmp_path / "ModelSeal"


@pytest.mark.asyncio
async def test_stream_persists_audit_before_collection_finishes(isolated_data_dir, monkeypatch):
    """An interrupted stream must leave an audit visible in history."""
    async def fake_collect(config, on_sample=None, existing_results=None):
        # The audit must already be durable while collection is running,
        # before the simulated upstream failure occurs.
        sid = server.session_id(request.base_url, request.model_name, request.samples_per_cell)
        audit_path = isolated_data_dir / "audits" / f"{sid}.json"
        assert audit_path.exists()
        collecting_audit = json.loads(audit_path.read_text(encoding="utf-8"))
        assert collecting_audit["status"] == "collecting"
        assert collecting_audit["collected_samples"] == 0

        from modelseal.api.server import ProbeResult

        result = ProbeResult(
            cell_id="random_number_100_en",
            probe_type="random_number_100",
            language="en",
            sample_idx=0,
            raw_answer="42",
            normalized_answer="42",
            timestamp=1.0,
        )
        on_sample(0, result)
        raise RuntimeError("simulated upstream failure")

    monkeypatch.setattr(server, "collect_fingerprint", fake_collect)

    request = server.CollectRequest(
        base_url="https://example.test/v1",
        api_key="test-key",
        model_name="test-model",
        samples_per_cell=1,
        max_concurrent=1,
    )

    response = await server.collect_stream(request)
    events = []
    async for chunk in response.body_iterator:
        text = chunk.decode() if isinstance(chunk, bytes) else chunk
        for line in text.splitlines():
            if line.startswith("data: "):
                events.append(json.loads(line[6:]))

    assert events[-1]["type"] == "error"
    sid = server.session_id(request.base_url, request.model_name, request.samples_per_cell)
    audit_path = isolated_data_dir / "audits" / f"{sid}.json"
    assert audit_path.exists(), "audit must be durable before stream completion"
    audit = json.loads(audit_path.read_text(encoding="utf-8"))
    assert audit["audit_id"] == sid
    assert audit["status"] == "partial"
    assert audit["collected_samples"] == 1
    assert audit["total_expected"] == 40


@pytest.mark.asyncio
async def test_stream_updates_audit_to_completed(isolated_data_dir, monkeypatch):
    """A normally finished stream must upgrade its early audit to completed."""
    async def fake_collect(config, on_sample=None, existing_results=None):
        return {c.cell_id: [] for c in server.get_all_cells()}

    monkeypatch.setattr(server, "collect_fingerprint", fake_collect)
    monkeypatch.setattr(server, "_load_reference_fingerprints", lambda: [])

    request = server.CollectRequest(
        base_url="https://example.test/v1",
        api_key="test-key",
        model_name="test-model",
        samples_per_cell=1,
        max_concurrent=1,
    )

    response = await server.collect_stream(request)
    events = []
    async for chunk in response.body_iterator:
        text = chunk.decode() if isinstance(chunk, bytes) else chunk
        for line in text.splitlines():
            if line.startswith("data: "):
                events.append(json.loads(line[6:]))

    assert events[-1]["type"] == "done"
    sid = server.session_id(request.base_url, request.model_name, request.samples_per_cell)
    audit = json.loads((isolated_data_dir / "audits" / f"{sid}.json").read_text(encoding="utf-8"))
    assert audit["status"] == "completed"
    assert audit["collected_samples"] == 0
    assert audit["total_expected"] == 40
