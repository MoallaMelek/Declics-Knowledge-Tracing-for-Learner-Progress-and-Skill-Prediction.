"""Physically specified monophonic exercises, not random IDs labelled as difficulty."""
from __future__ import annotations
import hashlib,json
from fractions import Fraction
import numpy as np
from ..contracts import Event,Reference,Tempo,digest,quarter_to_seconds

FEATURE_NAMES=('note_density_per_quarter','pitch_range_octaves','mean_interval_octaves',
               'rhythmic_duration_cv','rest_fraction','bpm_over_120','tempo_change_fraction',
               'repeated_motif_fraction','short_note_fraction')


def make_catalog(seed=20261207,n_families=8,per_family=8):
    rng=np.random.default_rng(seed);catalog=[]
    patterns=[(.5,.5,1.,1.),(.25,.25,.5,1.),(1.,.5,.25,.25),(.75,.25,.5,.5),
              (1/3,1/3,1/3,1.),(.25,.5,.25,1.),(1.5,.5,1.,1.),(.25,.25,.25,.25)]
    for family in range(n_families):
        for variant in range(per_family):
            durations=patterns[family%len(patterns)];n=24+4*(variant%5)
            motif=np.clip(60+np.cumsum(rng.choice([-4,-2,-1,0,1,2,4],size=8)),55,88).astype(int)
            tempo=int(60+10*variant+5*family);events=[];position=Fraction(0)
            for j in range(n):
                dur=Fraction(durations[j%4]).limit_denominator(12);rest=(j%11==10 and family%2==1)
                pitch=None if rest else int(motif[j%8]+12*(variant%2))
                pitch=min(pitch,100) if pitch is not None else None
                events.append(Event(event_id=f'n{j:03}',part_id='P1',onset_quarter=float(position),duration_quarter=float(dur),
                                    midi=pitch,measure=str(int(position//4)+1),voice='1'))
                position+=dur
            tempos=[Tempo(quarter=0,bpm=tempo,verified=True)]
            if family in (3,5,7):tempos.append(Tempo(quarter=events[n//2].onset_quarter,bpm=tempo*(1+.08*(variant+1)),verified=True))
            pitches=np.array([e.midi for e in events if not e.rest]);ds=np.array([e.duration_quarter for e in events if not e.rest])
            features=np.array([len(pitches)/float(position),(pitches.max()-pitches.min())/12,
                np.abs(np.diff(pitches)).mean()/12,ds.std()/ds.mean(),sum(e.rest for e in events)/n,
                tempo/120,abs(tempos[-1].bpm-tempo)/tempo,(n-8)/n,float((ds<.5).mean())],np.float32)
            # Content-derived demands, not arbitrary item difficulty attached to an ID.
            demands=np.clip([.15+.18*features[0]+.16*features[5],
                             .12+.45*features[3]+.25*features[6],
                             .12+.35*features[1]+.7*features[2]+.1*features[8]],.05,.95)
            content={'events':[e.model_dump() for e in events],'tempos':[t.model_dump() for t in tempos]}
            revision=digest(content);opaque=hashlib.sha256(('catalog:'+revision).encode()).hexdigest()[:16]
            ref=Reference(reference_id='syn-'+opaque,revision=revision,source_sha256=revision,kind='symbolic',
                provenance='synthetic exact reference; not an optical OMR output',instrument='violin-monophonic',
                events=tuple(events),tempos=tuple(tempos),scope='generated_written_order_with_repeated_motif')
            notes=[e for e in events if not e.rest]
            catalog.append({'id':ref.reference_id,'family':family,'reference':ref.model_dump(mode='json'),
                'features':features.tolist(),'feature_names':list(FEATURE_NAMES),'demands':demands.tolist(),
                'note_ids':[e.event_id for e in notes],'pitches':[e.midi for e in notes],
                'expected_ms':[1000*quarter_to_seconds(e.onset_quarter,ref.tempos) for e in notes],
                'duration_quarters':float(position),'end_seconds':quarter_to_seconds(float(position),ref.tempos)})
    return catalog
