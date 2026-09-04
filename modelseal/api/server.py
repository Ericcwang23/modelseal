"""FastAPI sidecar server for ModelSeal.

Runs on localhost, called by the Tauri frontend.
Handles: theme delivery, fingerprint collection, verification, reference library management.
"""

import asyncio
import json
import os
import time
import logging
from pathlib import Path

# Defensive: strip proxy env vars at import time so httpx/urllib never try
# to route through a WSL-side proxy that isn't reachable from the Windows
# process (mihomo runs on the host, port 7890 is not bridged into WSL).
for _k in ("HTTP_PROXY","HTTPS_PROXY","ALL_PROXY","http_proxy","https_proxy","all_proxy","REQUESTS_CA_BUNDLE","SSL_CERT_FILE"):
    os.environ.pop(_k, None)
os.environ["NO_PROXY"] = "*"
os.environ["no_proxy"] = "*"
from typing import Optional

from fastapi import FastAPI, HTTPException
from fastapi.responses import StreamingResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from ..core.probes import get_all_cells, ProbeType, Language
from ..core.collector import CollectionConfig, collect_fingerprint
from ..core.fingerprint import Fingerprint, build_fingerprint, compare_fingerprints
from ..core.verify import verify_endpoint, VerificationResult, Verdict
from .config import load_config, save_config, get_config_dir, get_user_fingerprints_dir, get_data_directory

# ─── Session management ─────────────────────────────────────────────
import hashlib
from ..core.collector import ProbeResult

def get_sessions_dir() -> Path:
    """Get the directory for collection sessions."""
    d = get_config_dir() / "sessions"
    d.mkdir(parents=True, exist_ok=True)
    return d

def session_id(base_url: str, model_name: str, samples_per_cell: int = 0) -> str:
    """Generate a stable session ID from endpoint + model only.
    
    samples_per_cell is ignored — same endpoint+model always maps to the
    same session, so you can collect 10 samples then bump to 30 and the
    existing 10 samples are reused (only samples 10-29 are collected).
    """
    raw = f"{base_url}|{model_name}"
    return hashlib.sha256(raw.encode()).hexdigest()[:16]

def session_path(sid: str) -> Path:
    return get_sessions_dir() / f"{sid}.jsonl"

def session_meta_path(sid: str) -> Path:
    return get_sessions_dir() / f"{sid}.meta.json"

def save_session_meta(sid: str, meta: dict):
    """Save session metadata (config, timestamps)."""
    path = session_meta_path(sid)
    path.write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")

def load_session_meta(sid: str) -> dict | None:
    """Load session metadata."""
    path = session_meta_path(sid)
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return None

def append_session_result(sid: str, result: ProbeResult):
    """Append a single ProbeResult to the session JSONL file."""
    path = session_path(sid)
    line = json.dumps({
        "cell_id": result.cell_id,
        "probe_type": result.probe_type,
        "language": result.language,
        "sample_idx": result.sample_idx,
        "raw_answer": result.raw_answer,
        "normalized_answer": result.normalized_answer,
        "timestamp": result.timestamp,
    }, ensure_ascii=False)
    with open(path, "a", encoding="utf-8") as f:
        f.write(line + "\n")

def load_session_results(sid: str) -> dict[str, list[ProbeResult]]:
    """Load all existing results from a session JSONL file."""
    path = session_path(sid)
    if not path.exists():
        return {}
    results: dict[str, list[ProbeResult]] = {}
    for line in path.read_text(encoding="utf-8").strip().split("\n"):
        if not line:
            continue
        d = json.loads(line)
        r = ProbeResult(
            cell_id=d["cell_id"],
            probe_type=d["probe_type"],
            language=d["language"],
            sample_idx=d["sample_idx"],
            raw_answer=d["raw_answer"],
            normalized_answer=d.get("normalized_answer"),
            timestamp=d.get("timestamp", 0),
        )
        results.setdefault(d["cell_id"], []).append(r)
    return results

def delete_session(sid: str):
    """Delete a session's JSONL and meta files."""
    for path in [session_path(sid), session_meta_path(sid)]:
        if path.exists():
            path.unlink()


# ─── Audit management ────────────────────────────────────────────────

def get_audits_dir() -> Path:
    """Directory for completed/partial audit records."""
    d = get_config_dir() / "audits"
    d.mkdir(parents=True, exist_ok=True)
    return d

def audit_path(aid: str) -> Path:
    return get_audits_dir() / f"{aid}.json"

def save_audit(aid: str, audit: dict):
    """Save or update an audit record."""
    audit["updated_at"] = time.time()
    path = audit_path(aid)
    path.write_text(json.dumps(audit, indent=2, ensure_ascii=False), encoding="utf-8")


def _build_audit(
    sid: str,
    req: "CollectRequest",
    status: str,
    collected: int,
    expected: int,
    started_at: float,
    *,
    fingerprint: dict | None = None,
    verification: dict | None = None,
    error: str | None = None,
) -> dict:
    """Build an audit dict for collect_stream / collect.

    Centralised so the same record shape is used when the audit is first
    written (status="collecting"), persisted on error (status="partial"),
    and finalised on success (status="completed").
    """
    audit = {
        "audit_id": sid,
        "model_name": req.model_name,
        "base_url": req.base_url,
        "status": status,
        "samples_per_cell": req.samples_per_cell,
        "collected_samples": collected,
        "total_expected": expected,
        "progress": round(collected / expected * 100, 1) if expected else 0,
        "created_at": started_at,
    }
    if fingerprint is not None:
        audit["fingerprint"] = fingerprint
    if verification is not None:
        audit["verification"] = verification
    if error is not None:
        audit["error"] = error
    return audit


def write_audit(aid: str, audit: dict) -> None:
    """Public alias for save_audit used by collect_stream/collect."""
    save_audit(aid, audit)

def load_audit(aid: str) -> dict | None:
    """Load a single audit record."""
    path = audit_path(aid)
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return None

def delete_audit(aid: str):
    """Delete an audit and its associated session files."""
    path = audit_path(aid)
    if path.exists():
        path.unlink()
    # Also clean up any session files
    delete_session(aid)

def list_audits() -> list[dict]:
    """List all audit records (summary only)."""
    audits = []
    for p in sorted(get_audits_dir().glob("*.json"), key=lambda x: x.stat().st_mtime, reverse=True):
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
            audits.append({
                "audit_id": data["audit_id"],
                "model_name": data.get("model_name", ""),
                "base_url": data.get("base_url", ""),
                "status": data.get("status", "completed"),
                "samples_per_cell": data.get("samples_per_cell", 0),
                "collected_samples": data.get("collected_samples", 0),
                "total_expected": data.get("total_expected", 0),
                "progress": data.get("progress", 0),
                "verdict": data.get("verification", {}).get("verdict", "") if data.get("verification") else "",
                "jsd": data.get("verification", {}).get("jsd", 0) if data.get("verification") else 0,
                "matched_model": data.get("verification", {}).get("matched_model", "") if data.get("verification") else "",
                "created_at": data.get("created_at", 0),
                "updated_at": data.get("updated_at", 0),
            })
        except (json.JSONDecodeError, KeyError, IOError):
            pass
    return audits

logger = logging.getLogger("modelseal.api")

app = FastAPI(title="ModelSeal API", version="0.1.0")

# CORS for dev mode (Tauri dev server on different port)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Paths
THEMES_DIR = Path(__file__).parent.parent / "themes"
DATA_DIR = Path(__file__).parent.parent / "data"
USER_FINGERPRINTS_DIR = get_user_fingerprints_dir()


# ─── Theme API ───────────────────────────────────────────────────────

@app.get("/api/theme")
async def get_theme(theme_name: Optional[str] = None):
    """Get the current theme. If theme_name is given, switch to it."""
    if theme_name is None:
        theme_name = os.environ.get("MODELOSEAL_THEME", "default")

    theme_file = THEMES_DIR / f"{theme_name}.json"
    if not theme_file.exists():
        theme_file = THEMES_DIR / "default.json"

    return json.loads(theme_file.read_text(encoding="utf-8"))


@app.get("/api/themes")
async def list_themes():
    """List all available themes."""
    themes = []
    for f in sorted(THEMES_DIR.glob("*.json")):
        data = json.loads(f.read_text(encoding="utf-8"))
        themes.append({
            "id": f.stem,
            "name": data.get("name", f.stem),
            "description": data.get("description", ""),
        })
    return themes


# ─── Probe info ──────────────────────────────────────────────────────

@app.get("/api/probes")
async def get_probes():
    """Get all probe cell definitions."""
    cells = get_all_cells()
    return {
        "cells": [
            {
                "cell_id": c.cell_id,
                "probe_type": c.probe_type.value,
                "language": c.language.value,
                "prompt": c.prompt,
            }
            for c in cells
        ],
        "total_cells": len(cells),
        "languages": [l.value for l in Language],
        "probe_types": [p.value for p in ProbeType],
    }


# ─── Fingerprint collection ──────────────────────────────────────────

class CollectRequest(BaseModel):
    base_url: str
    api_key: str
    model_name: str
    samples_per_cell: int = 30
    temperature: float = 1.0
    max_tokens: int = 64
    max_concurrent: int = 3
    max_retries: int = 3
    retry_base_delay: float = 1.0
    rpm: int = 0  # requests per minute, 0 = unlimited (rate limiting)
    resume: bool = False
    reasoning_effort: Optional[str] = "none"  # default: disable reasoning


@app.post("/api/collect")
async def collect(req: CollectRequest):
    """Collect a fingerprint from an LLM endpoint.

    If resume=True and a prior session exists for the same
    (base_url, model_name, samples_per_cell), continue from where it left off.
    """
    sid = session_id(req.base_url, req.model_name, req.samples_per_cell)

    # Always load existing results for incremental collection
    existing_results = load_session_results(sid)
    if existing_results:
        total_existing = sum(len(v) for v in existing_results.values())
        if total_existing > 0:
            logger.info("Incremental collection: %d existing samples for session %s", total_existing, sid)

    config = CollectionConfig(
        base_url=req.base_url,
        api_key=req.api_key,
        model_name=req.model_name,
        samples_per_cell=req.samples_per_cell,
        temperature=req.temperature,
        max_tokens=req.max_tokens,
        max_concurrent=req.max_concurrent,
        max_retries=req.max_retries,
        retry_base_delay=req.retry_base_delay,
        rpm=req.rpm,
        reasoning_effort=req.reasoning_effort,
    )

    # Save session metadata
    save_session_meta(sid, {
        "base_url": req.base_url,
        "model_name": req.model_name,
        "samples_per_cell": req.samples_per_cell,
        "temperature": req.temperature,
        "max_tokens": req.max_tokens,
        "max_concurrent": req.max_concurrent,
        "started_at": time.time(),
    })

    # Collect, with incremental persistence
    def on_sample(sample_idx, result):
        append_session_result(sid, result)

    results = await collect_fingerprint(config, on_sample=on_sample, existing_results=existing_results)
    fp = build_fingerprint(req.model_name, results)

    # Keep session JSONL for incremental re-collection (e.g. 10→30)
    # Session is cleaned up only when audit is deleted

    # Auto-verify against reference library
    refs = _load_reference_fingerprints()
    verification = verify_endpoint(
        endpoint_fingerprint=fp,
        reference_fingerprints=refs,
        claimed_model=req.model_name,
        threshold=0.15,
    )
    ver_dict = verification.to_dict()

    # Save audit record
    total_samples = sum(len(v) for v in results.values())
    expected = req.samples_per_cell * 40
    audit = {
        "audit_id": sid,
        "model_name": req.model_name,
        "base_url": req.base_url,
        "status": "completed",
        "samples_per_cell": req.samples_per_cell,
        "collected_samples": total_samples,
        "total_expected": expected,
        "progress": round(total_samples / expected * 100, 1) if expected else 0,
        "fingerprint": fp.to_dict(),
        "verification": ver_dict,
        "created_at": time.time(),
        "updated_at": time.time(),
    }
    save_audit(sid, audit)

    return {**fp.to_dict(), "verification": ver_dict, "audit_id": sid}


@app.post("/api/collect/stream")
async def collect_stream(req: CollectRequest):
    """Stream collection progress via SSE — one event per completed sample.

    Each SSE event contains a JSON payload with:
      - type: 'sample' | 'done' | 'error'
      - cell_id, sample_idx, raw_answer, normalized_answer (for 'sample')
      - fingerprint: partial fingerprint dict (for 'sample')
      - verification: full verification result (for 'done')

    An audit record is created up-front (status="collecting") so the run
    shows up in the history list even if the stream is interrupted by a
    browser close, network drop, or upstream failure. The same record is
    then upgraded to "partial" on error or "completed" on success.
    """
    sid = session_id(req.base_url, req.model_name, req.samples_per_cell)
    # Always load existing results for incremental collection (e.g. 10→30)
    existing_results = load_session_results(sid)
    existing_count = sum(len(v) for v in existing_results.values())
    if existing_count:
        logger.info("Incremental collection: %d existing samples for session %s", existing_count, sid)

    expected = req.samples_per_cell * 40
    started_at = time.time()
    write_audit(sid, _build_audit(
        sid, req, "collecting", existing_count, expected, started_at,
    ))

    config = CollectionConfig(
        base_url=req.base_url,
        api_key=req.api_key,
        model_name=req.model_name,
        samples_per_cell=req.samples_per_cell,
        temperature=req.temperature,
        max_tokens=req.max_tokens,
        max_concurrent=req.max_concurrent,
        max_retries=req.max_retries,
        retry_base_delay=req.retry_base_delay,
        reasoning_effort=req.reasoning_effort,
    )

    save_session_meta(sid, {
        "base_url": req.base_url,
        "model_name": req.model_name,
        "samples_per_cell": req.samples_per_cell,
        "temperature": req.temperature,
        "max_tokens": req.max_tokens,
        "max_concurrent": req.max_concurrent,
        "started_at": started_at,
    })

    async def event_stream():
        from collections import defaultdict
        results: dict[str, list] = {c.cell_id: [] for c in get_all_cells()}
        if existing_results:
            for cell_id, prior in existing_results.items():
                if cell_id in results:
                    results[cell_id] = list(prior)

        queue: asyncio.Queue = asyncio.Queue()
        stream_error: dict = {"value": None}
        last_payload: dict = {}

        def on_sample(sample_idx, result):
            append_session_result(sid, result)
            # Build partial fingerprint
            results[result.cell_id].append(result)
            fp = build_fingerprint(req.model_name, results)
            total_tokens = sum(getattr(r, "tokens", 0) for cell_results in results.values() for r in (cell_results if isinstance(cell_results, list) else []))
            payload = {
                "type": "sample",
                "cell_id": result.cell_id,
                "sample_idx": result.sample_idx,
                "raw_answer": result.raw_answer,
                "normalized_answer": result.normalized_answer,
                "error": result.error,
                "fingerprint": fp.to_dict(),
                "completed": sum(len(v) for v in results.values()),
                "total": req.samples_per_cell * 40,
                "total_tokens": total_tokens,
            }
            queue.put_nowait(payload)

        async def run_collection():
            try:
                logger.info("Starting collect_fingerprint")
                await collect_fingerprint(
                    config, on_sample=on_sample, existing_results=existing_results
                )
                logger.info("collect_fingerprint completed")
                queue.put_nowait({"type": "done"})
            except Exception as e:
                logger.error(f"Collection error: {e}", exc_info=True)
                stream_error["value"] = str(e)
                queue.put_nowait({"type": "error", "message": str(e)})

        task = asyncio.create_task(run_collection())

        def _finalise_partial():
            """Persist whatever was collected as a partial audit."""
            try:
                total_samples = sum(len(v) for v in results.values())
            except Exception:
                total_samples = 0
            error_msg = stream_error["value"] or "client disconnected"
            try:
                write_audit(sid, _build_audit(
                    sid, req, "partial", total_samples, expected, started_at,
                    error=error_msg,
                ))
            except Exception:
                logger.exception("Failed to write partial audit")

        try:
            while True:
                payload = await queue.get()
                last_payload = payload
                yield f"data: {json.dumps(payload, ensure_ascii=False)}\n\n"
                if payload["type"] in ("done", "error"):
                    break
        except (asyncio.CancelledError, GeneratorExit):
            # Client disconnected (browser tab closed, network drop, etc.)
            stream_error["value"] = stream_error["value"] or "client disconnected"
            task.cancel()
            try:
                await task
            except BaseException:
                pass
            _finalise_partial()
            raise
        except BaseException:
            # Anything else — still persist a partial audit so the run is not
            # silently lost from the history.
            stream_error["value"] = stream_error["value"] or "unexpected error"
            _finalise_partial()
            raise
        finally:
            if not task.done():
                task.cancel()
                try:
                    await task
                except BaseException:
                    pass

        # Normal completion path: stream ended with `done` or `error`.
        if last_payload and last_payload.get("type") == "done":
            fp = build_fingerprint(req.model_name, results)
            # Keep session JSONL for incremental re-collection
            refs = _load_reference_fingerprints()
            verification = verify_endpoint(
                endpoint_fingerprint=fp,
                reference_fingerprints=refs,
                claimed_model=req.model_name,
                threshold=0.15,
            )
            ver_dict = verification.to_dict()
            total_samples = sum(len(v) for v in results.values())
            write_audit(sid, _build_audit(
                sid, req, "completed", total_samples, expected, started_at,
                fingerprint=fp.to_dict(),
                verification=ver_dict,
            ))
            final_total_tokens = sum(getattr(r, "tokens", 0) for cell_results in results.values() for r in (cell_results if isinstance(cell_results, list) else []))
            final_payload = {
                "type": "done",
                "fingerprint": fp.to_dict(),
                "verification": ver_dict,
                "audit_id": sid,
                "total_tokens": final_total_tokens,
            }
            yield f"data: {json.dumps(final_payload, ensure_ascii=False)}\n\n"
        else:
            # Stream errored (upstream failure / exception in run_collection).
            # Persist whatever was collected so the run still shows up in
            # history with status="partial".
            _finalise_partial()

    return StreamingResponse(event_stream(), media_type="text/event-stream")

@app.get("/api/sessions")
async def list_sessions():
    """List all incomplete collection sessions."""
    sessions = []
    for meta_path in get_sessions_dir().glob("*.meta.json"):
        sid = meta_path.stem
        meta = load_session_meta(sid)
        if not meta:
            continue
        # Count existing results
        results = load_session_results(sid)
        total_samples = sum(len(v) for v in results.values())
        total_cells = len(results)
        expected = meta.get("samples_per_cell", 30) * 40
        sessions.append({
            "session_id": sid,
            "model_name": meta.get("model_name", ""),
            "base_url": meta.get("base_url", ""),
            "samples_per_cell": meta.get("samples_per_cell", 30),
            "collected_samples": total_samples,
            "collected_cells": total_cells,
            "expected_total": expected,
            "progress": round(total_samples / expected * 100, 1) if expected else 0,
            "started_at": meta.get("started_at", 0),
        })
    return {"sessions": sessions}


@app.delete("/api/sessions/{sid}")
async def remove_session(sid: str):
    """Delete a collection session."""
    delete_session(sid)
    return {"status": "ok"}


# ─── Audit API ───────────────────────────────────────────────────────

@app.get("/api/audits")
async def list_audits_endpoint():
    """List all audit records (summaries)."""
    return {"audits": list_audits()}

@app.get("/api/audits/{aid}")
async def get_audit(aid: str):
    """Get full audit record including fingerprint and verification."""
    audit = load_audit(aid)
    if not audit:
        raise HTTPException(status_code=404, detail="Audit not found")
    return audit

@app.delete("/api/audits/{aid}")
async def delete_audit_endpoint(aid: str):
    """Delete an audit and its session files."""
    delete_audit(aid)
    return {"status": "ok"}


@app.post("/api/audits/{aid}/resume")
async def resume_audit(aid: str, req: CollectRequest):
    """Resume an incomplete audit collection."""
    audit = load_audit(aid)
    if not audit:
        raise HTTPException(status_code=404, detail="Audit not found")

    existing_results = load_session_results(aid)
    if not existing_results:
        raise HTTPException(status_code=400, detail="No session data to resume")

    config = CollectionConfig(
        base_url=req.base_url or audit.get("base_url", ""),
        api_key=req.api_key,
        model_name=audit.get("model_name", req.model_name),
        samples_per_cell=audit.get("samples_per_cell", req.samples_per_cell),
        temperature=req.temperature,
        max_tokens=req.max_tokens,
        max_concurrent=req.max_concurrent,
        max_retries=req.max_retries,
        retry_base_delay=req.retry_base_delay,
    )

    save_session_meta(aid, {
        "base_url": config.base_url,
        "model_name": config.model_name,
        "samples_per_cell": config.samples_per_cell,
        "temperature": config.temperature,
        "max_tokens": config.max_tokens,
        "max_concurrent": config.max_concurrent,
        "started_at": time.time(),
    })

    def on_sample(sample_idx, result):
        append_session_result(aid, result)

    results = await collect_fingerprint(config, on_sample=on_sample, existing_results=existing_results)
    fp = build_fingerprint(config.model_name, results)

    # Keep session JSONL for incremental re-collection
    refs = _load_reference_fingerprints()
    verification = verify_endpoint(
        endpoint_fingerprint=fp,
        reference_fingerprints=refs,
        claimed_model=config.model_name,
        threshold=0.15,
    )
    ver_dict = verification.to_dict()

    total_samples = sum(len(v) for v in results.values())
    expected = config.samples_per_cell * 40
    audit.update({
        "status": "completed",
        "collected_samples": total_samples,
        "total_expected": expected,
        "progress": round(total_samples / expected * 100, 1) if expected else 0,
        "fingerprint": fp.to_dict(),
        "verification": ver_dict,
        "updated_at": time.time(),
    })
    save_audit(aid, audit)

    return {**fp.to_dict(), "verification": ver_dict, "audit_id": aid}


# ─── Verification ────────────────────────────────────────────────────

class VerifyRequest(BaseModel):
    endpoint_fingerprint: dict
    claimed_model: str
    threshold: float = 0.15


@app.post("/api/verify")
async def verify(req: VerifyRequest):
    """Verify an endpoint against the reference fingerprint library."""
    endpoint_fp = Fingerprint.from_dict(req.endpoint_fingerprint)

    # Load reference fingerprints (built-in + user-created)
    refs = _load_reference_fingerprints()

    result = verify_endpoint(
        endpoint_fingerprint=endpoint_fp,
        reference_fingerprints=refs,
        claimed_model=req.claimed_model,
        threshold=req.threshold,
    )

    return result.to_dict()


# ─── Reference fingerprint library ───────────────────────────────────

@app.get("/api/references")
async def list_references():
    """List all reference fingerprints (built-in + user)."""
    refs = []

    # Built-in
    builtin_file = DATA_DIR / "reference_fingerprints.json"
    if builtin_file.exists():
        data = json.loads(builtin_file.read_text(encoding="utf-8"))
        for fp_data in data.get("fingerprints", []):
            refs.append({
                "model_name": fp_data["model_name"],
                "source": "builtin",
                "cells_count": len(fp_data.get("cells", {})),
            })

    # User-created
    if USER_FINGERPRINTS_DIR.exists():
        for f in sorted(USER_FINGERPRINTS_DIR.glob("*.json")):
            data = json.loads(f.read_text(encoding="utf-8"))
            refs.append({
                "model_name": data["model_name"],
                "source": "user",
                "cells_count": len(data.get("cells", {})),
                "file": f.name,
            })

    return {"references": refs, "total": len(refs)}


@app.post("/api/references/save")
async def save_reference(fingerprint: dict):
    """Save a collected fingerprint as a user reference."""
    USER_FINGERPRINTS_DIR.mkdir(parents=True, exist_ok=True)
    model_name = fingerprint.get("model_name", "unknown")
    # Sanitize filename
    safe_name = "".join(c if c.isalnum() or c in "-_" else "_" for c in model_name)
    filename = f"{safe_name}.json"
    filepath = USER_FINGERPRINTS_DIR / filename
    filepath.write_text(json.dumps(fingerprint, indent=2, ensure_ascii=False), encoding="utf-8")
    return {"saved": True, "file": filename}


@app.delete("/api/references/{filename}")
async def delete_reference(filename: str):
    """Delete a user reference fingerprint."""
    filepath = USER_FINGERPRINTS_DIR / filename
    if not filepath.exists():
        raise HTTPException(status_code=404, detail="Reference not found")
    filepath.unlink()
    return {"deleted": True}


def _load_reference_fingerprints() -> list[Fingerprint]:
    """Load all reference fingerprints (built-in + user)."""
    refs = []

    # Built-in
    builtin_file = DATA_DIR / "reference_fingerprints.json"
    if builtin_file.exists():
        data = json.loads(builtin_file.read_text(encoding="utf-8"))
        for fp_data in data.get("fingerprints", []):
            refs.append(Fingerprint.from_dict(fp_data))

    # User-created
    if USER_FINGERPRINTS_DIR.exists():
        for f in sorted(USER_FINGERPRINTS_DIR.glob("*.json")):
            data = json.loads(f.read_text(encoding="utf-8"))
            refs.append(Fingerprint.from_dict(data))

    return refs


# ─── Compare two fingerprints directly ───────────────────────────────

class CompareRequest(BaseModel):
    fingerprint_a: dict
    fingerprint_b: dict


@app.post("/api/compare")
async def compare(req: CompareRequest):
    """Compare two fingerprints directly."""
    fp_a = Fingerprint.from_dict(req.fingerprint_a)
    fp_b = Fingerprint.from_dict(req.fingerprint_b)
    return compare_fingerprints(fp_a, fp_b)



# --- Models API ---

@app.post("/api/models")
async def list_models(req: dict):
    """Fetch available models from an OpenAI-compatible endpoint."""
    import httpx
    base_url = req.get("base_url", "").rstrip("/")
    api_key = req.get("api_key", "")
    if not base_url:
        raise HTTPException(status_code=400, detail="base_url required")

    url = f"{base_url}/models"
    headers = {}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"

    try:
        async with httpx.AsyncClient(timeout=15, trust_env=False, http2=False) as client:
            try:
                resp = await client.get(url, headers=headers)
            except Exception as inner_e:
                import logging
                logging.getLogger("modelseal.api").warning(
                    "models probe GET failed: url=%s err=%s", url, inner_e, exc_info=True
                )
                raise
        resp.raise_for_status()
        data = resp.json()
        # OpenAI format: {data: [{id: "model-name", ...}, ...]}
        models = []
        for m in data.get("data", data if isinstance(data, list) else []):
            model_id = m.get("id", "") if isinstance(m, dict) else str(m)
            if model_id:
                models.append(model_id)
        models.sort()
        return {"models": models, "count": len(models)}
    except httpx.HTTPStatusError as e:
        raise HTTPException(status_code=502, detail=f"Endpoint returned {e.response.status_code}")
    except httpx.RequestError as e:
        raise HTTPException(status_code=502, detail=f"Connection failed: {e}")


# --- Config API ---

@app.get("/api/config")
async def get_config():
    return load_config()


@app.post("/api/config")
async def update_config(config: dict):
    saved = save_config(config)
    return saved


@app.get("/api/data-directory")
async def get_data_dir():
    return {"path": get_data_directory()}


@app.get("/api/user-fingerprints")
async def list_user_fingerprints():
    fp_dir = get_user_fingerprints_dir()
    fingerprints = []
    for f in sorted(fp_dir.glob("*.json")):
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
            fingerprints.append({
                "file": f.name,
                "model_name": data.get("model_name", "unknown"),
                "cells_count": len(data.get("cells", {})),
                "total_samples": sum(data.get("sample_counts", {}).values()),
            })
        except (json.JSONDecodeError, IOError):
            pass
    return {"fingerprints": fingerprints, "directory": str(fp_dir)}


@app.delete("/api/user-fingerprints/{filename}")
async def delete_user_fingerprint(filename: str):
    fp_dir = get_user_fingerprints_dir()
    filepath = fp_dir / filename
    if not filepath.exists():
        raise HTTPException(status_code=404, detail="Fingerprint not found")
    filepath.unlink()
    return {"deleted": True}


# ─── Health ──────────────────────────────────────────────────────────

@app.get("/api/health")
async def health():
    return {"status": "ok", "version": "0.1.0"}
