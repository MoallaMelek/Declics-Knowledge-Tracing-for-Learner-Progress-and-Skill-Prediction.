"""Multi-criteria evaluation of the DÉCLIC forecasts (network, product formula, naive rate).

  replay <learning.sqlite> <out_dir>   strictly causal replay of a stored history (read only),
                                       following docs/o08/PROTOCOLE-DL-OMBRE.md
  simulation <out_dir>                 stored cross-fit predictions of the synthetic study,
                                       with learner bootstrap and learner-profile subgroups

No training happens here.
"""
from __future__ import annotations

import csv
import gzip
import json
import sqlite3
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import numpy as np
from sklearn.metrics import average_precision_score, roc_auc_score

from axis7 import dl_shadow, learning

EPS = 1e-6
MODELS = ('gru', 'elo', 'naive')


def metrics(y, p):
    """Success is the positive class; 'difficulty' scores the detection of failures (score 1-p)."""
    y = np.asarray(y, int)
    p = np.clip(np.asarray(p, float), EPS, 1 - EPS)
    yhat = (p >= .5).astype(int)
    tp = int(((yhat == 1) & (y == 1)).sum()); tn = int(((yhat == 0) & (y == 0)).sum())
    fp = int(((yhat == 1) & (y == 0)).sum()); fn = int(((yhat == 0) & (y == 1)).sum())

    def ratio(a, b):
        return float(a / b) if b else None

    def f1(precision, recall):
        return 2 * precision * recall / (precision + recall) if precision and recall else 0.0

    precision, recall, specificity = ratio(tp, tp + fp), ratio(tp, tp + fn), ratio(tn, tn + fp)
    fail_precision, fail_recall = ratio(tn, tn + fn), specificity
    bins = np.minimum((p * 10).astype(int), 9)
    ece = sum((bins == b).mean() * abs(p[bins == b].mean() - y[bins == b].mean()) for b in range(10) if (bins == b).any())
    out = {'n': int(len(y)), 'success_rate': float(y.mean()),
           'log_loss': float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p))), 'brier': float(np.mean((p - y) ** 2)),
           'ece_10_bins': float(ece), 'accuracy': ratio(tp + tn, len(y)),
           'balanced_accuracy': None if recall is None or specificity is None else (recall + specificity) / 2,
           'precision': precision, 'recall': recall, 'f1': f1(precision, recall),
           'confusion': {'tp': tp, 'fp': fp, 'fn': fn, 'tn': tn},
           'difficulty': {'precision': fail_precision, 'recall': fail_recall,
                          'f1': f1(fail_precision, fail_recall), 'base_rate': float(1 - y.mean()),
                          'false_alarms': fn, 'missed': fp}}
    if 0 < y.sum() < len(y):
        out['roc_auc'] = float(roc_auc_score(y, p))
        out['pr_auc'] = float(average_precision_score(y, p))
        out['difficulty']['pr_auc'] = float(average_precision_score(1 - y, 1 - p))
    return out


def paired_bootstrap(groups, y, a, b, draws=2000, seed=2026):
    """95 % interval of (loss of a) - (loss of b), resampling whole groups (learners or sessions)."""
    y = np.asarray(y, float)
    a = np.clip(np.asarray(a, float), EPS, 1 - EPS); b = np.clip(np.asarray(b, float), EPS, 1 - EPS)
    ll = (-(y * np.log(a) + (1 - y) * np.log(1 - a))) - (-(y * np.log(b) + (1 - y) * np.log(1 - b)))
    br = (a - y) ** 2 - (b - y) ** 2
    names, index = np.unique(np.asarray(groups), return_inverse=True)
    count = np.bincount(index).astype(float)
    sums = {'log_loss': np.bincount(index, weights=ll), 'brier': np.bincount(index, weights=br)}
    rng = np.random.default_rng(seed)
    picks = rng.integers(0, len(names), size=(draws, len(names)))
    out = {'groups': int(len(names)), 'draws': draws}
    for name, total in sums.items():
        values = total[picks].sum(1) / count[picks].sum(1)
        out[name] = {'point': float(total.sum() / count.sum()),
                     'ci95': [float(np.quantile(values, .025)), float(np.quantile(values, .975))]}
    return out


def compare(rows, group_key):
    """All metrics on the questions where the three forecasts answer, plus paired differences."""
    common = [r for r in rows if all(r.get(m) is not None for m in MODELS)]
    if not common:
        return {'n': 0}
    y = [r['y'] for r in common]
    groups = [r[group_key] for r in common]
    out = {'n': len(common), 'metrics': {m: metrics(y, [r[m] for r in common]) for m in MODELS},
           # positive difference = the network has the lower loss
           'elo_minus_gru': paired_bootstrap(groups, y, [r['elo'] for r in common], [r['gru'] for r in common]),
           'naive_minus_gru': paired_bootstrap(groups, y, [r['naive'] for r in common], [r['gru'] for r in common])}
    return out


def difficulty_with_tuned_threshold(rows, seed=2026):
    """Flag 'difficulty' when p < t, with t chosen on half of the learners and scored on the other half."""
    common = [r for r in rows if all(r.get(m) is not None for m in MODELS)]
    learners = sorted({r['learner'] for r in common})
    validation = set(np.random.default_rng(seed).permutation(learners)[:len(learners) // 2])
    out = {'validation_learners': len(validation), 'test_learners': len(learners) - len(validation), 'models': {}}

    def score(subset, model, threshold):
        flagged = np.array([r[model] < threshold for r in subset])
        failed = np.array([r['y'] == 0 for r in subset])
        tp = int((flagged & failed).sum()); fp = int((flagged & ~failed).sum()); fn = int((~flagged & failed).sum())
        precision = tp / (tp + fp) if tp + fp else 0.0
        recall = tp / (tp + fn) if tp + fn else 0.0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        return {'precision': precision, 'recall': recall, 'f1': f1, 'tp': tp, 'false_alarms': fp, 'missed': fn}

    val = [r for r in common if r['learner'] in validation]
    test = [r for r in common if r['learner'] not in validation]
    for model in MODELS:
        grid = [round(t, 2) for t in np.arange(.30, .91, .01)]
        best = max(grid, key=lambda t: score(val, model, t)['f1'])
        out['models'][model] = {'threshold': best, **score(test, model, best)}
    return out


def write(path, payload):
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding='utf-8')


def replay(database, out_dir):
    state = dl_shadow.load()
    if state['status'] != 'ready':
        raise SystemExit(f"Réseau indisponible : {state.get('reason')}")
    conn = sqlite3.connect(f'file:{Path(database).resolve().as_posix()}?mode=ro', uri=True)
    conn.row_factory = sqlite3.Row
    learners = [r['learner'] for r in conn.execute(
        'SELECT DISTINCT learner FROM items WHERE answered_at IS NOT NULL ORDER BY learner')]
    rows, timings = [], []
    for number, learner in enumerate(learners, 1):
        history = learning._history(conn, learner)
        created = {r['id']: r['created_at'] for r in conn.execute('SELECT id, created_at FROM items WHERE learner=?', (learner,))}
        for position, h in enumerate(history):
            earlier = [x for x in history if x['answered_at'] < created[h['id']]]
            start = time.perf_counter()
            e = dl_shadow.estimate(earlier, h['exercise'], h['level'], h['skill'], h['cents'], created[h['id']], wait=True)
            timings.append(time.perf_counter() - start)
            reference = h['prediction']
            rows.append({'learner': f'A{number}', 'session': h['session'], 'position': position, 'item_key': e['item_key'],
                         'skill': h['skill'], 'y': int(h['correct']), 'gru': e['p'], 'gru_status': e['status'],
                         'gru_reason': e['reason'], 'gru_min': e['p_min'], 'gru_max': e['p_max'],
                         'elo': reference.get('p') if reference.get('status') == 'ok' else None,
                         'naive': reference.get('baseline'), 'history_n': len(earlier)})
    conn.close()
    sessions = {s: i for i, s in enumerate(dict.fromkeys(r['session'] for r in rows), 1)}
    for r in rows:
        r['session'] = f"S{sessions[r['session']]:02d}"
    abstentions = {}
    for r in rows:
        if r['gru'] is None:
            abstentions[r['gru_reason']] = abstentions.get(r['gru_reason'], 0) + 1
    summary = {'schema': 'declic-shadow-replay-v1', 'model': state['version'], 'learners': len(learners),
               'answered_questions': len(rows), 'network_answers': sum(r['gru'] is not None for r in rows),
               'network_abstentions': abstentions, 'reference_answers': sum(r['elo'] is not None for r in rows),
               'comparison': compare(rows, 'session'),
               'inference': {'median_ms_ensemble': float(np.median(timings) * 1000),
                             'p95_ms_ensemble': float(np.quantile(timings, .95) * 1000),
                             'parameters_per_member': [int(cfg['parameters']) for _, cfg in state['members']],
                             'weights_bytes': sum((dl_shadow.MODEL_ROOT / n / 'model.pt').stat().st_size for n in dl_shadow.MEMBERS),
                             'training_seconds_per_member': [cfg.get('train_seconds') for _, cfg in state['members']]},
               'reading': 'Une seule personne (ou très peu) : aucune validation ni invalidation du réseau, aucune décision produit.'}
    out_dir.mkdir(parents=True, exist_ok=True)
    write(out_dir / 'replay-summary.json', summary)
    with open(out_dir / 'replay-predictions.csv', 'w', newline='', encoding='utf-8') as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader(); writer.writerows(rows)
    print(json.dumps(summary, ensure_ascii=False, indent=1))


def simulation(out_dir):
    source = dl_shadow.MODEL_ROOT.parent / 'results' / 'A1-crossfit-questions.json.gz'
    with gzip.open(source, 'rt', encoding='utf-8') as handle:
        rows = json.load(handle)
    # Profiles are fixed here from the question's own context, never from the results.
    profiles = {
        'tous': lambda r: True,
        'nouvel_apprenant (moins de 20 reponses)': lambda r: r['n_prior'] < 20,
        'historique_long (150 reponses ou plus)': lambda r: r['n_prior'] >= 150,
        'apprenant_irregulier': lambda r: r['family'] == 'irregulier',
        'difficultes_persistantes': lambda r: r['family'] == 'en_difficulte',
        'progression_rapide (debutant motive)': lambda r: r['family'] == 'debutant_motive',
        'exercices_complexes (niveau 3 ou plus)': lambda r: r['level'] >= 3,
        'reprise_apres_inactivite (3 jours ou plus)': lambda r: (r['gap_days'] or 0) >= 3,
    }
    out = {'schema': 'declic-simulation-multimetric-v1', 'source': source.name, 'synthetic': True,
           'questions': len(rows), 'learners': len({r['learner'] for r in rows}),
           'profiles': {name: compare([r for r in rows if keep(r)], 'learner') for name, keep in profiles.items()}}
    by_skill = sorted({r['skill'] for r in rows})
    out['skills'] = {s: compare([r for r in rows if r['skill'] == s], 'learner') for s in by_skill}
    out['difficulty_tuned_threshold'] = difficulty_with_tuned_threshold(rows)
    out_dir.mkdir(parents=True, exist_ok=True)
    write(out_dir / 'simulation-multimetric.json', out)
    for name, block in out['profiles'].items():
        if block['n']:
            d = block['elo_minus_gru']['log_loss']
            print(f"{name:48s} n={block['n']:6d} ll gru={block['metrics']['gru']['log_loss']:.4f} "
                  f"elo={block['metrics']['elo']['log_loss']:.4f} diff={d['point']:+.4f} [{d['ci95'][0]:+.4f}, {d['ci95'][1]:+.4f}]")


if __name__ == '__main__':
    if len(sys.argv) == 4 and sys.argv[1] == 'replay':
        replay(sys.argv[2], Path(sys.argv[3]))
    elif len(sys.argv) == 3 and sys.argv[1] == 'simulation':
        simulation(Path(sys.argv[2]))
    else:
        raise SystemExit(__doc__)
