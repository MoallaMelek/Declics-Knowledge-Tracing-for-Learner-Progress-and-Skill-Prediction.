"""Single fail-closed command that connects the genuine coordination producer to O08.

Written by Codex; hardened during the Claude finalisation (2026-12-07):
* the control inference must now reproduce offsets recorded by the colleague
  (predictions_validation.csv) within a tolerance, otherwise the weights are not accepted;
* malformed manifests (missing keys, wrong types) stop the procedure with a logged status;
* the output must live under artifacts/multimodal so that the laboratory can read it.

It never trains or modifies the colleague model and never guesses a timing origin. Every stage is
written to <output>/connection-status.json, also when the procedure is blocked.
"""
from pathlib import Path
import argparse, json

import numpy as np

from axis7.data import ROOT
from axis7.multimodal.coordination_adapter import CoordinationPredictor, expected_events, prepare_graph_tensor
from axis7.multimodal.omr_adapter import import_reference, adapt_optical
from axis7.multimodal.fusion import fuse_attempt
from axis7.multimodal.contracts import Unavailable
from axis7.multimodal.experiment import run


def connect(args, *, experiment=run):
    out = Path(args.output)
    steps = []

    def log(stage, status, detail):
        steps.append({'stage': stage, 'status': status, 'detail': detail})
        (out / 'connection-status.json').write_text(json.dumps({'steps': steps}, indent=2, ensure_ascii=False),
                                                    encoding='utf-8')
    try:
        allowed = (ROOT / 'artifacts/multimodal').resolve()
        if not getattr(args, 'allow_any_output', False) and not out.resolve().is_relative_to(allowed):
            raise Unavailable('output_outside_artifacts', f'Use an output folder under {allowed}')
        out.mkdir(parents=True, exist_ok=True)

        # 1. Genuine weights: existence before construction, preprocessing config, strict state_dict.
        model = CoordinationPredictor(args.checkpoint, args.config, expected_sha256=args.sha256)
        log('checkpoint', 'loaded', {'sha256': model.sha256, 'strict_state_dict': True, 'channels': 90})
        if not args.reference_map or not args.alignment_map or not args.control:
            raise Unavailable('confirmed_reference_required',
                              'Supply reference-map.json, alignment-map.json and an original control manifest; '
                              'no timing origins are guessed')
        refs = json.loads(Path(args.reference_map).read_text(encoding='utf-8'))
        maps = json.loads(Path(args.alignment_map).read_text(encoding='utf-8'))
        control = json.loads(Path(args.control).read_text(encoding='utf-8'))
        data_path = Path(args.dataset)
        data = json.loads(data_path.read_text(encoding='utf-8'))
        root = data_path.parent

        # 2. Accepted musical references (symbolic, reviewed or accepted optical).
        references = {}
        for fragment, r in refs.items():
            if not r.get('tempo_verified') or not r.get('provenance'):
                raise Unavailable('reference_not_accepted', 'Reference and tempo require explicit supporting provenance')
            if 'optical_analysis' in r:
                analysis = json.loads(Path(r['optical_analysis']).read_text(encoding='utf-8'))
                references[fragment] = adapt_optical(analysis, Path(r['source']).read_bytes(), provenance=r['provenance'],
                                                     instrument='violin', tempo_verified=True)
            else:
                references[fragment] = import_reference(r['source'], provenance=r['provenance'], instrument='violin',
                                                        tempo_verified=True, kind=r.get('kind', 'symbolic'))

        def observe(record, ref, learner, attempt, exercise):
            if not record.get('confirmed') or not record.get('evidence'):
                raise Unavailable('ambiguous_correspondence',
                                  'Alignment needs explicit confirmation and evidence; DTW estimates alone are not accepted')
            if record.get('reference_revision') != ref.revision:
                raise Unavailable('reference_revision_mismatch', 'Alignment is for another reference revision')
            observations = []
            for start in record['window_starts_s']:
                chosen = expected_events(ref, part_id=record['part_id'], alignment_origin_s=record['origin_s'],
                                         window_start_s=start)
                tensors = prepare_graph_tensor(record['audio'], [t for _, t in chosen], [e.midi for e, _ in chosen],
                                               start_s=start)
                observations.extend(model.predict(tensors, events=[e for e, _ in chosen], reference_revision=ref.revision,
                                                  learner=learner, attempt=attempt, exercise=exercise))
            return observations

        # 3. Control: the loaded weights must reproduce offsets the colleague recorded.
        cr = references[control['fragment']]
        control_obs = observe(control, cr, 'control', 'original-control', control['fragment'])
        expected = control.get('expected_offsets_ms')
        if not expected:
            raise Unavailable('control_reference_missing',
                              'Copy the recorded offsets of this control window from the colleague predictions_validation.csv '
                              'into expected_offsets_ms; an unchecked control does not validate the weights')
        if any(o.provenance != 'real' for o in control_obs):
            raise Unavailable('observation_not_real', 'The control inference must come from the genuine producer')
        got = np.array([o.offset_ms for o in control_obs], dtype=float)
        expected = np.asarray(expected, dtype=float)
        tolerance = float(control.get('tolerance_ms', 1.0))
        if got.shape != expected.shape:
            raise Unavailable('control_mismatch', f'{len(got)} control offsets predicted, {len(expected)} recorded')
        gap = float(np.max(np.abs(got - expected)))
        if not gap <= tolerance:
            raise Unavailable('control_mismatch', f'Control offsets differ by {gap:.3f} ms > {tolerance} ms')
        log('original_control', 'verified', {'events': len(got), 'max_abs_difference_ms': gap, 'tolerance_ms': tolerance,
                                             'fused': fuse_attempt(cr, control_obs, learner='control', attempt='original-control',
                                                                   exercise=control['fragment'])})

        # 4. Coordination features for every Violin AR attempt; no partial dataset is written.
        for s in data['sequences']:
            ref = references.get(s['fragment'])
            if not ref:
                raise Unavailable('reference_missing', s['fragment'])
            for r in s['rows']:
                if r['key'] not in maps:
                    raise Unavailable('alignment_missing', r['key'])
                result = fuse_attempt(ref, observe(maps[r['key']], ref, s['learner'], r['key'], s['fragment']),
                                      learner=s['learner'], attempt=r['key'], exercise=s['fragment'])
                if not result['coordination_available']:
                    raise Unavailable('observation_unavailable', r['key'])
                if result['provenance'] != ['real']:
                    raise Unavailable('observation_not_real', f"{r['key']}: {result['provenance']} observations cannot feed HC/HSC")
                r['coordination'] = result['coordination'] | {'coverage': result['coverage']}
                r['coordination_available'] = True
                r['coordination_provenance'] = 'real'
                r['coordination_reference_revision'] = ref.revision
                r['coordination_checkpoint_sha256'] = model.sha256
        target = out / 'dataset-with-coordination.json'
        target.write_text(json.dumps(data, indent=2), encoding='utf-8')
        # New dataset revision beside the media; existing datasets are never replaced.
        export = root / (out.name + '-dataset-with-coordination.json')
        if export.exists():
            raise ValueError('Dataset revision exists; choose another output name')
        export.write_bytes(target.read_bytes())
        log('dataset', 'prepared', str(export))

        # 5. Same pre-declared protocol, now with the four information conditions.
        summary = experiment(export, out / 'experiment', conditions=('H', 'HS', 'HC', 'HSC'))
        log('experiments', 'complete', {'checkpoint_count': summary['checkpoints_trained'], 'matrix': summary['matrix']})

        # 6. Atomic switch of the laboratory pointer (historical O08 serving is untouched).
        active = root / 'active.json'
        temp = active.with_suffix('.next.json')
        temp.write_text(json.dumps({'dataset': export.name, 'run': str((out / 'experiment').resolve())}))
        temp.replace(active)
        log('laboratory', 'ready', 'The multimodal laboratory reads the new active pointer on its next request. '
                                   'Historical O08 serving is unchanged.')
        return 0
    except (Unavailable, ValueError, FileNotFoundError, RuntimeError, KeyError, TypeError) as exc:
        code = getattr(exc, 'code', 'manifest_invalid' if isinstance(exc, (KeyError, TypeError)) else 'validation_failed')
        if out.resolve().is_relative_to((ROOT / 'artifacts/multimodal').resolve()) or getattr(args, 'allow_any_output', False):
            out.mkdir(parents=True, exist_ok=True)
            log('blocked', code, str(exc))
        return 2


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--checkpoint', required=True)
    p.add_argument('--config', required=True)
    p.add_argument('--sha256')
    p.add_argument('--reference-map')
    p.add_argument('--alignment-map')
    p.add_argument('--control')
    p.add_argument('--dataset', default='runtime/multimodal/dataset.json')
    p.add_argument('--output', default='artifacts/multimodal/coordination-connected')
    raise SystemExit(connect(p.parse_args()))
