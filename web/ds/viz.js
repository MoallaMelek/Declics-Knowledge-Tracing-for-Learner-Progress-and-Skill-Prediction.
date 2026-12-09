'use strict';
/* DÉCLIC · visualisations de l'espace apprenant. Chacune répond à une question, à partir des réponses
   enregistrées : rien n'est lissé, interpolé ni complété. Un jour sans pratique reste vide (ce n'est pas zéro),
   les réussites ne sont comparées qu'à niveau égal, et chaque valeur reste lisible sans couleur ni survol. */
(function (DS) {
  const {h, svg, fmt, icon, titleOf} = DS;
  const FAMILY_NAME = {ecoute: 'Écoute', rythme: 'Rythme', jeu: 'Clavier et lecture', harmonie: 'Harmonie'};

  // ---------------------------------------------------------------- dates (jour local de l'apprenant)
  const pad = n => String(n).padStart(2, '0');
  const keyOf = d => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
  const dayKey = iso => keyOf(new Date(iso));
  const dayDate = key => { const [y, m, d] = key.split('-').map(Number); return new Date(y, m - 1, d, 12); };
  const dayLabel = (key, long) => dayDate(key).toLocaleDateString('fr-FR', long ? {weekday: 'long', day: 'numeric', month: 'long'} : {day: 'numeric', month: 'short'});
  const dayShift = (key, n) => { const d = dayDate(key); d.setDate(d.getDate() + n); return keyOf(d); };
  const dayGap = (a, b) => Math.round((dayDate(b) - dayDate(a)) / 86400000);
  const todayKey = () => keyOf(new Date());

  function practiceDays(attempts) {
    const days = new Map();
    for (const a of attempts) {
      const k = dayKey(a.at);
      if (!days.has(k)) days.set(k, {key: k, answers: 0, correct: 0});
      const d = days.get(k); d.answers++; d.correct += a.correct ? 1 : 0;
    }
    return [...days.values()].sort((a, b) => a.key < b.key ? -1 : 1);
  }
  /* Deux notions distinctes, comptées ici pour toutes les pages (règles du serveur) :
     franchi = le critère a été atteint au moins une fois (daté de ce jour-là) ;
     acquis  = le critère est tenu aujourd'hui, ou un niveau plus difficile du même exercice l'est. */
  const levelCounts = mastery => ({
    reached: mastery.filter(m => m.mastered_at).length,
    held: mastery.filter(m => m.status === 'maitrise' || m.covered_by).length,
    slipping: mastery.filter(m => m.mastered_at && m.status === 'a_consolider' && !m.covered_by).length,
    covered: mastery.filter(m => m.covered_by && !m.mastered_at).length});
  // Un niveau franchi est daté du jour où le critère a été atteint pour la première fois (règle du serveur).
  const milestones = mastery => mastery.filter(m => m.mastered_at).sort((a, b) => a.mastered_at < b.mastered_at ? -1 : 1);

  // ---------------------------------------------------------------- carrés de réponses
  /* Un carré par question : plein = juste, barré = fausse, pointillé = prévue mais sans réponse. */
  function answerDots(results, {planned = results.length, label, cls = ''} = {}) {
    const right = results.filter(Boolean).length;
    const text = label || `${right} juste${right > 1 ? 's' : ''} sur ${results.length}${planned > results.length ? `, ${planned - results.length} sans réponse` : ''}`;
    return h('span', {class: `dots ${cls}`, role: 'img', 'aria-label': text},
      results.map(ok => h('i', {class: ok ? 'ok' : 'ko'})),
      Array.from({length: Math.max(0, planned - results.length)}, () => h('i', {class: 'none'})));
  }
  const dotsKey = (withNone = true) => h('p', {class: 'dots-key'}, [['ok', 'juste'], ['ko', 'fausse'], withNone ? ['none', 'sans réponse'] : null].filter(Boolean).map(([c, t]) =>
    h('span', {}, h('span', {class: 'dots', 'aria-hidden': 'true'}, h('i', {class: c})), t)));

  // ---------------------------------------------------------------- « Est-ce que je progresse, et quand ai-je pratiqué ? »
  /* Courbe en marches du nombre de niveaux franchis (cumul), sur un axe de temps réel, au-dessus d'une barre par
     jour pratiqué. `from` limite l'affichage à une période ; le cumul garde les niveaux franchis auparavant. */
  function levelsTimeline(attempts, mastery, {from = null, minDays = 2, table = true} = {}) {
    const all = practiceDays(attempts);
    const done = milestones(mastery);
    if (all.length < minDays) {
      return h('div', {class: 'empty'}, h('p', {text: all.length
        ? `Un seul jour de pratique pour l’instant : il en faut au moins ${minDays} pour montrer une évolution.`
        : 'Aucune réponse enregistrée pour l’instant : la courbe commencera à ta première séance.'}),
        all.map(d => h('p', {text: `${dayLabel(d.key, true)} : ${fmt.plural(d.answers, 'réponse', 'réponses')}, ${d.correct} juste${d.correct > 1 ? 's' : ''}.`})));
    }
    const end = todayKey() > all[all.length - 1].key ? todayKey() : all[all.length - 1].key;
    const start = from && from > all[0].key ? from : all[0].key;
    const days = all.filter(d => d.key >= start);
    const span = Math.max(1, dayGap(start, end));
    const x = key => Math.min(1, Math.max(0, dayGap(start, key) / span));
    const gained = key => done.filter(m => dayKey(m.mastered_at) === key);
    const before = done.filter(m => dayKey(m.mastered_at) < start).length;
    const top = Math.max(4, Math.ceil(done.length / 4) * 4);
    const y = n => 100 - (n / top) * 100;

    // Marches : le cumul ne change qu'un jour où un niveau est franchi.
    let path = `M0 ${y(before)}`, count = before;
    const marks = [];
    for (const d of days) {
      const n = gained(d.key).length;
      if (!n) continue;
      path += ` H${x(d.key) * 100} V${y(count + n)}`;
      count += n;
      marks.push({at: x(d.key), n: count, gain: n});
    }
    path += ' H100';

    const most = Math.max(...days.map(d => d.answers), 1);
    const readout = h('p', {class: 'tl-readout', 'aria-live': 'polite'});
    let bars = [];
    const show = d => {
      const got = gained(d.key);
      readout.replaceChildren(h('strong', {text: dayLabel(d.key, true)}), ` : ${fmt.plural(d.answers, 'réponse', 'réponses')}, dont ${d.correct} juste${d.correct > 1 ? 's' : ''}. `,
        got.length ? `Niveau${got.length > 1 ? 'x' : ''} franchi${got.length > 1 ? 's' : ''} : ${got.map(m => `${titleOf(m.exercise)} (niveau ${m.level})`).join(', ')}.` : 'Pas de nouveau niveau ce jour-là.');
      for (const b of bars) b.setAttribute('aria-pressed', String(b.dataset.day === d.key));
    };
    bars = days.map(d => h('button', {type: 'button', class: `tl-day ${gained(d.key).length ? 'has-level' : ''}`, 'data-day': d.key, style: `--x:${x(d.key)}`,
      'aria-label': `${dayLabel(d.key, true)} : ${d.answers} réponses, ${d.correct} justes, niveaux franchis : ${gained(d.key).length}`,
      onclick: () => show(d), onmouseenter: () => show(d), onfocus: () => show(d)}, h('i', {style: `height:${Math.max(10, Math.round(d.answers / most * 100))}%`})));
    const axis = [start, span > 9 ? dayShift(start, Math.round(span / 2)) : null, end].filter(Boolean);

    const node = h('figure', {class: 'timeline'},
      h('div', {class: 'tl-grid'},
        h('div', {class: 'tl-ylab', 'aria-hidden': 'true'}, h('span', {text: String(top)}), h('span', {text: String(top / 2)}), h('span', {text: '0'})),
        h('div', {class: 'tl-plot', role: 'img', 'aria-label': `Niveaux franchis : ${before} au début de la période, ${count} aujourd’hui.`},
          svg('svg', {viewBox: '0 0 100 100', preserveAspectRatio: 'none', 'aria-hidden': 'true'},
            [0, 50, 100].map(v => svg('line', {x1: 0, x2: 100, y1: v, y2: v, class: 'tl-gridline', 'vector-effect': 'non-scaling-stroke'})),
            svg('path', {d: path, class: 'tl-line', fill: 'none', 'vector-effect': 'non-scaling-stroke'})),
          marks.map(m => h('span', {class: 'tl-mark', 'aria-hidden': 'true', style: `--x:${m.at};bottom:${m.n / top * 100}%`}, `+${m.gain}`))),
        h('div', {class: 'tl-ylab', 'aria-hidden': 'true'}, h('span', {text: String(most)}), h('span', {text: 'rép.'})),
        h('div', {class: 'tl-days', role: 'group', 'aria-label': 'Jours pratiqués : choisis un jour pour le détail'}, bars),
        h('span', {}),
        h('div', {class: 'tl-axis', 'aria-hidden': 'true'}, axis.map((k, i) => h('span', {text: i === axis.length - 1 && k === todayKey() ? 'aujourd’hui' : dayLabel(k)})))),
      readout,
      h('figcaption', {class: 'fine'}, `Courbe : niveaux franchis, cumul (${count} aujourd’hui). Barres : réponses par jour pratiqué. Un vide = pas de pratique.`),
      table ? h('details', {class: 'more'}, h('summary', {text: 'Lire sous forme de tableau'}), h('div', {class: 'more-body', style: 'overflow-x:auto'},
        h('table', {}, h('caption', {class: 'sr-only', text: 'Jours pratiqués et niveaux franchis'}),
          h('thead', {}, h('tr', {}, ['Jour', 'Réponses', 'Justes', 'Niveaux franchis'].map(t => h('th', {scope: 'col', text: t})))),
          h('tbody', {}, days.slice().reverse().map(d => h('tr', {}, h('td', {text: dayLabel(d.key)}), h('td', {text: d.answers}), h('td', {text: d.correct}),
            h('td', {text: gained(d.key).map(m => `${titleOf(m.exercise)} ${m.level}`).join(', ') || '—'})))))))
        : null);
    if (days.length) show(days[days.length - 1]);
    else readout.textContent = 'Aucune pratique sur cette période.';
    return node;
  }

  // ---------------------------------------------------------------- niveaux
  function levelState(m, f) {
    if (m.status === 'maitrise') return 'done';
    if (m.covered_by) return 'done';
    if (f && f.level === m.level && f.available) return 'now';
    if (m.status === 'en_cours' || m.status === 'a_consolider') return 'part';
    return 'todo';
  }
  const LEVEL_TEXT = {done: 'acquis', now: 'prochaine étape', part: 'en cours', todo: 'à venir'};
  const levelButtons = (levels, frontier, {onPick} = {}) => h('div', {class: 'levels', role: 'group', 'aria-label': 'Niveaux'}, levels.map(m => {
    const st = levelState(m, frontier);
    return h('button', {type: 'button', class: `lvl ${st === 'done' ? 'is-done' : st === 'now' ? 'is-now' : ''}`, 'aria-label': `Niveau ${m.level} : ${LEVEL_TEXT[st]}. S’entraîner à ce niveau.`,
      onclick: () => onPick && onPick(m)}, st === 'done' ? icon('check') : null, `N${m.level}`, h('span', {class: 'm', text: LEVEL_TEXT[st]}));
  }));
  // Segments compacts : un groupe par exercice de la compétence (les mesures n'ont pas de niveaux).
  function levelSegments(entries, frontier) {
    const byEx = new Map();
    for (const m of entries) {
      if (m.status === 'mesure') continue;
      if (!byEx.has(m.exercise)) byEx.set(m.exercise, []);
      byEx.get(m.exercise).push(m);
    }
    const flat = [...byEx.values()].flat();
    const done = flat.filter(m => levelState(m, frontier[m.exercise]) === 'done').length;
    return {done, total: flat.length, node: h('span', {class: 'segs', role: 'img', 'aria-label': `${done} niveau${done > 1 ? 'x' : ''} acquis sur ${flat.length}`},
      [...byEx.entries()].map(([ex, list]) => h('span', {class: 'seg-ex', style: `flex-grow:${list.length}`}, list.map(m => h('i', {class: levelState(m, frontier[ex])})))))};
  }

  // ---------------------------------------------------------------- « Qu'est-ce qui tient, qu'est-ce qui résiste ? »
  const GROUPS = [['solide', 'Ça tient', 'nettement au-dessus du hasard'], ['renforcer', 'À renforcer', 'peu au-dessus de ce que donnerait le hasard'],
    ['milieu', 'En chemin', 'au-dessus du hasard, pas encore solide'], ['inconnu', 'Pas assez de réponses', 'moins de 6 : rien à conclure']];
  function skillGroup(s, thresholds) {
    if (s.status !== 'evalue' || s.above_chance == null) return 'inconnu';
    if (s.above_chance >= thresholds.strength_above_chance) return 'solide';
    if (s.above_chance < thresholds.weakness_above_chance) return 'renforcer';
    return 'milieu';
  }
  const chanceText = s => s.chance > 0 ? `le hasard donnerait ${fmt.pct(s.chance)}` : 'pas de réussite au hasard';
  function successBar(s) {
    return h('span', {class: 'meter', role: 'img', 'aria-label': `${fmt.pct(s.recent_rate)} de réussite sur les ${s.recent_count} dernières réponses ; ${chanceText(s)}`},
      h('i', {style: `width:${Math.round(s.recent_rate * 100)}%`}), s.chance > 0 ? h('b', {style: `left:${Math.round(s.chance * 100)}%`}) : null);
  }
  /* Une ligne par compétence, rangée selon ce que les réponses permettent de dire. `row(skill, group, parts)` permet
     à la page Compétences d'ouvrir le détail sur place ; sinon chaque ligne mène à la page Compétences. */
  function skillMap(p, thresholds, {row = null, foldUnknown = false} = {}) {
    const entries = id => p.mastery.filter(m => DS.SKILL_OF[m.exercise] === id);
    const nextSkill = p.next_plan && p.next_plan[0] ? DS.SKILL_OF[p.next_plan[0].exercise] : null;
    const line = (s, group) => {
      const seg = levelSegments(entries(s.id), p.frontier);
      const value = group === 'inconnu'
        ? h('span', {class: 'smap-val is-thin'}, s.attempts ? `${s.attempts} réponse${s.attempts > 1 ? 's' : ''} sur 6` : 'pas encore travaillée')
        : h('span', {class: 'smap-val'}, successBar(s), h('strong', {text: fmt.pct(s.recent_rate)}), h('small', {text: `sur ${s.recent_count}`}),
          s.recent_count < 10 ? h('em', {class: 'smap-thin', text: 'peu de réponses, à confirmer'}) : null);
      const parts = [h('i', {class: 'fam-mark', 'aria-hidden': 'true'}), h('span', {class: 'smap-name'}, h('span', {text: s.label}), h('small', {text: `${seg.done} / ${seg.total} niveaux${s.id === nextSkill ? ' · proposé maintenant' : ''}`})), seg.node, value];
      return row ? row(s, group, parts) : h('a', {class: 'smap-row', href: `/web/competences.html#s-${s.id}`, 'data-family': DS.family(s.id)}, parts);
    };
    const groups = GROUPS.map(([key, title, why]) => [key, title, why, p.skills.filter(s => skillGroup(s, thresholds) === key)
      .sort((a, b) => (b.above_chance ?? -1) - (a.above_chance ?? -1) || b.attempts - a.attempts)]).filter(g => g[3].length);
    return h('div', {class: 'smap'},
      h('div', {class: 'smap-groups'}, groups.filter(g => !(foldUnknown && g[0] === 'inconnu')).map(([key, title, why, list]) => h('section', {class: `smap-group is-${key}`, 'aria-label': title},
        h('h3', {}, title, h('small', {text: why})), h('div', {class: 'smap-rows'}, list.map(s => line(s, key)))))),
      foldUnknown ? groups.filter(g => g[0] === 'inconnu').map(([, title, , list]) => h('p', {class: 'smap-folded'}, h('strong', {text: `${title} : `}),
        list.map((s, i) => [i ? ', ' : '', h('a', {href: `/web/competences.html#s-${s.id}`, text: s.label}), ` (${s.attempts} sur 6)`]))) : null,
      h('p', {class: 'fine smap-key'}, h('span', {class: 'segs', 'aria-hidden': 'true'}, h('span', {class: 'seg-ex'}, h('i', {class: 'done'}), h('i', {class: 'now'}), h('i', {class: 'part'}), h('i', {class: 'todo'}))),
        ' Niveaux : acquis, prochaine étape, en cours, à venir. Barre : réussite sur les 20 dernières réponses au plus ; le trait marque le hasard. Ce n’est pas une note : monter de niveau fait baisser la réussite.'),
      h('p', {class: 'fine smap-key'}, `« Ça tient » : au moins ${Math.round(thresholds.strength_above_chance * 100)} % du chemin entre le hasard et le sans-faute. « À renforcer » : moins de ${Math.round(thresholds.weakness_above_chance * 100)} %. Il faut 6 réponses pour classer. Ce classement porte sur les réponses récentes : il ne vaut pas un niveau acquis.`));
  }

  /* Comparaison à exercice ET niveau égaux : les premières réponses à ce niveau contre les plus récentes, en deux
     paquets disjoints de même taille (8 à 12). En dessous de 16 réponses on ne compare pas. L'écart est une observation
     sur un petit échantillon, jamais une preuve : en dessous de 3 réponses sur 10, on ne conclut rien. */
  const COMPARE_MIN = 8, COMPARE_MAX = 12, CLEAR_GAP = 0.3;
  function sameLevel(attempts) {
    const groups = new Map();
    for (const a of attempts) {
      if (a.exercise === 'hauteur-seuil') continue;
      const k = `${a.exercise}|${a.level}`;
      if (!groups.has(k)) groups.set(k, []);
      groups.get(k).push(a);
    }
    const compared = [], short = [];
    for (const list of groups.values()) {
      const {exercise, level} = list[0], n = Math.min(COMPARE_MAX, Math.floor(list.length / 2));
      if (n < COMPARE_MIN) { short.push({exercise, level, count: list.length}); continue; }
      const pack = part => ({r: part.filter(a => a.correct).length, n, from: dayKey(part[0].at), to: dayKey(part[part.length - 1].at)});
      const first = pack(list.slice(0, n)), last = pack(list.slice(-n)), gap = (last.r - first.r) / n;
      compared.push({exercise, level, count: list.length, first, last, last_at: list[list.length - 1].at,
        trend: gap >= CLEAR_GAP ? 'up' : gap <= -CLEAR_GAP ? 'down' : 'flat'});
    }
    compared.sort((a, b) => a.last_at < b.last_at ? 1 : -1);
    return {compared, short};
  }
  const TREND_TEXT = {up: 'plus de justes récemment', down: 'moins de justes récemment', flat: 'écart trop faible pour conclure'};
  const span = x => x.from === x.to ? dayLabel(x.from) : `${dayLabel(x.from)} au ${dayLabel(x.to)}`;
  function compareRows(rows, shown = rows.length) {
    const {h, titleOf} = DS;
    const rest = rows.slice(shown);
    const row = c => {
        const a = c.first.r / c.first.n * 100, b = c.last.r / c.last.n * 100;
        const text = `${titleOf(c.exercise)}, niveau ${c.level}. Au début : ${c.first.r} justes sur ${c.first.n} (${span(c.first)}). Récemment : ${c.last.r} sur ${c.last.n} (${span(c.last)}). ${TREND_TEXT[c.trend]}.`;
        return h('li', {class: `cmp-row is-${c.trend}`, 'data-family': DS.family(c.exercise), title: text},
          h('p', {class: 'cmp-name'}, h('strong', {text: titleOf(c.exercise)}), ` · niveau ${c.level}`),
          h('div', {class: 'cmp-track', role: 'img', 'aria-label': text},
            h('i', {class: 'cmp-link', style: `left:${Math.min(a, b)}%;width:${Math.abs(b - a)}%`}),
            h('i', {class: 'cmp-then', style: `left:${a}%`}), h('i', {class: 'cmp-now', style: `left:${b}%`})),
          h('p', {class: 'cmp-values', 'aria-hidden': 'true'}, h('span', {text: `${c.first.r}/${c.first.n}`}), ' puis ', h('strong', {text: `${c.last.r}/${c.last.n}`})),
          h('p', {class: 'cmp-verdict', 'aria-hidden': 'true', text: TREND_TEXT[c.trend]}));
    };
    return h('div', {class: 'cmp'},
      h('ul', {}, rows.slice(0, shown).map(row)),
      rest.length ? h('details', {class: 'more'}, h('summary', {text: rest.length > 1 ? `Voir les ${rest.length} autres niveaux comparés` : 'Voir l’autre niveau comparé'}), h('ul', {}, rest.map(row))) : null,
      h('p', {class: 'fine cmp-key'}, h('i', {class: 'cmp-then', 'aria-hidden': 'true'}), ' tes premières réponses à ce niveau ', h('i', {class: 'cmp-now', 'aria-hidden': 'true'}),
        ' les plus récentes. Échelle de 0 à 100 % de justes ; à deux choix, le hasard donne environ 50 %. Petit échantillon : c’est une observation, pas une preuve de maîtrise.'));
  }

  DS.viz = {sameLevel, compareRows, FAMILY_NAME, dayKey, dayDate, dayLabel, dayShift, dayGap, todayKey, practiceDays, milestones, levelCounts, answerDots, dotsKey, levelsTimeline,
    levelState, levelButtons, levelSegments, skillGroup, skillMap, successBar, chanceText};
})(window.DS);
