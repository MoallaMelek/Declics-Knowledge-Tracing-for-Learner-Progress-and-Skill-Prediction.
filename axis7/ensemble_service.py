"""Jouer ensemble: synchronisation of the members of one ensemble, from the colleague's coordination network.

Original contribution (decliccoordination-agent.ipynb): GraphNet estimates, for each expected note of ONE track, the
offset between the played onset and the expected instant (note level), from which the notebook derived "musicien bon"
(>= 80 % of notes within 80 ms) and "équipe synchronisée" (two good musicians whose median offsets differ by <= 80 ms).
Its team metric paired windows on (piece, t0) only, so musicians from different perturbation scenarios were compared.

Here, one submission is one session: the tracks of the same take, sent together, analysed against ONE common time
reference (the whole score mapped once to the recordings' clock: same tempo, same origin for every part). No track is
realigned on its own, so a delay shared by everyone stays visible as a delay against the score, while the offsets
BETWEEN musicians are measured on attacks the score writes at the same position (same quarter-note position), never
by note index. The network and its weights are those of axis7.coordination_service (hash-verified), unchanged.
"""
from __future__ import annotations

import hashlib
import json
import math
import statistics
import uuid
from collections import defaultdict
from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from . import coordination_service as coord
from . import fusion
from . import learning
from .data import ROOT

router = APIRouter(prefix='/api/ensemble', tags=['Jouer ensemble'])

SCHEMA = 'declic-ensemble-v1'
MIN_MEMBERS, MAX_MEMBERS = 2, 4
TOLERANCE_MS = coord.TOLERANCE_MS            # 80 ms, TOL_MS of the original training configuration
MODEL_ERROR_MS = fusion.MODEL_ERROR_MS       # 25 ms, mean absolute error of the network on its validation
TEAM_SPREAD_MS = 80.0                        # TEAM_SPREAD of the original notebook
GOOD_FRACTION = 0.8                          # SEUIL of the original notebook ("musicien bon")
MIN_COMMON = 6                               # LOCAL_MIN_PAIRS of the original notebook
SAME_TAKE_SECONDS = 1.0                      # tracks of one take have (almost) the same length
# Relative offsets subtract two network outputs: about sqrt(2) x 25 ms of error. A difference is reported only beyond
# twice the network's error, on most of the comparable attacks (same rule as the individual cross report).
SIGNIFICANT_MS = 2 * MODEL_ERROR_MS
FORMULAS = {
    'common_attack': 'notes de parties différentes écrites à la même position dans la partition (même temps, à 1e-6 noire près)',
    'spread_ms': 'étendue d’une attaque commune = décalage maximal − décalage minimal parmi les musiciens qui la jouent',
    'pairwise_ms': '|décalage A − décalage B| pour chaque paire de musiciens présents sur l’attaque',
    'group_offset_ms': 'médiane, sur les attaques communes, de la moyenne des décalages : retard (+) ou avance (−) commune sur la partition',
    'relative_ms': 'pour un musicien : médiane de (son décalage − décalage médian de l’attaque) sur les attaques communes ; '
                   'en duo, l’écart est symétrique : on dit seulement qui joue après l’autre',
    'within_tolerance': f'part des attaques communes dont l’étendue est ≤ {TOLERANCE_MS} ms',
    'team_criterion': f'critère du notebook original, par paire : deux musiciens « bons » (≥ {int(GOOD_FRACTION * 100)} % de notes à ≤ {TOLERANCE_MS} ms) '
                      f'dont les décalages médians diffèrent de ≤ {int(TEAM_SPREAD_MS)} ms, appliqué à une seule session',
    'significance': f'une différence entre musiciens n’est signalée qu’au-delà de {int(SIGNIFICANT_MS)} ms (2 × l’erreur moyenne du réseau) '
                    'et sur au moins 60 % des attaques communes',
}
VALIDATION = ('Expérimental. Le réseau est celui de la collègue (erreur moyenne par note sur sa validation : 25 ms ; par taille '
              'd’ensemble : duo 33,7 ms, trio 33,0 ms, quatuor 26,8 ms). L’agrégation collective (attaques communes, étendue, '
              'retard commun) est un calcul explicite sur ces sorties, pas un modèle entraîné ni validé sur des ensembles d’élèves.')


def _ensure(conn):
    conn.executescript('''
      CREATE TABLE IF NOT EXISTS ensemble_analyses(id TEXT PRIMARY KEY,
        owner TEXT NOT NULL REFERENCES learners(id) ON DELETE CASCADE, created_at TEXT NOT NULL, piece TEXT NOT NULL,
        size INTEGER NOT NULL, attempt INTEGER NOT NULL, reference_sha256 TEXT NOT NULL, reference TEXT NOT NULL,
        members TEXT NOT NULL, events TEXT NOT NULL, metrics TEXT NOT NULL, report TEXT NOT NULL,
        model_sha256 TEXT, schema TEXT NOT NULL);
      CREATE INDEX IF NOT EXISTS ensemble_owner ON ensemble_analyses(owner, created_at);''')


# ---------------------------------------------------------------- common time reference
def common_expected(score, part_ids, tempo_bpm, start_s):
    """Expected onsets of several parts on ONE clock: the earliest note of the chosen parts sounds at start_s, and
    every part keeps its written distance to it (no per-part anchoring)."""
    from .multimodal.contracts import Tempo, quarter_to_seconds, Unavailable
    parts = coord.parts_of(score)
    missing = [p for p in part_ids if p not in parts]
    if missing:
        raise coord.Refused('partie', 'Partie absente de la partition : ' + ', '.join(missing) + '.')
    if tempo_bpm:
        tempos = (Tempo(quarter=0, bpm=tempo_bpm, verified=True),)
    else:
        tempos = tuple(Tempo(quarter=t['start'], bpm=t['bpm'], verified=True) for t in score.get('tempos') or [])
    try:
        origin_q = min(min(e['start'] for e in parts[p]) for p in part_ids)
        origin = quarter_to_seconds(origin_q, tempos)
        out = {}
        for p in part_ids:
            evs = sorted(parts[p], key=lambda e: e['start'])
            out[p] = [{'t': round(start_s + quarter_to_seconds(e['start'], tempos) - origin, 4), 'midi': int(e['midi_pitch']),
                       'q': round(float(e['start']), 6), 'measure': str(e.get('measure') or '')} for e in evs]
    except (Unavailable, ValueError) as exc:
        raise coord.Refused('tempo', 'Indique le tempo commun : la partition ne donne pas de tempo utilisable.') from exc
    return out


# ---------------------------------------------------------------- aggregation (pure, tested with controlled offsets)
def _q(v, p):
    s = sorted(v)
    if not s:
        return None
    k = (len(s) - 1) * p
    lo, hi = math.floor(k), math.ceil(k)
    return s[lo] + (s[hi] - s[lo]) * (k - lo)


def aggregate(members, expected_common_q=None):
    """members: [{'key', 'label', 'notes': [{'q', 'measure', 'offset_ms', 'expected_s'}], 'summary'}] of ONE session.
    Returns comparable attacks and collective metrics. Attacks are matched by score position only."""
    by_q = defaultdict(dict)
    meta = {}
    for m in members:
        for n in m['notes']:
            by_q[n['q']][m['key']] = n['offset_ms']
            meta[n['q']] = (n['measure'], n['expected_s'])
    events = []
    for q in sorted(by_q):
        offs = by_q[q]
        if len(offs) < 2:
            continue
        vals = list(offs.values())
        keys = sorted(offs)
        pairs = {f'{a}|{b}': round(abs(offs[a] - offs[b]), 1) for i, a in enumerate(keys) for b in keys[i + 1:]}
        events.append({'q': q, 'measure': meta[q][0], 'expected_s': meta[q][1], 'offsets': {k: offs[k] for k in keys},
                       'mean_ms': round(statistics.fmean(vals), 1), 'spread_ms': round(max(vals) - min(vals), 1), 'pairwise_ms': pairs,
                       'members': len(vals)})
    keys = [m['key'] for m in members]
    metrics = {'members_analysed': len(members), 'common_attacks': len(events),
               'common_attacks_expected': expected_common_q, 'coverage': (len(events) / expected_common_q) if expected_common_q else None}
    if len(events) < MIN_COMMON:
        metrics['abstention'] = (f'Seulement {len(events)} attaques communes comparables : il en faut au moins {MIN_COMMON} '
                                 'pour parler de synchronisation.')
        return events, metrics, {}
    spreads = [e['spread_ms'] for e in events]
    means = [e['mean_ms'] for e in events]
    metrics.update({'spread_median_ms': round(statistics.median(spreads), 1), 'spread_mean_ms': round(statistics.fmean(spreads), 1),
                    'spread_p90_ms': round(_q(spreads, 0.9), 1), 'within_tolerance': sum(s <= TOLERANCE_MS for s in spreads) / len(spreads),
                    'group_offset_ms': round(statistics.median(means), 1),
                    'group_side': sum((x > 0) == (statistics.median(means) > 0) for x in means) / len(means)})
    relative = {}
    for k in keys:
        # deviation from the attack's median: one late musician does not make the others look early
        rel = [e['offsets'][k] - statistics.median(e['offsets'].values()) for e in events if k in e['offsets']]
        if len(rel) >= MIN_COMMON:
            med = statistics.median(rel)
            side = sum((r > 0) == (med > 0) for r in rel) / len(rel)
            relative[k] = {'attacks': len(rel), 'median_ms': round(med, 1), 'same_side': round(side, 3),
                           'significant': abs(med) >= SIGNIFICANT_MS and side >= 0.6}
        else:
            relative[k] = {'attacks': len(rel), 'median_ms': None, 'same_side': None, 'significant': False}
    # Passages: median spread per measure (at least two common attacks in the measure)
    per_measure = defaultdict(list)
    for e in events:
        per_measure[e['measure']].append(e['spread_ms'])
    passages = [{'measure': mm, 'attacks': len(v), 'spread_median_ms': round(statistics.median(v), 1)}
                for mm, v in per_measure.items() if len(v) >= 2]
    passages.sort(key=lambda p: -p['spread_median_ms'])
    metrics['unstable_passages'] = [p for p in passages if p['spread_median_ms'] > TOLERANCE_MS][:3]
    metrics['passages'] = sorted(passages, key=lambda p: (len(p['measure']), p['measure']))
    # Original notebook criterion, by pair, within this one session only
    pairs = []
    for i, a in enumerate(members):
        for b in members[i + 1:]:
            sa, sb = a['summary'], b['summary']
            good_a, good_b = sa['within_tolerance'] >= GOOD_FRACTION, sb['within_tolerance'] >= GOOD_FRACTION
            gap = abs(sa['median_offset_ms'] - sb['median_offset_ms'])
            pairs.append({'pair': f"{a['key']}|{b['key']}", 'good': [good_a, good_b], 'median_gap_ms': round(gap, 1),
                          'synchronised': bool(good_a and good_b and gap <= TEAM_SPREAD_MS)})
    metrics['team_criterion_pairs'] = pairs
    return events, metrics, relative


def conclusion(metrics, relative, labels):
    """Short synthesis by explicit rules; never blames a musician without a significant, consistent difference."""
    if metrics.get('abstention'):
        return {'code': 'abstention', 'text': metrics['abstention']}
    spread, group = metrics['spread_median_ms'], metrics['group_offset_ms']
    together = spread <= SIGNIFICANT_MS
    late_together = abs(group) >= SIGNIFICANT_MS and metrics['group_side'] >= 0.6
    lines = []
    if together and late_together:
        code = 'ensemble_decale'
        lines.append(f"Le groupe joue bien ensemble (étendue médiane {spread:.0f} ms), mais tous les musiciens sont "
                     f"{'en retard' if group > 0 else 'en avance'} sur la partition (environ {abs(group):.0f} ms) : un tempo commun "
                     f"{'un peu plus lent' if group > 0 else 'un peu plus rapide'} que celui saisi, ou un départ décalé.")
    elif together:
        code = 'synchronise'
        lines.append(f"Le groupe semble jouer ensemble : sur les attaques communes, l’étendue médiane ({spread:.0f} ms) reste dans la marge d’erreur du réseau.")
    else:
        code = 'ecarts'
        where = metrics.get('unstable_passages') or []
        lines.append(f"Les musiciens présentent des écarts autour de certaines attaques communes (étendue médiane {spread:.0f} ms, "
                     f"{metrics['within_tolerance'] * 100:.0f} % des attaques à {TOLERANCE_MS} ms ou moins).")
        if where:
            lines.append('Passages les plus instables : ' + ', '.join(f"mesure {p['measure']}" for p in where) +
                         '. Retravaillez-les ensemble, avec une référence de tempo partagée.')
    duo = len(relative) == 2
    for k, r in relative.items():
        if r['significant'] and duo:
            if r['median_ms'] > 0:  # symmetric in a duo: state the relation once, without designating a culprit
                other = next(labels[o] for o in relative if o != k)
                lines.append(f"{labels[k]} joue en général après {other} (écart médian {2 * r['median_ms']:.0f} ms sur {r['attacks']} attaques communes) ; "
                             "les données ne disent pas lequel des deux s’écarte du tempo voulu.")
        elif r['significant']:
            lines.append(f"{labels[k]} joue en général {'après' if r['median_ms'] > 0 else 'avant'} les autres "
                         f"(médiane {r['median_ms']:+.0f} ms sur {r['attacks']} attaques communes).")
    if not any(r['significant'] for r in relative.values()) and code == 'ecarts':
        lines.append('Aucun musicien n’est systématiquement en avance ou en retard sur les autres : les écarts varient selon les passages.')
    return {'code': code, 'text': ' '.join(lines)}


def member_bilan(member, history, has_profile, relative, cutoff, analyses=None):
    """Collective cross report for one member: the individual rules of fusion.build on this member's notes, plus the
    collective observation. Personal estimates only for an associated profile."""
    rep = fusion.build({'id': member['key'], 'learner': member.get('learner') or '-', 'created_at': cutoff, 'notes': member['notes'],
                        'summary': member['summary'], 'reference': {'kind': 'partition'}}, [], history, analyses)
    rel = relative.get(member['key']) or {}
    observed = rep['focus']
    if rel.get('significant') and (not rep['recommendation']):
        code = 'retard' if rel['median_ms'] > 0 else 'avance'
        observed = {'code': 'decalage_ensemble', 'label': 'Décalé par rapport aux autres musiciens',
                    'explanation': f"médiane {rel['median_ms']:+.0f} ms par rapport aux autres sur {rel['attacks']} attaques communes",
                    'sources': ['coordination', 'ensemble']}
        rec = fusion.recommendation(code, history, cutoff, analyses, member['key'])
        rec['why'] = 'Hypothèse pédagogique : la pulsation travaille le placement dans le temps. Elle n’est pas validée par une étude.'
    else:
        rec = rep['recommendation']
    if rec and not has_profile:
        rec = {k: rec[k] for k in ('exercise', 'title', 'level', 'href', 'why')} | {
            'formula': None, 'neural': None, 'multimodal': None, 'general': True,
            'explanation': 'Sans profil Pupitre associé : observation musicale générale, aucune estimation personnalisée.'}
    history_note = None
    if has_profile:
        skill_answers = [h for h in history if rec and h['exercise'] == rec['exercise']]
        history_note = (f"{sum(h['correct'] for h in skill_answers)} réussite(s) sur {len(skill_answers)} réponse(s) à « {rec['title']} » dans Pupitre."
                        if rec and skill_answers else ('Aucune réponse encore à cet exercice dans Pupitre.' if rec else None))
    return {'focus': observed, 'findings': rep['findings'], 'recommendation': rec, 'history_note': history_note,
            'history_answers': len(history) if has_profile else None, 'profile': has_profile}


# ---------------------------------------------------------------- API
INSTRUMENTS = Literal['violon', 'alto', 'violoncelle', 'contrebasse', 'flute', 'hautbois', 'clarinette', 'basson',
                      'saxophone', 'trompette', 'cor', 'trombone', 'tuba', 'piano', 'voix', 'guitare', 'autre']


class Member(BaseModel):
    model_config = ConfigDict(extra='forbid')
    name: str = Field(min_length=1, max_length=40)
    instrument: INSTRUMENTS
    part: str = Field(min_length=1, max_length=80)
    audio_b64: str = Field(max_length=16_100_000)
    learner: str | None = Field(default=None, max_length=80)


class Body(BaseModel):
    model_config = ConfigDict(extra='forbid')
    owner: str = Field(min_length=1, max_length=80)
    piece: str = Field(min_length=1, max_length=80)
    reference_name: str = Field(min_length=1, max_length=120)
    reference_b64: str = Field(max_length=700_000)
    tempo_bpm: float | None = Field(default=None, gt=20, le=300)
    start_s: float = Field(default=0.0, ge=0, le=60)
    members: list[Member] = Field(min_length=MIN_MEMBERS, max_length=MAX_MEMBERS)
    confirmed: bool = False


def _refuse(code, detail):
    raise HTTPException(422, {'code': code, 'detail': detail})


@router.post('/analyses')
def create(body: Body):
    if not body.confirmed:
        _refuse('confirmation', 'Confirme que les pistes correspondent au même morceau et à une référence temporelle commune.')
    for m in body.members:
        if m.instrument not in coord.INSTRUMENTS:
            _refuse('hors_domaine', f'{m.name} : le réseau n’a jamais entendu cet instrument (cordes frottées, bois et cuivres seulement).')
    if len({m.part for m in body.members}) != len(body.members):
        _refuse('partie', 'Chaque musicien doit jouer une partie différente de la partition.')
    linked = [m.learner for m in body.members if m.learner]
    if len(set(linked)) != len(linked):
        _refuse('profil', 'Un même profil Pupitre ne peut être associé qu’à un seul musicien.')
    with learning.connect() as conn:
        learning._learner(conn, body.owner)
        for lid in linked:
            learning._learner(conn, lid)
    try:
        data = coord._decode(body.reference_b64, 500_000, 'Partition')
        score = coord.read_score(body.reference_name, data)
        expected = common_expected(score, [m.part for m in body.members], body.tempo_bpm, body.start_s)
        audios, infos = [], []
        for m in body.members:
            a = coord._decode(m.audio_b64, coord.MAX_AUDIO_BYTES, f'Enregistrement de {m.name}')
            sr, frames, seconds = coord.read_audio(a)
            audios.append(a); infos.append({'sha256': hashlib.sha256(a).hexdigest(), 'seconds': round(seconds, 3), 'sample_rate': sr})
    except coord.Refused as exc:
        _refuse(exc.code, exc.detail)
    if len({i['sha256'] for i in infos}) != len(infos):
        _refuse('doublon', 'Deux musiciens ont envoyé le même enregistrement.')
    lengths = [i['seconds'] for i in infos]
    if max(lengths) - min(lengths) > SAME_TAKE_SECONDS:
        _refuse('meme_prise', 'Les pistes n’ont pas la même durée (écart de plus d’une seconde) : elles ne semblent pas venir de la même prise, '
                'donc pas d’une référence temporelle commune. Coupe-les au même instant de départ.')
    members, refused = [], []
    if not coord._lock.acquire(timeout=30):
        raise HTTPException(409, 'Une autre analyse est en cours.')
    try:
        model_sha = None
        for idx, (m, a) in enumerate(zip(body.members, audios)):
            notes = expected[m.part]
            by_t = {n['t']: n for n in notes}
            key = f'm{idx + 1}'
            try:
                res = coord.analyze(a, m.instrument, [(n['t'], n['midi']) for n in notes])
            except coord.Refused as exc:
                refused.append({'key': key, 'name': m.name, 'code': exc.code, 'detail': exc.detail}); continue
            model_sha = res['model_sha256']
            if res['summary']['alignment_suspect']:
                refused.append({'key': key, 'name': m.name, 'code': 'alignement',
                                'detail': 'Décalages si grands que cette piste et la partition ne sont sans doute pas alignées : piste écartée.'}); continue
            enriched = [{**n, 'q': by_t[n['expected_s']]['q'], 'measure': by_t[n['expected_s']]['measure']} for n in res['notes']]
            members.append({'key': key, 'name': m.name, 'label': f'{m.name} ({coord_name(m.instrument)})', 'instrument': m.instrument,
                            'part': m.part, 'learner': m.learner, 'audio': res['audio'], 'notes': enriched, 'summary': res['summary'],
                            'notes_after_end': res['notes_after_end']})
    finally:
        coord._lock.release()
    if len(members) < MIN_MEMBERS:
        _refuse('ensemble_incomplet', 'Moins de deux pistes analysables : pas d’analyse collective. ' +
                ' '.join(f"{r['name']} : {r['detail']}" for r in refused))
    # Common attacks the score writes inside the shortest recording, among the analysed members
    horizon = min(i['seconds'] for i in infos) - 0.1
    pos = defaultdict(int)
    for m in members:
        for n in expected[m['part']]:
            if n['t'] <= horizon:
                pos[n['q']] += 1
    expected_common = sum(1 for v in pos.values() if v >= 2)
    events, metrics, relative = aggregate(members, expected_common)
    labels = {m['key']: m['label'] for m in members}
    concl = conclusion(metrics, relative, labels)
    created = learning._iso(learning._now())
    bilans = {}
    with learning.connect() as conn:
        for m in members:
            history = learning._history(conn, m['learner'], before=created) if m['learner'] else []
            # Only this member's own GraphNet results: earlier analyses of their profile + their own track in this take.
            own = ([a for a in learning.mm_analyses(conn, m['learner']) if a['at'] < created] +
                   [{'id': m['key'], 'at': created, 'offsets': [n['offset_ms'] for n in m['notes']], 'source': 'collective (ta piste seulement)'}]) if m['learner'] else []
            bilans[m['key']] = member_bilan(m, history, bool(m['learner']), relative, created, own)
    for m in members:
        m['relative'] = relative.get(m['key'])
    report = {'version': SCHEMA, 'kind': 'règles explicites sur les sorties du réseau (non entraînées)', 'conclusion': concl,
              'members': bilans, 'refused': refused, 'validation': VALIDATION, 'formulas': FORMULAS,
              'effect': 'Ne change ni la maîtrise, ni les séances, ni les conseils des profils associés.'}
    reference = {'name': body.reference_name, 'sha256': hashlib.sha256(data).hexdigest(), 'tempo_bpm': body.tempo_bpm,
                 'start_s': body.start_s, 'clock': 'une seule horloge : la première note du morceau (parties choisies) à start_s, même tempo pour tous',
                 'reader': 'lecteur symbolique natif de la contribution OMR (MusicXML/MIDI)', 'title': score.get('title')}
    aid = 'ens-' + uuid.uuid4().hex[:16]
    with learning.connect(write=True) as conn:
        _ensure(conn)
        attempt = conn.execute('SELECT COUNT(*) FROM ensemble_analyses WHERE owner=? AND reference_sha256=?',
                               (body.owner, reference['sha256'])).fetchone()[0] + 1
        conn.execute('''INSERT INTO ensemble_analyses(id,owner,created_at,piece,size,attempt,reference_sha256,reference,members,events,
                        metrics,report,model_sha256,schema) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)''',
                     (aid, body.owner, created, body.piece.strip(), len(body.members), attempt, reference['sha256'],
                      json.dumps(reference, ensure_ascii=False), json.dumps(members, ensure_ascii=False), json.dumps(events),
                      json.dumps(metrics, ensure_ascii=False), json.dumps(report, ensure_ascii=False), model_sha, SCHEMA))
        row = conn.execute('SELECT * FROM ensemble_analyses WHERE id=?', (aid,)).fetchone()
        return _public(conn, row, detail=True)


def coord_name(i):
    return {'flute': 'flûte', 'violoncelle': 'violoncelle'}.get(i, i)


def _public(conn, row, detail=False):
    members = json.loads(row['members'])
    report = json.loads(row['report'])
    # A profile deleted since the analysis: its personal part of the report is no longer shown.
    for m in members:
        if m.get('learner') and not conn.execute('SELECT 1 FROM learners WHERE id=?', (m['learner'],)).fetchone():
            m['learner'] = None
            b = report['members'].get(m['key'])
            if b:
                b.update(recommendation=None, history_note=None, history_answers=None, profile=False)
    out = {'id': row['id'], 'created_at': row['created_at'], 'piece': row['piece'], 'size': row['size'], 'attempt': row['attempt'],
           'reference': json.loads(row['reference']), 'metrics': json.loads(row['metrics']), 'conclusion': report['conclusion'],
           'members': [{k: v for k, v in m.items() if detail or k != 'notes'} for m in members], 'model_sha256': row['model_sha256'],
           'schema': row['schema']}
    if detail:
        out['events'] = json.loads(row['events'])
        out['report'] = report
    return out


@router.get('/learners/{learner_id}/analyses')
def history(learner_id: str):
    with learning.connect() as conn:
        learning._learner(conn, learner_id)
        _ensure(conn)
        rows = conn.execute('SELECT * FROM ensemble_analyses WHERE owner=? ORDER BY created_at DESC', (learner_id,)).fetchall()
        return {'analyses': [_public(conn, r) for r in rows]}


@router.get('/learners/{learner_id}/analyses/{analysis_id}')
def detail(learner_id: str, analysis_id: str):
    with learning.connect() as conn:
        _ensure(conn)
        row = conn.execute('SELECT * FROM ensemble_analyses WHERE id=? AND owner=?', (analysis_id, learner_id)).fetchone()
        if not row:
            raise HTTPException(404, 'Analyse collective inconnue pour ce profil.')
        return _public(conn, row, detail=True)


@router.delete('/learners/{learner_id}/analyses/{analysis_id}')
def remove(learner_id: str, analysis_id: str):
    with learning.connect(write=True) as conn:
        _ensure(conn)
        n = conn.execute('DELETE FROM ensemble_analyses WHERE id=? AND owner=?', (analysis_id, learner_id)).rowcount
        if not n:
            raise HTTPException(404, 'Analyse collective inconnue pour ce profil.')
    return {'deleted': analysis_id}


DEMO_DIR = ROOT / 'runtime' / 'demo-ensemble'


@router.get('/demo')
def demo():
    """A real URMP take prepared on this computer (Desktop DECLIC-DEMO copied to runtime/demo-ensemble): the files
    and form values, so the learner runs a NEW inference on them. Nothing pre-computed is returned."""
    manifest = DEMO_DIR / 'demo.json'
    if not manifest.is_file():
        raise HTTPException(404, 'Aucun exemple installé sur cet ordinateur.')
    import base64
    d = json.loads(manifest.read_text(encoding='utf-8'))
    d['reference_b64'] = base64.b64encode((DEMO_DIR / d['reference_name']).read_bytes()).decode()
    for m in d['members']:
        m['audio_b64'] = base64.b64encode((DEMO_DIR / m['audio_name']).read_bytes()).decode()
    return d


@router.get('/status')
def status():
    return {'min_members': MIN_MEMBERS, 'max_members': MAX_MEMBERS, 'instruments': sorted(coord.INSTRUMENTS),
            'tolerance_ms': TOLERANCE_MS, 'significant_ms': SIGNIFICANT_MS, 'formulas': FORMULAS, 'validation': VALIDATION,
            'demo_available': (DEMO_DIR / 'demo.json').is_file(), 'coordination': coord.status()}
