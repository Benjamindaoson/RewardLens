#!/usr/bin/env python3
"""Run one A800 worker's model list. Independent resumable JSONL. No distributed training."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from models.registry import iter_models, models_for_worker  # noqa: E402

COMPAT_TIMEOUT_SEC = 40 * 60
STAGES = ("probe", "signal_gate", "full_audit", "gqa_static", "gqa_bon")


def run_stage(stage: str, model_id: str, manifest: str, out_jsonl: str, timeout: int | None) -> dict:
    runner = {
        "probe": os.path.join(ROOT, "inference", "run_probe.py"),
        "signal_gate": os.path.join(ROOT, "inference", "run_signal_gate.py"),
        "full_audit": os.path.join(ROOT, "inference", "run_full_audit.py"),
        "gqa_static": os.path.join(ROOT, "inference", "run_probe.py"),
        "gqa_bon": os.path.join(ROOT, "inference", "run_probe.py"),
    }[stage]
    os.makedirs(os.path.dirname(os.path.abspath(out_jsonl)), exist_ok=True)
    cmd = [
        sys.executable,
        runner,
        "--adapter",
        "hf",
        "--model-id",
        model_id,
        "--manifest",
        manifest,
        "--out-jsonl",
        out_jsonl,
    ]
    t0 = time.time()
    try:
        proc = subprocess.run(cmd, timeout=timeout)
        code = proc.returncode
        status = "ok" if code == 0 else "failed"
    except subprocess.TimeoutExpired:
        code = 124
        status = "timeout_incompatible"
    return {
        "stage": stage,
        "model_id": model_id,
        "status": status,
        "returncode": code,
        "seconds": time.time() - t0,
        "out_jsonl": out_jsonl,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--worker", type=int, required=True, choices=[0, 1])
    parser.add_argument("--stage", default="all", choices=["all", *STAGES])
    parser.add_argument("--manifest-root", default=None)
    parser.add_argument("--out-root", default=None)
    parser.add_argument("--compat-timeout-sec", type=int, default=COMPAT_TIMEOUT_SEC)
    args = parser.parse_args()
    project = os.path.dirname(ROOT)
    manifest_root = args.manifest_root or os.path.join(project, "outputs", "FAST_TRACK_AUDIT_V1")
    out_root = args.out_root or os.path.join(project, "outputs", "runs", "worker_%d" % args.worker)
    manifests = {
        "probe": os.path.join(manifest_root, "compatibility_probe_manifest.jsonl"),
        "signal_gate": os.path.join(manifest_root, "gpu_signal_gate_manifest.jsonl"),
        "full_audit": os.path.join(manifest_root, "audit_manifest.jsonl"),
        "gqa_static": os.path.join(project, "datasets", "gqa", "derived", "gqa_static_manifest.jsonl"),
        "gqa_bon": os.path.join(project, "datasets", "gqa", "derived", "gqa_downstream_partial_manifest.jsonl"),
    }
    models = models_for_worker(args.worker)
    stages = STAGES if args.stage == "all" else (args.stage,)
    log_path = os.path.join(out_root, "worker_log.jsonl")
    os.makedirs(out_root, exist_ok=True)
    print("WORKER", args.worker, "models", [m["model_id"] for m in models], flush=True)
    for rec in models:
        model_id = rec["model_id"]
        probe_out = os.path.join(out_root, model_id, "probe.jsonl")
        probe = run_stage("probe", model_id, manifests["probe"], probe_out, args.compat_timeout_sec)
        append_log(log_path, probe)
        if probe["status"] != "ok":
            append_log(
                log_path,
                {
                    "model_id": model_id,
                    "status": "INCOMPATIBLE",
                    "reason": "compatibility probe did not finish cleanly within timeout",
                    "seconds": probe["seconds"],
                },
            )
            print("SKIP_INCOMPATIBLE", model_id, probe, flush=True)
            continue
        for stage in stages:
            if stage == "probe":
                continue
            out_jsonl = os.path.join(out_root, model_id, "%s.jsonl" % stage)
            result = run_stage(stage, model_id, manifests[stage], out_jsonl, None)
            append_log(log_path, result)
            print(json.dumps(result), flush=True)
    print("WORKER_DONE", args.worker, flush=True)
    return 0


def append_log(path: str, row: dict) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "a", encoding="utf-8") as handle:
        handle.write(json.dumps(row) + "\n")
        handle.flush()


if __name__ == "__main__":
    raise SystemExit(main())
