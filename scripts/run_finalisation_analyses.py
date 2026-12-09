"""Freeze the finalisation analyses (Claude, 2026-12-07) into a new folder, without retraining.

Reads only saved artefacts:
* artifacts/multimodal/violin-ar-20261207-v1/{predictions.csv,summary.json}  (pre-registered v1 run)
* artifacts/multimodal/temporal-verification.json and artifacts/phase7/summary.json (Yousician temporal study)

Writes artifacts/multimodal/finalisation-20261207/{seed-variability.json,temporal-consistency.json,manifest.json}.
Refuses to overwrite an existing output folder, so v1 and earlier results are never replaced.

Usage:  PYTHONPATH=. python scripts/run_finalisation_analyses.py [--output DIR]
"""
from pathlib import Path
import argparse, hashlib, json, sys

from axis7.data import ROOT
from axis7.multimodal.analysis import seed_variability, temporal_consistency

V1 = ROOT / 'artifacts/multimodal/violin-ar-20261207-v1'


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main(argv=None) -> int:
    p = argparse.ArgumentParser()
    p.add_argument('--output', default=str(ROOT / 'artifacts/multimodal/finalisation-20261207'))
    args = p.parse_args(argv)
    out = Path(args.output)
    if out.exists() and any(out.iterdir()):
        print(f'{out} already exists; choose another --output (results are never overwritten)', file=sys.stderr)
        return 2
    out.mkdir(parents=True, exist_ok=True)
    seeds = seed_variability(V1)
    timing = temporal_consistency(ROOT)
    (out / 'seed-variability.json').write_text(json.dumps(seeds, indent=2, ensure_ascii=False), encoding='utf-8')
    (out / 'temporal-consistency.json').write_text(json.dumps(timing, indent=2, ensure_ascii=False), encoding='utf-8')
    inputs = [V1 / 'predictions.csv', V1 / 'summary.json', ROOT / 'artifacts/multimodal/temporal-verification.json',
              ROOT / 'artifacts/phase7/summary.json']
    manifest = {
        'purpose': 'Post-hoc descriptive analyses of saved predictions; no model was trained or modified.',
        'inputs': {str(f.relative_to(ROOT)).replace('\\', '/'): sha256(f) for f in inputs},
        'outputs': {f.name: sha256(f) for f in (out / 'seed-variability.json', out / 'temporal-consistency.json')},
        'post_hoc_bootstrap_rng_seed': 20261208,
    }
    (out / 'manifest.json').write_text(json.dumps(manifest, indent=2), encoding='utf-8')
    print(json.dumps({'output': str(out), 'summary_recomputation_max_abs_difference':
                      seeds.get('summary_recomputation_max_abs_difference')}, indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
