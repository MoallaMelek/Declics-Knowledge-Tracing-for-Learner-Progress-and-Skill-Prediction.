'use strict';
/* Historique : toutes les séances du profil actif, regroupées par jour. Chaque séance se lit sans l'ouvrir : type,
   familles travaillées et réponses dans l'ordre (justes, fausses, sans réponse). Les réponses viennent de la lecture
   seule `timeline` : rien n'est recalculé. */
(function (DS) {
  const {h, api, fmt, titleOf} = DS;
  const SESSION = '/web/seance.html';
  const PAGE = 15;
  const KINDS = [['tous', 'Tous les types'], ['evaluation', 'Évaluation initiale'], ['seance', 'Séances'], ['ciblee', 'Séances ciblées']];
  const STATUSES = [['tous', 'Tous les états'], ['terminee', 'Terminées'], ['interrompue', 'Interrompues'], ['active', 'En cours']];

  DS.boot({page: 'history', title: 'Historique', needsProfile: true, load});

  async function load(ctx) {
    // Les analyses d'enregistrement sont facultatives : si le service manque, l'historique des séances reste lisible.
    const [p, t, takes, ensembles] = await Promise.all([api.progress(ctx.id), api.timeline(ctx.id), api.takes(ctx.id).then(r => r.analyses, () => []),
      DS.call(`/api/ensemble/learners/${encodeURIComponent(ctx.id)}/analyses`).then(r => r.analyses, () => [])]);
    if (ctx.stale()) return null;
    const all = p.sessions.slice().reverse().filter(s => s.status === 'active' || s.answered);
    const head = h('header', {class: 'page-head'}, h('h1', {text: 'Historique'}), h('p', {text: 'Tes séances, jour par jour, de la plus récente à la plus ancienne.'}));
    const recordings = takes.length ? h('section', {class: 'stack', style: 'margin-top:32px', 'aria-labelledby': 'enregistrements'},
      h('h2', {id: 'enregistrements', text: 'Analyses musicales individuelles'}),
      h('p', {class: 'hint', text: 'Passages joués sur ton instrument et comparés à leur partition. Mesures indicatives, sans effet sur tes niveaux.'}),
      h('ul', {class: 'panel divide', style: 'list-style:none'}, takes.map(a => h('li', {class: 'row'},
        h('div', {class: 'row-main'}, h('h3', {text: `${a.piece} · essai ${a.attempt}`}),
          h('p', {text: `${fmt.dateTime(a.created_at)} · ${fmt.plural(a.summary.notes, 'note', 'notes')} · ${fmt.pct(a.summary.within_tolerance)} à moins de ${a.summary.tolerance_ms} ms`})),
        h('a', {class: 'btn', href: `/web/coordination.html?analyse=${encodeURIComponent(a.id)}`, 'aria-label': `Voir l’analyse : ${a.piece}, essai ${a.attempt}`, text: 'Voir'}))))) : null;
    const collective = ensembles.length ? h('section', {class: 'stack', style: 'margin-top:32px', 'aria-labelledby': 'collectives'},
      h('h2', {id: 'collectives', text: 'Analyses collectives'}),
      h('p', {class: 'hint', text: 'Synchronisation des musiciens d’un ensemble, sur une horloge commune. Mesures expérimentales, sans effet sur les niveaux.'}),
      h('ul', {class: 'panel divide', style: 'list-style:none'}, ensembles.map(a => h('li', {class: 'row'},
        h('div', {class: 'row-main'}, h('h3', {text: `${a.piece} · essai ${a.attempt}`}),
          h('p', {text: `${fmt.dateTime(a.created_at)} · ${a.members.map(m => m.name).join(', ')} · ${a.metrics.common_attacks} attaques communes`})),
        h('a', {class: 'btn', href: `/web/ensemble.html?analyse=${encodeURIComponent(a.id)}`, 'aria-label': `Voir l’analyse collective : ${a.piece}, essai ${a.attempt}`, text: 'Voir'}))))) : null;
    if (!all.length) return h('div', {class: 'page'}, head, h('div', {class: 'empty'}, h('h2', {text: 'Pas encore de séance'}), h('p', {text: 'Tes séances apparaîtront ici dès que tu auras répondu à une première question.'}),
      h('a', {class: 'btn btn-primary', href: '/web/aujourdhui.html', text: 'Aller à Aujourd’hui'})), recordings, collective);
    const answers = new Map();
    for (const a of t.attempts) { if (!answers.has(a.session)) answers.set(a.session, []); answers.get(a.session).push(a); }
    const f = {kind: 'tous', status: 'tous'};
    let shown = PAGE;
    const list = h('div', {'aria-live': 'polite'});
    const count = h('p', {class: 'fine', role: 'status'});
    const select = (key, items, label) => h('label', {class: 'field'}, h('span', {class: 'sr-only', text: label}), h('select', {class: 'input', 'aria-label': label, onchange: e => { f[key] = e.target.value; shown = PAGE; draw(); }}, items.map(([v, text]) => h('option', {value: v, text}))));

    function draw() {
      const rows = all.filter(s => (f.kind === 'tous' || s.kind === f.kind) && (f.status === 'tous' || s.status === f.status));
      count.textContent = `${fmt.plural(rows.length, 'séance', 'séances')}${rows.length > shown ? `, ${shown} affichées` : ''}`;
      if (!rows.length) { list.replaceChildren(h('div', {class: 'empty'}, h('p', {text: 'Aucune séance ne correspond à ces filtres.'}))); return; }
      const days = new Map();
      for (const s of rows.slice(0, shown)) { const k = DS.viz.dayKey(s.created_at); if (!days.has(k)) days.set(k, []); days.get(k).push(s); }
      list.replaceChildren(...[...days.entries()].map(([k, sessions]) => day(k, sessions, rows.filter(s => DS.viz.dayKey(s.created_at) === k))),
        ...(rows.length > shown ? [h('div', {class: 'actions', style: 'margin-top:16px'}, h('button', {type: 'button', class: 'btn btn-secondary', text: `Afficher ${Math.min(PAGE, rows.length - shown)} séances de plus`, onclick: () => { shown += PAGE; draw(); }}))] : []));
    }

    // Le résumé du jour porte sur toutes les séances filtrées de ce jour, même si la page n'en montre qu'une partie.
    function day(key, sessions, whole) {
      const date = DS.viz.dayDate(key);
      const text = date.toLocaleDateString('fr-FR', {weekday: 'long', day: 'numeric', month: 'long', ...(date.getFullYear() !== new Date().getFullYear() ? {year: 'numeric'} : {})});
      const n = whole.reduce((a, s) => a + s.answered, 0);
      return h('section', {class: 'hist-day', 'aria-label': text}, h('h2', {}, text, h('small', {text: `${fmt.plural(whole.length, 'séance', 'séances')} · ${fmt.plural(n, 'réponse', 'réponses')}`})),
        h('ul', {}, sessions.map(row)));
    }

    function row(s) {
      const rows = answers.get(s.id) || [];
      const hour = new Date(s.created_at).toLocaleTimeString('fr-FR', {hour: '2-digit', minute: '2-digit'});
      const families = DS.FAMILIES.filter(([fam]) => rows.some(a => DS.family(a.exercise) === fam));
      const exercises = [...new Set(rows.map(a => a.exercise))];
      const measure = exercises.length === 1 && exercises[0] === 'hauteur-seuil';
      const missing = Math.max(0, s.total - s.answered);
      const score = !s.answered ? 'aucune réponse' : measure ? `${fmt.plural(s.answered, 'réponse', 'réponses')} de mesure`
        : `${s.correct} juste${s.correct > 1 ? 's' : ''} sur ${s.answered}${missing && s.status !== 'terminee' ? ` · ${s.total} prévues` : ''}`;
      return h('li', {class: `hist is-${s.kind} is-${s.status}`},
        h('time', {datetime: s.created_at, text: hour}),
        h('div', {class: 'hist-main'}, h('h3', {}, fmt.KIND[s.kind], s.status !== 'terminee' ? h('span', {class: `tag ${s.status === 'active' ? 'tag-next' : ''}`, text: fmt.STATUS[s.status]}) : null),
          h('div', {class: 'fam-list'}, families.map(([fam, name]) => h('span', {class: 'hist-fam', 'data-family': fam}, h('i', {'aria-hidden': 'true'}), name)),
            h('span', {class: 'sr-only', text: exercises.length ? `Exercices : ${exercises.map(titleOf).join(', ')}.` : ''}))),
        h('div', {class: 'hist-score'}, h('span', {text: score}),
          s.answered && !measure ? DS.viz.answerDots(rows.map(a => a.correct), {planned: s.status === 'terminee' ? rows.length : Math.max(s.total, rows.length)}) : null),
        s.status === 'active' ? h('a', {class: 'btn btn-primary', href: `${SESSION}?resume=1`, text: 'Reprendre'})
          : s.answered ? h('a', {class: 'btn', href: `${SESSION}?bilan=${encodeURIComponent(s.id)}`, 'aria-label': `Bilan : ${fmt.KIND[s.kind]} du ${fmt.dateTime(s.created_at)}`, text: 'Bilan'}) : h('span'));
    }

    draw();
    return h('div', {class: 'page'}, head, h('div', {class: 'toolbar is-row'}, select('kind', KINDS, 'Type de séance'), select('status', STATUSES, 'État de la séance'), count),
      t.attempts.length ? DS.viz.dotsKey(true) : null, list, recordings, collective);
  }
})(window.DS);
