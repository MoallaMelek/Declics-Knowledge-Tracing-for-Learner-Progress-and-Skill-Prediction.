from __future__ import annotations

import hashlib
import json
import math
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class Unavailable(ValueError):
    def __init__(self, code: str, detail: str):
        super().__init__(detail)
        self.code, self.detail = code, detail


def digest(value) -> str:
    data = json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()
    return hashlib.sha256(data).hexdigest()


class Strict(BaseModel):
    model_config = ConfigDict(extra='forbid', frozen=True, allow_inf_nan=False)


class Tempo(Strict):
    quarter: float = Field(ge=0)
    bpm: float = Field(gt=0, le=1000)
    verified: bool = False


class Event(Strict):
    event_id: str = Field(min_length=1)
    part_id: str = Field(min_length=1)
    onset_quarter: float = Field(ge=0)
    duration_quarter: float = Field(gt=0)
    midi: int | None = Field(default=None, ge=0, le=127)
    voice: str = '1'
    measure: str = ''
    occurrence: int = Field(default=1, ge=1)

    @property
    def rest(self):
        return self.midi is None


class Reference(Strict):
    reference_id: str
    revision: str
    source_sha256: str = Field(pattern=r'^[a-f0-9]{64}$')
    kind: Literal['symbolic', 'optical', 'reviewed']
    provenance: str = Field(min_length=1)
    instrument: str
    events: tuple[Event, ...]
    tempos: tuple[Tempo, ...]
    warnings: tuple[str, ...] = ()
    scope: str = 'written_order'

    @model_validator(mode='after')
    def unique(self):
        keys = [(e.event_id, e.part_id, e.occurrence) for e in self.events]
        if len(set(keys)) != len(keys):
            raise ValueError('Duplicate musical event occurrence')
        ts = [t.quarter for t in self.tempos]
        if len(set(ts)) != len(ts):
            raise ValueError('Ambiguous simultaneous tempo changes')
        return self


class Observation(Strict):
    observation_id: str
    learner: str
    attempt: str
    exercise: str
    reference_revision: str
    event_id: str
    part_id: str
    occurrence: int = Field(default=1, ge=1)
    offset_ms: float | None = None
    status: Literal['measured', 'missing', 'confirmed_omission']
    producer: str
    provenance: Literal['real', 'synthetic', 'historical']
    confirmation: str | None = None

    @model_validator(mode='after')
    def meaning(self):
        if (self.status == 'measured') != (self.offset_ms is not None):
            raise ValueError('Only measured observations carry an offset')
        if self.status == 'confirmed_omission' and not self.confirmation:
            raise ValueError('An absent detector output cannot confirm an omission')
        return self


def quarter_to_seconds(quarter: float, tempos: tuple[Tempo, ...], *, offset_s=0.) -> float:
    if not math.isfinite(quarter) or quarter < 0 or not math.isfinite(offset_s):
        raise ValueError('Finite nonnegative quarter position required')
    ts = sorted(tempos, key=lambda t: t.quarter)
    if not ts or ts[0].quarter != 0 or not all(t.verified for t in ts if t.quarter <= quarter):
        raise Unavailable('tempo_unverified', 'Timing requires a corroborated quarter-note tempo map from position zero')
    if len({t.quarter for t in ts}) != len(ts):
        raise ValueError('Conflicting tempo map')
    value = offset_s
    for i, t in enumerate(ts):
        end = min(quarter, ts[i+1].quarter if i+1 < len(ts) else quarter)
        if end > t.quarter:
            value += (end-t.quarter)*60/t.bpm
        if end == quarter:
            break
    return value


def seconds_to_quarter(seconds: float, tempos: tuple[Tempo, ...], *, offset_s=0.) -> float:
    if not math.isfinite(seconds) or seconds < offset_s:
        raise ValueError('Recording time precedes the confirmed alignment origin')
    ts = sorted(tempos, key=lambda t: t.quarter)
    quarter_to_seconds(0, tuple(ts), offset_s=offset_s)
    elapsed = seconds-offset_s
    for i, t in enumerate(ts):
        if not t.verified:
            raise Unavailable('tempo_unverified', 'Uncorroborated tempo segment')
        if i+1 == len(ts):
            return t.quarter+elapsed*t.bpm/60
        duration = (ts[i+1].quarter-t.quarter)*60/t.bpm
        if elapsed <= duration:
            return t.quarter+elapsed*t.bpm/60
        elapsed -= duration
    raise ValueError('No tempo map')
