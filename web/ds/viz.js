'use strict';
/* DÉCLIC · visualisations de l'espace apprenant. Toutes calculées sur les données réelles du serveur ;
   aucune série n'est lissée, complétée ni inventée. La « grille de pratique » se lit comme un séquenceur : une
   ligne par famille d'exercices, une colonne par jour réellement pratiqué ; un tableau chiffré reste disponible. */
(function (DS) {
  const {h, fmt} = DS;
  const label = iso => { const [, m, d] = iso.split('-'); return `${d}/${m}`; };
  const NAMES = {ecoute: 'Écoute', rythme: 'Rythme', jeu: 'Clavier, lecture', harmonie: 'Harmonie'};
  const step = n => !n ? 0 : n < 10 ? 1 : n < 30 ? 2 : 3;

  function practiceGrid(days, {max = 14, minDays = 3} = {}) {
    if (days.length < minDays) {
      return h('div', {class: 'empty'}, h('p', {text: days.length
        ? `Tu as pratiqué ${days.length === 1 ? 'un seul jour' : `${days.length} jours`} pour l’instant : il faut au moins ${minDays} jours pour dessiner une évolution qui ait un sens.`
        : 'Aucune réponse enregistrée pour l’instant.'}),
        days.length ? h('ul', {class: 'stack'}, days.map(d => h('li', {text: `${fmt.date(d.date)} : ${fmt.plural(d.answers, 'réponse', 'réponses')}, ${fmt.pct(d.correct / d.answers)} justes`}))) : null);
    }
    const shown = days.slice(-max);
    const old = i => i < shown.length - 7 ? 'is-old is-older' : i < shown.length - 5 ? 'is-older' : null;   // petit écran : les 7, puis 5 derniers jours (le tableau garde tout)
    const count = (d, fam) => Object.entries(d.skills || {}).reduce((a, [skill, v]) => a + (DS.family(skill) === fam ? v.answers : 0), 0);
    const sequencer = h('table', {class: 'sequencer', style: `--days:${shown.length}`},
      h('caption', {class: 'sr-only', text: 'Nombre de réponses par famille d’exercices et part de réponses justes, par jour de pratique'}),
      h('thead', {}, h('tr', {}, h('td'), shown.map((d, i) => h('th', {scope: 'col', class: old(i), text: label(d.date)})))),
      h('tbody', {}, DS.FAMILIES.map(([fam]) => h('tr', {'data-family': fam}, h('th', {scope: 'row', text: NAMES[fam]}), shown.map((d, i) => {
        const n = count(d, fam);
        return h('td', {class: old(i), title: `${fmt.date(d.date)} · ${NAMES[fam]} : ${fmt.plural(n, 'réponse', 'réponses')}`}, h('i', {class: `l${step(n)}`, 'aria-hidden': 'true'}), h('span', {class: 'sr-only', text: String(n)}));
      }))),
        h('tr', {class: 'seq-rate'}, h('th', {scope: 'row', text: 'Justes'}), shown.map((d, i) => h('td', {class: old(i), title: `${d.correct} sur ${d.answers}`, text: fmt.pct(d.correct / d.answers)})))));
    const legend = h('p', {class: 'seq-legend'}, h('span', {text: 'Réponses :'}), [['l0', 'aucune'], ['l1', '1 à 9'], ['l2', '10 à 29'], ['l3', '30 et plus']].map(([c, t]) => h('span', {}, h('i', {class: c, 'aria-hidden': 'true'}), t)));
    const table = h('table', {}, h('caption', {text: 'Pratique jour par jour'}),
      h('thead', {}, h('tr', {}, ['Jour', 'Réponses', 'Justes', 'Part de justes'].map(t => h('th', {scope: 'col', text: t})))),
      h('tbody', {}, shown.map(d => h('tr', {}, h('td', {text: fmt.date(d.date)}), h('td', {text: d.answers}), h('td', {text: d.correct}), h('td', {text: fmt.pct(d.correct / d.answers)})))));
    return h('figure', {class: 'stack'}, sequencer, legend,
      h('figcaption', {class: 'fine', text: `Chaque colonne est un jour où tu as pratiqué${days.length > shown.length ? ' (les plus récents)' : ''}. Quand tu passes à un niveau plus difficile, la part de réussite baisse normalement : regarde aussi les niveaux dans Compétences.`}),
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

  DS.viz = {practiceGrid, levelState, levelButtons};
})(window.DS);
