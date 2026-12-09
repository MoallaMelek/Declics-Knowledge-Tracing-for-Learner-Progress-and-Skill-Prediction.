"""Discriminating tests added during the Claude finalisation (2026-12-07).

Each test would fail if a scientific or technical guarantee were broken: summaries not recomputable
from saved predictions, seed averages silently turned into an ensemble, temporal runs not matching
the historical study, previews served for another PDF revision, producer states frozen as static
labels, alignment estimates promoted to validated alignments, or the coordination connection
accepting unchecked, synthetic or misplaced outputs. Synthetic fixtures are labelled as such and
written only to pytest temporary folders.
"""
from argparse import Namespace
from pathlib import Path
import importlib.util
import json
import shutil

import numpy as np
import pytest
from fastapi.testclient import TestClient

from axis7.data import ROOT
from axis7.multimodal import api
from axis7.multimodal.analysis import per_participant_mae, read_predictions, seed_variability, temporal_consistency
from axis7.multimodal.contracts import Event, Observation, Reference, Tempo
from axis7.server import app

client = TestClient(app)
V1 = ROOT / 'artifacts/multimodal/violin-ar-20261207-v1'
DATA = ROOT / 'runtime/multimodal'
needs_v1 = pytest.mark.skipif(not (V1 / 'predictions.csv').exists(), reason='v1 experiment artifacts absent')
needs_data = pytest.mark.skipif(not (DATA / 'dataset.json').exists(), reason='prepared Violin AR data absent')


# ---------------------------------------------------------------- post-hoc analyses of saved v1 results
@needs_v1
def test_saved_summary_is_exactly_recomputable_from_saved_predictions():
    result = seed_variability(V1)
    assert result['summary_recomputation_max_abs_difference'] < 1e-12
    summary = json.loads((V1 / 'summary.json').read_text())
    primary = {r['model']: r['MAE'] for r in summary['primary']}
    h = result['seed_variability']['H']['primary']
    assert set(h['per_seed']) == {'GRU-H-s42', 'GRU-H-s43', 'GRU-H-s44'}
    assert h['mean'] == pytest.approx(np.mean([primary[m] for m in h['per_seed']]), abs=1e-12)
    assert h['sd'] == pytest.approx(np.std([primary[m] for m in h['per_seed']], ddof=1), abs=1e-12)
    assert 'HC' not in result['seed_variability'] and 'HSC' not in result['seed_variability']


@needs_v1
def test_seed_mean_is_mean_of_errors_not_an_ensemble_prediction():
    result = seed_variability(V1)
    rows = read_predictions(V1)
    seeds = ['GRU-H-s42', 'GRU-H-s43', 'GRU-H-s44']
    per_seed = [per_participant_mae(rows, m, primary=True) for m in seeds]
    for line in result['per_participant_primary']:
        p = line['learner']
        assert line['GRU-H-seed-mean'] == pytest.approx(np.mean([d[p] for d in per_seed]), abs=1e-12)
    # An ensemble (averaging predictions first) gives different numbers on this data: guard the wording.
    ensemble = {}
    for r in rows:
        if r['model'] in seeds and r['future_trial'] == 4:
            ensemble.setdefault((r['learner'], r['sample']), []).append((r['prediction'], r['observed_PD']))
    ens = {}
    for (learner, _), v in ensemble.items():
        ens.setdefault(learner, []).append(abs(np.mean([a for a, _ in v]) - v[0][1]))
    assert any(abs(np.mean(ens[l['learner']]) - l['GRU-H-seed-mean']) > 1e-6 for l in result['per_participant_primary'])
    assert any('not an ensemble' in n for n in result['notes'])


@needs_v1
def test_post_hoc_persistence_comparisons_are_labelled_and_grouped_by_people():
    result = seed_variability(V1)
    rows = {c['model']: c for c in result['post_hoc_vs_persistence']}
    assert 'last-observed' not in rows and len(rows) == 11
    assert all(c['people'] == 11 and 0 <= c['people_where_model_is_better'] <= 11 for c in rows.values())
    low, high = rows['GRU-H-s42']['post_hoc_grouped_bootstrap_95_percentile']
    assert low < rows['GRU-H-s42']['MAE_difference_model_minus_persistence'] < high
    assert result['provenance'].startswith('post_hoc')
    # Persistence is the strongest primary model: every mean difference is positive on v1.
    assert all(c['MAE_difference_model_minus_persistence'] > 0 for c in rows.values())


@needs_v1
def test_replica_with_final_code_reproduces_v1_predictions_bit_for_bit():
    replica = ROOT / 'artifacts/multimodal/violin-ar-20261207-replica-r1'
    if not (replica / 'predictions.csv').exists():
        pytest.skip('replica not run')
    a = {(r['model'], r['sample']): r['prediction'] for r in read_predictions(V1)}
    b = {(r['model'], r['sample']): r['prediction'] for r in read_predictions(replica)}
    assert a == b
    pa, pb = (json.loads((d / 'protocol.json').read_text()) for d in (V1, replica))
    assert [k for k in pa if pa[k] != pb.get(k)] == ['implementation_sha256']
    assert pa['implementation_sha256']['models.py'] == pb['implementation_sha256']['models.py']
    assert pa['implementation_sha256']['longitudinal.py'] == pb['implementation_sha256']['longitudinal.py']


def test_temporal_runs_reproduce_historical_phase7_and_show_no_gap_benefit():
    if not (ROOT / 'artifacts/multimodal/temporal-verification.json').exists():
        pytest.skip('temporal study not run')
    t = temporal_consistency(ROOT)
    assert len(t['runs']) == 6 and {r['seed'] for r in t['runs']} == {42, 17, 83}
    assert t['max_abs_difference_with_historical_phase7'] < 1e-6
    assert len({r['trainable_parameters'] for r in t['runs']}) == 1
    effects = [p['past_gaps_minus_gru_test_MAE'] for p in t['paired_by_seed']]
    assert max(map(abs, effects)) < .001 and min(effects) < 0 < max(effects)
    assert t['Violin_AR_calendar_gaps_available'] is False


# ---------------------------------------------------------------- laboratory routes
@needs_data
def test_score_preview_is_png_of_matching_pdf_revision_and_not_called_omr(tmp_path, monkeypatch):
    r = client.get('/api/multimodal/score-preview/F1')
    if r.status_code == 503:
        pytest.skip('previews not rendered')
    assert r.status_code == 200 and r.content[:8] == b'\x89PNG\r\n\x1a\n'
    assert 'not OMR' in r.headers['x-declic-role'] and r.headers['x-declic-pages'] == '2'
    for bad in ('F9', '..%2Fdataset.json', 'F1.png'):
        assert client.get(f'/api/multimodal/score-preview/{bad}').status_code == 404
    shutil.copy(DATA / 'dataset.json', tmp_path / 'dataset.json')
    shutil.copytree(DATA / 'score-previews', tmp_path / 'score-previews')
    monkeypatch.setenv('DECLIC_MULTIMODAL_DATA', str(tmp_path))
    manifest = json.loads((tmp_path / 'score-previews/manifest.json').read_text())
    manifest['previews']['F1']['source_sha256'] = '0' * 64  # preview made from another PDF revision
    (tmp_path / 'score-previews/manifest.json').write_text(json.dumps(manifest))
    assert client.get('/api/multimodal/score-preview/F1').status_code == 409
    png = tmp_path / 'score-previews' / manifest['previews']['F2']['file']
    png.write_bytes(png.read_bytes() + b'tampered')
    assert client.get('/api/multimodal/score-preview/F2').status_code == 409


def _dataset_copy(tmp_path, mutate):
    data = json.loads((DATA / 'dataset.json').read_text(encoding='utf-8'))
    mutate(data)
    (tmp_path / 'dataset.json').write_text(json.dumps(data), encoding='utf-8')
    return tmp_path


@needs_data
@pytest.mark.parametrize('scope,provenance,expected,loaded', [
    ('all', 'real', 'genuine_features_available', True),
    ('half', 'real', 'partial_real_features', True),
    ('all', 'synthetic', 'checkpoint_missing', False)])
def test_producer_states_follow_the_active_dataset(tmp_path, monkeypatch, scope, provenance, expected, loaded):
    def mutate(data):
        rows = [r for s in data['sequences'] for r in s['rows']]
        for r in rows[:len(rows) if scope == 'all' else len(rows) // 2]:
            r.update(coordination_available=True, coordination_provenance=provenance,
                     coordination_checkpoint_sha256='f' * 64,
                     coordination={'signed_median_ms': 1., 'median_absolute_ms': 2., 'mad_ms': 1., 'observed_within_fraction': .5})
    monkeypatch.setenv('DECLIC_MULTIMODAL_DATA', str(_dataset_copy(tmp_path, mutate)))
    p = client.get('/api/multimodal/producers').json()['producers']['coordination']
    assert p['status'] == expected and p['trained_model_loaded'] is loaded
    assert p['rows'] == 88 and p['rows_with_real_coordination'] == (0 if provenance != 'real' else 88 if scope == 'all' else 44)


@needs_data
def test_real_dataset_reports_missing_checkpoint_and_no_accepted_optical_reference():
    d = client.get('/api/multimodal/overview').json()
    assert d['producers']['coordination']['status'] == 'checkpoint_missing'
    assert d['producers']['omr']['optical_reference_accepted'] is False
    assert d['producers']['omr']['full_symbolic_references'] == 0
    assert d['active']['run'] == 'violin-ar-20261207-v1' and d['active']['run_status'] == 'complete'


@needs_data
def test_alignment_routes_never_present_estimates_as_validated_alignment():
    a = client.get('/api/multimodal/alignment').json()
    if a['status'] == 'not_run':
        pytest.skip('alignment diagnostic not run')
    assert a['status'] == 'diagnostic_estimate_not_validated'
    assert a['confirmed_score_to_audio_alignment'] is False and a['note_level_verified'] == 0
    assert a['n_recordings'] == 88 == len(a['records'])
    r = client.get(f"/api/multimodal/alignment/{a['records'][0]['key']}").json()
    assert 'not a note-level alignment' in r['warning']
    assert client.get('/api/multimodal/alignment/P999_T1_3D_F1').status_code == 404


def test_every_status_code_emitted_by_the_api_has_a_french_label():
    js = (ROOT / 'web/multimodal.js').read_text(encoding='utf-8')
    codes = ['exploratory_out_of_participant_prediction', 'coordination_unavailable', 'trained_model_unavailable',
             'dataset_revision_mismatch', 'target_or_information_mismatch', 'not_an_eligible_heldout_model',
             'independent_timing_labels_not_available', 'symbolic_connector_ready', 'review_required_on_tested_examples',
             'checkpoint_missing', 'genuine_features_available', 'partial_real_features', 'confirmed_reference_required',
             'control_reference_missing', 'control_mismatch', 'manifest_invalid', 'output_outside_artifacts',
             'observation_not_real', 'diagnostic_estimate_not_validated', 'coarse_estimate_only']
    assert [c for c in codes if f'{c}:' not in js] == []
    assert "'Three optimization seeds are not three population replications'" in js


# ---------------------------------------------------------------- coordination connection procedure
def _connect_module():
    spec = importlib.util.spec_from_file_location('connect_coordination', ROOT / 'scripts/connect_coordination.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _args(tmp_path, **kw):
    values = dict(checkpoint=str(tmp_path / 'missing.pt'), config=str(tmp_path / 'config.json'), sha256=None,
                  reference_map=None, alignment_map=None, control=None, dataset=str(tmp_path / 'data/dataset.json'),
                  output=str(tmp_path / 'out'), allow_any_output=True)
    values.update(kw)
    return Namespace(**values)


def _status(tmp_path):
    return json.loads((tmp_path / 'out/connection-status.json').read_text(encoding='utf-8'))['steps']


def test_connection_blocks_before_any_network_when_checkpoint_is_missing(tmp_path):
    module = _connect_module()
    assert module.connect(_args(tmp_path)) == 2
    steps = _status(tmp_path)
    assert steps[-1]['stage'] == 'blocked' and steps[-1]['status'] == 'checkpoint_missing'
    assert not (tmp_path / 'data').exists()


def test_connection_refuses_an_output_the_laboratory_cannot_read(tmp_path):
    module = _connect_module()
    assert module.connect(_args(tmp_path, allow_any_output=False)) == 2
    assert not (tmp_path / 'out').exists()


SYNTHETIC_REF = Reference(reference_id='synthetic', revision='synthetic-r1', source_sha256='b' * 64, kind='symbolic',
                          provenance='SYNTHETIC test fixture', instrument='violin',
                          events=tuple(Event(event_id=str(i), part_id='P1', onset_quarter=i, duration_quarter=1, midi=67 + i)
                                       for i in range(3)), tempos=(Tempo(quarter=0, bpm=120, verified=True),))


class SyntheticPredictor:
    """Stands in for the colleague network in tests only; never used for a scientific result."""
    offsets = (10., -20., 30.)
    provenance = 'real'  # what the genuine producer would emit; the tests flip it to 'synthetic'

    def __init__(self, *args, **kwargs):
        self.sha256 = 'c' * 64

    def predict(self, batch, *, events, reference_revision, learner, attempt, exercise):
        return [Observation(observation_id=f'{attempt}:{e.event_id}', learner=learner, attempt=attempt, exercise=exercise,
                            reference_revision=reference_revision, event_id=e.event_id, part_id=e.part_id,
                            status='measured', offset_ms=self.offsets[int(e.event_id)], producer='synthetic-test-double',
                            provenance=self.provenance) for e in events]


def _synthetic_world(tmp_path, monkeypatch, module, *, control_offsets, provenance='real'):
    monkeypatch.setattr(module, 'CoordinationPredictor', type('P', (SyntheticPredictor,), {'provenance': provenance}))
    monkeypatch.setattr(module, 'import_reference', lambda *a, **k: SYNTHETIC_REF)
    monkeypatch.setattr(module, 'expected_events', lambda ref, **k: [(e, 100. * i) for i, e in enumerate(ref.events)])
    monkeypatch.setattr(module, 'prepare_graph_tensor', lambda *a, **k: {'synthetic': True})
    data_dir = tmp_path / 'data'
    data_dir.mkdir()
    rows = [{'key': f'S1_T{t}', 'trial': t} for t in (1, 2)]
    (data_dir / 'dataset.json').write_text(json.dumps({'sequences': [{'learner': 'S1', 'fragment': 'F1', 'rows': rows}]}))
    window = {'confirmed': True, 'evidence': 'synthetic', 'reference_revision': 'synthetic-r1', 'window_starts_s': [0.],
              'part_id': 'P1', 'origin_s': 0., 'audio': 'synthetic.wav'}
    files = {'refs.json': {'F1': {'source': 'synthetic.musicxml', 'provenance': 'SYNTHETIC', 'tempo_verified': True}},
             'maps.json': {r['key']: window for r in rows},
             'control.json': window | {'fragment': 'F1'} | ({'expected_offsets_ms': control_offsets} if control_offsets else {})}
    for name, value in files.items():
        (tmp_path / name).write_text(json.dumps(value))
    (tmp_path / 'synthetic.pt').write_bytes(b'not a real checkpoint')
    return _args(tmp_path, checkpoint=str(tmp_path / 'synthetic.pt'), reference_map=str(tmp_path / 'refs.json'),
                 alignment_map=str(tmp_path / 'maps.json'), control=str(tmp_path / 'control.json'))


@pytest.mark.parametrize('control,code', [(None, 'control_reference_missing'), ([10., -20., 31.5], 'control_mismatch'),
                                          ([10., -20.], 'control_mismatch')])
def test_connection_requires_control_to_reproduce_recorded_colleague_offsets(tmp_path, monkeypatch, control, code):
    module = _connect_module()
    args = _synthetic_world(tmp_path, monkeypatch, module, control_offsets=control)
    assert module.connect(args, experiment=lambda *a, **k: pytest.fail('must not train')) == 2
    assert _status(tmp_path)[-1]['status'] == code
    assert not (tmp_path / 'data/active.json').exists()


def test_connection_rejects_non_real_observations(tmp_path, monkeypatch):
    module = _connect_module()
    args = _synthetic_world(tmp_path, monkeypatch, module, control_offsets=[10., -20., 30.], provenance='synthetic')
    assert module.connect(args, experiment=lambda *a, **k: pytest.fail('must not train')) == 2
    assert _status(tmp_path)[-1]['status'] == 'observation_not_real'


def test_connection_writes_new_revision_and_pointer_only_after_every_check(tmp_path, monkeypatch):
    module = _connect_module()
    args = _synthetic_world(tmp_path, monkeypatch, module, control_offsets=[10.2, -20., 30.])
    real_pointer = DATA / 'active.json'
    before = real_pointer.read_bytes() if real_pointer.exists() else None
    calls = []

    def fake_experiment(dataset, output, conditions):
        calls.append((Path(dataset), Path(output), conditions))
        return {'checkpoints_trained': 0, 'matrix': {c: 'synthetic test only' for c in conditions}}
    assert module.connect(args, experiment=fake_experiment) == 0
    steps = _status(tmp_path)
    assert [s['stage'] for s in steps] == ['checkpoint', 'original_control', 'dataset', 'experiments', 'laboratory']
    assert steps[1]['detail']['max_abs_difference_ms'] == pytest.approx(.2)
    revision = tmp_path / 'data/out-dataset-with-coordination.json'
    rows = json.loads(revision.read_text())['sequences'][0]['rows']
    assert all(r['coordination_provenance'] == 'real' and r['coordination']['coverage'] == 1. for r in rows)
    assert rows[0]['coordination']['signed_median_ms'] == 10.
    assert json.loads((tmp_path / 'data/dataset.json').read_text())['sequences'][0]['rows'][0].get('coordination') is None
    assert calls == [(revision, tmp_path / 'out/experiment', ('H', 'HS', 'HC', 'HSC'))]
    pointer = json.loads((tmp_path / 'data/active.json').read_text())
    assert pointer['dataset'] == revision.name and Path(pointer['run']) == (tmp_path / 'out/experiment').resolve()
    assert (real_pointer.read_bytes() if real_pointer.exists() else None) == before
    # A second connection cannot overwrite the revision it produced.
    assert module.connect(args, experiment=fake_experiment) == 2
    assert _status(tmp_path)[-1]['status'] == 'validation_failed'
