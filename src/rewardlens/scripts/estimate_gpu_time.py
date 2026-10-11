#!/usr/bin/env python3
"""Estimate GPU hours from measured throughput. No guessed constants."""

from __future__ import annotations

import argparse
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROJECT = os.path.dirname(ROOT)
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from lib.common import write_json  # noqa: E402
from lib.jsonl_io import read_jsonl  # noqa: E402


STAGES = {
    "compatibility_probe": {"default_items": 50, "candidates_per_item": 1},
    "signal_gate": {"default_items": 400 * 3, "candidates_per_item": 1},
    "full_controlled_audit": {"default_items": 2000 * 3, "candidates_per_item": 1},
    "gqa_static": {"default_items": 4000, "candidates_per_item": 1},
    "gqa_bon": {"default_items": 4000, "candidates_per_item": 8},
}


def load_throughput(path: str | None) -> dict:
    if not path:
        return {}
    with open(path, "r", encoding="utf-8") as handle:
        payload = json.load(handle)
    if "items_per_sec" in payload:
        return payload
    if "throughput" in payload:
        return payload["throughput"]
    return payload


def estimate(items: int, candidates: int, items_per_sec: float) -> dict:
    if not items_per_sec or items_per_sec <= 0:
        return {
            "status": "MISSING_THROUGHPUT",
            "items": items,
            "candidates_per_item": candidates,
            "note": "Run gpu_qualification.sh first. Refusing to invent hours.",
        }
    n_forwards = items * candidates
    seconds = n_forwards / float(items_per_sec)
    return {
        "status": "OK",
        "items": items,
        "candidates_per_item": candidates,
        "forwards": n_forwards,
        "items_per_sec": items_per_sec,
        "sec_per_item": 1.0 / items_per_sec,
        "seconds": seconds,
        "hours": seconds / 3600.0,
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--throughput-json", default=os.path.join(PROJECT, "outputs", "gpu_qualification_report.json"))
    parser.add_argument("--items-per-sec", type=float, default=None)
    parser.add_argument("--probe-items", type=int, default=None)
    parser.add_argument("--signal-items", type=int, default=None)
    parser.add_argument("--audit-items", type=int, default=None)
    parser.add_argument("--gqa-static-items", type=int, default=None)
    parser.add_argument("--gqa-bon-items", type=int, default=None)
    parser.add_argument("--n-pool", type=int, default=8)
    parser.add_argument("--n-models", type=int, default=1)
    parser.add_argument("--out", default=None)
    return parser.parse_args()


def count_jsonl(path: str) -> int:
    return len(read_jsonl(path)) if os.path.isfile(path) else 0


def main() -> int:
    args = parse_args()
    thr = load_throughput(args.throughput_json) if os.path.isfile(args.throughput_json) else {}
    items_per_sec = args.items_per_sec or thr.get("items_per_sec") or thr.get("items/sec")
    controlled = os.path.join(PROJECT, "outputs", "controlled_v1")
    probe_n = args.probe_items if args.probe_items is not None else (
        count_jsonl(os.path.join(controlled, "compatibility_probe_manifest.jsonl")) or STAGES["compatibility_probe"]["default_items"]
    )
    signal_n = args.signal_items if args.signal_items is not None else (
        count_jsonl(os.path.join(controlled, "gpu_signal_gate_manifest.jsonl")) or STAGES["signal_gate"]["default_items"]
    )
    audit_n = args.audit_items if args.audit_items is not None else (
        count_jsonl(os.path.join(controlled, "audit_manifest_pass.jsonl")) or STAGES["full_controlled_audit"]["default_items"]
    )
    gqa_static_n = args.gqa_static_items if args.gqa_static_items is not None else (
        count_jsonl(os.path.join(PROJECT, "datasets", "gqa", "derived", "gqa_static_manifest.jsonl"))
        or STAGES["gqa_static"]["default_items"]
    )
    gqa_bon_n = args.gqa_bon_items if args.gqa_bon_items is not None else (
        count_jsonl(os.path.join(PROJECT, "datasets", "gqa", "derived", "gqa_downstream_partial_manifest.jsonl"))
        or STAGES["gqa_bon"]["default_items"]
    )
    per_model = {
        "compatibility_probe": estimate(probe_n, 1, items_per_sec or 0),
        "signal_gate": estimate(signal_n, 1, items_per_sec or 0),
        "full_controlled_audit": estimate(audit_n, 1, items_per_sec or 0),
        "gqa_static": estimate(gqa_static_n, 1, items_per_sec or 0),
        "gqa_bon": estimate(gqa_bon_n, args.n_pool, items_per_sec or 0),
    }
    payload = {
        "items_per_sec": items_per_sec,
        "n_models": args.n_models,
        "per_model": per_model,
        "all_models_hours": {
            k: (v["hours"] * args.n_models if v.get("status") == "OK" else None) for k, v in per_model.items()
        },
        "source_throughput_json": args.throughput_json if os.path.isfile(args.throughput_json) else None,
        "policy": "No guessed hour constants. Missing throughput => MISSING_THROUGHPUT.",
    }
    print(json.dumps(payload, indent=2))
    if args.out:
        write_json(args.out, payload)
    return 0 if items_per_sec else 2


if __name__ == "__main__":
    raise SystemExit(main())
