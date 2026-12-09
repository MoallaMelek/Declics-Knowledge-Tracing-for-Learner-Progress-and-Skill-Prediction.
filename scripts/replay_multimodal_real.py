"""Read-only replay of a real Pupitre history (COPY of the database): Elo (stored before each answer), EnhancedGRU
(stored before each answer, when it answered) and MultimodalGRU (computed now, causally: each prediction uses only
earlier answers, earlier GraphNet analyses and the question's own stimulus).
usage: python -X utf8 scripts/replay_multimodal_real.py runtime/learning.sqlite OUT.json [learner_id]"""
import json, sqlite3, sys, tempfile, time
from collections import defaultdict
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from axis7 import multimodal_predictor as mm  # noqa: E402

src, out = Path(sys.argv[1]), Path(sys.argv[2])
copy = Path(tempfile.mkdtemp()) / 'copy.sqlite'
s = sqlite3.connect(f'file:{src}?mode=ro', uri=True); d = sqlite3.connect(copy); s.backup(d); s.close(); d.close()
c = sqlite3.connect(copy); c.row_factory = sqlite3.Row
lid = sys.argv[3] if len(sys.argv) > 3 else c.execute('SELECT learner FROM items WHERE answered_at IS NOT NULL GROUP BY learner ORDER BY COUNT(*) DESC LIMIT 1').fetchone()[0]
items = c.execute('''SELECT i.*, d.p AS gru_p, d.status AS gru_status FROM items i LEFT JOIN dl_predictions d ON d.item_id=i.id
                     WHERE i.learner=? AND i.answered_at IS NOT NULL ORDER BY i.answered_at, i.seq''', (lid,)).fetchall()
analyses = [{'id': r['id'], 'at': r['created_at'], 'offsets': [n['offset_ms'] for n in json.loads(r['notes'])], 'source': 'individuelle'}
            for r in c.execute('SELECT * FROM coordination_analyses WHERE learner=?', (lid,))]
assert mm.load()['status'] == 'ready'
hist = [{'exercise': r['exercise'], 'level': r['level'], 'skill': r['skill'], 'correct': bool(r['correct']), 'answered_at': r['answered_at'],
         'created_at': r['created_at'], 'served': json.loads(r['served'])} for r in items]
t0 = time.perf_counter()
rows, _ = mm.build_rows(hist[:-1], dict(hist[-1]), analyses) if len(hist) > 1 else ([], None)
# build_rows marks the last item as the target (outcome unused); every position t is predicted from rows < t.
p_mm = np.mean([mm.all_positions(rows, m) for m in mm._state['members']], axis=0)
seconds = time.perf_counter() - t0
y = np.array([int(r['correct']) for r in items])
elo = np.array([json.loads(r['prediction']).get('p') if json.loads(r['prediction']).get('status') == 'ok' else np.nan for r in items], float)
gru = np.array([r['gru_p'] if r['gru_status'] == 'ok' else np.nan for r in items], float)
naive = np.array([y[:i].mean() if i else np.nan for i in range(len(y))])


def metrics(p, yy):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    out = {'n': int(len(yy)), 'log_loss': float(-np.mean(yy * np.log(p) + (1 - yy) * np.log(1 - p))),
           'brier': float(np.mean((p - yy) ** 2)), 'mean_p': float(p.mean()), 'observed': float(yy.mean())}
    pos, neg = p[yy == 1], p[yy == 0]
    out['auc'] = float((pos[:, None] > neg[None, :]).mean() + .5 * (pos[:, None] == neg[None, :]).mean()) if len(pos) and len(neg) else None
    b = np.clip((p * 10).astype(int), 0, 9)
    out['ece'] = float(sum(abs(p[b == k].mean() - yy[b == k].mean()) * (b == k).mean() for k in range(10) if (b == k).any()))
    return out


common = ~np.isnan(elo) & ~np.isnan(gru)
rep = {'learner': lid, 'answers': int(len(y)), 'coordination_analyses_of_this_profile': len(analyses),
       'coverage': {'elo': float((~np.isnan(elo)).mean()), 'enhanced_gru': float((~np.isnan(gru)).mean()), 'multimodal_gru': 1.0},
       'common_observations': int(common.sum()), 'all_answers_multimodal': metrics(p_mm, y),
       'common': {name: metrics(arr[common], y[common]) for name, arr in (('elo', elo), ('enhanced_gru', gru), ('multimodal_gru', p_mm), ('naive', np.nan_to_num(naive, nan=.5)))}}
# session bootstrap of the log-loss difference (variability within this one person only)
sess = np.array([r['session'] for r in items])[common]
ll = lambda p, yy: -(yy * np.log(np.clip(p, 1e-6, 1)) + (1 - yy) * np.log(np.clip(1 - p, 1e-6, 1)))
diffs = {}
for other, arr in (('elo', elo), ('enhanced_gru', gru)):
    dl = ll(p_mm[common], y[common]) - ll(arr[common], y[common])
    groups = defaultdict(list)
    for sid, v in zip(sess, dl):
        groups[sid].append(v)
    keys = list(groups); rng = np.random.default_rng(1907); boots = []
    for _ in range(2000):
        pick = rng.choice(len(keys), len(keys))
        vals = np.concatenate([groups[keys[i]] for i in pick]); boots.append(vals.mean())
    diffs[f'multimodal_minus_{other}'] = {'point': float(dl.mean()), 'ci95': [float(np.percentile(boots, 2.5)), float(np.percentile(boots, 97.5))]}
rep['log_loss_differences'] = diffs
both = ~np.isnan(elo)
rep['elo_and_multimodal_common'] = {'n': int(both.sum()), 'elo': metrics(elo[both], y[both]), 'multimodal_gru': metrics(p_mm[both], y[both]),
                                    'naive': metrics(np.nan_to_num(naive, nan=.5)[both], y[both])}
sess_b = np.array([r['session'] for r in items])[both]
dl = ll(p_mm[both], y[both]) - ll(elo[both], y[both]); groups = defaultdict(list)
for sid, v in zip(sess_b, dl):
    groups[sid].append(v)
keys = list(groups); rng = np.random.default_rng(1907); boots = []
for _ in range(2000):
    pick = rng.choice(len(keys), len(keys)); boots.append(np.concatenate([groups[keys[i]] for i in pick]).mean())
rep['elo_and_multimodal_common']['multimodal_minus_elo'] = {'point': float(dl.mean()), 'ci95': [float(np.percentile(boots, 2.5)), float(np.percentile(boots, 97.5))], 'sessions': len(keys)}
by2 = defaultdict(list)
for i, r in enumerate(items):
    if both[i]:
        by2[f"{r['exercise']}@{r['level']}"].append(i)
rep['by_item_elo_mm'] = {k: {'n': len(v), 'observed': float(y[v].mean()), 'elo': float(np.mean(elo[v])), 'multimodal_gru': float(np.mean(p_mm[v]))}
                         for k, v in sorted(by2.items(), key=lambda kv: -len(kv[1])) if len(v) >= 8}
by = defaultdict(list)
for i, r in enumerate(items):
    if common[i]:
        by[f"{r['exercise']}@{r['level']}"].append(i)
rep['by_item'] = {k: {'n': len(v), 'observed': float(y[v].mean()), 'elo': float(np.nanmean(elo[v])), 'enhanced_gru': float(np.nanmean(gru[v])),
                      'multimodal_gru': float(np.mean(p_mm[v]))} for k, v in sorted(by.items(), key=lambda kv: -len(kv[1])) if len(v) >= 8}
by_skill = defaultdict(list)
for i, r in enumerate(items):
    if common[i]:
        by_skill[r['skill']].append(i)
rep['by_skill'] = {k: {name: metrics(arr[v], y[v])['log_loss'] for name, arr in (('elo', elo), ('enhanced_gru', gru), ('multimodal_gru', p_mm))} | {'n': len(v)}
                   for k, v in by_skill.items() if len(v) >= 10}
# Sensitivity: flip the last 5 / 10 answers before the final question
target = dict(hist[-1])
def p_final(h):
    return float(np.mean(mm.forward_rows(mm.build_rows(h, target, analyses)[0])))
base_h = hist[:-1]
sens = {'base': p_final(base_h)}
for kk in (5, 10):
    for val in (True, False):
        h2 = [dict(x) for x in base_h]
        for x in h2[-kk:]:
            x['correct'] = val
        sens[f'last_{kk}_all_{"right" if val else "wrong"}'] = p_final(h2)
rep['sensitivity_final_question'] = {'question': f"{target['exercise']}@{target['level']}", **sens}
rep['cpu_seconds_full_replay'] = round(seconds, 3)
out.write_text(json.dumps(rep, indent=2, ensure_ascii=False), encoding='utf-8')
print(json.dumps({k: rep[k] for k in ('answers', 'common_observations', 'common', 'log_loss_differences', 'sensitivity_final_question')}, indent=1, ensure_ascii=False))
print('intervalles@1:', rep['by_item'].get('intervalles@1'))
print(json.dumps(rep['coverage']), json.dumps({k: v for k, v in rep['elo_and_multimodal_common'].items()}, indent=1))
print(json.dumps(rep['by_item_elo_mm'], indent=0))
