'use strict';
/* Pratiquer : le catalogue interactif. Nom, courte description, compétence, niveaux avec leur état, action claire.
   Les formulations statistiques, seuils, règles de mesure et références vivent dans la documentation technique
   du laboratoire (exercices.html) : la fiche apprenant ne les affiche pas, le moteur d'exercices n'est pas touché. */
(function (DS) {
  const {h, api, fmt, icon, titleOf, tu} = DS;
  const SESSION = '/web/seance.html';
  const CATEGORY = {hauteur: 'ecoute', intervalles: 'ecoute', accords: 'ecoute', memoire: 'ecoute', pulsation: 'rythme', rythme: 'rythme', reproduction: 'clavier', lecture: 'lecture', tonalite: 'harmonie'};
  const CATEGORIES = [['tous', 'Tous'], ['ecoute', 'Écoute'], ['rythme', 'Rythme'], ['clavier', 'Clavier'], ['lecture', 'Lecture'], ['harmonie', 'Harmonie']];
  const STATES = [['tous', 'Tous'], ['reprendre', 'À reprendre'], ['nouveau', 'Nouveaux'], ['acquis', 'Acquis']];
  const HOW = {choice: 'Tu écoutes, puis tu choisis ta réponse.', keyboard: 'Tu écoutes une mélodie, puis tu la rejoues sur le clavier à l’écran.', tap: 'Tu tapes en rythme, du doigt, à la souris ou avec la barre d’espace.', staff: 'Tu regardes une note sur la portée et tu la nommes.'};
  let filters = {q: '', cat: 'tous', state: 'tous', fam: null};
  const FAMILY_NAMES = Object.fromEntries(DS.FAMILIES);
  const LABEL = {nouveau: 'Nouveau', reprendre: 'En cours', acquis: 'Acquis'};

  DS.boot({page: 'practice', title: 'Pratiquer', needsProfile: true, load});

  async function load(ctx) {
    const [cat, p, l] = await Promise.all([api.catalog(), api.progress(ctx.id), api.learner(ctx.id)]);
    if (ctx.stale()) return null;
    // Le tableau de bord peut ouvrir le catalogue sur une famille (?famille=rythme).
    const wanted = new URLSearchParams(location.search).get('famille');
    filters = {q: '', cat: 'tous', state: 'tous', fam: FAMILY_NAMES[wanted] ? wanted : null};
    const view = model(cat, p);
    const list = h('div', {id: 'list', 'aria-live': 'polite'});
    const count = h('p', {class: 'fine', role: 'status', id: 'count'});
    const search = h('input', {class: 'input', type: 'search', id: 'q', placeholder: 'Rechercher un exercice (intervalle, rythme, clavier…)', 'aria-label': 'Rechercher un exercice', oninput: e => { filters.q = e.target.value; draw(); }});
    const chips = (items, key, label) => h('div', {class: 'chips', role: 'group', 'aria-label': label}, items.map(([v, t]) => h('button', {type: 'button', class: 'chip', 'aria-pressed': String(filters[key] === v), 'data-v': v,
      onclick: e => { filters[key] = v; if (key === 'cat') clearFamily(); e.currentTarget.parentElement.querySelectorAll('.chip').forEach(c => c.setAttribute('aria-pressed', String(c.dataset.v === v))); draw(); }, text: t})));
    const pill = h('button', {type: 'button', class: 'fam-pill', hidden: !filters.fam, 'data-family': filters.fam, onclick: () => { clearFamily(); draw(); search.focus(); },
      'aria-label': filters.fam ? `Retirer le filtre de famille ${FAMILY_NAMES[filters.fam]}` : null}, h('i', {'aria-hidden': 'true'}), filters.fam ? `Famille : ${FAMILY_NAMES[filters.fam]}` : '', h('span', {'aria-hidden': 'true', text: '×'}));
    function clearFamily() { filters.fam = null; pill.hidden = true; if (location.search) history.replaceState(null, '', location.pathname); }
    function draw() {
      const q = filters.q.trim().toLowerCase();
      const rows = view.rows.filter(r => (filters.cat === 'tous' || r.category === filters.cat) && (!filters.fam || DS.family(r.skill) === filters.fam) && (filters.state === 'tous' || r.state === filters.state)
        && (!q || `${r.title} ${r.objective} ${r.skillLabel}`.toLowerCase().includes(q)));
      count.textContent = rows.length ? `${fmt.plural(rows.length, 'exercice', 'exercices')}` : '';
      if (!rows.length) {
        list.replaceChildren(h('div', {class: 'empty'}, h('h3', {text: 'Aucun exercice ne correspond'}), h('p', {text: 'Essaie un autre mot ou retire un filtre.'}),
          h('button', {type: 'button', class: 'btn btn-secondary', text: 'Tout afficher', onclick: () => { search.value = ''; if (location.search) history.replaceState(null, '', location.pathname); DS.reload(); }})));
        return;
      }
      // Regroupés par famille : la couleur et l'emblème disent d'un coup d'œil de quel travail il s'agit.
      list.replaceChildren(...DS.FAMILIES.map(([fam, name]) => {
        const group = rows.filter(r => DS.family(r.skill) === fam);
        return group.length ? h('section', {class: 'family-group', 'data-family': fam, 'aria-labelledby': `fam-${fam}`},
          h('h3', {class: 'group-title', id: `fam-${fam}`}, h('i', {'aria-hidden': 'true'}), name), h('ul', {}, group.map(r => row(r, view)))) : null;
      }).filter(Boolean));
    }
    const recommended = l.initial_assessment_done && p.next_plan.length ? h('section', {'aria-labelledby': 'rec'}, h('h2', {id: 'rec', class: 'cat-h', text: 'Recommandés pour toi'}),
      h('ul', {class: 'reco-slim'}, p.next_plan.slice(0, 3).map(b => h('li', {},
        h('a', {'data-family': DS.family(b.exercise), href: `${SESSION}?exercise=${encodeURIComponent(b.exercise)}&level=${b.level}`},
          h('span', {class: 'fam-chip', 'aria-hidden': 'true'}, DS.motif(b.exercise)),
          h('span', {class: 'reco-text'}, h('strong', {text: `${titleOf(b.exercise)} · niveau ${b.level}`}), h('small', {text: DS.reasonFr(b)})),
          h('span', {class: 'go', 'aria-hidden': 'true'}, icon('play'))))))) : null;
    draw();
    return h('div', {class: 'page'},
      h('header', {class: 'page-head'}, h('h1', {text: 'Pratiquer'}), h('p', {text: 'Choisis un exercice, ou laisse DÉCLIC composer ta séance depuis Aujourd’hui.'})),
      recommended,
      h('section', {class: recommended ? 'cat-all' : '', 'aria-labelledby': 'all'}, h('h2', {id: 'all', class: 'cat-h', text: 'Tous les exercices'}),
        h('div', {class: 'search'}, icon('search'), search),
        h('div', {class: 'filterbar'}, chips(CATEGORIES, 'cat', 'Catégorie'), chips(STATES, 'state', 'État')),
        pill, count, list),
      h('section', {class: 'cat-all', 'aria-labelledby': 'instrument'}, h('h2', {id: 'instrument', class: 'cat-h', text: 'Avec ton instrument'}),
        h('div', {class: 'panel row'}, h('div', {class: 'row-main'}, h('h3', {text: 'Jouer avec la partition'}),
          h('p', {text: 'Enregistre un passage joué sur ton instrument : DÉCLIC mesure, note par note, ton avance ou ton retard sur la partition. Expérimental, sans effet sur tes niveaux.'})),
          h('a', {class: 'btn btn-secondary', href: '/web/coordination.html', text: 'Analyser un enregistrement'}))));
  }

  // Un modèle par exercice : état dérivé des données réelles du profil, jamais inventé.
  function model(cat, p) {
    const skillLabel = Object.fromEntries(cat.skills.map(s => [s.id, s.label]));
    const rows = cat.exercises.map(e => {
      const levels = p.mastery.filter(m => m.exercise === e.id && m.status !== 'mesure');
      const f = p.frontier[e.id];
      const attempts = levels.reduce((a, m) => a + m.attempts, 0);
      const done = levels.filter(m => m.status === 'maitrise' || m.covered_by).length;
      let state = 'nouveau';
      if (e.mastery_window == null) state = p.mastery.some(m => m.exercise === e.id && m.attempts) || p.pitch_threshold ? 'reprendre' : 'nouveau';
      else if (levels.length && done === levels.length) state = 'acquis';
      else if (attempts > 0) state = 'reprendre';
      return {e, id: e.id, title: e.title, objective: tu((e.objective || '').replace(/ ?\(.*?\)/, '')), skill: e.skill, skillLabel: skillLabel[e.skill] || e.skill, category: CATEGORY[e.skill] || 'ecoute', levels, f, attempts, done, state};
    });
    return {rows, skillLabel, cat, p};
  }

  function row(r, view) {
    const e = r.e, f = r.f;
    const measure = e.mastery_window == null;
    const ticks = r.levels.length ? DS.beats(r.levels.map(m => { const st = DS.viz.levelState(m, f); return st === 'done' ? 'on' : st === 'now' ? 'now' : ''; }),
      {label: `${r.done} niveau${r.done > 1 ? 'x' : ''} acquis sur ${r.levels.length}`, cls: 'ex-levels'}) : null;
    const state = measure ? 'Mesure' : LABEL[r.state];
    const detail = measure ? 'sans niveaux' : r.state === 'acquis' ? `${r.done} niveaux sur ${r.levels.length}`
      : f && f.level != null ? `niveau ${f.level} sur ${r.levels.length}` : '';
    const needs = f && f.prerequisites.filter(x => !x.met);
    const start = measure ? 1 : (f && f.level != null ? f.level : 1);
    const action = measure ? 'Faire la mesure' : 'S’entraîner';
    return h('li', {class: 'ex', 'data-family': DS.family(e.skill)}, h('span', {class: 'fam-chip', 'aria-hidden': 'true'}, DS.motif(e.id)),
      h('div', {class: 'row-main'}, h('h4', {text: r.title}), h('p', {class: 'ex-sub muted', text: r.objective}),
        h('div', {class: 'ex-meta'}, h('span', {class: `ex-state is-${measure ? 'mesure' : r.state}`, text: state}), h('span', {class: 'fine', text: detail}), ticks),
        needs && needs.length ? h('p', {class: 'fine', text: `Conseillé d’abord : ${needs.map(x => `${x.title}, niveau ${x.level}`).join(' ; ')}`}) : null),
      h('div', {class: 'ex-act'}, h('a', {class: 'btn btn-primary ex-go', href: `${SESSION}?exercise=${encodeURIComponent(e.id)}&level=${start}`, 'aria-label': `${action} : ${r.title}`}, icon('play'), h('span', {text: action})),
        h('button', {type: 'button', class: 'btn btn-quiet', onclick: () => sheet(r, view), 'aria-label': `Fiche de l’exercice : ${r.title}`, text: 'Fiche'})));
  }

  // Fiche détaillée à la demande (dialogue accessible).
  function sheet(r, view) {
    const e = r.e;
    const dlg = h('dialog', {class: 'dlg', style: 'width:min(640px,100vw - 24px);max-height:90dvh;overflow:auto', 'aria-labelledby': 'sh-t', 'data-family': DS.family(e.skill)},
      h('div', {class: 'fam-field sheet-field', 'aria-hidden': 'true'}, DS.motif(e.id)),
      h('h2', {id: 'sh-t', text: r.title}),
      h('p', {class: 'fine', text: r.skillLabel}),
      h('div', {class: 'stack', style: 'margin-top:16px'},
        h('div', {}, h('h3', {text: 'Ce que ça développe'}), h('p', {text: tu(e.objective)})),
        h('div', {}, h('h3', {text: 'Comment ça se passe'}), h('p', {text: HOW[e.response] || ''}), e.instructions && e.instructions.length ? h('ul', {class: 'stack', style: 'margin-top:8px'}, e.instructions.map(i => h('li', {text: tu(i)}))) : null),
        r.levels.length ? h('div', {}, h('h3', {text: 'Niveaux'}), h('div', {class: 'divide', style: 'margin-top:8px'}, r.levels.map(m => {
          const st = DS.viz.levelState(m, r.f);
          const text = st === 'done' ? 'acquis' : st === 'now' ? 'prochaine étape' : st === 'part' ? `en cours (${m.recent.successes} sur ${m.recent.count} récemment)` : 'à venir';
          const lv = e.difficulty.levels.find(x => x.level === m.level);
          return h('div', {class: 'row'}, h('div', {class: 'row-main'}, h('h4', {text: `Niveau ${m.level}${lv ? ` · ${lv.label}` : ''}`}), h('p', {text: `${text}${m.attempts ? ` · ${fmt.plural(m.attempts, 'réponse', 'réponses')}` : ''}`})),
            h('a', {class: 'btn btn-secondary', href: `${SESSION}?exercise=${encodeURIComponent(e.id)}&level=${m.level}`, text: 'Commencer'}));
        }))) : null,
        h('div', {}, h('h3', {text: 'Ta progression ici'}), h('p', {text: r.attempts ? `${fmt.plural(r.attempts, 'réponse', 'réponses')} sur cet exercice, ${r.done} niveau${r.done > 1 ? 'x' : ''} acquis sur ${r.levels.length || 1}.` : 'Tu n’as pas encore essayé cet exercice.'})),
        h('p', {class: 'fine'}, h('a', {href: `/web/exercices.html#${encodeURIComponent(e.id)}`, text: 'Spécification technique (règles de mesure, seuils, références) dans le laboratoire'}))),
      h('div', {class: 'actions'}, h('button', {type: 'button', class: 'btn btn-primary', text: 'Fermer', onclick: () => close()})));
    function close() { dlg.close(); dlg.remove(); }
    dlg.addEventListener('close', () => dlg.remove());
    document.body.append(dlg); dlg.showModal();
  }
})(window.DS);
