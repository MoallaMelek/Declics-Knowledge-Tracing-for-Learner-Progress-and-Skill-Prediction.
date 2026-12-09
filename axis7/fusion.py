"""declic-fusion-v1: one pedagogical report from score, coordination, take history, Pupitre history and both estimators.

Explicit rules, NOT a trained network: no dataset links a learner's history, a score and the learner's own audio
(see the fusion dossier). Each modality contributes a different kind of evidence; nothing adds a probability to a
timing error:
* score (S)        -> which notes are demanding (fast notes, leaps, re-entries after a rest);
* coordination (C) -> where the timing actually went wrong (colleague's network, unchanged);
* S x C            -> whether errors concentrate on one demanding category (a localised weakness);
* take history (H) -> whether this score is improving across the learner's earlier attempts only;
* Pupitre history  -> current level and the two estimators (formula, experimental network) for the suggested
                      exercise, computed from answers strictly before the analysis.
The report never changes mastery, sessions or advice. Thresholds come from the coordination model's own measured
error (25 ms mean absolute error on the colleague's validation) and its 80 ms tolerance; E1 (83 real piano
performances, 21 players) only supports the direction "more regular timing <-> better teacher ratings".
"""
from __future__ import annotations

import json
import logging
import statistics

from . import dl_shadow
from . import multimodal_predictor as mmp
from . import learning
from . import learning_catalog as cat
from . import learning_model as lm

VERSION = 'declic-fusion-v1'
MODEL_ERROR_MS = 25.0       # mean absolute error of the coordination network on its own validation
TOLERANCE_MS = 80.0
MIN_NOTES = 8
MIN_GROUP = 4
CATEGORIES = {
    'rapides': ('notes rapides', 'les notes plus serrées que la moyenne du passage'),
    'sauts': ('sauts', 'les notes atteintes par un saut d’une quarte ou plus'),
    'reprises': ('reprises', 'les notes qui suivent un silence ou une note longue'),
}
# Which Pupitre exercise trains each weakness. A pedagogical hypothesis, stated as such in the interface.
TARGET = {'regularite': 'pulsation', 'avance': 'pulsation', 'retard': 'pulsation', 'reprises': 'pulsation',
          'rapides': 'rythme-echo', 'sauts': 'intervalles'}
VALIDATION = ('Règles explicites, pas un réseau entraîné. Aucune base publique ne réunit l’historique d’un élève, '
              'sa partition et son propre enregistrement : une fusion apprise ne peut être ni entraînée ni validée. '
              'Sur 83 interprétations réelles de piano (21 pianistes, E1), une exécution plus régulière va avec de '
              'meilleures notes des enseignants (effet modeste). Les seuils ne sont pas validés sur des élèves de DÉCLIC.')


def _pct(x):
    return f'{round(100 * x)} %'


def _ms(x):
    return f'{x:+.0f} ms'.replace('-', '\u2212')


def score_profile(notes):
    """Per-note demands read from the reference alone (no timing outcome used)."""
    times = [n['expected_s'] for n in notes]
    iois = [b - a for a, b in zip(times, times[1:])]
    med = statistics.median(iois) if iois else None
    tags = []
    for i, n in enumerate(notes):
        t = set()
        if i == 0:
            t.add('reprises')
        else:
            ioi = iois[i - 1]
            if med and ioi <= 0.6 * med:
                t.add('rapides')
            if med and ioi >= 2.0 * med:
                t.add('reprises')
            if abs(n['midi'] - notes[i - 1]['midi']) >= 5:
                t.add('sauts')
        tags.append(t)
    span = times[-1] - times[0] if len(times) > 1 else 0.0
    counts = {c: sum(c in t for t in tags) for c in CATEGORIES}
    return tags, {'notes': len(notes), 'notes_per_second': round((len(notes) - 1) / span, 2) if span > 0 else None,
                  'median_gap_s': round(med, 3) if med else None, 'range_semitones': max(n['midi'] for n in notes) - min(n['midi'] for n in notes),
                  'demanding': counts}


def cross(notes, tags):
    """Mean |offset| of each demanding category against the other notes; flagged only beyond the model's error."""
    out = []
    for c, (label, what) in CATEGORIES.items():
        inside = [abs(n['offset_ms']) for n, t in zip(notes, tags) if c in t]
        rest = [abs(n['offset_ms']) for n, t in zip(notes, tags) if c not in t]
        entry = {'category': c, 'label': label, 'notes': len(inside), 'mean_abs_ms': None, 'others_mean_abs_ms': None,
                 'flag': False, 'reason': None}
        if len(inside) < MIN_GROUP or len(rest) < MIN_GROUP:
            entry['reason'] = f'moins de {MIN_GROUP} notes de chaque côté'
        else:
            a, b = sum(inside) / len(inside), sum(rest) / len(rest)
            entry.update(mean_abs_ms=round(a, 1), others_mean_abs_ms=round(b, 1))
            entry['flag'] = a - b >= MODEL_ERROR_MS and a >= 1.5 * b
            entry['reason'] = ('écart plus grand que l’erreur du réseau (25 ms)' if entry['flag']
                               else 'différence dans la marge d’erreur du réseau')
        out.append(entry)
    return out


def _target_level(history, exercise):
    ex = next(e for e in cat.EXERCISES if e['id'] == exercise)
    status = learning.mastery(history)
    for lv in ex['levels']:
        e = status[(exercise, lv['level'])]
        if e['status'] != 'maitrise' and not e.get('covered_by'):
            return ex, lv['level'], e
    lv = ex['levels'][-1]['level']
    return ex, lv, status[(exercise, lv)]


def multimodal_for(exercise, level, skill, history, cutoff, analyses, current_id):
    """Neural fusion: MultimodalGRU for the recommended exercise, with the learner's own GraphNet results up to and including
    this analysis (the exercise would be asked after it), and the same estimate WITHOUT this analysis, to show its effect.
    The stimulus of a question not yet drawn does not exist: that modality stays unavailable (trained mask)."""
    from datetime import datetime, timedelta
    target = {'exercise': exercise, 'level': level, 'skill': skill, 'served': None,
              'created_at': (datetime.fromisoformat(cutoff) + timedelta(seconds=1)).isoformat()}
    try:
        with_c = mmp.estimate(history, target, analyses or [])
        without = mmp.estimate(history, target, [a for a in (analyses or []) if a['id'] != current_id])
    except Exception:
        return {'status': 'error', 'reason': 'erreur'}
    out = {k: with_c.get(k) for k in ('status', 'reason', 'p', 'members', 'modalities', 'model', 'latency_ms')}
    out['explanation'] = mmp.REASONS.get(with_c.get('reason'))
    out['without_this_analysis'] = without.get('p')
    return out


def recommendation(code, history, cutoff, analyses=None, current_id=None):
    exercise = TARGET[code]
    ex, level, state = _target_level(history, exercise)
    try:
        formula = lm.predict(history, ex['skill'], exercise, level, None)
    except Exception:
        formula = {'status': 'error'}
    try:
        neural = dl_shadow.estimate(history, exercise, level, ex['skill'], None, cutoff, wait=True)
    except Exception:
        neural = {'status': 'error', 'reason': 'erreur'}
    multimodal = multimodal_for(exercise, level, ex['skill'], history, cutoff, analyses, current_id)
    return {'exercise': exercise, 'title': ex['title'], 'level': level, 'level_status': state['status'], 'multimodal': multimodal,
            'href': f'/web/seance.html?exercise={exercise}&level={level}',
            'formula': {'status': formula.get('status'), 'p': formula.get('p'), 'model': lm.MODEL_ID,
                        'explanation': None if formula.get('p') is not None else 'pas encore assez de réponses à cet exercice'},
            'neural': {'status': neural.get('status'), 'p': neural.get('p'), 'p_min': neural.get('p_min'),
                       'p_max': neural.get('p_max'), 'reason': neural.get('reason'),
                       'explanation': dl_shadow.REASONS.get(neural.get('reason')), 'model': neural.get('model')},
            'history_answers': len(history)}


def build(analysis, previous, history, analyses=None):
    """analysis: the stored analysis (notes, summary, reference, created_at); previous: earlier analyses of the same
    reference by the same learner (created strictly before); history: Pupitre answers strictly before it."""
    cutoff = analysis['created_at']
    assert all(p['created_at'] < cutoff for p in previous), 'future take in history'
    assert all(h['answered_at'] < cutoff for h in history), 'future answer in history'
    notes = sorted(analysis['notes'], key=lambda n: n['expected_s'])
    s = analysis['summary']
    ref = analysis['reference']
    modalities = {
        'partition': {'status': 'utilisée', 'source': 'partition MusicXML/MIDI lue par le lecteur symbolique' if ref.get('kind') == 'partition'
                      else 'liste de notes saisie (pas de partition)'},
        'coordination': {'status': 'utilisée', 'source': 'réseau GraphNet du collègue, poids inchangés', 'notes': s.get('notes')},
        'essais_precedents': {'status': 'utilisés' if previous else 'absents', 'count': len(previous)},
        'historique_pupitre': {'status': 'utilisé' if history else 'absent', 'answers': len(history)},
        'partition_optique': {'status': 'absente', 'source': 'OMR optique bloqué : aucune image de partition n’est lue'},
    }
    report = {'version': VERSION, 'kind': 'règles explicites (non entraînées)', 'analysis_id': analysis['id'],
              'learner': analysis['learner'], 'cutoff': cutoff, 'modalities': modalities, 'findings': [],
              'focus': None, 'recommendation': None, 'trend': None, 'score': None, 'cross': [],
              'validation': VALIDATION, 'effect': 'Ne change ni ta maîtrise, ni tes séances, ni les conseils.'}
    if s.get('alignment_suspect'):
        report['focus'] = {'code': 'abstention', 'label': 'Pas de bilan',
                           'explanation': 'Les décalages sont si grands que la partition et l’enregistrement ne sont sans doute pas alignés '
                                          '(instant de départ ou tempo). Corrige-les et relance : aucun conseil plutôt qu’un faux conseil.'}
        modalities['coordination']['status'] = 'écartée (alignement douteux)'
        return report
    if len(notes) < MIN_NOTES:
        report['focus'] = {'code': 'abstention', 'label': 'Pas de bilan',
                           'explanation': f'Seulement {len(notes)} notes analysées : il en faut au moins {MIN_NOTES} pour comparer des passages.'}
        return report
    tags, profile = score_profile(notes)
    report['score'] = profile
    report['cross'] = cross(notes, tags)
    findings = []
    med = s['median_offset_ms']
    side = sum(1 for n in notes if (n['offset_ms'] > 0) == (med > 0)) / len(notes)
    if abs(med) >= 2 * MODEL_ERROR_MS and side >= 0.6:
        code = 'retard' if med > 0 else 'avance'
        findings.append({'code': code, 'label': 'En retard sur la partition' if med > 0 else 'En avance sur la partition',
                         'evidence': f'écart médian {_ms(med)}, {_pct(side)} des notes du même côté', 'source': ['coordination']})
    if s['within_tolerance'] < 0.7 or s['dispersion_ms'] > 60:
        findings.append({'code': 'regularite', 'label': 'Exécution irrégulière',
                         'evidence': f"{_pct(s['within_tolerance'])} des notes à moins de 80 ms, dispersion {s['dispersion_ms']:.0f} ms",
                         'source': ['coordination', 'E1 : la régularité va avec le jugement des enseignants']})
    for c in sorted((c for c in report['cross'] if c['flag']), key=lambda c: c['others_mean_abs_ms'] - c['mean_abs_ms']):
        findings.append({'code': c['category'], 'label': f"Difficulté sur les {c['label']}",
                         'evidence': f"{c['mean_abs_ms']:.0f} ms d’écart moyen sur {c['notes']} {c['label']}, contre "
                                     f"{c['others_mean_abs_ms']:.0f} ms ailleurs",
                         'source': ['partition', 'coordination']})
    report['findings'] = findings
    if previous:
        last = previous[-1]['summary']
        delta = s['mean_absolute_offset_ms'] - last['mean_absolute_offset_ms']
        verdict = 'progrès' if delta <= -MODEL_ERROR_MS else 'recul' if delta >= MODEL_ERROR_MS else 'stable'
        report['trend'] = {'verdict': verdict, 'previous_attempt': previous[-1]['attempt'], 'delta_mean_abs_ms': round(delta, 1),
                           'series': [{'attempt': p['attempt'], 'mean_abs_ms': p['summary']['mean_absolute_offset_ms'],
                                       'within_tolerance': p['summary']['within_tolerance']} for p in previous],
                           'rule': 'variation retenue au-delà de 25 ms, l’erreur moyenne du réseau'}
    # Priority: a localised weakness is the most specific advice, then a systematic shift, then irregularity.
    order = ['sauts', 'rapides', 'reprises', 'retard', 'avance', 'regularite']
    chosen = next((f for code in order for f in findings if f['code'] == code), None)
    if chosen is None:
        report['focus'] = {'code': 'solide', 'label': 'Rien de net à travailler sur cet essai',
                           'explanation': 'Les écarts restent dans la marge d’erreur du réseau. Passe à un passage plus difficile.'}
    else:
        report['focus'] = {'code': chosen['code'], 'label': chosen['label'], 'explanation': chosen['evidence'],
                           'sources': chosen['source']}
        report['recommendation'] = recommendation(chosen['code'], history, cutoff, analyses, analysis['id'])
        report['recommendation']['why'] = ('Hypothèse pédagogique : cet exercice de Pupitre travaille la même compétence. '
                                           'Elle n’est pas validée par une étude.')
    return report


def _analysis(row):
    return {'id': row['id'], 'learner': row['learner'], 'created_at': row['created_at'], 'attempt': row['attempt'],
            'notes': json.loads(row['notes']), 'summary': json.loads(row['summary']), 'reference': json.loads(row['reference'])}


def compute(conn, row):
    previous = [_analysis(r) for r in conn.execute(
        'SELECT * FROM coordination_analyses WHERE learner=? AND reference_sha256=? AND created_at<? ORDER BY created_at',
        (row['learner'], row['reference_sha256'], row['created_at']))]
    history = learning._history(conn, row['learner'], before=row['created_at'])
    analyses = [a for a in learning.mm_analyses(conn, row['learner']) if a['at'] <= row['created_at']]
    return build(_analysis(row), previous, history, analyses)


def record(analysis_id):
    """Compute and store the report of one analysis. Never blocks or alters the analysis itself."""
    try:
        with learning.connect(write=True) as conn:
            row = conn.execute('SELECT * FROM coordination_analyses WHERE id=?', (analysis_id,)).fetchone()
            if row is None:
                return None
            report = compute(conn, row)
            report['computed_at'] = learning._iso(learning._now())
            conn.execute('INSERT OR REPLACE INTO fusion_reports(analysis_id,learner,computed_at,cutoff,version,report) VALUES(?,?,?,?,?,?)',
                         (analysis_id, row['learner'], report['computed_at'], row['created_at'], VERSION,
                          json.dumps(report, ensure_ascii=False)))
            return report
    except Exception:
        logging.getLogger(__name__).warning('Bilan croisé non enregistré', exc_info=True)
        return None


def stored(conn, analysis_id):
    r = conn.execute('SELECT report FROM fusion_reports WHERE analysis_id=?', (analysis_id,)).fetchone()
    return json.loads(r['report']) if r else None
