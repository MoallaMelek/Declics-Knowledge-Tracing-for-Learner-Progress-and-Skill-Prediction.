'use strict';
/* DÉCLIC · visualisations de l'espace apprenant. Toutes calculées sur les données réelles du serveur ;
   aucune série n'est lissée, complétée ni inventée. Chaque graphique a des axes nommés, des infobulles
   (<title>), un état « données insuffisantes » et une alternative en tableau. */
(function (DS) {
  const {h, svg, svgText, fmt} = DS;
  const label = iso => { const [, m, d] = iso.split('-'); return `${d}/${m}`; };

  // Deux mesures distinctes, jamais mélangées : nombre de réponses (barres) et part de réponses justes (ligne).
  function dayCharts(days, {max = 14, minDays = 3} = {}) {
    if (days.length < minDays) {
      return h('div', {class: 'empty'}, h('p', {text: days.length
        ? `Tu as pratiqué ${days.length === 1 ? 'un seul jour' : `${days.length} jours`} pour l’instant : il faut au moins ${minDays} jours pour dessiner une évolution qui ait un sens.`
        : 'Aucune réponse enregistrée pour l’instant.'}),
        days.length ? h('ul', {class: 'stack'}, days.map(d => h('li', {text: `${fmt.date(d.date)} : ${fmt.plural(d.answers, 'réponse', 'réponses')}, ${fmt.pct(d.correct / d.answers)} justes`}))) : null);
    }
    const shown = days.slice(-max);
    const W = 640, padL = 44, padR = 12, plotW = W - padL - padR;
    const x = i => padL + (i + 0.5) * plotW / shown.length;
    const step = Math.max(1, Math.ceil(shown.length / 7));
    const maxA = Math.max(...shown.map(d => d.answers));
    const niceMax = maxA <= 10 ? 10 : Math.ceil(maxA / 20) * 20;

    const bars = (() => {
      const H = 150, top = 14, bot = 30, ph = H - top - bot;
      const s = svg('svg', {viewBox: `0 0 ${W} ${H}`, class: 'chart', role: 'img', 'aria-label': `Nombre de réponses par jour de pratique, de ${label(shown[0].date)} à ${label(shown[shown.length - 1].date)}`});
      for (const v of [0, niceMax / 2, niceMax]) { const y = top + ph - v / niceMax * ph; s.append(svg('line', {x1: padL, x2: W - padR, y1: y, y2: y, class: 'grid'}), svgText(padL - 8, y + 4, String(v), {'text-anchor': 'end'})); }
      const bw = Math.min(34, plotW / shown.length * 0.62);
      shown.forEach((d, i) => {
        const bh = d.answers / niceMax * ph;
        const r = svg('rect', {x: x(i) - bw / 2, y: top + ph - bh, width: bw, height: Math.max(bh, 1), class: 'bar', rx: 2}, svg('title', {}, `${fmt.date(d.date)} : ${fmt.plural(d.answers, 'réponse', 'réponses')}`));
        s.append(r);
        if (i % step === 0 || i === shown.length - 1) s.append(svgText(x(i), H - 10, label(d.date), {'text-anchor': 'middle'}));
      });
      return s;
    })();
    const line = (() => {
      const H = 190, top = 14, bot = 30, ph = H - top - bot;
      const y = v => top + ph - v * ph;
      const s = svg('svg', {viewBox: `0 0 ${W} ${H}`, class: 'chart', role: 'img', 'aria-label': 'Part de réponses justes par jour de pratique, en pourcentage'});
      for (const v of [0, .25, .5, .75, 1]) s.append(svg('line', {x1: padL, x2: W - padR, y1: y(v), y2: y(v), class: 'grid'}), svgText(padL - 8, y(v) + 4, `${v * 100} %`, {'text-anchor': 'end'}));
      const pts = shown.map((d, i) => [x(i), y(d.correct / d.answers)]);
      s.append(svg('path', {d: pts.map((p, i) => `${i ? 'L' : 'M'}${p[0].toFixed(1)} ${p[1].toFixed(1)}`).join(' '), class: 'line'}));
      shown.forEach((d, i) => {
        s.append(svg('circle', {cx: pts[i][0], cy: pts[i][1], r: 5, class: 'dot'}, svg('title', {}, `${fmt.date(d.date)} : ${fmt.pct(d.correct / d.answers)} de réponses justes (${d.correct} sur ${d.answers})`)));
        if (i % step === 0 || i === shown.length - 1) s.append(svgText(x(i), H - 10, label(d.date), {'text-anchor': 'middle'}));
      });
      return s;
    })();
    const table = h('table', {}, h('caption', {text: 'Pratique jour par jour'}),
      h('thead', {}, h('tr', {}, ['Jour', 'Réponses', 'Justes', 'Part de justes'].map(t => h('th', {scope: 'col', text: t})))),
      h('tbody', {}, shown.map(d => h('tr', {}, h('td', {text: fmt.date(d.date)}), h('td', {text: d.answers}), h('td', {text: d.correct}), h('td', {text: fmt.pct(d.correct / d.answers)})))));
    return h('figure', {class: 'stack'},
      h('div', {}, h('h3', {text: 'Réponses par jour'}), bars),
      h('div', {}, h('h3', {text: 'Part de réponses justes'}), line),
      h('figcaption', {class: 'fine', text: `Les ${shown.length} derniers jours de pratique${days.length > shown.length ? ` (sur ${days.length})` : ''}. Quand tu passes à un niveau plus difficile, la part de réussite baisse normalement : regarde aussi les niveaux dans Compétences.`}),
      h('details', {class: 'more'}, h('summary', {text: 'Lire sous forme de tableau'}), h('div', {class: 'more-body', style: 'overflow-x:auto'}, table)));
  }

  // Niveaux d'un exercice : une mesure (état du niveau) par segment.
  function levelState(m, f) {
    if (m.status === 'maitrise') return 'done';
    if (m.covered_by) return 'done';
    if (f && f.level === m.level && f.available) return 'now';
    if (m.status === 'en_cours' || m.status === 'a_consolider') return 'part';
    return 'todo';
  }
  const levelButtons = (levels, frontier, {onPick} = {}) => h('div', {class: 'levels', role: 'group', 'aria-label': 'Niveaux'}, levels.map(m => {
    const st = levelState(m, frontier);
    const text = st === 'done' ? 'acquis' : st === 'now' ? 'prochaine étape' : st === 'part' ? 'en cours' : 'à venir';
    return h('button', {type: 'button', class: `lvl ${st === 'done' ? 'is-done' : st === 'now' ? 'is-now' : ''}`, 'aria-label': `Niveau ${m.level} : ${text}. S’entraîner à ce niveau.`,
      onclick: () => onPick && onPick(m)}, st === 'done' ? DS.icon('check') : null, `N${m.level}`, h('span', {class: 'm', text: text}));
  }));

  DS.viz = {dayCharts, levelState, levelButtons};
})(window.DS);
