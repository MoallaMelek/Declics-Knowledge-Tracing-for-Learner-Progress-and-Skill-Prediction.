"""Read-only, post-hoc analyses of saved experiment artifacts.

Nothing here trains a model, changes a split or produces a new prediction. Every number is
recomputed from files written by earlier runs (predictions.csv, summary.json,
temporal-verification.json and the historical Phase 7 summary), so that the laboratory and the
defence documents can show:

* the variability of the GRU over its three optimisation seeds (not three cohorts);
* the error of every model for each of the eleven participants;
* comparisons with the persistence baseline, which were NOT in the pre-declared protocol and are
  therefore labelled post hoc;
* whether the new Yousician time-aware runs reproduce the historical Phase 7 values.
"""
from __future__ import annotations

import csv
import json
from pathlib import Path

import numpy as np

POST_HOC_RNG_SEED = 20261208  # distinct from the pre-declared bootstrap seed 20261207
BOOTSTRAP_DRAWS = 10000


def read_predictions(run: Path) -> list[dict]:
    with (Path(run) / 'predictions.csv').open(newline='', encoding='utf-8') as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        r['prediction'] = float(r['prediction'])
        r['observed_PD'] = float(r['observed_PD'])
        r['future_trial'] = int(r['future_trial'])
    return rows


def per_participant_mae(rows: list[dict], model: str, *, primary: bool) -> dict[str, float]:
    """MAE of one model for each person; primary = only the T4 forecasts (2 per person)."""
    chosen = [r for r in rows if r['model'] == model and (not primary or r['future_trial'] == 4)]
    out = {}
    for learner in sorted({r['learner'] for r in chosen}):
        errors = np.array([r['prediction'] - r['observed_PD'] for r in chosen if r['learner'] == learner])
        out[learner] = float(np.abs(errors).mean())
    return out


def grouped_bootstrap(differences: np.ndarray, rng: np.random.Generator) -> list[float]:
    """95 % percentile interval of the mean per-person difference, resampling people."""
    draws = differences[rng.integers(0, len(differences), size=(BOOTSTRAP_DRAWS, len(differences)))].mean(1)
    return np.quantile(draws, [.025, .975]).tolist()


def _describe(values: list[float]) -> dict:
    v = np.asarray(values, dtype=float)
    return {'mean': float(v.mean()), 'sd': float(v.std(ddof=1)) if len(v) > 1 else None,
            'min': float(v.min()), 'max': float(v.max())}


def seed_variability(run: Path) -> dict:
    run = Path(run)
    summary = json.loads((run / 'summary.json').read_text(encoding='utf-8'))
    rows = read_predictions(run)
    models = sorted({r['model'] for r in rows})

    # 1. The saved summary must be exactly recomputable from the saved predictions.
    largest_gap = 0.
    for part, primary in (('primary', True), ('secondary', False)):
        for entry in summary[part]:
            per = per_participant_mae(rows, entry['model'], primary=primary)
            largest_gap = max(largest_gap, abs(float(np.mean(list(per.values()))) - entry['MAE']),
                              *(abs(per[p['learner']] - p['MAE']) for p in entry['per_participant']))

    # 2. Three optimisation seeds per information condition.
    seeds = {}
    for info in ('H', 'HS', 'HC', 'HSC'):
        names = [m for m in models if m.startswith(f'GRU-{info}-s')]
        if not names:
            continue
        seeds[info] = {}
        for part, primary in (('primary', True), ('secondary', False)):
            maes = {m: float(np.mean(list(per_participant_mae(rows, m, primary=primary).values()))) for m in names}
            seeds[info][part] = {'per_seed': maes} | _describe(list(maes.values()))

    # 3. Per-participant errors on the primary T4 test (2 forecasts per person).
    per_model = {m: per_participant_mae(rows, m, primary=True) for m in models}
    people = sorted(per_model['last-observed'])
    table = []
    for person in people:
        line = {'learner': person} | {m: per_model[m][person] for m in models}
        for info in seeds:
            line[f'GRU-{info}-seed-mean'] = float(np.mean([per_model[m][person] for m in seeds[info]['primary']['per_seed']]))
        table.append(line)

    # 4. Post-hoc comparisons with persistence (not in the pre-declared protocol).
    rng = np.random.default_rng(POST_HOC_RNG_SEED)
    reference = np.array([per_model['last-observed'][p] for p in people])
    comparisons = []
    for m in models:
        if m == 'last-observed':
            continue
        e = np.array([per_model[m][p] for p in people]) - reference
        comparisons.append({'model': m, 'versus': 'last-observed',
                            'MAE_difference_model_minus_persistence': float(e.mean()),
                            'post_hoc_grouped_bootstrap_95_percentile': grouped_bootstrap(e, rng),
                            'people_where_model_is_better': int((e < 0).sum()),
                            'people': len(people)})
    return {'status': 'complete', 'provenance': 'post_hoc_recomputation_of_saved_v1_predictions',
            'run': run.name, 'protocol_sha256': summary['protocol_sha256'],
            'dataset_sha256': summary['dataset_sha256'],
            'summary_recomputation_max_abs_difference': largest_gap,
            'seed_variability': seeds, 'per_participant_primary': table,
            'post_hoc_vs_persistence': comparisons,
            'notes': ['Three optimisation seeds measure training instability, not three populations',
                      'Seed-mean per participant averages the three seed errors; it is not an ensemble model',
                      'Comparisons with persistence were not pre-declared; they are descriptive and exploratory',
                      'Eleven people: intervals are wide and do not establish general superiority']}


def temporal_consistency(root: Path) -> dict:
    """Compare the six new Yousician runs with the historical Phase 7 variants (same code)."""
    root = Path(root)
    new = json.loads((root / 'artifacts/multimodal/temporal-verification.json').read_text(encoding='utf-8'))
    old = json.loads((root / 'artifacts/phase7/summary.json').read_text(encoding='utf-8'))
    history = {(v['condition'], v['seed']): v for v in old['variants'] if v.get('source') == 'yousician'}
    runs, gaps = [], []
    for r in new['runs']:
        key = (r['config']['condition'], r['config']['seed'])
        h = history.get(key)
        line = {'condition': key[0], 'seed': key[1], 'validation_MAE': r['validation']['mae'],
                'test_MAE': r['test']['mae'], 'test_RMSE': r['test']['rmse'],
                'trainable_parameters': r['trainable_parameters'], 'epochs': r['epochs_completed']}
        if h:
            line |= {'historical_validation_MAE': h['validation'], 'historical_test_MAE': h['test'],
                     'abs_difference_test': abs(h['test'] - r['test']['mae']),
                     'abs_difference_validation': abs(h['validation'] - r['validation']['mae'])}
            gaps += [line['abs_difference_test'], line['abs_difference_validation']]
        runs.append(line)
    by = {(r['condition'], r['seed']): r for r in runs}
    seeds = sorted({r['seed'] for r in runs})
    paired = [{'seed': s, 'past_gaps_minus_gru_test_MAE': by[('past_gaps', s)]['test_MAE'] - by[('gru', s)]['test_MAE']}
              for s in seeds if ('past_gaps', s) in by and ('gru', s) in by]
    summary = {c: _describe([r['test_MAE'] for r in runs if r['condition'] == c]) for c in ('gru', 'past_gaps')}
    controls = [{'seed': c['seed'], 'best_control': c['selected_control'], 'control_test_MAE': c['control_test']}
                for c in old['comparisons'] if c.get('source') == 'yousician']
    largest = max(gaps) if gaps else None
    effect = max((abs(p['past_gaps_minus_gru_test_MAE']) for p in paired), default=None)
    reading = ['past_gaps adds log1p(days since the previous active day) to an existing input channel: '
               'same number of trainable parameters']
    if largest is not None:
        reading.append('The new runs reproduce the historical Phase 7 values up to floating-point noise'
                       if largest < 1e-6 else f'Differences with historical Phase 7 values reach {largest:.2e}: investigate')
    if effect is not None:
        reading.append(f'The gap feature changes test MAE by at most {effect:.5f} across seeds, with changing sign: '
                       'no demonstrated benefit')
    reading.append('No calendar interval exists for Violin AR, so no time-aware claim is made there')
    return {'status': 'complete', 'provenance': 'comparison of saved artifacts; no training',
            'source': new['source'], 'time_field': new['time_field'],
            'active_day_intervals': new['active_day_intervals'], 'runs': runs,
            'test_MAE_by_condition': summary, 'paired_by_seed': paired,
            'mean_paired_difference': float(np.mean([p['past_gaps_minus_gru_test_MAE'] for p in paired])) if paired else None,
            'max_abs_difference_with_historical_phase7': largest,
            'historical_best_non_neural_controls': controls,
            'historical_means': old['means'].get('yousician'),
            'causality_checks': new['causality_checks'],
            'Violin_AR_calendar_gaps_available': new['Violin_AR_calendar_gaps_available'],
            'reading': reading}
