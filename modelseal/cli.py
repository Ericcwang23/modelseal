"""ModelSeal CLI."""

import argparse
import asyncio
import json
import sys

from .core.collector import CollectionConfig, collect_fingerprint
from .core.fingerprint import build_fingerprint
from .core.verify import verify_endpoint, Verdict
from .api.server import _load_reference_fingerprints


def cmd_serve(args):
    """Start the FastAPI sidecar."""
    import uvicorn
    from .api.server import app
    uvicorn.run(app, host="127.0.0.1", port=args.port, log_level="info")


def cmd_verify(args):
    config = CollectionConfig(
        base_url=args.base_url,
        api_key=args.api_key,
        model_name=args.model,
    )
    results = asyncio.run(collect_fingerprint(config))
    fp = build_fingerprint(args.model, results)
    refs = _load_reference_fingerprints()
    result = verify_endpoint(fp, refs, args.model)

    print(f"
{chr(61)*50}")
    print(f"Model:      {result.claimed_model}")
    print(f"Verdict:    {result.verdict.value.upper()}")
    print(f"JSD:        {result.jsd:.4f}")
    print(f"Threshold:  {result.threshold}")
    print(f"Confidence: {result.confidence:.1%}")
    print(f"Samples:    {result.samples_collected}")
    if result.matched_model and result.matched_model != result.claimed_model:
        print(f"Best match: {result.matched_model}")
    print(f"{chr(61)*50}
")

    if result.verdict == Verdict.MISMATCH:
        sys.exit(1)


def cmd_collect(args):
    config = CollectionConfig(
        base_url=args.base_url,
        api_key=args.api_key,
        model_name=args.model,
    )
    results = asyncio.run(collect_fingerprint(config))
    fp = build_fingerprint(args.model, results)

    output_file = args.output or f"{args.model}_fingerprint.json"
    with open(output_file, "w", encoding="utf-8") as f:
        json.dump(fp.to_dict(), f, indent=2, ensure_ascii=False)
    print(f"Fingerprint saved to {output_file}")


def main():
    parser = argparse.ArgumentParser(prog="modelseal", description="LLM Fingerprinting Toolkit")
    sub = parser.add_subparsers(dest="command")

    p_serve = sub.add_parser("serve", help="Start API sidecar")
    p_serve.add_argument("--port", type=int, default=8765)

    p_verify = sub.add_parser("verify", help="Verify an endpoint")
    p_verify.add_argument("base_url", help="API base URL")
    p_verify.add_argument("model", help="Model name to verify")
    p_verify.add_argument("--api-key", default="", help="API key")

    p_collect = sub.add_parser("collect", help="Collect and save a fingerprint")
    p_collect.add_argument("base_url", help="API base URL")
    p_collect.add_argument("model", help="Model name")
    p_collect.add_argument("--api-key", default="", help="API key")
    p_collect.add_argument("--output", help="Output file path")

    args = parser.parse_args()
    if args.command == "serve":
        cmd_serve(args)
    elif args.command == "verify":
        cmd_verify(args)
    elif args.command == "collect":
        cmd_collect(args)
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
