"""Small evidence fusion, with expected-event coverage and explicit missingness (Claude 02/03/05)."""
from collections import defaultdict
import numpy as np

from .contracts import Reference, Observation, Unavailable


def fuse_attempt(reference: Reference, observations: list[Observation], *, learner, attempt,
                 exercise, tolerance_ms=80.):
    if not np.isfinite(tolerance_ms) or tolerance_ms <= 0:
        raise ValueError('Versioned positive timing tolerance required')
    expected = {(e.event_id, e.part_id, e.occurrence) for e in reference.events if not e.rest}
    seen, ids = {}, {}
    for o in observations:
        if (o.learner, o.attempt, o.exercise, o.reference_revision) != (learner, attempt, exercise, reference.revision):
            raise ValueError('Cross-learner, attempt, exercise or reference association')
        k = (o.event_id, o.part_id, o.occurrence)
        if k not in expected:
            raise ValueError('Unknown or ambiguous musical event occurrence')
        if o.observation_id in ids and ids[o.observation_id] != o:
            raise ValueError('Conflicting reuse of observation identity')
        ids[o.observation_id] = o
        if k in seen and seen[k] != o:
            # A new window/producer cannot double-vote on the same occurrence.
            if seen[k].model_dump(exclude={'observation_id'}) != o.model_dump(exclude={'observation_id'}):
                raise ValueError('Conflicting observations: explicit resolution required')
        else:
            seen[k] = o
    measured = [o.offset_ms for o in seen.values() if o.status == 'measured']
    omitted = sum(o.status == 'confirmed_omission' for o in seen.values())
    missing = len(expected)-len(measured)-omitted
    good = sum(abs(x) <= tolerance_ms for x in measured)
    C = None
    if measured:
        x = np.asarray(measured)
        C = {'signed_median_ms': float(np.median(x)), 'median_absolute_ms': float(np.median(abs(x))),
             'mad_ms': float(np.median(abs(x-np.median(x)))), 'observed_within_fraction': good/len(x)}
    return {'learner': learner, 'attempt': attempt, 'exercise': exercise,
            'reference_revision': reference.revision, 'expected_events': len(expected),
            'observed_events': len(measured), 'confirmed_omissions': omitted, 'missing_events': missing,
            'coverage': len(measured)/len(expected) if expected else None,
            'success_fraction_bounds': [good/len(expected), (good+missing)/len(expected)] if expected else None,
            'coordination': C, 'coordination_available': C is not None,
            'reference_kind': reference.kind, 'tolerance_ms': tolerance_ms,
            'interpretation': 'Detector-derived observations, not independent learner truth or mastery',
            'provenance': sorted({o.provenance for o in observations})}


def longitudinal_profile(rows, *, cutoff: int):
    if cutoff < 1 or cutoff > len(rows):
        raise ValueError('History cutoff out of bounds')
    past = rows[:cutoff]
    pd = [r['PD'] for r in past]
    trend = float(np.polyfit(np.arange(len(pd)), pd, 1)[0]) if len(pd) > 1 else None
    return {'attempts_observed': cutoff, 'latest_PD': pd[-1], 'PD_change': pd[-1]-pd[0] if cutoff > 1 else None,
            'PD_slope_per_trial': trend, 'latest_dSI': past[-1]['dSI'],
            'coverage': [r['coverage_PD'] for r in past],
            'skill_estimate': {'status': 'descriptive_only', 'value': None,
                               'reason': 'PD is gesture resemblance, not validated general musical mastery'},
            'weaknesses': ([{'indicator': 'PD increases on the observed trials', 'status': 'descriptive',
                            'scope': 'same fragment and condition only'}] if trend is not None and trend > 0 else []),
            'history': past}
