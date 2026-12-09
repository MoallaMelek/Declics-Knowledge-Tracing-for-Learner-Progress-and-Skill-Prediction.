"""Prepare real URMP ensemble takes (read only from declic_work.zip) for Jouer ensemble, with ONE common clock.

URMP tracks of a piece are sample-aligned (same length, same time zero), so they share a time reference. The common
tempo and the instant of the piece's first note are fitted ONCE on the human onset annotations of all tracks together.
Then the product's own pipeline (ensemble_service: common clock -> GraphNet per track -> attacks matched by score
position -> metrics) is run, and the same metrics are computed from the human annotations for comparison."""
import base64, io, json, math, shutil, statistics, sys, zipfile
from pathlib import Path
import numpy as np, soundfile as sf
REPO = Path(r'C:\Users\moall\Documents\Codex\2026-12-08\declic-resolution')
sys.path.insert(0, str(REPO))
from axis7 import coordination_service as coord, ensemble_service as ens  # noqa: E402
DEMO = Path(r'C:\Users\moall\Desktop\DECLIC-DEMO')
SECONDS = 30.0
NAMES = {'fl': 'flute', 'cl': 'clarinette', 'vn': 'violon', 'va': 'alto', 'vc': 'violoncelle'}
LABEL = {'flute': 'Flûte', 'clarinette': 'Clarinette', 'violon': 'Violon', 'alto': 'Alto', 'violoncelle': 'Violoncelle'}
CASES = [('C-ensemble-trio-Hark', '13_Hark_vn_vn_va', 'Hark the Herald (URMP 13), trio'),
         ('D-ensemble-duo-Dance', '03_Dance_fl_cl', 'Dance (URMP 03), duo')]
z = zipfile.ZipFile(r'C:\Users\moall\Downloads\declic_work.zip')
report = {}
for folder, piece, title in CASES:
    out = DEMO / folder; out.mkdir(parents=True, exist_ok=True)
    num, name, *insts = piece.split('_')
    score_name = f'Sco_{piece}.mid'
    score_bytes = z.read(f'{piece}/urmp_raw/{piece}/{score_name}'); (out / score_name).write_bytes(score_bytes)
    score = coord.read_score(score_name, score_bytes); parts = coord.parts_of(score)
    tracks = []
    for i, ins in enumerate(insts, 1):
        txt = z.read(f'{piece}/urmp_raw/{piece}/Notes_{i}_{ins}_{num}_{name}.txt').decode()
        (out / f'annotations_humaines_{i}_{ins}.txt').write_text(txt, encoding='utf-8')
        ann = [(float(l.split()[0]), int(round(69 + 12 * math.log2(float(l.split()[1]) / 440)))) for l in txt.strip().splitlines()]
        def agree(p):
            s = [int(e['midi_pitch']) for e in sorted(parts[p], key=lambda e: e['start'])]; n = min(len(s), len(ann), 40)
            return sum(a == b for a, (_, b) in zip(s[:n], ann[:n])) / n
        part = f'P{i}' if f'P{i}' in parts and agree(f'P{i}') >= 0.9 else max(parts, key=agree)
        assert agree(part) >= 0.9, (piece, i, agree(part))
        data, sr = sf.read(io.BytesIO(z.read(f'{piece}/urmp_raw/{piece}/AuSep_{i}_{ins}_{num}_{name}.wav')), dtype='int16', always_2d=True)
        buf = io.BytesIO(); sf.write(buf, data[:int(SECONDS * sr), 0], sr, format='WAV', subtype='PCM_16')
        wavname = f'piste_{i}_{NAMES[ins]}.wav'; (out / wavname).write_bytes(buf.getvalue())
        tracks.append({'index': i, 'instrument': NAMES[ins], 'part': part, 'ann': ann, 'wav': wavname,
                       'name': f'{LABEL[NAMES[ins]]} {i}' if insts.count(ins) > 1 else LABEL[NAMES[ins]]})
    # ONE fit over all tracks: recording time = a + b * (quarter position), common to every part
    qs, ts = [], []
    for tr in tracks:
        ev = sorted(parts[tr['part']], key=lambda e: e['start'])
        for k, (t, m) in enumerate(tr['ann']):
            if t <= SECONDS - 0.1 and k < len(ev) and ev[k]['midi_pitch'] == m:
                qs.append(ev[k]['start']); ts.append(t)
    qs, ts = np.array(qs), np.array(ts)
    origin_q = min(min(e['start'] for e in parts[tr['part']]) for tr in tracks)
    b, a = np.polyfit(qs - origin_q, ts, 1)
    tempo, start = round(60 / b, 1), round(float(a), 2)
    expected = ens.common_expected(score, [tr['part'] for tr in tracks], tempo, start)
    # Human-annotation version of the same collective metrics (what a perfect onset detector would give)
    truth_members, net_members, per_track = [], [], []
    for tr in tracks:
        ev = expected[tr['part']]
        ann_notes = [{'q': e['q'], 'measure': e['measure'], 'expected_s': e['t'], 'offset_ms': round((t - e['t']) * 1000, 1), 'midi': e['midi']}
                     for e, (t, m) in zip(ev, tr['ann']) if e['t'] <= SECONDS - 0.1 and e['midi'] == m]
        res = coord.analyze((out / tr['wav']).read_bytes(), tr['instrument'], [(e['t'], e['midi']) for e in ev])
        by_t = {e['t']: e for e in ev}
        net_notes = [{**n, 'q': by_t[n['expected_s']]['q'], 'measure': by_t[n['expected_s']]['measure']} for n in res['notes']]
        truth = {n['q']: n['offset_ms'] for n in ann_notes}
        err = [abs(n['offset_ms'] - truth[n['q']]) for n in net_notes if n['q'] in truth]
        key = f"m{tr['index']}"
        summ = coord.summarize([n['offset_ms'] for n in ann_notes])
        truth_members.append({'key': key, 'label': tr['name'], 'notes': ann_notes, 'summary': summ})
        net_members.append({'key': key, 'label': tr['name'], 'notes': net_notes, 'summary': res['summary']})
        per_track.append({'name': tr['name'], 'instrument': tr['instrument'], 'part': tr['part'], 'recording': tr['wav'],
                          'notes_analysed': res['summary']['notes'], 'within_80': round(res['summary']['within_tolerance'], 3),
                          'alignment_suspect': res['summary']['alignment_suspect'],
                          'network_vs_human_mae_ms': round(statistics.mean(err), 1) if err else None,
                          'network_vs_human_within80_percent': round(100 * sum(e <= 80 for e in err) / len(err), 1) if err else None})
    _, m_net, r_net = ens.aggregate(net_members, None)
    _, m_true, r_true = ens.aggregate(truth_members, None)
    keep = ('common_attacks', 'spread_median_ms', 'spread_p90_ms', 'within_tolerance', 'group_offset_ms', 'unstable_passages')
    labels = {m['key']: m['label'] for m in net_members}
    report[folder] = {'piece': title, 'score': score_name, 'tempo_common': tempo, 'start_common': start, 'tempo_fit_points': int(len(qs)),
                      'tempo_fit_residual_ms': round(float(np.std(ts - (a + b * (qs - origin_q)))) * 1000, 1), 'tracks': per_track,
                      'collective_network': {k: m_net.get(k) for k in keep}, 'collective_human_annotations': {k: m_true.get(k) for k in keep},
                      'relative_network': r_net, 'relative_human': r_true,
                      'conclusion_network': ens.conclusion(m_net, r_net, labels)['text'],
                      'conclusion_human': ens.conclusion(m_true, r_true, labels)['text']}
    demo = {'provenance': f'URMP, morceau {piece} : vraies pistes séparées de musiciens professionnels, 30 premières secondes, '
                          'partition MIDI originale du jeu de données. Préparé sur cet ordinateur depuis declic_work.zip.',
            'piece': title, 'reference_name': score_name, 'tempo_bpm': tempo, 'start_s': start,
            'members': [{'name': t['name'], 'instrument': t['instrument'], 'part': t['part'], 'audio_name': t['wav']} for t in tracks]}
    (out / 'demo.json').write_text(json.dumps(demo, indent=2, ensure_ascii=False), encoding='utf-8')
    (out / 'verification.json').write_text(json.dumps(report[folder], indent=2, ensure_ascii=False), encoding='utf-8')
# "Essayer avec un exemple" uses the trio (copied into the app's runtime folder, not versioned)
dst = REPO / 'runtime' / 'demo-ensemble'
dst.mkdir(parents=True, exist_ok=True)
for f in (DEMO / CASES[0][0]).iterdir():
    if f.suffix in ('.wav', '.mid', '.json') and f.name != 'verification.json':
        shutil.copy2(f, dst / f.name)
print(json.dumps(report, indent=2, ensure_ascii=False))
