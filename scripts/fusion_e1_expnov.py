"""E1: do coordination-type timing measures carry a real pedagogical signal?

Protocol written before computation: outputs/fusion-final/master/09-RESULTATS-SCIENTIFIQUES/E1-PROTOCOLE-PREENREGISTRE.md
Data: Expert and Novice Evaluations of Piano Performances (Zenodo 8392772, CC BY-NC-SA 4.0):
evaluation_data_anonymous.csv, self-identified_skill_levels.txt, Scores.zip and the alignment .txt files.

usage: python scripts/fusion_e1_expnov.py <data_dir> <out_dir>
"""
import csv, json, re, sys, zipfile
from fractions import Fraction
from pathlib import Path
import xml.etree.ElementTree as ET

import numpy as np

SEED = 20261208
TOL_MS = 80.0


def key(name):
    return re.sub(r'[^a-z]', '', name.lower())


def read_alignment(path):
    pos, t = [], []
    for line in path.read_text(encoding='utf-8').splitlines():
        if not line.strip():
            continue
        p, s = line.split('\t')
        m, f = p.split('+')
        pos.append(int(m) - 1 + float(Fraction(f)))
        t.append(float(s))
    return np.array(pos), np.array(t)


def timing_features(pos, t):
    """Deviations from a local tempo fitted on +/- 2 measures, the current position excluded (no self-fit)."""
    res = []
    for i in range(len(pos)):
        m = (np.abs(pos - pos[i]) <= 2.0) & (np.arange(len(pos)) != i)
        if m.sum() < 3:
            continue
        a, b = np.polyfit(pos[m], t[m], 1)
        res.append((t[i] - (a * pos[i] + b)) * 1000.0)
    res = np.array(res)
    slope = np.polyfit(pos, t, 1)[0]
    half = len(pos) // 2
    s1 = np.polyfit(pos[:half], t[:half], 1)[0]; s2 = np.polyfit(pos[half:], t[half:], 1)[0]
    return {
        'C_median_abs_ms': float(np.median(np.abs(res))),
        'C_iqr_ms': float(np.subtract(*np.percentile(res, [75, 25]))),
        'C_within_80ms': float(np.mean(np.abs(res) <= TOL_MS)),
        'C_note_to_note_ms': float(np.median(np.abs(np.diff(res)))),
        'C_tempo_drift': float((s2 - s1) / slope),
        '_tempo_s_per_measure': float(slope), '_n_positions': int(len(pos)),
    }


def score_features(xml_bytes):
    root = ET.fromstring(xml_bytes)
    parts = root.findall('part')
    measures = max(len(p.findall('measure')) for p in parts)
    notes = [n for n in root.iter('note') if n.find('rest') is None]
    chord = sum(1 for n in notes if n.find('chord') is not None)
    steps = {'C': 0, 'D': 2, 'E': 4, 'F': 5, 'G': 7, 'A': 9, 'B': 11}
    midi = []
    for n in notes:
        p = n.find('pitch')
        if p is not None:
            alter = float(p.findtext('alter') or 0)
            midi.append(12 * (int(p.findtext('octave')) + 1) + steps[p.findtext('step')] + alter)
    return {'S_notes_per_measure': len(notes) / measures, 'S_chord_fraction': chord / max(len(notes), 1),
            'S_pitch_range': float(max(midi) - min(midi)), 'S_parts': float(len(parts)), 'S_measures': float(measures)}


def read_scores(zpath):
    out = {}
    with zipfile.ZipFile(zpath) as z:
        for name in z.namelist():
            if name.endswith('.mxl') and '__MACOSX' not in name:
                with zipfile.ZipFile(__import__('io').BytesIO(z.read(name))) as m:
                    inner = [x for x in m.namelist() if x.endswith('.xml') and not x.startswith('META-INF')][0]
                    out[key(Path(name).stem)] = score_features(m.read(inner))
    return out


def ridge_fit_predict(Xtr, ytr, Xte, alpha=1.0):
    mu, sd = Xtr.mean(0), Xtr.std(0); sd[sd == 0] = 1
    A, B = (Xtr - mu) / sd, (Xte - mu) / sd
    A1 = np.c_[np.ones(len(A)), A]; B1 = np.c_[np.ones(len(B)), B]
    I = np.eye(A1.shape[1]); I[0, 0] = 0
    w = np.linalg.solve(A1.T @ A1 + alpha * I, A1.T @ ytr)
    return B1 @ w


def spearman(a, b):
    ra = np.argsort(np.argsort(a)); rb = np.argsort(np.argsort(b))
    return float(np.corrcoef(ra, rb)[0, 1])


def main(data, out):
    data, out = Path(data), Path(out); out.mkdir(parents=True, exist_ok=True)
    scores = read_scores(data / 'expnov_scores.zip')
    skill = {}
    for line in (data / 'expnov_skill.txt').read_text(encoding='utf-8').splitlines()[1:]:
        if line.strip():
            pid, lvl = line.split('\t'); skill[pid.strip()] = {'Beginner': 0, 'Intermediate': 1, 'Advanced': 2}[lvl.strip()]
    rows = []
    for r in csv.DictReader(open(data / 'expnov_eval.csv', encoding='utf-8')):
        k = key(r['Piece_name'])
        f = data / 'expnov' / f"{[n for n in scores if n == k][0] if k in scores else k}.txt"
        stem = next(p for p in (data / 'expnov').glob('*.txt') if key(p.stem.split('.')[0]) == k).stem.split('.')[0]
        f = data / 'expnov' / f"{stem}.{int(r['Recording_number']):03d}.txt"
        if not f.exists():
            raise FileNotFoundError(f)
        pos, t = read_alignment(f)
        ratings = [float(r[f'Instructor{i}_rating']) for i in range(1, 5) if r[f'Instructor{i}_rating'].strip()]
        rows.append({'piece': k, 'recording': int(r['Recording_number']), 'player': r['Player_id'],
                     'instructor_mean': float(np.mean(ratings)), 'n_instructors': len(ratings),
                     'skill': skill[r['Player_id']], **scores[k], **timing_features(pos, t)})
    # piece-normalised drift is already relative; C features are per performance.
    S = [c for c in rows[0] if c.startswith('S_')]; C = [c for c in rows[0] if c.startswith('C_')]
    y = np.array([r['instructor_mean'] for r in rows]); players = np.array([r['player'] for r in rows])
    sets = {'S': S, 'C': C, 'S+C': S + C}
    preds = {m: np.zeros(len(rows)) for m in ['mean', 'S', 'C', 'S+C', 'RF S+C']}
    try:
        from sklearn.ensemble import RandomForestRegressor
    except Exception:
        RandomForestRegressor = None
    for p in np.unique(players):
        te = players == p; tr = ~te
        preds['mean'][te] = y[tr].mean()
        for name, cols in sets.items():
            X = np.array([[r[c] for c in cols] for r in rows])
            preds[name][te] = ridge_fit_predict(X[tr], y[tr], X[te])
        if RandomForestRegressor:
            X = np.array([[r[c] for c in S + C] for r in rows])
            rf = RandomForestRegressor(n_estimators=300, min_samples_leaf=3, random_state=SEED).fit(X[tr], y[tr])
            preds['RF S+C'][te] = rf.predict(X[te])
    if not RandomForestRegressor:
        preds.pop('RF S+C')
    metrics = {m: {'MAE': float(np.mean(np.abs(v - y))), 'spearman': spearman(v, y)} for m, v in preds.items()}
    rng = np.random.default_rng(SEED); up = np.unique(players); diffs = []
    err_s = np.abs(preds['S'] - y); err_sc = np.abs(preds['S+C'] - y)
    for _ in range(2000):
        pick = rng.choice(up, len(up), replace=True)
        idx = np.concatenate([np.where(players == q)[0] for q in pick])
        diffs.append(err_s[idx].mean() - err_sc[idx].mean())
    lo, hi = np.percentile(diffs, [2.5, 97.5])
    corr = {c: spearman(np.array([r[c] for r in rows]), y) for c in C}
    corr_within = {}
    for c in C:  # within-piece association: ranks inside each piece, pooled
        a, b = [], []
        for k in {r['piece'] for r in rows}:
            sub = [r for r in rows if r['piece'] == k]
            if len(sub) >= 4:
                xs = np.array([r[c] for r in sub]); ys = np.array([r['instructor_mean'] for r in sub])
                a += list((np.argsort(np.argsort(xs)) / (len(sub) - 1))); b += list((np.argsort(np.argsort(ys)) / (len(sub) - 1)))
        corr_within[c] = float(np.corrcoef(a, b)[0, 1])
    skill_corr = {c: spearman(np.array([r[c] for r in rows]), np.array([r['skill'] for r in rows])) for c in C}
    decision = 'C informatif' if (metrics['S+C']['MAE'] < metrics['S']['MAE'] and lo > 0) else 'C non démontré'
    summary = {'n_performances': len(rows), 'n_players': int(len(up)), 'n_pieces': len(scores),
               'target': 'mean of instructor ratings', 'rating_range': [float(y.min()), float(y.max())],
               'metrics_leave_one_player_out': metrics,
               'MAE_S_minus_SC': {'mean': float(np.mean(diffs)), 'ci95': [float(lo), float(hi)]},
               'spearman_feature_vs_rating_pooled': corr, 'spearman_feature_vs_rating_within_piece': corr_within,
               'spearman_feature_vs_self_skill': skill_corr, 'decision_rule_result': decision, 'seed': SEED,
               'note': 'Piano polyphony: colleague coordination model NOT applied; C computed from author-provided alignments.'}
    (out / 'e1-summary.json').write_text(json.dumps(summary, indent=1, ensure_ascii=False), encoding='utf-8')
    with open(out / 'e1-predictions.csv', 'w', newline='', encoding='utf-8') as fh:
        w = csv.writer(fh); cols = ['piece', 'recording', 'player', 'instructor_mean', 'skill'] + S + C
        w.writerow(cols + [f'pred_{m}' for m in preds])
        for i, r in enumerate(rows):
            w.writerow([r[c] for c in cols] + [round(float(preds[m][i]), 4) for m in preds])
    print(json.dumps(summary, indent=1, ensure_ascii=False))


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
