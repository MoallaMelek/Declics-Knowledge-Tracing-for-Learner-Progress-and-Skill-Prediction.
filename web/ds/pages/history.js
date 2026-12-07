'use strict';
/* Historique : toutes les séances du profil actif, filtrables, chargées par paquets. Chaque ligne mène au bilan ou à la reprise.
   Les familles travaillées viennent du bilan de la séance (lecture seule), chargé seulement pour les lignes affichées. */
(function (DS) {
  const {h, api, fmt} = DS;
  const SESSION = '/web/seance.html';
  const PAGE = 15;
  const KINDS = [['tous', 'Tous les types'], ['evaluation', 'Évaluation initiale'], ['seance', 'Séances'], ['ciblee', 'Séances ciblées']];
  const STATUSES = [['tous', 'Tous les états'], ['terminee', 'Terminées'], ['interrompue', 'Interrompues'], ['active', 'En cours']];

  DS.boot({page: 'history', title: 'Historique', needsProfile: true, load});

  async function load(ctx) {
    const p = await api.progress(ctx.id);
    if (ctx.stale()) return null;
    const all = p.sessions.slice().reverse().filter(s => s.status === 'active' || s.answered);
    const head = h('header', {class: 'page-head'}, h('h1', {text: 'Historique'}), h('p', {text: 'Toutes tes séances, de la plus récente à la plus ancienne.'}));
    if (!all.length) return h('div', {class: 'page'}, head, h('div', {class: 'empty'}, h('h2', {text: 'Pas encore de séance'}), h('p', {text: 'Tes séances apparaîtront ici dès que tu auras répondu à une première question.'}),
      h('a', {class: 'btn btn-primary', href: '/web/aujourdhui.html', text: 'Aller à Aujourd’hui'})));
    const f = {kind: 'tous', status: 'tous'};
    let shown = PAGE, drawn = 0;
    const list = h('div', {'aria-live': 'polite'});
    const count = h('p', {class: 'fine', role: 'status'});
    const select = (key, items, label) => h('label', {class: 'field'}, h('span', {class: 'sr-only', text: label}), h('select', {class: 'input', 'aria-label': label, onchange: e => { f[key] = e.target.value; shown = PAGE; draw(); }}, items.map(([v, t]) => h('option', {value: v, text: t}))));
    const worked = new Map();   // id de séance -> exercices travaillés (ordre du bilan)

    function chips(box, exercises) {
      const families = new Map();
      for (const b of exercises) {
        const fam = DS.family(b.exercise);
        families.set(fam, [...(families.get(fam) || []), b]);
      }
      box.replaceChildren(...DS.FAMILIES.filter(([fam]) => families.has(fam)).map(([fam, name]) => h('span', {class: 'hist-fam', 'data-family': fam},
        h('i', {'aria-hidden': 'true'}), name, h('span', {class: 'sr-only', text: ` : ${families.get(fam).map(b => b.title).join(', ')}`}))));
    }

    // Un bilan à la fois, pour les lignes visibles ; on s'arrête dès que la liste est redessinée ou que le profil change.
    async function fill(rows, round) {
      for (const [s, box] of rows) {
        if (ctx.stale() || round !== drawn) return;
        if (!s.answered) continue;
        if (!worked.has(s.id)) {
          try { worked.set(s.id, (await api.summary(s.id)).blocks.filter(b => b.answered)); }
          catch (e) { if (ctx.stale()) return; continue; }   // la ligne reste utilisable sans cette précision
          if (ctx.stale() || round !== drawn) return;
        }
        chips(box, worked.get(s.id));
      }
    }

    function draw() {
      const rows = all.filter(s => (f.kind === 'tous' || s.kind === f.kind) && (f.status === 'tous' || s.status === f.status));
      count.textContent = `${fmt.plural(rows.length, 'séance', 'séances')}${rows.length > shown ? `, ${shown} affichées` : ''}`;
      const pending = [];
      list.replaceChildren(rows.length ? h('div', {}, h('ul', {}, rows.slice(0, shown).map(s => row(s, pending))),
        rows.length > shown ? h('div', {class: 'actions', style: 'margin-top:16px'}, h('button', {type: 'button', class: 'btn btn-secondary', text: `Afficher ${Math.min(PAGE, rows.length - shown)} séances de plus`, onclick: () => { shown += PAGE; draw(); }})) : null)
        : h('div', {class: 'empty'}, h('p', {text: 'Aucune séance ne correspond à ces filtres.'})));
      fill(pending, ++drawn);
    }

    function row(s, pending) {
      const date = new Date(s.created_at);
      const day = date.getFullYear() === new Date().getFullYear() ? fmt.dateShort(s.created_at) : fmt.date(s.created_at);
      const hour = date.toLocaleString('fr-FR', {weekday: 'short', hour: '2-digit', minute: '2-digit'});
      const score = s.answered ? `${s.correct} juste${s.correct > 1 ? 's' : ''} sur ${s.answered}` : 'aucune réponse';
      const planned = s.status !== 'terminee' && s.total > s.answered ? `séance prévue : ${s.total}` : '';
      const box = h('div', {class: 'fam-list'});
      pending.push([s, box]);
      return h('li', {class: 'hist'}, h('time', {datetime: s.created_at}, day, h('small', {text: hour})),
        h('div', {class: 'row-main'}, h('h3', {}, `${fmt.KIND[s.kind]} `, h('span', {class: `tag ${s.status === 'active' ? 'tag-next' : ''}`, text: fmt.STATUS[s.status]})), box),
        h('div', {class: 'hist-score'}, h('span', {text: score}), planned ? h('span', {class: 'fine', text: planned}) : null,
          s.answered ? h('div', {class: 'meter is-thin', 'aria-hidden': 'true'}, h('i', {style: `width:${100 * s.correct / s.answered}%`})) : null),
        s.status === 'active' ? h('a', {class: 'btn btn-primary', href: `${SESSION}?resume=1`, text: 'Reprendre'})
          : s.answered ? h('a', {class: 'btn', href: `${SESSION}?bilan=${encodeURIComponent(s.id)}`, 'aria-label': `Bilan : ${fmt.KIND[s.kind]} du ${fmt.dateTime(s.created_at)}`, text: 'Voir le bilan'}) : null);
    }

    draw();
    return h('div', {class: 'page'}, head, h('div', {class: 'toolbar is-row'}, select('kind', KINDS, 'Type de séance'), select('status', STATUSES, 'État de la séance'), count), h('h2', {class: 'sr-only', text: 'Liste des séances'}), list);
  }
})(window.DS);
