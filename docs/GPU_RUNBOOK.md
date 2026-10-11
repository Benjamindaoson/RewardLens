# GPU Runbook — FAST_TRACK P0 (2× A800 80GB)

Inference only. Do not render CLEVR, re-split GQA, or invent numbers.

Default: **bf16 + Transformers + SDPA/eager**. No FlashAttention2 on the first pass.

Workers are **model-level** shards, not tensor parallel. Each writes independent resumable JSONL.

## Layout

- `rewardlens/` code, configs (`gpu_worker_0.yaml`, `gpu_worker_1.yaml`), model registry
- `manifests/` FAST_TRACK audit, probe, signal gate, GQA static/downstream when frozen
- `images/` audit PNGs referenced by manifests
- `requirements-gpu.txt`

If `image_path` in a manifest is an absolute Windows path, symlink or rewrite to the copied tree under `images/`.

## STEP 1 — Environment probe

```bash
export PYTHONPATH=./rewardlens
python rewardlens/scripts/device_probe.py --out outputs/device_probe.json
python rewardlens/scripts/estimate_gpu_time.py --throughput-json outputs/gpu_qualification/gpu_qualification_report.json || true
```

## STEP 2 — Compatibility probe (~50 judgments, 40-minute timeout)

Worker 0:

```bash
MODEL_SHARD=0 bash rewardlens/scripts/run_worker.sh --stage probe
```

Worker 1:

```bash
MODEL_SHARD=1 bash rewardlens/scripts/run_worker.sh --stage probe
```

If a model is not clean within ~40 minutes: mark `INCOMPATIBLE` in the registry, swap the listed replacement, do not block the paper.

## STEP 3 — Signal gate (100 triplets/factor, 2–4 families first)

```bash
MODEL_SHARD=0 bash rewardlens/scripts/run_worker.sh --stage signal_gate
MODEL_SHARD=1 bash rewardlens/scripts/run_worker.sh --stage signal_gate
```

Compute BaseAcc, PFC, PSC, PFC_cond, PSC_cond.

**Stop and diagnose (do not run full audit) if:** all PFC/PSC ≈ 100% (ceiling), all BaseAcc ≈ chance (floor), or all models have indistinguishable dependence.

## STEP 4 — Full FAST_TRACK audit (only if signal gate PASSES)

```bash
MODEL_SHARD=0 bash rewardlens/scripts/run_worker.sh --stage full_audit
MODEL_SHARD=1 bash rewardlens/scripts/run_worker.sh --stage full_audit
```

Manifest: 800 PASS triplets × 3 variants. Append JSONL, skip completed `item_id`.

## STEP 5 — GQA Static (800 items)

```bash
python rewardlens/inference/run_static.py \
  --adapter hf --model-id <id> \
  --manifest manifests/gqa_static_manifest.jsonl \
  --out-jsonl outputs/runs/<worker>/<id>/gqa_static.jsonl
```

This is confirmatory **A**. Never compute A on CLEVR audit bases.

## STEP 6 — GQA Best-of-N (N=8, shared pools)

```bash
python rewardlens/inference/run_downstream.py \
  --adapter hf --model-id <id> \
  --manifest manifests/gqa_downstream_partial_manifest.jsonl \
  --out-jsonl outputs/runs/<worker>/<id>/gqa_bon.jsonl
```

Score the frozen pool. Do not refill natural-distractor slots with invented strings.

## STEP 7 — Sync JSONL + environment reports back to the CPU host

Then run, on CPU, only:

```bash
python rewardlens/scripts/compute_audit_metrics.py audit-metrics ...
python rewardlens/scripts/accuracy_matched_pairs.py ...
python rewardlens/scripts/incremental_validity.py ...
python rewardlens/scripts/factor_specificity.py ...
```

P2 (TallyQA, VQA, MMVP, editing, LoRA) stays deferred until P0 RQ1–RQ3 exist.

## Time

After STEP 1 produces `items_per_sec`, run `estimate_gpu_time.py`. Do not use guessed hours.
