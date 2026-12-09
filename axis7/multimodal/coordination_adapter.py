"""Inference boundary for the original 90-channel GraphNet, without fake trained weights."""
from __future__ import annotations
import hashlib
import importlib
import json
import os
from pathlib import Path
import tempfile

import numpy as np
import torch

from .contracts import Observation, Reference, Unavailable, quarter_to_seconds

CHANNELS = tuple([f'mel_{i}' for i in range(64)]+['positive_flux']+
                 [f'chroma_{i}' for i in range(12)]+
                 [f'expected_pitch_class_{i}' for i in range(12)]+['expected_onset'])
assert len(CHANNELS) == 90


def load_audio(path, *, start_s=None):
    import soundfile as sf
    from scipy.signal import resample_poly
    from math import gcd
    with sf.SoundFile(path) as f:
        sr = f.samplerate
        if start_s is not None:
            if not np.isfinite(start_s) or start_s < 0:
                raise ValueError('Invalid recording window')
            f.seek(int(round(start_s*sr))); x=f.read(int(4*sr), dtype='float32', always_2d=True)
            if len(x) != 4*sr:
                raise Unavailable('incomplete_window', 'Native producer requires a complete four-second window')
        else:
            x=f.read(dtype='float32', always_2d=True)
    if not len(x) or not np.isfinite(x).all():
        raise ValueError('Unreadable/nonfinite audio')
    y=x.mean(axis=1)
    if sr != 16000:
        g=gcd(sr,16000);y=resample_poly(y,16000//g,sr//g)
    return np.asarray(y, dtype=np.float32),16000


def native():
    # Keep JIT caches inside the isolated workspace, not the system Python installation.
    cache=Path(__file__).resolve().parents[2]/'runtime/numba-cache'
    cache.mkdir(parents=True,exist_ok=True)
    os.environ.setdefault('NUMBA_CACHE_DIR',str(cache))
    try:
        return importlib.import_module('axis7.multimodal._coordination_original')
    except ModuleNotFoundError as exc:
        raise Unavailable('definitions_unavailable', 'Run scripts/extract_coordination_definitions.py with the original notebook') from exc


def prepare_graph_tensor(path, expected_ms, pitches, *, start_s=0.):
    times=np.asarray(expected_ms,dtype=float);mi=np.asarray(pitches)
    if times.ndim != 1 or len(times) != len(mi) or not len(times) or not np.isfinite(times).all():
        raise ValueError('One finite expected time per pitched event required')
    if np.any(times < 0) or np.any(times > 4000) or np.any(np.diff(times) <= 0):
        raise Unavailable('ambiguous_correspondence', 'Select a strictly ordered monophonic window; simultaneous/duplicate events require resolution')
    if not np.issubdtype(mi.dtype,np.integer) or np.any((mi<0)|(mi>127)):
        raise ValueError('Verified integer MIDI pitches required')
    y,sr=load_audio(path,start_s=start_s);n=native()
    import soundfile as sf
    with tempfile.TemporaryDirectory(prefix='declic-features-') as d:
        temp=Path(d)/'window.wav';sf.write(temp,y,sr,subtype='FLOAT')
        mel,flux=n.feat_audio(temp);chroma=n.feat_chroma(temp)
    expected=np.zeros((13,n.NF),np.float32);f=np.round(times/n.FR_MS).astype(int)
    for i,a in enumerate(f):
        b=f[i+1] if i+1<len(f) else n.NF
        if 0<=a<n.NF:
            expected[mi[i]%12,a:max(a+1,min(b,n.NF))]=1.;expected[12,a]=1.
    features=np.pad(np.concatenate([mel,flux,chroma,expected]),((0,0),(n.PADF,n.PADF)))
    if features.shape != (90,571) or not np.isfinite(features).all():
        raise ValueError('Native feature shape or finiteness failure')
    return {'x':torch.from_numpy(features)[None], 'e_ms':torch.tensor(times,dtype=torch.float32)[None],
            'midi':torch.tensor(mi,dtype=torch.long)[None], 'nmask':torch.ones((1,len(mi)),dtype=torch.bool),
            'channels':CHANNELS, 'window_start_s':start_s, 'units':'graph output in 100 ms; convert by multiplying 100'}


def expected_events(ref: Reference, *, part_id, alignment_origin_s, window_start_s):
    events=[e for e in ref.events if e.part_id==part_id and not e.rest]
    expected=[(e,quarter_to_seconds(e.onset_quarter,ref.tempos,offset_s=alignment_origin_s)) for e in events]
    selected=[(e,(t-window_start_s)*1000) for e,t in expected if window_start_s<=t<window_start_s+4]
    if not selected:
        raise Unavailable('no_reference_events','No confirmed events in this window')
    return selected


class CoordinationPredictor:
    def __init__(self, checkpoint, config, *, expected_sha256=None):
        checkpoint=Path(checkpoint)
        # This check happens before even constructing a randomly initialized network.
        if not checkpoint.is_file():
            raise Unavailable('checkpoint_missing','Original coordination state_dict is required; no substitute predictions')
        self.sha256=hashlib.sha256(checkpoint.read_bytes()).hexdigest()
        if expected_sha256 and self.sha256!=expected_sha256:
            raise ValueError('Checkpoint hash mismatch')
        c=json.loads(Path(config).read_text()) if isinstance(config,(str,Path)) else config
        for k,v in {'SR_M':16000,'HOP':160,'N_MELS':64,'CTX_MS':600}.items():
            if c.get(k)!=v:raise ValueError(f'Incompatible original preprocessing: {k}')
        self.model=native().DeclicGraphNet(90)
        state=torch.load(checkpoint,map_location='cpu',weights_only=True)
        self.model.load_state_dict(state,strict=True);self.model.eval()

    def predict(self, batch, *, events, reference_revision, learner, attempt, exercise):
        if len(events)!=batch['midi'].shape[1]:raise ValueError('Event/tensor correspondence mismatch')
        with torch.inference_mode():
            _,offset,_=self.model(batch['x'],batch['e_ms'],batch['midi'],batch['nmask'])
        values=offset[0].cpu().numpy()*100.
        if not np.isfinite(values).all():raise ValueError('Nonfinite native model output')
        return [Observation(observation_id=f'{attempt}:{e.event_id}:{e.occurrence}', learner=learner,
                  attempt=attempt,exercise=exercise,reference_revision=reference_revision,
                  event_id=e.event_id,part_id=e.part_id,occurrence=e.occurrence,
                  status='measured',offset_ms=float(value),producer=f'colleague-graph:{self.sha256}',provenance='real')
                for e,value in zip(events,values)]
