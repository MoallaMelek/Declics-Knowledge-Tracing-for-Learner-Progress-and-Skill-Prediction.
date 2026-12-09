"""Wrap the colleague's native Score readers; do not reinterpret rejected optical outputs."""
from pathlib import Path
import hashlib
import importlib
import json
import os
import sys

import numpy as np

from .contracts import Event, Reference, Tempo, Unavailable, digest


def native_modules():
    root = os.environ.get('DECLIC_OMR_ROOT')
    if not root:
        raise Unavailable('producer_unavailable', 'Set DECLIC_OMR_ROOT to the unchanged OMR project')
    source = Path(root)/'src'
    if not (source/'omr/music/score.py').exists():
        raise Unavailable('producer_unavailable', 'Native Score implementation not found')
    if str(source) not in sys.path:
        sys.path.insert(0, str(source))
    return tuple(importlib.import_module('omr.music.'+n) for n in ('score', 'musicxml', 'midi'))


def adapt_score(payload: dict, *, source_bytes: bytes, kind='symbolic', provenance: str,
                instrument='unknown', tempo_verified=False, reference_id='score') -> Reference:
    native, _, _ = native_modules()
    score = native.Score.from_dict(payload)
    normalized = score.to_dict()
    events = []
    for e in normalized['events']:
        events.append(Event(event_id=e['event_id'], part_id=e['part_id'],
                            onset_quarter=e['start'], duration_quarter=e['duration'],
                            midi=e.get('midi_pitch'), voice=str(e.get('voice', '1')),
                            measure=str(e.get('measure', '')), occurrence=1))
    # Written repeats/navigation are retained as warnings, never silently unfolded.
    ts = tuple(Tempo(quarter=t['start'], bpm=t['bpm'], verified=tempo_verified) for t in normalized['tempos'])
    source_hash = hashlib.sha256(source_bytes).hexdigest()
    return Reference(reference_id=reference_id, revision=digest({'source': source_hash, 'kind': kind,
                     'tempo_verified': tempo_verified, 'score': normalized}), source_sha256=source_hash,
                     kind=kind, provenance=provenance, instrument=instrument, events=tuple(events),
                     tempos=ts, warnings=tuple(normalized.get('warnings', [])))


def import_reference(path, *, provenance: str, instrument='unknown', tempo_verified=False,
                     kind='symbolic') -> Reference:
    path = Path(path); data = path.read_bytes()
    native, xml, midi = native_modules()
    suffix = path.suffix.lower()
    if suffix in ('.musicxml', '.xml'):
        score = xml.read_musicxml(data, path.stem)
    elif suffix in ('.mid', '.midi'):
        score = midi.read_midi(data, path.stem)
    elif suffix == '.json':
        score = native.Score.from_dict(json.loads(data))
    else:
        raise ValueError('Use native Score JSON, MusicXML or MIDI; optical images use analyze_optical')
    return adapt_score(score.to_dict(), source_bytes=data, kind=kind, provenance=provenance,
                       instrument=instrument, tempo_verified=tempo_verified, reference_id=path.stem)


def adapt_optical(result: dict, source_bytes: bytes, *, provenance: str, instrument='unknown',
                  tempo_verified=False) -> Reference:
    if result.get('status') != 'predicted' or not result.get('score'):
        raise Unavailable('reference_not_accepted', 'Native optical producer requires review; no accepted score was returned')
    return adapt_score(result['score'], source_bytes=source_bytes, kind='optical', provenance=provenance,
                       instrument=instrument, tempo_verified=tempo_verified)


def analyze_optical(path, output, *, provenance, **kwargs):
    native_modules()
    from omr.recognition.visual_pipeline import analyze_visual
    result = analyze_visual(path, output, **kwargs).to_dict()
    return adapt_optical(result, Path(path).read_bytes(), provenance=provenance)


def score_features(ref: Reference):
    notes = [e for e in ref.events if not e.rest]
    pitches = [e.midi for e in notes]
    end = max((e.onset_quarter+e.duration_quarter for e in ref.events), default=0)
    onsets = {e.onset_quarter for e in notes}
    return {'note_count': len(notes), 'rest_count': sum(e.rest for e in ref.events),
            'parts': len({e.part_id for e in ref.events}), 'duration_quarters': end,
            'notes_per_quarter': len(notes)/end if end else None,
            'pitch_range_semitones': max(pitches)-min(pitches) if pitches else None,
            'median_duration_quarters': float(np.median([e.duration_quarter for e in notes])) if notes else None,
            'simultaneous_note_excess': len(notes)-len(onsets),
            'reference_kind': ref.kind, 'scope': ref.scope,
            'interpretation': 'Structural descriptors; not a validated pedagogical difficulty score'}
