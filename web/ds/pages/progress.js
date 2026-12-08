'use strict';
/* Progression : l'analyse dans le temps. Les dates sont réelles, les jours sans pratique restent vides, et une
   réussite n'est comparée qu'avec une réussite au même exercice et au même niveau. */
(function (DS) {
  const {h, api, fmt, titleOf} = DS;
  const SHOWN = 4;           // petits multiples visibles avant « voir les autres »
  const COMPARABLE = 4;      // réponses minimales par jour pour comparer deux jours

  DS.boot({page: 'progress', title: 'Progression', needsProfile: true, load});

  async function load(ctx) {
    const [p, t] = await Promise.all([api.progress(ctx.id), api.timeline(ctx.id)]);
    if (ctx.stale()) return null;
    const head = h('header', {class: 'page-head'}, h('h1', {text: 'Progression'}), h('p', {text: 'Ce qui change avec le temps, et ce que tes réponses permettent d’en dire.'}));
    if (!t.attempts.length) return h('div', {class: 'page'}, head, h('div', {class: 'empty'}, h('h2', {text: 'Ta progression commencera avec ta première séance'}),
      h('p', {text: 'Chaque réponse est enregistrée : tu verras ici ta pratique jour après jour et les niveaux que tu franchis.'}), h('a', {class: 'btn btn-primary', href: '/web/aujourdhui.html', text: 'Aller à Aujourd’hui'})));

    const {viz} = DS;
    const span = viz.dayGap(viz.dayKey(t.attempts[0].at), viz.todayKey());
    const body = h('div', {class: 'prog-body'});
    const estimates = estimatesSection(ctx.id);
    const periods = [['all', 'Depuis le début', null], ['30', '30 derniers jours', 30], ['7', '7 derniers jours', 7]];
    let buttons = [];
    const pick = (id, n) => {
      buttons.forEach((b, i) => b.setAttribute('aria-pressed', String(periods[i][0] === id)));
      body.replaceChildren(...render(p, t, n == null ? null : viz.dayShift(viz.todayKey(), 1 - n)));
    };
    buttons = periods.map(([id, label, n]) => h('button', {type: 'button', class: 'chip', 'aria-pressed': 'false', disabled: n != null && span < n,
      title: n != null && span < n ? 'Ta pratique ne remonte pas assez loin' : null, onclick: () => pick(id, n)}, label));
    pick('all', null);
    return h('div', {class: 'page'}, head, h('div', {class: 'chips', role: 'group', 'aria-label': 'Période affichée'}, buttons), body, estimates);
  }

  // ------------------------------------------------------------ estimations enregistrées avant les réponses
  // Chargées à la demande. La formule de référence guide les conseils ; le réseau est observé à côté, sans effet.
  function estimatesSection(id) {
    const content = h('div', {class: 'more-body stack'}, h('p', {class: 'fine', text: 'Chargement…'}));
    const box = h('details', {class: 'more', id: 'estimations'}, h('summary', {text: 'Les deux estimations faites avant tes réponses'}), content);
    let loaded = false;
    box.addEventListener('toggle', async () => {
      if (!box.open || loaded) return;
      loaded = true;
      try { content.replaceChildren(...estimatesContent(await api.neural(id), id)); }
      catch (e) { loaded = false; content.replaceChildren(h('p', {class: 'fine', role: 'alert', text: `Impossible de lire les estimations : ${e.message}`})); }
    });
    if (location.hash === '#estimations') box.open = true;
    return h('section', {class: 'prog-sec', 'aria-label': 'Estimations'}, box);
  }

  const loss = v => fmt.num(v, 3);

  function estimatesContent(d, id) {
    const m = d.model, sim = m.simulation;
    const out = [
      h('p', {text: 'Avant chaque question, DÉCLIC peut noter tes chances de la réussir de deux façons. La formule de référence (transparente, sans réseau de neurones) sert aux conseils. Un réseau de neurones expérimental fait sa propre estimation à côté : il ne change ni les séances ni les conseils.'}),
      h('p', {class: 'fine', text: `Réseau : ${m.architecture}. Il lit tes réponses précédentes (exercice, niveau, juste ou faux, ordre) et n’a appris que sur des élèves simulés.${sim ? ` Sur ${fmt.num(sim.learners, 0)} élèves simulés, son erreur de probabilité était un peu plus faible que celle de la formule (${loss(sim.log_loss.gru)} contre ${loss(sim.log_loss.elo)}, plus bas = mieux). Cela ne dit pas qu’il convient à de vrais élèves.` : ''}`}),
    ];
    if (d.comparison && d.comparison.n >= d.comparison.minimum) out.push(h('p', {text: `Sur tes ${fmt.num(d.comparison.n, 0)} questions où les deux ont répondu (perte logarithmique, plus bas = mieux) : réseau ${loss(d.comparison.neural.log_loss)}, formule ${loss(d.comparison.reference.log_loss)}.`}),
      h('p', {class: 'fine', text: d.comparison.note}));
    else if (d.comparison) out.push(h('p', {class: 'fine', text: `${fmt.plural(d.comparison.n, 'question commune', 'questions communes')} aux deux estimations pour l’instant : la comparaison s’affichera à partir de ${d.comparison.minimum}, avant ce n’est que du bruit.`}));
    if (d.recent.length) out.push(h('div', {class: 'table-wrap'}, h('table', {class: 'est-table'},
      h('caption', {class: 'sr-only', text: 'Dernières estimations'}),
      h('thead', {}, h('tr', {}, ['Question', 'Formule', 'Réseau', 'Résultat'].map(t => h('th', {scope: 'col', text: t})))),
      h('tbody', {}, d.recent.slice(0, 8).map(r => h('tr', {}, h('th', {scope: 'row', text: `${titleOf(r.exercise)} · ${r.level}`}),
        h('td', {text: r.reference == null ? 'abstention' : fmt.pct(r.reference)}), h('td', {text: fmt.pct(r.neural)}),
        h('td', {text: r.correct == null ? 'sans réponse' : r.correct ? 'réussie' : 'manquée'})))))));
    else out.push(h('p', {class: 'fine', text: 'Le réseau n’a pas encore enregistré d’estimation pour ce profil : il lui faut au moins 5 réponses, puis tes prochaines questions.'}));
    if (d.abstentions.length) out.push(h('ul', {class: 'fine'}, d.abstentions.map(a => h('li', {text: `${fmt.plural(a.count, 'abstention', 'abstentions')} : ${a.label}`}))));
    out.push(h('p', {class: 'fine'}, 'Détail complet : ', h('a', {href: api.exportUrl(id), text: 'export de tes données', download: 'declic-donnees.json'}),
      m.version ? ` · version du réseau : ${m.version}` : m.status === 'unavailable' ? ` · réseau indisponible : ${m.reason}` : ''));
    return out;
  }

  function render(p, t, from) {
    const {viz} = DS;
    const attempts = from ? t.attempts.filter(a => viz.dayKey(a.at) >= from) : t.attempts;
    const days = viz.practiceDays(attempts);
    const gained = viz.milestones(p.mastery).filter(m => !from || viz.dayKey(m.mastered_at) >= from);
    const right = attempts.filter(a => a.correct).length;
    const summary = attempts.length
      ? `Sur cette période : ${fmt.plural(attempts.length, 'réponse', 'réponses')} (${right} juste${right > 1 ? 's' : ''}) sur ${fmt.plural(days.length, 'jour pratiqué', 'jours pratiqués')}, ${fmt.plural(gained.length, 'niveau franchi', 'niveaux franchis')}.`
      : 'Aucune réponse sur cette période.';
    const overview = h('section', {class: 'prog-sec', 'aria-labelledby': 'p-over'}, h('h2', {id: 'p-over', text: 'Vue d’ensemble'}),
      h('div', {class: 'panel stack'}, h('p', {class: 'dash-summary', text: summary}), viz.levelsTimeline(t.attempts, p.mastery, {from, minDays: 1})));
    if (!attempts.length) return [overview];
    return [overview, comparison(attempts), byExercise(attempts), recurring(p), levelsGained(gained, from), threshold(p),
      h('p', {class: 'fine prog-note'}, 'Prévisions et calibration du modèle de référence : voir le ', h('a', {href: '/web/parcours.html#o08', text: 'laboratoire'}), '. Elles ne changent rien à cette page, qui vient uniquement de tes réponses.')].filter(Boolean);
  }

  // ------------------------------------------------------------ avant / récemment, au même niveau
  function comparison(attempts) {
    const {compared, short} = DS.viz.sameLevel(attempts);
    const ordered = [...compared].sort((a, b) => (a.trend === 'flat') - (b.trend === 'flat'));   // les écarts nets d'abord
    return h('section', {class: 'prog-sec', id: 'comparer', 'aria-labelledby': 'p-cmp'}, h('h2', {id: 'p-cmp', text: 'Avant et récemment, au même niveau'}),
      h('div', {class: 'panel stack'}, ordered.length ? DS.viz.compareRows(ordered, 4)
        : h('p', {text: 'Rien à comparer sur cette période : il faut au moins 16 réponses au même exercice et au même niveau.'}),
        short.length ? h('p', {class: 'fine', text: `Pas assez de réponses pour comparer : ${short.map(x => `${DS.titleOf(x.exercise)} niveau ${x.level} (${x.count})`).join(', ')}.`}) : null));
  }

  // ------------------------------------------------------------ exercice par exercice, à niveau égal
  function points(rows) {
    const groups = new Map();
    for (const a of rows) {
      const key = DS.viz.dayKey(a.at), k = `${key}|${a.level}`;
      if (!groups.has(k)) groups.set(k, {key, level: a.level, n: 0, right: 0});
      const g = groups.get(k); g.n++; g.right += a.correct ? 1 : 0;
    }
    return [...groups.values()].sort((a, b) => a.key < b.key ? -1 : a.key > b.key ? 1 : a.level - b.level);
  }
  const COLUMNS = 8;         // jours affichés au plus par niveau
  const dot = s => s.endsWith('.') ? s : `${s}.`;
  const right = n => `${n} juste${n > 1 ? 's' : ''}`;
  const shortDate = key => `${key.slice(8, 10)}/${key.slice(5, 7)}`;
  // Premier et dernier jour comparables d'un même niveau.
  function reading(same) {
    const ok = same.filter(q => q.n >= COMPARABLE);
    if (ok.length < 2) return `Pas encore deux jours avec au moins ${COMPARABLE} réponses à ce niveau : rien à comparer.`;
    const a = ok[0], b = ok[ok.length - 1];
    return dot(`${right(a.right)} sur ${a.n} le ${DS.viz.dayLabel(a.key)}, puis ${b.right} sur ${b.n} le ${DS.viz.dayLabel(b.key)}`);
  }
  // Le niveau montré d'abord : le plus récemment travaillé qui a deux jours comparables, sinon le plus récent.
  function firstLevel(pts) {
    const recent = [...new Set([...pts].reverse().map(q => q.level))];
    return recent.find(l => pts.filter(q => q.level === l && q.n >= COMPARABLE).length >= 2) ?? recent[0];
  }
  function columns(exercise, level, same) {
    const shown = same.slice(-COLUMNS);
    const label = q => `${DS.viz.dayLabel(q.key)} : ${right(q.right)} sur ${q.n}`;
    return h('div', {class: 'cols', role: 'img', 'aria-label': `${titleOf(exercise)}, niveau ${level}, part de justes par jour pratiqué. ${shown.map(label).join(' ; ')}.`},
      shown.map(q => h('div', {class: `col ${q.n < COMPARABLE ? 'is-thin' : ''}`, title: label(q), 'aria-hidden': 'true'},
        h('span', {class: 'col-v', text: `${q.right}/${q.n}`}), h('span', {class: 'col-track'}, h('i', {style: `height:${q.right / q.n * 100}%`})), h('span', {class: 'col-d', text: shortDate(q.key)}))));
  }
  function exerciseCard(ex, rows) {
    const head = h('header', {}, h('i', {class: 'fam-mark', 'aria-hidden': 'true'}), h('h3', {text: titleOf(ex)}), h('span', {class: 'fine', text: fmt.plural(rows.length, 'réponse', 'réponses')}));
    const card = h('li', {class: 'multi', 'data-family': DS.family(ex)}, head);
    if (ex === 'hauteur-seuil') {
      card.append(h('p', {class: 'fine', text: 'Mesure adaptative : l’écart se resserre quand tu réussis, le taux de justes ne dit donc rien. Son résultat est le seuil de hauteur, plus bas.'}));
      return card;
    }
    const pts = points(rows);
    const levels = [...new Set(pts.map(q => q.level))].sort((a, b) => a - b);
    const view = h('div', {class: 'multi-view'});
    const tabs = levels.map(l => h('button', {type: 'button', class: 'lv-tab', 'aria-label': `Niveau ${l}`, onclick: () => show(l)}, String(l)));
    const show = level => {
      tabs.forEach((b, i) => b.setAttribute('aria-pressed', String(levels[i] === level)));
      const same = pts.filter(q => q.level === level);
      view.replaceChildren(columns(ex, level, same), h('p', {class: 'multi-read', text: reading(same)}),
        ...(same.length > COLUMNS ? [h('p', {class: 'fine', text: `${COLUMNS} derniers jours pratiqués à ce niveau, sur ${same.length}.`})] : []));
    };
    card.append(h('div', {class: 'lv-tabs', role: 'group', 'aria-label': `Niveau de ${titleOf(ex)}`}, h('span', {class: 'fine', 'aria-hidden': 'true', text: 'Niveau'}), tabs), view);
    show(firstLevel(pts));
    return card;
  }
  function byExercise(attempts) {
    const groups = new Map();
    for (const a of attempts) { if (!groups.has(a.exercise)) groups.set(a.exercise, []); groups.get(a.exercise).push(a); }
    // Le dernier travaillé d'abord.
    const list = [...groups.entries()].sort((a, b) => a[1][a[1].length - 1].at < b[1][b[1].length - 1].at ? 1 : -1);
    const ul = h('ul', {class: 'multis'}, list.slice(0, SHOWN).map(([ex, rows]) => exerciseCard(ex, rows)));
    const rest = list.slice(SHOWN);
    const more = rest.length ? h('button', {type: 'button', class: 'btn', onclick: () => { ul.append(...rest.map(([ex, rows]) => exerciseCard(ex, rows))); more.remove(); }},
      rest.length > 1 ? `Voir les ${rest.length} autres exercices` : 'Voir l’autre exercice') : null;
    return h('section', {class: 'prog-sec', 'aria-labelledby': 'p-ex'}, h('h2', {id: 'p-ex', text: 'Exercice par exercice'}),
      h('p', {class: 'muted', text: `À niveau égal : une colonne par jour pratiqué, avec les justes sur le total. Les jours sans pratique n’apparaissent pas. Colonne hachurée : moins de ${COMPARABLE} réponses.`}),
      ul, more);
  }

  // ------------------------------------------------------------ ce qui revient
  function recurring(p) {
    if (!p.recurring_errors.length) return null;
    const most = p.recurring_errors[0].count;
    return h('section', {class: 'prog-sec', 'aria-labelledby': 'p-err'}, h('h2', {id: 'p-err', text: 'Ce qui revient'}),
      h('p', {class: 'muted', text: 'Erreurs vues au moins deux fois parmi tes 40 dernières réponses (toutes périodes). La liste dit ce qui s’est passé, pas pourquoi.'}),
      h('ul', {class: 'errbars'}, p.recurring_errors.slice(0, 5).map(e => h('li', {'data-family': DS.family(e.exercise)},
        h('span', {class: 'errbar-text'}, h('strong', {text: titleOf(e.exercise)}), ` : ${DS.tu(e.error)}`),
        h('span', {class: 'errbar', 'aria-hidden': 'true'}, h('i', {style: `width:${e.count / most * 100}%`})),
        h('span', {class: 'errbar-n', text: `${e.count} fois`})))));
  }

  function levelsGained(gained, from) {
    const title = h('h2', {id: 'p-lv', text: 'Niveaux franchis'});
    if (!gained.length) return h('section', {class: 'prog-sec', 'aria-labelledby': 'p-lv'}, title,
      h('p', {class: 'muted', text: from ? 'Aucun nouveau niveau sur cette période.' : 'Aucun niveau pour l’instant : un niveau est franchi quand tes dernières réponses à ce niveau sont presque toutes justes.'}));
    const byDay = new Map();
    for (const m of gained) { const k = DS.viz.dayKey(m.mastered_at); if (!byDay.has(k)) byDay.set(k, []); byDay.get(k).push(m); }
    return h('section', {class: 'prog-sec', 'aria-labelledby': 'p-lv'}, title,
      h('ol', {class: 'milestones'}, [...byDay.entries()].reverse().map(([k, list]) => h('li', {}, h('time', {datetime: k, text: DS.viz.dayLabel(k)}),
        h('ul', {}, list.map(m => h('li', {'data-family': DS.family(m.exercise)}, h('i', {'aria-hidden': 'true'}), `${titleOf(m.exercise)}, niveau ${m.level}`,
          m.status === 'a_consolider' ? h('span', {class: 'tag', text: 'à consolider'}) : null)))))));
  }

  function threshold(p) {
    const th = p.pitch_threshold;
    if (!th) return null;
    return h('section', {class: 'prog-sec', 'aria-labelledby': 'p-th'}, h('h2', {id: 'p-th', text: 'Seuil de hauteur'}),
      h('p', {text: th.threshold_cents != null ? `Dernière mesure, le ${fmt.date(th.measured_at)} : environ ${fmt.num(th.threshold_cents)} cents (100 cents = un demi-ton).` : `Dernière mesure, le ${fmt.date(th.measured_at)} : seuil non estimé.`}),
      h('p', {class: 'fine', text: `Fiabilité : ${DS.tu(th.reliability)}. Une seule mesure ne dit rien d’une évolution ; refais-la de temps en temps pour comparer.`}));
  }
})(window.DS);
