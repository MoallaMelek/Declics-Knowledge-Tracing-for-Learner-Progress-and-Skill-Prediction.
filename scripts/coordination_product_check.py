"""Does the product's coordination path reproduce the colleague's validation?

Runs axis7.coordination_service.analyze (the code behind /api/coordination/analyses, with its input checks and
windowing) on the 400 URMP validation clips, using the expected notes of each clip, and compares the offsets with
(1) the colleague's saved predictions and (2) the artificially injected ground truth. Read-only; writes one JSON.

usage: python scripts/coordination_product_check.py <predictions_validation.csv> <val_audio dir> <out.json>
"""
import collections
import csv
import json
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from axis7 import coordination_service as coord  # noqa: E402

NAMES = {'fl': 'flute', 'cl': 'clarinette', 'vn': 'violon', 'va': 'alto', 'vc': 'violoncelle', 'db': 'contrebasse', 'ob': 'hautbois',
         'bn': 'basson', 'sax': 'saxophone', 'tpt': 'trompette', 'hn': 'cor', 'tbn': 'trombone', 'tba': 'tuba'}
STEP = {'C': 0, 'D': 2, 'E': 4, 'F': 5, 'G': 7, 'A': 9, 'B': 11}
SAVED = 'pred_Graphe-partition_(audio_+_partition)'


def midi(name):
    acc = name[1:-1]
    return 12 * (int(name[-1]) + 1) + STEP[name[0]] + acc.count('#') - acc.count('b')


def main(labels, audio_dir, out):
    clips = collections.defaultdict(list)
    for r in csv.DictReader(open(labels, encoding='utf-8')):
        clips[r['id_sample']].append(r)
    rows, refused, t0 = [], collections.Counter(), time.time()
    for clip, notes in sorted(clips.items()):
        notes.sort(key=lambda r: float(r['instant_attendu_clip_ms']))
        expected = [(float(r['instant_attendu_clip_ms']) / 1000, midi(r['note_attendue'])) for r in notes]
        try:
            got = coord.analyze((Path(audio_dir) / f'{clip}.wav').read_bytes(), NAMES[notes[0]['instrument']], expected)
        except coord.Refused as exc:
            refused[exc.code] += 1
            continue
        by_time = {n['expected_s']: n['offset_ms'] for n in got['notes']}
        for (t, _), r in zip(expected, notes):
            if round(t, 4) in by_time:
                rows.append({'clip': clip, 'profil': r['profil'], 'product': by_time[round(t, 4)], 'saved': float(r[SAVED]), 'truth': float(r['ecart_ms'])})
    diff = [abs(r['product'] - r['saved']) for r in rows]
    err = [abs(r['product'] - r['truth']) for r in rows]
    by_profile = collections.defaultdict(list)
    for r in rows:
        by_profile[r['profil']].append(abs(r['product'] - r['truth']))
    result = {
        'clips': len(clips), 'notes_analysed': len(rows), 'refused_clips': dict(refused), 'seconds': round(time.time() - t0, 1),
        'product_vs_saved': {'max_abs_ms': max(diff), 'within_1ms': sum(d <= 1 for d in diff) / len(diff)},
        'product_vs_truth': {'mae_ms': statistics.mean(err), 'median_ms': statistics.median(err), 'within_80ms': sum(e <= 80 for e in err) / len(err),
                             'by_profile_mae_ms': {k: statistics.mean(v) for k, v in sorted(by_profile.items())}},
        'note': 'Vérité terrain = décalages injectés artificiellement sur URMP (pas des élèves). Chemin produit = analyze() de coordination_service.',
    }
    Path(out).write_text(json.dumps(result, indent=1, ensure_ascii=False), encoding='utf-8')
    print(json.dumps(result, indent=1, ensure_ascii=False))


if __name__ == '__main__':
    main(*sys.argv[1:4])
