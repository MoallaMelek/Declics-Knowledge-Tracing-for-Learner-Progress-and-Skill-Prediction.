'use strict';
/* Historique : toutes les séances du profil actif, filtrables, chargées par paquets. Chaque ligne mène au bilan ou à la reprise. */
(function (DS) {
  const {h, api, fmt, icon} = DS;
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
    let shown = PAGE;
    const list = h('div', {'aria-live': 'polite'});
    const count = h('p', {class: 'fine', role: 'status'});
    const select = (key, items, label) => h('label', {class: 'field'}, h('span', {class: 'sr-only', text: label}), h('select', {class: 'input', 'aria-label': label, onchange: e => { f[key] = e.target.value; shown = PAGE; draw(); }}, items.map(([v, t]) => h('option', {value: v, text: t}))));
    function draw() {
      const rows = all.filter(s => (f.kind === 'tous' || s.kind === f.kind) && (f.status === 'tous' || s.status === f.status));
      count.textContent = `${fmt.plural(rows.length, 'séance', 'séances')}${rows.length > shown ? `, ${shown} affichées` : ''}`;
      list.replaceChildren(rows.length ? h('div', {}, h('ul', {class: 'divide'}, rows.slice(0, shown).map(row)),
        rows.length > shown ? h('div', {class: 'actions', style: 'margin-top:16px'}, h('button', {type: 'button', class: 'btn btn-secondary', text: `Afficher ${Math.min(PAGE, rows.length - shown)} séances de plus`, onclick: () => { shown += PAGE; draw(); }})) : null)
        : h('div', {class: 'empty'}, h('p', {text: 'Aucune séance ne correspond à ces filtres.'})));
    }
    draw();
    return h('div', {class: 'page'}, head, h('div', {class: 'toolbar'}, select('kind', KINDS, 'Type de séance'), select('status', STATUSES, 'État de la séance'), count), h('h2', {class: 'sr-only', text: 'Liste des séances'}), list);
  }

  function row(s) {
    const score = s.answered ? `${s.correct} juste${s.correct > 1 ? 's' : ''} sur ${s.answered}${s.status !== 'terminee' && s.total > s.answered ? ` (séance prévue : ${s.total})` : ''}` : 'aucune réponse';
    return h('li', {class: 'row'}, h('div', {class: 'row-main'}, h('h3', {}, `${fmt.KIND[s.kind]} `, h('span', {class: `tag ${s.status === 'active' ? 'tag-next' : ''}`, text: fmt.STATUS[s.status]})),
      h('p', {text: `${fmt.dateTime(s.created_at)} · ${score}`})),
      s.status === 'active' ? h('a', {class: 'btn btn-primary', href: `${SESSION}?resume=1`, text: 'Reprendre'}, ) : s.answered ? h('a', {class: 'btn btn-secondary', href: `${SESSION}?bilan=${encodeURIComponent(s.id)}`, 'aria-label': `Bilan : ${fmt.KIND[s.kind]} du ${fmt.dateTime(s.created_at)}`, text: 'Voir le bilan'}) : null);
  }
})(window.DS);
