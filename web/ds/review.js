'use strict';
/* Corrections illustrées, affichées APRÈS la réponse et seulement en entraînement. Tout vient de données réelles : le
   stimulus servi à la question, la réponse envoyée et le détail renvoyé par le serveur. Quand l'illustration demande de
   refaire un calcul (frappes, mélodies), le résultat est comparé à celui du serveur ; en cas d'écart, rien n'est dessiné.
   Aucune cause n'est supposée : on montre ce qui a été joué, demandé et répondu. */
(function (DS) {
  const {h} = DS;
  const name = m => window.Learn.widgets.noteName(m);
  const pct = v => `${(v * 100).toFixed(2)}%`;
  const near = (a, b, tol) => Math.abs(a - b) <= tol;

  const section = (title, note, ...body) => h('section', {class: 'rv', 'aria-label': title}, h('h2', {text: title}), ...body, note ? h('p', {class: 'fine', text: note}) : null);

  function pair(res) {
    const d = res.details, given = d.given_label ?? d.given, expected = d.expected_label ?? d.expected;
    if (given == null || expected == null || Array.isArray(given)) return null;
    const card = (label, value, cls) => h('div', {class: `rv-card ${cls}`}, h('small', {text: label}), h('strong', {text: DS.tu(String(value))}));
    return h('div', {class: 'rv-pair'}, res.correct ? card('Ta réponse, la bonne', expected, 'is-ok') : [card('Ta réponse', given, 'is-ko'), card('Bonne réponse', expected, 'is-ok')]);
  }

  // Hauteurs à l'échelle : une ligne par demi-ton, des colonnes côte à côte.
  function ladder(columns, label) {
    const all = columns.flatMap(c => c.notes.map(n => n.midi));
    const low = Math.min(...all), span = Math.max(...all) - low;
    const unit = Math.max(8, Math.min(16, Math.floor(176 / Math.max(1, span))));
    return h('div', {class: 'rv-ladder', role: 'img', 'aria-label': label}, columns.map(c => h('div', {class: `rv-col ${c.cls || ''}`, 'aria-hidden': 'true'},
      h('div', {class: 'rv-lines', style: `height:${span * unit + 22}px;--unit:${unit}px`}, c.notes.map(n => h('b', {style: `bottom:${(n.midi - low) * unit}px`, text: name(n.midi)}))),
      h('span', {text: c.title}))));
  }

  // Une mélodie : position = ordre, hauteur = note, à l'échelle ; les positions qui diffèrent sont cerclées.
  function roll(title, notes, low, span, marks) {
    return h('div', {class: 'rv-row'}, h('span', {text: title}), h('ol', {class: 'rv-roll', style: `--cols:${Math.max(notes.length, 1)}`}, notes.map((m, i) =>
      h('li', {class: marks.has(i) ? 'is-diff' : null}, h('b', {style: `bottom:calc(${pct(span ? (m - low) / span : .5)} * .72)`, text: name(m)}), marks.has(i) ? h('span', {class: 'sr-only', text: ' (différente)'}) : null))));
  }
  const rolls = rows => {
    const all = rows.flatMap(r => r.notes);
    const low = Math.min(...all), span = Math.max(...all) - low;
    return h('div', {class: 'rv-rows'}, rows.map(r => roll(r.title, r.notes, low, span, r.marks || new Set())));
  };

  // Des instants sur un même axe de temps (en temps ou en secondes).
  function track(title, times, end, marks, tolerance) {
    return h('div', {class: 'rv-row'}, h('span', {text: title}), h('div', {class: 'rv-track'},
      tolerance ? tolerance.at.map(t => h('s', {style: `left:${pct(t / end)};width:${pct(2 * tolerance.width / end)}`})) : null,
      times.map((t, i) => h('b', {class: marks && marks.has(i) ? 'is-diff' : null, style: `left:${pct(Math.min(1, t / end))}`}, h('span', {text: String(i + 1)})))));
  }

  // ------------------------------------------------------------ écoute
  function pitch(item, res) {
    const up = res.details.expected === 'higher';
    return section('Ce qui a été joué', 'La position montre le sens du changement, pas sa taille.',
      h('div', {class: 'rv-pitch', role: 'img', 'aria-label': `Le second son était plus ${up ? 'aigu' : 'grave'} que le premier.`},
        h('b', {style: 'top:44%', text: '1er son'}), h('b', {class: 'is-second', style: `top:${up ? 8 : 80}%`, text: '2e son'})),
      res.details.cents != null ? h('p', {text: `Écart joué : ${DS.fmt.num(res.details.cents)} cents (100 cents = un demi-ton).`}) : null);
  }
  function interval(item, res) {
    const [a, b] = item.served.audio;
    if (!a || !b || a.midi == null || b.midi == null) return null;
    const expected = Number(res.details.expected), given = Number(res.details.given);
    if (Math.abs(b.midi - a.midi) !== expected) return null;
    const dir = b.midi >= a.midi ? 1 : -1;
    const column = (title, from, to, cls) => ({title, cls, notes: [{midi: from}, {midi: to}]});
    const columns = [column('Joué', a.midi, b.midi, 'is-ok')];
    if (!res.correct && Number.isFinite(given)) columns.push(column('Ton choix', a.midi, a.midi + dir * given, 'is-ko'));
    return section('Les écarts, à l’échelle', 'Une ligne par demi-ton. « Ton choix » part de la même première note.',
      ladder(columns, `Joué : ${name(a.midi)} puis ${name(b.midi)}, ${expected} demi-tons.${res.correct ? '' : ` Ton choix correspondait à ${given} demi-tons.`}`));
  }
  function chord(item) {
    const notes = item.served.audio.map(e => e.midi).filter(m => m != null);
    if (!notes.length) return null;
    const unique = [...new Set(notes)].sort((x, y) => x - y);
    return section('Les notes de cet accord', 'Une ligne par demi-ton.', ladder([{title: 'Joué', notes: unique.map(midi => ({midi}))}], `Notes jouées : ${unique.map(name).join(', ')}.`));
  }
  function melodies(item, res) {
    const notes = item.served.audio.map(e => e.midi);
    if (notes.length % 2 || notes.some(m => m == null)) return null;
    const first = notes.slice(0, notes.length / 2), second = notes.slice(notes.length / 2);
    const shift = res.details.shift || 0;
    const aligned = second.map(m => m - shift);
    const marks = new Set(aligned.map((m, i) => m !== first[i] ? i : -1).filter(i => i >= 0));
    if ((res.details.expected === 'same') !== (marks.size === 0)) return null;
    return section('Les deux mélodies', `${shift ? `La seconde était transposée de ${Math.abs(shift)} demi-tons : elle est ramenée à la même hauteur pour comparer. ` : ''}${marks.size ? 'La note qui change est cerclée.' : 'Les deux suites de notes sont identiques.'}`,
      rolls([{title: 'A', notes: first}, {title: 'B', notes: aligned, marks}]));
  }
  function rhythms(item, res) {
    const t = item.served.audio.map(e => e.t);
    if (t.length < 4) return null;
    let cut = 1;
    for (let i = 2; i < t.length; i++) if (t[i] - t[i - 1] > t[cut] - t[cut - 1]) cut = i;
    const a = t.slice(0, cut).map(x => x - t[0]), b = t.slice(cut).map(x => x - t[cut]);
    const same = a.length === b.length && a.every((x, i) => near(x, b[i], .02));
    if ((res.details.expected === 'same') !== same) return null;
    const end = Math.max(a[a.length - 1], b[b.length - 1]) * 1.04 || 1;
    return section('Les deux rythmes', 'Chaque repère est un son, placé à son instant. Les deux lignes ont la même échelle de temps.',
      h('div', {class: 'rv-rows', role: 'img', 'aria-label': `Rythme A : ${a.length} sons. Rythme B : ${b.length} sons. ${same ? 'Placés de la même façon.' : 'Placés différemment.'}`}, track('A', a, end), track('B', b, end)));
  }
  function degree(item, res) {
    const expected = Number(res.details.expected), given = Number(res.details.given);
    if (!(expected >= 1 && expected <= 7)) return null;
    return section('Sur les sept degrés', null, h('ol', {class: 'rv-degrees'}, [1, 2, 3, 4, 5, 6, 7].map(d => {
      const right = d === expected, mine = d === given && !res.correct;
      return h('li', {class: right ? 'is-ok' : mine ? 'is-ko' : null}, h('strong', {text: String(d)}), h('small', {text: right ? 'joué' : mine ? 'toi' : ''}));
    })));
  }

  // ------------------------------------------------------------ clavier
  function keyboard(res) {
    const {expected, given} = res.details;
    if (!Array.isArray(expected) || !Array.isArray(given) || !given.length) return null;
    const marks = new Set(given.map((m, i) => m !== expected[i] ? i : -1).filter(i => i >= 0));
    return section('Le contour des deux mélodies', 'De gauche à droite, note après note. Les notes différentes sont cerclées.',
      rolls([{title: 'Attendu', notes: expected}, {title: 'Toi', notes: given, marks}]));
  }

  // ------------------------------------------------------------ frappes (même règle que le serveur, vérifiée)
  function pulse(item, res, taps) {
    const d = res.details, tap = item.served.tap;
    if (!taps || d.mean_iti_ms == null) return null;
    const sorted = [...taps].sort((x, y) => x - y);
    const boundary = (tap.sync - 1) * tap.ioi + tap.ioi / 2;
    const sequence = sorted.filter(t => t <= boundary).slice(-1).concat(sorted.filter(t => t > boundary));
    const gaps = sequence.slice(1).map((t, i) => t - sequence[i]);
    const kept = gaps.filter(g => g >= .4 * tap.ioi && g <= 1.8 * tap.ioi);
    if (!kept.length || !near(kept.reduce((s, g) => s + g, 0) / kept.length * 1000, d.mean_iti_ms, 1)) return null;
    const top = Math.max(...gaps, tap.ioi) * 1000 * 1.12;
    return section('Tes intervalles, seul', `Chaque barre est le temps entre deux frappes. Trait : l’intervalle demandé (${d.target_ms} ms). Plus bas que le trait, c’est plus rapide.${gaps.length > kept.length ? ' Les barres hachurées (double frappe ou oubli) ne sont pas comptées.' : ''}`,
      h('div', {class: 'rv-pulse', role: 'img', 'aria-label': `Intervalles en millisecondes : ${gaps.map(g => Math.round(g * 1000)).join(', ')}. Demandé : ${d.target_ms}. Moyenne comptée : ${d.mean_iti_ms}.`},
        h('s', {style: `bottom:${pct(d.target_ms / top)}`}),
        gaps.map(g => h('i', {class: kept.includes(g) ? null : 'is-out', style: `height:${pct(g * 1000 / top)}`}))),
      h('p', {text: `Moyenne : ${DS.fmt.num(d.mean_iti_ms, 0)} ms pour ${d.target_ms} demandées (${d.tempo_error_pct > 0 ? '+' : ''}${DS.fmt.num(d.tempo_error_pct)} %). Variation : ${DS.fmt.num(d.cv_pct)} %. Il faut rester sous 8 % pour les deux.`}));
  }
  /* Cadences : les accords sont relus dans les notes jouées, puis vérifiés contre la bonne réponse du serveur.
     Si la lecture ne concorde pas avec elle, rien n'est dessiné. */
  const TRIADS = {'0,4,7': 'I', '2,5,9': 'ii', '0,5,9': 'IV', '2,7,11': 'V', '0,4,9': 'vi', '0,3,7': 'i', '0,5,8': 'iv'};
  const ROLE = {I: 'repos', i: 'repos', ii: 'préparation', IV: 'départ', iv: 'départ', V: 'tension', vi: 'surprise'};
  const ENDING = {'V,I': 'La tension (V) se résout sur le repos (I) : la phrase est terminée.',
    'IV,I': 'On revient au repos (I) depuis le IV, sans passer par la tension : une fin plus douce.',
    'V,vi': 'Après la tension (V), on attend le repos : un accord mineur (vi) arrive à sa place, la phrase continue.'};
  function cadence(item, res) {
    const label = String(res.details.expected_label ?? '');
    const at = new Map();
    for (const e of item.served.audio) if (e.midi != null) { if (!at.has(e.t)) at.set(e.t, []); at.get(e.t).push(e.midi); }
    const chords = [...at.entries()].sort((x, y) => x[0] - y[0]).map(x => x[1]);
    if (chords.length !== 4) return null;
    const read = tonic => chords.map(c => TRIADS[[...new Set(c.map(m => ((m - tonic) % 12 + 12) % 12))].sort((x, y) => x - y).join()]);
    const arrow = label.match(/\((?:(\w+) )?→ (\w+)\)/);
    const fits = r => r.every(Boolean) && (arrow ? r[3] === arrow[2] && (!arrow[1] || r[2] === arrow[1]) : r.join(' – ') === label);
    const found = [0, 2, 5, 7].map(read).filter(fits);
    if (found.length !== 1) return null;
    const roman = found[0];
    const why = arrow ? (arrow[1] ? ENDING[`${roman[2]},${roman[3]}`] : 'La phrase s’arrête sur la tension (V) : elle reste en suspens, comme une question.') : null;
    const text = `Quatre accords : ${roman.map((r, i) => `${r} (${ROLE[r]}) ${[...chords[i]].sort((x, y) => x - y).slice(1).map(name).join(' ')}`).join(', ')}.`;
    return section('La phrase, accord par accord', arrow ? 'Les deux derniers accords, encadrés, font la fin de phrase. Écoute-les à nouveau.' : 'Dans l’ordre où ils ont été joués.',
      h('ol', {class: `rv-chords${arrow ? ' is-cadence' : ''}`, 'aria-label': text}, roman.map((r, i) => h('li', {class: `is-${r === 'V' ? 'tension' : r === 'I' || r === 'i' ? 'rest' : 'other'}`},
        h('strong', {text: r}), h('span', {text: ROLE[r]}), h('small', {text: [...chords[i]].sort((x, y) => x - y).slice(1).map(name).join(' ')})))),
      why ? h('p', {class: 'rv-why', text: why}) : null);
  }

  const BEAT = 60 / 90;   // tempo fixe de cet exercice : le serveur exprime sa tolérance en temps (battements)
  const secs = t => `${DS.fmt.num(t, 1)} s`;
  function rhythmEcho(item, res, taps) {
    const d = res.details;
    const onsets = item.served.audio.slice(4).map(e => e.t);   // après les 4 clics du décompte
    if (!taps || taps.length < 2 || onsets.length !== d.expected) return null;
    const expected = onsets.map(o => o - onsets[0]);
    const sorted = [...taps].sort((x, y) => x - y);
    const length = expected[expected.length - 1], span = sorted[sorted.length - 1] - sorted[0];
    const tempo = `Durée du premier au dernier son : ${secs(length)} demandées, ${secs(span)} pour tes frappes.`;
    if (sorted.length !== expected.length || d.within == null) {
      // Nombre de frappes différent : le serveur ne compare pas les positions, on n'associe aucune frappe à un son.
      const own = sorted.map(t => t - sorted[0]);
      const end = Math.max(length, span) * 1.05;
      const gap = d.taps - d.expected;
      return section('Demandé et frappé, en temps réel',
        `Même échelle en secondes, chaque ligne part de son premier son. Aucune frappe n’est associée à un son précis : on ne peut pas savoir laquelle est ${gap > 0 ? 'en trop' : 'manquante'}. ${tempo}`,
        h('p', {class: 'rv-why', text: `${d.taps} frappe${d.taps > 1 ? 's' : ''} pour ${d.expected} sons : ${Math.abs(gap)} ${gap > 0 ? 'de trop' : 'de moins'}.`}),
        h('div', {class: 'rv-rows', role: 'img', 'aria-label': `${d.expected} sons demandés sur ${secs(length)}, ${own.length} frappes sur ${secs(span)}.`}, track('Demandé', expected, end), track('Toi', own, end)));
    }
    if (!(span > 0)) return null;
    const mine = sorted.map(t => (t - sorted[0]) / span * length);
    const pad = d.tolerance_beats * BEAT;
    const marks = new Set(mine.map((t, i) => Math.abs(t - expected[i]) > pad + 1e-3 ? i : -1).filter(i => i >= 0));
    if (mine.length - marks.size !== d.within) return null;
    const end = length + 2 * pad;
    const shifted = list => list.map(t => t + pad);
    return section('Demandé et frappé, durées ajustées', `Tes frappes sont ramenées à la même durée totale : le schéma montre le placement, pas la vitesse. ${tempo} Zone claire : tolérance. Repère cerclé : frappe en dehors.`,
      h('div', {class: 'rv-rows', role: 'img', 'aria-label': `${d.within} frappes bien placées sur ${d.expected}.${marks.size ? ` En dehors : ${[...marks].map(i => `n° ${i + 1}`).join(', ')}.` : ''} ${tempo}`},
        track('Demandé', shifted(expected), end), track('Toi', shifted(mine), end, marks, {at: shifted(expected).map(t => t - pad), width: pad})));
  }

  const BY_EXERCISE = {'hauteur-comparaison': pitch, intervalles: interval, accords: chord, melodies, rythmes: rhythms, degres: degree, cadences: cadence};

  /* Renvoie la comparaison illustrée, ou null s'il n'y a rien de fiable à montrer. */
  DS.review = function review(item, res, response) {
    try {
      const parts = [];
      if (item.response_type === 'choice' || item.response_type === 'staff') parts.push(pair(res));
      if (BY_EXERCISE[item.exercise]) parts.push(BY_EXERCISE[item.exercise](item, res));
      else if (item.response_type === 'keyboard') parts.push(keyboard(res));
      else if (item.exercise === 'pulsation') parts.push(pulse(item, res, response && response.taps));
      else if (item.exercise === 'rythme-echo') parts.push(rhythmEcho(item, res, response && response.taps));
      const shown = parts.filter(Boolean);
      return shown.length ? h('div', {class: 'review'}, shown) : null;
    } catch (e) { return null; }   // l'illustration est un plus : la correction reste complète sans elle
  };
})(window.DS);
