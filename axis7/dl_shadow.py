"""Experimental neural estimate shown beside DÉCLIC's reference formula (shadow mode).

The five EnhancedGRU members of the A1 cross-fit (artifacts/simulation/sim-2026-11) were trained
only on simulated learners doing DÉCLIC's real exercises. This module asks them, before the
answer is known, for the probability that the learner succeeds at the next question. Nothing here
changes sessions, difficulty or advice. Rules fixed in docs/o08/PROTOCOLE-DL-OMBRE.md.

No torch import at module level: the learning engine must keep working without it.
"""
from __future__ import annotations

import hashlib
import json
import threading

from .data import ROOT

MODEL_ROOT = ROOT / 'artifacts' / 'simulation' / 'sim-2026-11' / 'models'
MEMBERS = tuple(f'A1-fold{i}' for i in range(5))
FAMILY = 'declic-gru-a1x5'
MIN_HISTORY = 5

REASONS = {
    'question_inconnue': 'Cette question (exercice, niveau ou écart) n’apparaît pas dans les données d’entraînement du réseau.',
    'historique_court': f'Il faut au moins {MIN_HISTORY} réponses antérieures.',
    'modele_en_chargement': 'Le réseau n’était pas encore chargé.',
    'modele_absent': 'Un fichier du réseau est absent.',
    'modele_non_verifie': 'L’empreinte d’un fichier du réseau ne correspond pas à sa configuration.',
    'modele_incompatible': 'Le réseau n’a pas été entraîné sur les compétences actuelles de DÉCLIC.',
    'pytorch_indisponible': 'PyTorch n’est pas disponible sur cet ordinateur.',
    'erreur': 'Le calcul du réseau a échoué.',
}

_lock = threading.Lock()
_state: dict = {'status': 'unloaded'}


class _Refused(Exception):
    def __init__(self, reason):
        super().__init__(reason)
        self.reason = reason


def _verify(folder):
    """Compare the weights with the hash recorded at training time, before they are unpickled."""
    try:
        config = json.loads((folder / 'config.json').read_text(encoding='utf-8'))
        digest = hashlib.sha256((folder / 'model.pt').read_bytes()).hexdigest()
    except FileNotFoundError as exc:
        raise _Refused('modele_absent') from exc
    if digest != config.get('model_sha256'):
        raise _Refused('modele_non_verifie')


def load():
    """Load and check the five members once; the outcome is cached either way."""
    with _lock:
        if _state['status'] in ('ready', 'unavailable'):
            return _state
        _state['status'] = 'loading'
        try:
            folders = [MODEL_ROOT / name for name in MEMBERS]
            for folder in folders:
                _verify(folder)
            try:
                from . import sim_models
            except ImportError as exc:
                raise _Refused('pytorch_indisponible') from exc
            members = [sim_models.load_gru(folder) for folder in folders]
            for _, cfg in members:
                if not cfg.get('synthetic') or cfg.get('skills') != sim_models.SKILLS or cfg.get('K') != len(sim_models.SKILLS):
                    raise _Refused('modele_incompatible')
            # A question is only asked to the ensemble if every member knows it.
            vocabulary = set(members[0][1]['items'])
            for _, cfg in members[1:]:
                vocabulary &= set(cfg['items'])
            hashes = [cfg['model_sha256'] for _, cfg in members]
            _state.update(status='ready', members=members, vocabulary=frozenset(vocabulary), member_sha256=hashes,
                          version=f'{FAMILY}-{hashlib.sha256("".join(hashes).encode()).hexdigest()[:12]}')
        except _Refused as exc:
            _state.update(status='unavailable', reason=exc.reason)
        except Exception as exc:  # a broken artifact must never break a session
            _state.update(status='unavailable', reason='erreur', detail=type(exc).__name__)
    return _state


def warm():
    """Start loading in the background so that no question waits for PyTorch."""
    if _state['status'] == 'unloaded':
        threading.Thread(target=load, name='dl-shadow-load', daemon=True).start()


def estimate(history, exercise, level, skill, cents, at, *, wait=False):
    """P(success) of the question about to be asked, from strictly earlier answers only.

    history: answered items of one learner in answer order (exercise, level, skill, correct,
    answered_at, cents), all answered before `at`. wait=True loads synchronously (tests, replay)."""
    state = load() if wait else _state
    out = {'model': state.get('version', FAMILY), 'status': 'abstained', 'reason': None, 'item_key': None,
           'p': None, 'p_min': None, 'p_max': None, 'members': None, 'history_n': len(history)}
    if state['status'] != 'ready':
        if state['status'] == 'unavailable':
            return {**out, 'reason': state['reason']}
        warm()
        return {**out, 'reason': 'modele_en_chargement'}
    from . import sim_models
    key = sim_models.item_key(exercise, level, cents)
    out['item_key'] = key
    if key not in state['vocabulary']:
        return {**out, 'reason': 'question_inconnue'}
    if len(history) < MIN_HISTORY:
        return {**out, 'reason': 'historique_court'}
    rows = [{'key': sim_models.item_key(h['exercise'], h['level'], h.get('cents')), 'answered_at': h['answered_at'],
             'skill': h['skill'], 'y': int(bool(h['correct']))} for h in history]
    # The outcome of the target row is unknown; encode() only reads outcomes of earlier rows.
    rows.append({'key': key, 'answered_at': at, 'skill': skill, 'y': 0})
    try:
        probabilities = [sim_models.predict_gru(model, cfg, rows)[-1] for model, cfg in state['members']]
    except Exception:
        return {**out, 'status': 'error', 'reason': 'erreur'}
    return {**out, 'status': 'ok', 'p': sum(probabilities) / len(probabilities), 'p_min': min(probabilities),
            'p_max': max(probabilities), 'members': probabilities}


def public(row):
    """What the interface shows for one stored estimate."""
    if row is None:
        return None
    return {'status': row['status'], 'reason': row['reason'], 'explanation': REASONS.get(row['reason']),
            'p': row['p'], 'p_min': row['p_min'], 'p_max': row['p_max'], 'model': row['model']}


def model_card():
    """Identity and provenance of the ensemble, with the simulation figures read from the study files."""
    state = _state
    card = {'family': FAMILY, 'version': state.get('version'), 'status': state['status'],
            'reason': REASONS.get(state.get('reason')),
            'architecture': 'Cinq EnhancedGRU (environ 19 000 paramètres chacun), probabilités moyennées',
            'input': 'Réponses antérieures : exercice, niveau, compétence, juste ou faux, ordre',
            'output': 'Probabilité de réussir la prochaine question',
            'training_data': 'Apprenants simulés uniquement, sur les exercices réels de DÉCLIC',
            'influence': 'Aucune : les séances et les conseils viennent des règles et de la formule de référence',
            'members': list(MEMBERS), 'simulation': None}
    try:
        common = json.loads((MODEL_ROOT.parent / 'results' / 'main.json').read_text(encoding='utf-8'))['crossfit']['common']
        gain = common['bootstrap']['differences']['elo-gru:log_loss']
        card['simulation'] = {
            'questions': common['questions'], 'learners': common['learners'],
            'log_loss': {m: common['metrics'][m]['log_loss'] for m in ('gru', 'elo', 'naive')},
            'elo_minus_gru_log_loss': {'point': gain['point'], 'ci95': gain['ci95']}}
    except (OSError, ValueError, KeyError):
        pass
    return card
