"""Timing analysis of a user recording with the colleague's score-graph network, linked to a learner.

Partition (MusicXML/MIDI read by the OMR contribution's symbolic readers, or a note list)
  -> expected onsets -> colleague GraphNet (unchanged weights, hash checked) -> offsets per note
  -> stored in the learner's history, exported as future O08 features.

The offsets are measurements with their own error, not skills: nothing here changes mastery,
sessions or advice. The network was trained and checked on URMP recordings with injected
offsets; on any other recording the result is indicative and unvalidated.
"""
from __future__ import annotations

import base64
import binascii
import hashlib
import io
import json
import math
import os
from pathlib import Path
import tempfile
import threading
import uuid
from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from .data import ROOT
from . import fusion
from . import learning
from . import scientific_integration as science

router = APIRouter(prefix='/api/coordination', tags=['Coordination'])

# Instrument families present in URMP, the only recordings the network has seen.
INSTRUMENTS = {'violon': (55, 100), 'alto': (48, 88), 'violoncelle': (36, 81), 'contrebasse': (28, 67),
               'flute': (60, 96), 'hautbois': (58, 93), 'clarinette': (50, 94), 'basson': (34, 75),
               'saxophone': (44, 88), 'trompette': (52, 86), 'cor': (34, 77), 'trombone': (34, 77), 'tuba': (26, 65)}
TOLERANCE_MS = 80          # TOL_MS of the original training configuration
WINDOW_S = 4.0             # native input window
MAX_AUDIO_BYTES = 12_000_000
MAX_SECONDS = 60.0
MAX_NOTES = 400
SCHEMA = 'declic-coordination-v1'
# Measured by the original notebook on its validation split, reproduced during the audit (400 clips).
ORIGINAL_VALIDATION = {'clips': 400, 'notes': 2607, 'mean_absolute_error_ms': 25.0, 'median_absolute_error_ms': 11.6,
                       'within_80ms_percent': 94.5, 'data': 'URMP avec décalages ajoutés artificiellement'}

_lock = threading.Lock()
_model_cache: dict = {}


class Refused(ValueError):
    def __init__(self, code, detail):
        super().__init__(detail)
        self.code, self.detail = code, detail


# ---------------------------------------------------------------- model
def _model():
    status = science.coordination_status()
    if not status.get('executable'):
        raise Refused('modele_indisponible', 'Les fichiers du réseau de coordination sont absents ou modifiés.')
    evidence = science.read(science.EVIDENCE)
    entry = next(e for e in evidence['checkpoint_inventory'] if '/Graphe-partition_' in e['path'])
    if _model_cache.get('sha256') != entry['sha256']:
        from .multimodal.coordination_adapter import CoordinationPredictor
        predictor = CoordinationPredictor(science.CONTROL / 'model' / Path(entry['path']).name,
                                          science.CONTROL / 'model/config.json', expected_sha256=entry['sha256'])
        _model_cache.update(sha256=entry['sha256'], predictor=predictor)
    return _model_cache['predictor']


# ---------------------------------------------------------------- inputs
def _decode(value, limit, label):
    try:
        data = base64.b64decode(value, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise Refused('format', f'{label} : encodage illisible.') from exc
    if not data or len(data) > limit:
        raise Refused('format', f'{label} : fichier vide ou trop volumineux (maximum {limit // 1_000_000} Mo).')
    return data


def read_audio(data):
    """Return (sample_rate, frames, seconds) or refuse. WAV or FLAC only, never resampled upward."""
    import numpy as np
    import soundfile as sf
    try:
        with sf.SoundFile(io.BytesIO(data)) as f:
            fmt, sr, channels = f.format, f.samplerate, f.channels
            if fmt not in ('WAV', 'FLAC', 'WAVEX'):
                raise Refused('format', 'Enregistrement WAV ou FLAC requis (pas de MP3 ni d’audio compressé avec perte).')
            if not 16000 <= sr <= 192000:
                raise Refused('frequence', 'Fréquence d’échantillonnage d’au moins 16 kHz requise.')
            if channels > 2:
                raise Refused('format', 'Un enregistrement mono ou stéréo est attendu.')
            samples = f.read(dtype='float32', always_2d=True)
    except Refused:
        raise
    except (RuntimeError, TypeError, ValueError) as exc:
        raise Refused('format', 'Fichier audio illisible.') from exc
    seconds = len(samples) / sr
    if seconds < WINDOW_S:
        raise Refused('duree', 'Il faut au moins 4 secondes d’enregistrement (fenêtre native du réseau).')
    if seconds > MAX_SECONDS:
        raise Refused('duree', 'Maximum 60 secondes par analyse.')
    mono = samples.mean(axis=1)
    if not np.isfinite(mono).all() or float(np.abs(mono).max()) < 1e-3 or float(np.sqrt(np.mean(mono ** 2))) < 1e-4:
        raise Refused('silence', 'Enregistrement silencieux ou presque : rien à mesurer.')
    return sr, len(samples), seconds


def parts_of(score):
    notes = {}
    for e in score['events']:
        if e.get('midi_pitch') is not None and 'stop' not in (e.get('ties') or []):
            notes.setdefault(e['part_id'], []).append(e)
    return notes


def read_score(name, data):
    """Notes of a MusicXML or MIDI file through the OMR contribution's native symbolic readers."""
    from .multimodal import omr_adapter
    os.environ.setdefault('DECLIC_OMR_ROOT', str(ROOT / 'runtime/producers/omr-original'))
    suffix = Path(name).suffix.lower()
    try:
        _, xml, midi = omr_adapter.native_modules()
        if suffix in ('.musicxml', '.xml'):
            score = xml.read_musicxml(data, 'reference').to_dict()
        elif suffix in ('.mid', '.midi'):
            score = midi.read_midi(data, 'reference').to_dict()
        else:
            raise Refused('reference', 'Référence MusicXML (.musicxml, .xml) ou MIDI (.mid) requise.')
    except Refused:
        raise
    except omr_adapter.Unavailable as exc:
        raise Refused('lecteur_indisponible', 'Lecteur de partitions indisponible sur cet ordinateur : saisis la liste des notes.') from exc
    except Exception as exc:  # the native readers raise various parsing errors
        raise Refused('reference', f'Partition illisible ({type(exc).__name__}).') from exc
    return score


def notes_from_score(score, part, tempo_bpm, start_s):
    """Expected onsets (seconds in the recording) of one part: the first note sounds at start_s."""
    from .multimodal.contracts import Tempo, quarter_to_seconds, Unavailable
    parts = parts_of(score)
    if not parts:
        raise Refused('reference', 'La partition ne contient aucune note.')
    if part is None:
        if len(parts) > 1:
            raise Refused('partie', 'Plusieurs parties : choisis celle que tu as jouée parmi ' + ', '.join(sorted(parts)) + '.')
        part = next(iter(parts))
    if part not in parts:
        raise Refused('partie', 'Cette partie n’existe pas dans la partition.')
    if tempo_bpm:
        tempos = (Tempo(quarter=0, bpm=tempo_bpm, verified=True),)
    else:
        tempos = tuple(Tempo(quarter=t['start'], bpm=t['bpm'], verified=True) for t in score.get('tempos') or [])
    events = sorted(parts[part], key=lambda e: e['start'])
    try:
        times = [quarter_to_seconds(e['start'], tempos) for e in events]
    except (Unavailable, ValueError) as exc:
        raise Refused('tempo', 'Indique le tempo joué : la partition ne donne pas de tempo utilisable.') from exc
    return part, [(start_s + t - times[0], int(e['midi_pitch'])) for t, e in zip(times, events)]


def check_notes(notes, instrument, seconds):
    if not notes or len(notes) > MAX_NOTES:
        raise Refused('reference', f'Entre 1 et {MAX_NOTES} notes attendues.')
    low, high = INSTRUMENTS[instrument]
    previous = None
    for t, midi in notes:
        if not math.isfinite(t) or t < 0:
            raise Refused('reference', 'Instants attendus positifs requis.')
        if previous is not None and t - previous < 0.08:
            raise Refused('polyphonie', 'Une seule note à la fois, espacée d’au moins 80 ms, dans l’ordre : accords et notes simultanées ne sont pas gérés.')
        if not low - 2 <= midi <= high + 2:
            raise Refused('tessiture', 'Une note sort de la tessiture de cet instrument : vérifie l’instrument et la partie.')
        previous = t
    inside = [(t, m) for t, m in notes if t <= seconds - 0.1]
    if not inside:
        raise Refused('alignement', 'Aucune note attendue ne tombe dans l’enregistrement : vérifie l’instant de la première note.')
    return inside, len(notes) - len(inside)


def windows(notes, frames, sr):
    """Consecutive native 4 s windows; every note is analysed exactly once."""
    size = int(WINDOW_S * sr)
    i = 0
    while i < len(notes):
        first = max(0, int(round((notes[i][0] - 0.5) * sr)))
        first = min(first, frames - size)
        start = first / sr
        j = i
        while j < len(notes) and notes[j][0] - start < WINDOW_S:  # as in the colleague's 4 s training clips
            j += 1
        if j == i:  # cannot happen once the window starts half a second before the note; kept as a guard
            j = i + 1
        yield start, notes[i:j]
        i = j


def summarize(offsets):
    import numpy as np
    v = np.asarray(offsets, float)
    return {'notes': int(len(v)), 'median_offset_ms': float(np.median(v)), 'mean_absolute_offset_ms': float(np.mean(np.abs(v))),
            'dispersion_ms': float(np.std(v)), 'successive_change_ms': float(np.std(np.diff(v))) if len(v) >= 3 else None,
            'within_tolerance': float(np.mean(np.abs(v) <= TOLERANCE_MS)), 'early': int((v < -TOLERANCE_MS).sum()),
            'late': int((v > TOLERANCE_MS).sum()), 'tolerance_ms': TOLERANCE_MS,
            # offsets near the limit of what the network can point to usually mean a wrong start time
            'alignment_suspect': bool(abs(np.median(v)) > 300 or np.mean(np.abs(v) > 400) > 0.25)}


def analyze(audio, instrument, notes):
    """Offsets (ms, negative = early) of expected notes, with the colleague's network."""
    import torch
    from .multimodal.coordination_adapter import prepare_graph_tensor
    sr, frames, seconds = read_audio(audio)
    notes, ignored = check_notes(notes, instrument, seconds)
    predictor = _model()
    results = []
    with tempfile.TemporaryDirectory(prefix='declic-take-') as folder:
        path = Path(folder) / 'take.audio'
        path.write_bytes(audio)
        for start, chunk in windows(notes, frames, sr):
            batch = prepare_graph_tensor(path, [(t - start) * 1000 for t, _ in chunk], [m for _, m in chunk], start_s=start)
            with torch.inference_mode():
                _, offset, _ = predictor.model(batch['x'], batch['e_ms'], batch['midi'], batch['nmask'])
            for (t, midi), value in zip(chunk, (offset[0].numpy() * 100).tolist()):
                results.append({'expected_s': round(t, 4), 'midi': midi, 'offset_ms': round(float(value), 1)})
    return {'notes': results, 'summary': summarize([n['offset_ms'] for n in results]), 'notes_after_end': ignored,
            'audio': {'sha256': hashlib.sha256(audio).hexdigest(), 'seconds': round(seconds, 3), 'sample_rate': sr},
            'model_sha256': predictor.sha256}


# ---------------------------------------------------------------- API
class Body(BaseModel):
    model_config = ConfigDict(extra='forbid')
    learner: str = Field(min_length=1, max_length=80)
    instrument: Literal['violon', 'alto', 'violoncelle', 'contrebasse', 'flute', 'hautbois', 'clarinette', 'basson',
                        'saxophone', 'trompette', 'cor', 'trombone', 'tuba', 'piano', 'voix', 'guitare', 'autre']
    piece: str = Field(min_length=1, max_length=80)
    audio_b64: str = Field(max_length=16_100_000)
    reference_name: str | None = Field(default=None, max_length=120)
    reference_b64: str | None = Field(default=None, max_length=700_000)
    notes: list[tuple[float, int]] | None = Field(default=None, max_length=MAX_NOTES)
    part: str | None = Field(default=None, max_length=80)
    tempo_bpm: float | None = Field(default=None, gt=20, le=300)
    start_s: float = Field(default=0.0, ge=0, le=60)
    confirmed: bool = False


@router.get('/status')
def status():
    st = science.coordination_status()
    fusion.dl_shadow.warm()  # the joint report needs the network: load it while the learner fills the form
    return {'available': bool(st.get('executable')), 'instruments': sorted(INSTRUMENTS), 'tolerance_ms': TOLERANCE_MS,
            'window_s': WINDOW_S, 'max_seconds': MAX_SECONDS, 'original_validation': ORIGINAL_VALIDATION,
            'domain': 'Entraîné sur des enregistrements d’ensemble URMP (cordes, bois, cuivres), une note à la fois. '
                      'Sur ton propre enregistrement, le résultat est indicatif et non validé.',
            'learning_effect': 'Ces mesures ne changent ni ta maîtrise, ni tes séances, ni les conseils.',
            'fusion': {'version': fusion.VERSION, 'kind': 'règles explicites (non entraînées)', 'validation': fusion.VALIDATION}}


def _public(row, detail=False):
    out = {'id': row['id'], 'created_at': row['created_at'], 'instrument': row['instrument'], 'piece': row['piece'],
           'attempt': row['attempt'], 'summary': json.loads(row['summary']), 'reference': json.loads(row['reference']),
           'audio': json.loads(row['audio']), 'model_sha256': row['model_sha256'], 'schema': row['schema']}
    if detail:
        out['notes'] = json.loads(row['notes'])
    return out


@router.post('/analyses')
def create(body: Body):
    if body.instrument not in INSTRUMENTS:
        raise HTTPException(422, {'code': 'hors_domaine', 'detail': 'Le réseau n’a jamais entendu cet instrument (cordes frottées, bois et cuivres seulement) : pas d’analyse plutôt qu’un chiffre trompeur.'})
    if not body.confirmed:
        raise HTTPException(422, {'code': 'confirmation', 'detail': 'Confirme que la référence et le tempo correspondent à l’enregistrement.'})
    with learning.connect() as conn:
        learning._learner(conn, body.learner)
    try:
        audio = _decode(body.audio_b64, MAX_AUDIO_BYTES, 'Enregistrement')
        _, _, seconds = read_audio(audio)
        if body.reference_b64 is not None:
            data = _decode(body.reference_b64, 500_000, 'Partition')
            part, notes = notes_from_score(read_score(body.reference_name or '', data), body.part, body.tempo_bpm, body.start_s)
            reference = {'kind': 'partition', 'name': Path(body.reference_name or '').name, 'part': part,
                         'sha256': hashlib.sha256(data).hexdigest(), 'tempo_bpm': body.tempo_bpm, 'start_s': body.start_s,
                         'reader': 'lecteur symbolique natif de la contribution OMR (MusicXML/MIDI)'}
        elif body.notes:
            notes = [(float(t), int(m)) for t, m in body.notes]
            reference = {'kind': 'liste', 'sha256': hashlib.sha256(json.dumps(notes).encode()).hexdigest()}
        else:
            raise Refused('reference', 'Fournis une partition (MusicXML ou MIDI) ou la liste des notes attendues.')
        if not _lock.acquire(timeout=30):
            raise HTTPException(409, 'Une autre analyse est en cours.')
        try:
            result = analyze(audio, body.instrument, notes)
        finally:
            _lock.release()
    except Refused as exc:
        raise HTTPException(422, {'code': exc.code, 'detail': exc.detail}) from exc
    reference['expected_notes'] = len(notes)
    reference['ignored_after_end'] = result['notes_after_end']
    analysis_id = 'coord-' + uuid.uuid4().hex[:16]
    created = learning._iso(learning._now())
    with learning.connect(write=True) as conn:
        learning._learner(conn, body.learner)
        attempt = conn.execute('SELECT COUNT(*) FROM coordination_analyses WHERE learner=? AND reference_sha256=?',
                               (body.learner, reference['sha256'])).fetchone()[0] + 1
        conn.execute('''INSERT INTO coordination_analyses(id,learner,created_at,instrument,piece,attempt,reference_sha256,
                        reference,audio,notes,summary,model_sha256,schema) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)''',
                     (analysis_id, body.learner, created, body.instrument, body.piece.strip(), attempt, reference['sha256'],
                      json.dumps(reference, ensure_ascii=False), json.dumps(result['audio']), json.dumps(result['notes']),
                      json.dumps(result['summary']), result['model_sha256'], SCHEMA))
        row = conn.execute('SELECT * FROM coordination_analyses WHERE id=?', (analysis_id,)).fetchone()
        out = _public(row, detail=True)
    # Cross-modal report, outside the transaction: it can never block or change the analysis.
    out['fusion'] = fusion.record(analysis_id)
    return out


class ReferenceBody(BaseModel):
    model_config = ConfigDict(extra='forbid')
    reference_name: str = Field(min_length=1, max_length=120)
    reference_b64: str = Field(max_length=700_000)


@router.post('/reference')
def reference(body: ReferenceBody):
    """Parts of a score before any recording is sent, so the learner picks the part actually played."""
    try:
        score = read_score(body.reference_name, _decode(body.reference_b64, 500_000, 'Partition'))
        parts = parts_of(score)
        if not parts:
            raise Refused('reference', 'La partition ne contient aucune note.')
    except Refused as exc:
        raise HTTPException(422, {'code': exc.code, 'detail': exc.detail}) from exc
    names = {p['part_id']: p.get('name') for p in score.get('parts') or []}
    return {'parts': [{'id': k, 'name': names.get(k) or k, 'notes': len(v), 'lowest': min(e['midi_pitch'] for e in v),
                       'highest': max(e['midi_pitch'] for e in v)} for k, v in parts.items()],
            'tempos': [{'start': float(t['start']), 'bpm': float(t['bpm'])} for t in score.get('tempos') or []]}


@router.get('/learners/{learner_id}/analyses')
def history(learner_id: str):
    with learning.connect() as conn:
        learning._learner(conn, learner_id)
        rows = conn.execute('SELECT * FROM coordination_analyses WHERE learner=? ORDER BY created_at DESC', (learner_id,)).fetchall()
    return {'analyses': [_public(r) for r in rows]}


# An analysis is reached through the profile that owns it: profiles are not authentication, but one profile's
# page never shows or deletes another profile's recording by mistake.
@router.get('/learners/{learner_id}/analyses/{analysis_id}')
def detail(learner_id: str, analysis_id: str):
    with learning.connect() as conn:
        row = conn.execute('SELECT * FROM coordination_analyses WHERE id=? AND learner=?', (analysis_id, learner_id)).fetchone()
        report = fusion.stored(conn, analysis_id) if row else None
    if not row:
        raise HTTPException(404, 'Analyse inconnue pour ce profil.')
    # Analyses made before the fusion existed get their report now, with the same cut-off (their own date).
    return _public(row, detail=True) | {'fusion': report or fusion.record(analysis_id)}


@router.delete('/learners/{learner_id}/analyses/{analysis_id}')
def remove(learner_id: str, analysis_id: str):
    with learning.connect(write=True) as conn:
        done = conn.execute('DELETE FROM coordination_analyses WHERE id=? AND learner=?', (analysis_id, learner_id)).rowcount
    if not done:
        raise HTTPException(404, 'Analyse inconnue pour ce profil.')
    return {'deleted': True}
