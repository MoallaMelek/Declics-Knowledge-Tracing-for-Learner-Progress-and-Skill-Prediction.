'use strict';
/* DÉCLIC · vocabulaire graphique musical, en SVG léger. Ces dessins sont des emblèmes fixes de chaque type
   d'activité : ils ne représentent jamais le stimulus d'une question, ne s'animent pas et sont identiques pour
   tous les essais. Seuls les « beats » (segments groupés par quatre, comme des temps) portent des données.
   Validité des mesures : les écrans de question n'affichent aucun emblème (risque d'amorçage). */
(function (DS) {
  const {h, svg} = DS;

  const SKILL_OF = {'hauteur-comparaison': 'hauteur', 'hauteur-seuil': 'hauteur', intervalles: 'intervalles', accords: 'accords', melodies: 'memoire', echo: 'reproduction',
    pulsation: 'pulsation', rythmes: 'rythme', 'rythme-echo': 'rythme', lecture: 'lecture', degres: 'tonalite', cadences: 'tonalite'};
  const FAMILY_OF = {hauteur: 'ecoute', intervalles: 'ecoute', accords: 'ecoute', memoire: 'ecoute', pulsation: 'rythme', rythme: 'rythme', reproduction: 'jeu', lecture: 'jeu', tonalite: 'harmonie'};
  const FAMILIES = [['ecoute', 'Écoute'], ['rythme', 'Rythme'], ['jeu', 'Clavier et lecture'], ['harmonie', 'Harmonie']];
  const family = id => FAMILY_OF[id] || FAMILY_OF[SKILL_OF[id]] || 'ecoute';

  const line = (x1, y1, x2, y2, extra) => svg('line', {x1, y1, x2, y2, stroke: 'currentColor', 'stroke-width': 3.5, 'stroke-linecap': 'round', ...extra});
  const staffLines = (ys = [18, 34, 50, 66, 82]) => ys.map(y => line(10, y, 150, y, {'stroke-width': 1.6, opacity: .38}));
  const head = (cx, cy) => svg('ellipse', {cx, cy, rx: 11.5, ry: 8.5, transform: `rotate(-20 ${cx} ${cy})`, fill: 'currentColor'});
  const block = (x, y, w, hh, extra) => svg('rect', {x, y, width: w, height: hh, rx: 3, fill: 'currentColor', ...extra});
  const hollow = (x, y, w, hh) => svg('rect', {x: x + 1.75, y: y + 1.75, width: w - 3.5, height: hh - 3.5, rx: 2, fill: 'none', stroke: 'currentColor', 'stroke-width': 3.5});
  const dot = (cx, cy, r, extra) => svg('circle', {cx, cy, r, fill: 'currentColor', ...extra});

  const chevron = (x, y, up, w = 14) => svg('path', {d: `M${x - w} ${y}L${x} ${up ? y - w * .8 : y + w * .8}L${x + w} ${y}`, fill: 'none', stroke: 'currentColor', 'stroke-width': 5, 'stroke-linecap': 'round', 'stroke-linejoin': 'round'});
  // Emblèmes volontairement neutres : aucun ne montre une direction, une taille, une ressemblance ou une réponse
  // qui pourrait orienter une réponse. Ils n'apparaissent jamais sur un écran de question.
  const DRAW = {
    'hauteur-comparaison': () => [...staffLines(), head(80, 50), chevron(80, 24, true), chevron(80, 76, false)],
    'hauteur-seuil': () => [...staffLines([18, 34, 50, 66]), head(80, 42), chevron(80, 22, true, 10), chevron(80, 62, false, 10),
      ...Array.from({length: 21}, (_, i) => line(20 + i * 6, 94, 20 + i * 6, i === 10 ? 78 : i % 5 ? 88 : 83, {'stroke-width': 2}))],
    intervalles: () => [line(14, 86, 146, 86, {'stroke-width': 2, opacity: .38}), ...[[34, 18], [64, 36], [96, 54], [126, 72]].flatMap(([x, d]) =>
      [line(x, 86 - d, x, 86), line(x - 9, 86 - d, x + 9, 86 - d), line(x - 9, 86, x + 9, 86)])],
    accords: () => [...staffLines(), head(76, 70), head(76, 50), head(76, 30), line(87, 68, 87, 10)],
    melodies: () => [[0, 16], [1, 30], [2, 8], [3, 22]].flatMap(([i, y]) => [block(22 + i * 31, y, 22, 22), hollow(22 + i * 31, 64, 22, 22)]),
    echo: () => [...[0, 1, 2, 3, 4, 5, 6].map(i => hollow(17 + i * 18, 20, 15, 62)),
      ...[0, 1, 3, 4, 5].map(i => block(28 + i * 18, 16, 11, 38, {stroke: 'var(--motif-bg, none)', 'stroke-width': 2.5}))],
    pulsation: () => [dot(26, 50, 17), dot(66, 50, 10), dot(102, 50, 10), dot(138, 50, 10), line(10, 84, 150, 84, {'stroke-width': 2, opacity: .38})],
    rythmes: () => [...[[20, 34], [58, 14], [76, 14], [96, 44]].map(([x, w]) => block(x, 22, w, 20)), ...[20, 52, 84, 116].map(x => hollow(x, 58, 24, 20))],
    'rythme-echo': () => [block(12, 38, 34, 24), block(52, 38, 14, 24), block(72, 38, 14, 24), dot(128, 50, 8),
      ...[18, 28].map(r => svg('circle', {cx: 128, cy: 50, r, fill: 'none', stroke: 'currentColor', 'stroke-width': 3, opacity: r === 18 ? .7 : .38}))],
    lecture: () => [...staffLines(), line(24, 18, 24, 82, {'stroke-width': 5}), line(35, 18, 35, 82, {'stroke-width': 1.8}),
      line(96, 12, 96, 90, {'stroke-dasharray': '2 8'}), svg('path', {d: 'M88 2h16l-8 10z', fill: 'currentColor'})],
    degres: () => Array.from({length: 7}, (_, i) => { const a = -Math.PI / 2 + i * 2 * Math.PI / 7; return dot(80 + 36 * Math.cos(a), 52 + 36 * Math.sin(a), i ? 7 : 13); }),
    cadences: () => [block(14, 54, 24, 14), block(14, 36, 24, 14), block(46, 46, 24, 14), block(46, 28, 24, 14), block(78, 62, 24, 14), block(78, 44, 24, 14),
      block(110, 54, 38, 14), block(110, 36, 38, 14), block(110, 18, 38, 14)],
  };
  const SKILL_DRAW = {hauteur: 'hauteur-comparaison', intervalles: 'intervalles', accords: 'accords', memoire: 'melodies', reproduction: 'echo', pulsation: 'pulsation',
    rythme: 'rythmes', lecture: 'lecture', tonalite: 'degres'};

  function motif(id, cls = '') {
    const key = DRAW[id] ? id : SKILL_DRAW[id] || 'hauteur-comparaison';
    return svg('svg', {viewBox: '0 0 160 100', class: `motif ${cls}`, 'aria-hidden': 'true', focusable: 'false'}, ...DRAW[key]());
  }

  /* Des « temps » groupés par quatre : la langue commune de l'avancement, des niveaux et des réussites.
     states : tableau de classes ('on', 'now', 'ok', 'ko', '') ; l'étiquette accessible est obligatoire. */
  function beats(states, {label, cls = '', attrs = {}} = {}) {
    const groups = [];
    for (let i = 0; i < states.length; i += 4) groups.push(states.slice(i, i + 4));
    return h('div', {class: `beats ${cls}`, role: 'img', 'aria-label': label, ...attrs},
      groups.map(g => h('span', {class: 'bar-group', style: `flex-grow:${g.length}`}, g.map(s => h('i', {class: s || null})))));
  }
  const ratioBeats = (ratio, n = 10, opts = {}) => beats(Array.from({length: n}, (_, i) => i < Math.round(ratio * n) ? 'on' : ''), opts);

  /* Mot-symbole : lettres tracées, et l'accent du É devient le « déclic », une frappe nette. */
  function wordmark() {
    const s = svg('svg', {viewBox: '0 -8 86 29', class: 'logo', 'aria-hidden': 'true', focusable: 'false'});
    const stroke = d => svg('path', {d, fill: 'none', stroke: 'currentColor', 'stroke-width': 3.8, 'stroke-linecap': 'butt', 'stroke-linejoin': 'miter'});
    s.append(stroke('M1.9 1.9H6.5A8.1 8.1 0 0 1 6.5 18.1H1.9Z'),          // D
      stroke('M29.5 1.9H21.4V18.1H29.5M21.4 10H28.2'),                     // E
      svg('path', {d: 'M22.2-2.6 27.6-8h5.2l-5.9 5.4Z', class: 'logo-click'}),
      stroke('M46.6 4.4A8.1 8.1 0 1 0 46.6 15.6'),                          // C
      stroke('M52.9 0V18.1H61'),                                            // L
      stroke('M66.4 0V20'),                                                 // I
      stroke('M83.9 4.4A8.1 8.1 0 1 0 83.9 15.6'));                         // C
    return s;
  }

  Object.assign(DS, {motif, beats, ratioBeats, wordmark, family, FAMILIES, SKILL_OF});
})(window.DS);
