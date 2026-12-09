"""Reproduce the exported Kaggle test predictions of MultimodalGRU (seeds 42 and 83) with axis7.multimodal_predictor,
from the exported observable rows (observations.csv.gz), then evaluate the 2-seed ensemble on the whole test split.
usage: python -X utf8 scripts/reproduce_multimodal_kaggle.py runtime/multimodal-gru-repro OUT.json"""
import json, sys, time
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from axis7 import multimodal_predictor as mm  # noqa: E402
from sklearn.metrics import log_loss, brier_score_loss, roc_auc_score, accuracy_score, balanced_accuracy_score, f1_score  # noqa: E402

src, out = Path(sys.argv[1]), Path(sys.argv[2])
st = mm.load(); assert st['status'] == 'ready', st
test = json.loads((src / 'splits.json').read_text())['test']
obs = pd.read_csv(src / 'observations.csv.gz')
obs = obs[obs.learner.isin(test)].sort_values(['learner', 't'])
SC = [c for c in obs.columns if c.startswith('score_')]; CO = ['coord_' + n for n in mm._COORD]
preds = {s: pd.read_csv(src / f'predictions_seed_{s}.csv.gz') for s in (42, 83)}


def rows_of(g):
    return [{'key': r.key, 'exercise': r.exercise, 'level': int(r.level), 'cents': None if pd.isna(r.cents) else float(r.cents),
             'k': int(r.k), 'y': int(r.y), 'gap': float(r.gap), 'skill_gap': float(r.skill_gap), 'frequency': float(r.frequency),
             'score': np.array([getattr(r, c) for c in SC], np.float32), 'coord': np.array([getattr(r, c) for c in CO], np.float32)}
            for r in g.itertuples()]


report = {'learners': len(test), 'per_seed': {}, 'ensemble': None}
ours = {42: [], 83: []}; ys = []; t0 = time.perf_counter()
for lid, g in obs.groupby('learner', sort=False):
    rows = rows_of(g)
    for s, m in zip((42, 83), st['members']):
        ours[s].append(pd.DataFrame({'learner': lid, 't': g.t.values, 'ours': mm.all_positions(rows, m)}))
    ys.append(g[['learner', 't', 'y']])
seconds = time.perf_counter() - t0
y = pd.concat(ys)
for s in (42, 83):
    o = pd.concat(ours[s]).merge(preds[s][['learner', 't', 'MultimodalGRU']], on=['learner', 't'])
    d = (o.ours - o.MultimodalGRU).abs()
    report['per_seed'][s] = {'compared': int(len(o)), 'max_abs_diff': float(d.max()), 'mean_abs_diff': float(d.mean()),
                             'logloss_ours': float(log_loss(o.merge(y, on=['learner', 't']).y, o.ours)),
                             'logloss_exported': float(log_loss(o.merge(y, on=['learner', 't']).y, o.MultimodalGRU))}
e = pd.concat(ours[42]).merge(pd.concat(ours[83]), on=['learner', 't'], suffixes=('_42', '_83')).merge(y, on=['learner', 't'])
p = (e.ours_42 + e.ours_83) / 2
bins = np.clip((p * 10).astype(int), 0, 9)
ece = float(sum(abs(p[bins == b].mean() - e.y[bins == b].mean()) * (bins == b).mean() for b in range(10) if (bins == b).any()))
report['ensemble'] = {'n': int(len(e)), 'logloss': float(log_loss(e.y, p)), 'brier': float(brier_score_loss(e.y, p)),
                      'auc': float(roc_auc_score(e.y, p)), 'accuracy': float(accuracy_score(e.y, p >= .5)),
                      'balanced_accuracy': float(balanced_accuracy_score(e.y, p >= .5)), 'f1': float(f1_score(e.y, p >= .5)), 'ece': ece,
                      'note': 'moyenne des probabilités des deux initialisations, évaluée directement (pas la moyenne des métriques)'}
report['cpu_seconds_all_test_sequences'] = round(seconds, 2)
out.write_text(json.dumps(report, indent=2), encoding='utf-8')
print(json.dumps(report, indent=2))
