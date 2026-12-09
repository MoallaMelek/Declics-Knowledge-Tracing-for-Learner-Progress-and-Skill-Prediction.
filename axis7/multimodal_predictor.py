"""MultimodalGRU (final Kaggle T4 benchmark, synthetic learners) running on Pupitre's real data.

Source of truth: artifacts/multimodal-gru/source/benchmark.py (class ExtendedGRU, encode, tensorize) and the two
checkpoints results/MultimodalGRU_{42,83}/best.pt, copied with their vocabulary and normaliser. The architecture
below is copied verbatim from that file (no reconstruction from a description); learning_catalog.py and
learning_model.py used for training are byte-identical to Pupitre's (line endings aside).

What the network was trained to read, and what Pupitre gives it here:
- history: per-skill success/failure counts, previous outcome, previous/current item (exercise@level), difficulty
  -> Pupitre's stored answers, in answer order, outcomes of EARLIER answers only;
- time (days): log1p(gap since previous attempt, gap since previous attempt of the skill, attempts per day)
  -> real timestamps (answered_at of earlier answers, created_at of the question);
- "score" (7 values): descriptors of the AUDIO STIMULUS of the question itself (density, rhythm complexity, small
  and large intervals, duration variation, (level-1)/4, nuisance) -> computed exactly from the stored question
  (served['audio']); the nuisance value was pure noise in training and is set to its training mean here;
- "coordination" (7 values): timing of the learner's most recent earlier performance measurement (signed and
  absolute mean offset, dispersion, share within 80 ms, irregularity, change of absolute offset, age in days)
  -> the learner's most recent EARLIER GraphNet analysis (individual, or the learner's own track in a collective
  analysis). In training these came from a simulated sensor: the meaning is analogous, not identical, so values
  outside the training range (|z| > 4) are refused and the modality is marked unavailable.
Missing modalities use the trained availability mask and the training-mean imputation of benchmark.tensorize.
"""
from __future__ import annotations

import hashlib
import json
import math
import threading
import time
from datetime import datetime

import numpy as np

from .data import ROOT

ART = ROOT / 'artifacts' / 'multimodal-gru'
SEEDS = (42, 83)
SHA256 = {42: '99a53c8ad16024e3917df94b7973f9dc60d3773301e6e941257bb495af4dff96',
          83: '2127c49d2e3872540723987946565c0921ba998a36414459624c6940f604e041'}
FAMILY = 'declic-multimodal-gru'
PARAMETERS = 23969
Z_LIMIT = 4.0
REASONS = {
    'question_inconnue': 'Cet exercice et ce niveau n’existent pas dans le vocabulaire du réseau.',
    'modele_absent': 'Un fichier du réseau est absent.',
    'modele_non_verifie': 'L’empreinte d’un fichier du réseau ne correspond pas au benchmark.',
    'modele_incompatible': 'Le réseau ne correspond pas aux compétences de DÉCLIC.',
    'pytorch_indisponible': 'PyTorch n’est pas disponible sur cet ordinateur.',
    'erreur': 'Le calcul du réseau a échoué.',
    'modele_en_chargement': 'Le réseau n’était pas encore chargé.',
}

_lock = threading.Lock()
_state: dict = {'status': 'unloaded'}


# ---------------------------------------------------------------- architecture (verbatim from benchmark.py / base_gru.py)
def _classes():
    import torch
    from torch import nn

    class EnhancedGRU(nn.Module):
        """GRU + outcome counts + train-only item context and known query item."""
        def __init__(self, K, item_count, hidden=48, context=256):
            super().__init__(); self.K = K; self.context = context
            self.item = nn.Embedding(item_count, 12, padding_idx=0)
            self.encoder = nn.GRU(4*K + 13, hidden, batch_first=True)
            self.output = nn.Sequential(nn.Linear(hidden + 12 + 1 + 2*K, hidden), nn.ReLU(), nn.Linear(hidden, K))

    class ExtendedGRU(EnhancedGRU):
        def __init__(self, K, item_count, mode='time', hidden=48):
            super().__init__(K, item_count, hidden, 256); self.mode = mode
            self.time_projection = nn.Sequential(nn.Linear(3, 8), nn.Tanh())
            width = 8
            if mode == 'multi':
                self.score_projection = nn.Sequential(nn.Linear(8, 8), nn.Tanh())
                self.coord_projection = nn.Sequential(nn.Linear(8, 8), nn.Tanh()); width += 16
            self.encoder = nn.GRU(4*K + 13 + width, hidden, batch_first=True)
            self.output = nn.Sequential(nn.Linear(hidden + 12 + 1 + 2*K + width, hidden), nn.ReLU(), nn.Linear(hidden, K))

        def forward(self, x, previous_item, current_item, difficulty, extra):
            z = [self.time_projection(extra[:, :, :3])]
            if self.mode == 'multi':
                sm = extra[:, :, 17:18]; cm = extra[:, :, 18:19]
                z += [self.score_projection(torch.cat([extra[:, :, 3:10], sm], -1)),
                      self.coord_projection(torch.cat([extra[:, :, 10:17], cm], -1))]
            z = torch.cat(z, -1)
            memory = torch.cat([x, self.item(previous_item), difficulty[:, :, :1], z], -1)
            hidden, _ = self.encoder(memory)
            return self.output(torch.cat([hidden, self.item(current_item), difficulty[:, :, 1:], x[:, :, 2*self.K:], z], -1))

    return ExtendedGRU


# ---------------------------------------------------------------- encoding (verbatim logic of benchmark.encode / tensorize)
def encode(rows, vocab, K):
    from . import learning_model as elo
    T = len(rows); x = np.zeros((T, 4*K), np.float32); pi = np.zeros(T, np.int64); ci = pi.copy()
    diff = np.zeros((T, 2), np.float32); extra = np.zeros((T, 19), np.float32)
    succ = np.zeros(K); fail = succ.copy(); previous = np.zeros(2*K); prev_id = 0; prev_diff = 0.
    for t, r in enumerate(rows):
        x[t] = np.r_[previous, np.log1p(succ), np.log1p(fail)]
        ci[t] = vocab.get(r['key'], 0); pi[t] = prev_id
        d = elo.difficulty(r['exercise'], r['level'], r.get('cents'))
        diff[t] = [prev_diff, d]
        timef = np.log1p([r['gap'], r['skill_gap'], r['frequency']])
        masks = [float(np.isfinite(r['score']).all()), float(np.isfinite(r['coord']).all())]
        extra[t] = np.r_[timef, r['score'], r['coord'], masks]
        previous = np.zeros(2*K); previous[r['k'] + r['y']*K] = 1
        succ[r['k']] += r['y']; fail[r['k']] += 1 - r['y']
        prev_id = ci[t]; prev_diff = d
    return dict(x=x, pi=pi, ci=ci, diff=diff, extra=extra, k=np.array([r['k'] for r in rows], np.int64))


def _normalised(extra, norm):
    a = extra.copy()
    a[:, :17] = (a[:, :17] - np.asarray(norm['mean'])) / np.asarray(norm['std'])
    return np.nan_to_num(a, nan=0., posinf=0., neginf=0.)


# ---------------------------------------------------------------- real features
def score_features(served, level):
    """benchmark.score_features on the real stimulus, without the simulated sensor noise; nuisance = training mean."""
    events = served.get('audio', []) or []
    ts = np.array([e.get('t', 0.) for e in events], dtype=float)
    dur = np.array([e.get('d', .5) for e in events], dtype=float)
    notes = np.array([e.get('midi', 69 + 12*math.log2(max(e.get('hz', 440), 1)/440)) for e in events if 'click' not in e])
    intervals = np.abs(np.diff(notes)); iois = np.diff(np.unique(ts))
    density = len(events) / max(1., float(np.max(ts + dur)) if len(ts) else 1.)
    rhythm = float(np.std(iois)/(np.mean(iois) + .01)) if len(iois) else 0.
    cv = float(np.std(dur)/(np.mean(dur) + .01)) if len(dur) else 0.
    small = float(np.mean(intervals <= 2)) if len(intervals) else 0.
    large = float(np.mean(intervals >= 7)) if len(intervals) else 0.
    nuisance = _state.get('norm', {}).get('mean', [0.0] * 17)[9] if _state.get('norm') else 0.0
    return np.array([density, rhythm, small, large, cv, (level - 1)/4, nuisance], np.float32)


def coordination_features(analysis, previous_abs, cutoff_days):
    """7 training features from one GraphNet analysis (list of note offsets in ms) taken strictly before cutoff."""
    v = np.asarray(analysis['offsets'], float)
    if len(v) < 3:
        return None
    absolute = float(np.mean(np.abs(v)))
    return np.array([np.mean(v), absolute, np.std(v), np.mean(np.abs(v) < 80), np.std(np.diff(v)),
                     0. if previous_abs is None else absolute - previous_abs, cutoff_days - analysis['days']], np.float32)


def _days(iso):
    return datetime.fromisoformat(iso).timestamp() / 86400.0


def build_rows(history, target, analyses):
    """history: earlier answers (dicts: exercise, level, skill, correct, answered_at, created_at, served);
    target: {'exercise','level','skill','created_at','served' or None}; analyses: the learner's own GraphNet analyses
    [{'id','at','offsets'}], any date (filtered here: only strictly earlier than each row). Returns rows + modality report."""
    from . import learning_catalog as cat
    skills = [s['id'] for s in cat.SKILLS]
    analyses = sorted(({'id': a['id'], 'days': _days(a['at']), 'offsets': a['offsets'], 'source': a.get('source', 'individuelle')}
                       for a in analyses), key=lambda a: a['days'])
    norm = _state['norm']
    mean, std = np.asarray(norm['mean'][10:17]), np.asarray(norm['std'][10:17])
    rows, first, last_t, last_skill = [], None, None, {}
    items = [dict(h, _target=False) for h in history] + [dict(target, _target=True, correct=False)]
    report = {'history': len(history), 'time': True, 'score': None, 'coordination': None}
    for t, h in enumerate(items):
        at = _days(h['created_at'] if h['_target'] else h['answered_at'])
        first = at if first is None else first
        clock = at - first
        gap = 0. if last_t is None else max(0., at - last_t)
        skill_gap = max(0., at - last_skill[h['skill']]) if h['skill'] in last_skill else 0.
        served = h.get('served')
        score = score_features(served, h['level']) if isinstance(served, dict) and 'audio' in served else np.full(7, np.nan, np.float32)
        # coordination: most recent analysis strictly before this row; previous one gives the change
        prior = [a for a in analyses if a['days'] < at]
        coord, used = np.full(7, np.nan, np.float32), None
        if prior:
            c = coordination_features(prior[-1], (float(np.mean(np.abs(prior[-2]['offsets']))) if len(prior) > 1 else None), at)
            if c is not None:
                z = np.abs((c - mean) / std)
                if np.all(z <= Z_LIMIT):
                    coord, used = c, prior[-1]
                elif h['_target']:
                    report['coordination'] = {'available': False, 'reason': 'hors de la plage vue à l’entraînement', 'analysis_id': prior[-1]['id']}
        rows.append({'key': f"{h['exercise']}@{h['level']}", 'exercise': h['exercise'], 'level': h['level'], 'cents': None,
                     'k': skills.index(h['skill']), 'y': int(bool(h['correct'])), 'gap': gap, 'skill_gap': skill_gap,
                     'frequency': t / (clock + 1), 'score': score, 'coord': coord})
        if h['_target']:
            report['score'] = {'available': bool(np.isfinite(score).all()), 'source': 'stimulus audio de la question (served)'}
            if used is not None:
                report['coordination'] = {'available': True, 'analysis_id': used['id'], 'source': used['source'],
                                          'age_days': round(float(at - used['days']), 3),
                                          'values': dict(zip(_COORD, [round(float(x), 3) for x in coord]))}
            elif report['coordination'] is None:
                report['coordination'] = {'available': False, 'reason': 'aucune analyse GraphNet antérieure de ce profil'}
        else:
            last_t = at
            last_skill[h['skill']] = at
    return rows, report


_COORD = ['signed_offset_ms', 'absolute_offset_ms', 'dispersion_ms', 'within_tolerance', 'attack_irregularity',
          'previous_change_ms', 'age_days']


# ---------------------------------------------------------------- loading and inference
def load():
    with _lock:
        if _state['status'] in ('ready', 'unavailable'):
            return _state
        try:
            vocab_file = json.loads((ART / 'vocabulary.json').read_text(encoding='utf-8'))
            norm = json.loads((ART / 'normalizer.json').read_text(encoding='utf-8'))
            from . import learning_catalog as cat
            if vocab_file['skills'] != [s['id'] for s in cat.SKILLS]:
                raise _Refused('modele_incompatible')
            try:
                import torch
            except ImportError as exc:
                raise _Refused('pytorch_indisponible') from exc
            Model = _classes()
            members = []
            for seed in SEEDS:
                path = ART / f'MultimodalGRU_{seed}' / 'best.pt'
                if not path.is_file():
                    raise _Refused('modele_absent')
                if hashlib.sha256(path.read_bytes()).hexdigest() != SHA256[seed]:
                    raise _Refused('modele_non_verifie')
                cfg = json.loads((ART / f'MultimodalGRU_{seed}' / 'config.json').read_text(encoding='utf-8'))
                model = Model(cfg['K'], cfg['item_count'], 'multi', cfg['hidden'])
                model.load_state_dict(torch.load(path, map_location='cpu', weights_only=True), strict=True)
                model.eval()
                n = sum(p.numel() for p in model.parameters())
                if n != PARAMETERS or cfg['parameters'] != PARAMETERS:
                    raise _Refused('modele_incompatible')
                members.append(model)
            torch.set_num_threads(max(1, min(4, torch.get_num_threads())))
            _state.update(status='ready', members=members, vocab=vocab_file['items'], norm=norm, K=len(vocab_file['skills']),
                          version=f"{FAMILY}-{hashlib.sha256((SHA256[42] + SHA256[83]).encode()).hexdigest()[:12]}")
        except _Refused as exc:
            _state.update(status='unavailable', reason=exc.reason)
        except Exception as exc:
            _state.update(status='unavailable', reason='erreur', detail=type(exc).__name__)
    return _state


class _Refused(Exception):
    def __init__(self, reason):
        super().__init__(reason); self.reason = reason


def warm():
    if _state['status'] == 'unloaded':
        threading.Thread(target=load, name='mm-gru-load', daemon=True).start()


def forward_rows(rows):
    """Probability of success at the LAST row, for each member (rows built by build_rows or from benchmark exports)."""
    import torch
    st = _state
    e = encode(rows, st['vocab'], st['K'])
    extra = _normalised(e['extra'], st['norm'])
    args = [torch.as_tensor(e['x'])[None], torch.as_tensor(e['pi'])[None], torch.as_tensor(e['ci'])[None],
            torch.as_tensor(e['diff'])[None], torch.as_tensor(extra)[None]]
    k = int(e['k'][-1]); out = []
    with torch.inference_mode():
        for m in st['members']:
            out.append(float(torch.sigmoid(m(*args)[0, -1, k])))
    return out


def all_positions(rows, member):
    """Every position (benchmark-style evaluation over a whole sequence)."""
    import torch
    st = _state
    e = encode(rows, st['vocab'], st['K'])
    extra = _normalised(e['extra'], st['norm'])
    with torch.inference_mode():
        logits = member(torch.as_tensor(e['x'])[None], torch.as_tensor(e['pi'])[None], torch.as_tensor(e['ci'])[None],
                        torch.as_tensor(e['diff'])[None], torch.as_tensor(extra)[None])[0]
        return torch.sigmoid(logits.gather(-1, torch.as_tensor(e['k'])[:, None])[:, 0]).numpy()


def estimate(history, target, analyses, *, wait=True):
    state = load() if wait else _state
    out = {'model': state.get('version', FAMILY), 'status': 'abstained', 'reason': None, 'p': None, 'members': None,
           'history_n': len(history), 'modalities': None, 'latency_ms': None}
    if state['status'] != 'ready':
        if state['status'] == 'unloaded':
            warm(); return {**out, 'reason': 'modele_en_chargement'}
        return {**out, 'reason': state.get('reason', 'erreur')}
    key = f"{target['exercise']}@{target['level']}"
    if key not in state['vocab']:
        return {**out, 'reason': 'question_inconnue'}
    t0 = time.perf_counter()
    try:
        rows, report = build_rows(history, target, analyses)
        probs = forward_rows(rows)
    except Exception:
        return {**out, 'status': 'error', 'reason': 'erreur'}
    return {**out, 'status': 'ok', 'p': sum(probs) / len(probs), 'members': probs, 'modalities': report,
            'latency_ms': round((time.perf_counter() - t0) * 1000, 2)}


def card():
    st = _state
    return {'family': FAMILY, 'version': st.get('version'), 'status': st['status'], 'reason': REASONS.get(st.get('reason')),
            'architecture': 'MultimodalGRU (48 unités cachées, 23 969 paramètres), moyenne de deux initialisations (42, 83)',
            'inputs': 'historique (comptes par compétence, item, difficulté), temps (jours), stimulus de la question, dernière coordination GraphNet antérieure',
            'training_data': 'Apprenants simulés uniquement (1 000, simulateur A), benchmark Kaggle T4',
            'checkpoints': {str(s): SHA256[s] for s in SEEDS}}
