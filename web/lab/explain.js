'use strict';
// Couche d'explication partagée par le Laboratoire et le laboratoire temporel.
// Règle : aucune valeur n'est inventée ici. Ce fichier ne fait que (1) définir les métriques,
// (2) calculer des écarts arithmétiques entre valeurs déjà publiées et (3) dessiner des SVG.
(function (root) {
  const LOCALE = 'fr-FR';
  const nf = (d) => new Intl.NumberFormat(LOCALE, {minimumFractionDigits: d, maximumFractionDigits: d});
  const finite = (v) => typeof v === 'number' && isFinite(v);
  // « −0,0000 » n'a pas de sens : une valeur qui s'arrondit à zéro s'affiche sans signe.
  function num(v, d = 4) {
    if (!finite(v)) return '—';
    const s = nf(d).format(v);
    return /^-0([,.]0+)?$/.test(s) ? s.slice(1) : s.replace('-', '−');
  }
  function signed(v, d = 4) {
    if (!finite(v)) return '—';
    const body = num(Math.abs(v), d);
    return Math.abs(v) < 0.5 * Math.pow(10, -d) ? body : (v > 0 ? '+' : '−') + body;
  }
  const pct = (v, d = 1) => finite(v) ? num(v * 100, d) + ' %' : '—';
  const signedPct = (v, d = 1) => finite(v) ? signed(v * 100, d) + ' %' : '—';
  const int = (v) => finite(v) ? new Intl.NumberFormat(LOCALE).format(v) : '—';

  // ---------- Métriques : ce qu'elles mesurent, dans quel sens les lire, à quoi les comparer ----------
  const METRICS = {
    log_loss: {
      name: 'Perte logarithmique', short: 'Log-loss', better: 'lower',
      what: 'Pénalise chaque probabilité annoncée selon ce qui s’est réellement passé. Annoncer 90 % pour une note ratée coûte très cher ; annoncer 60 % coûte peu.',
      read: 'Plus bas = mieux. 0 serait une prévision parfaite et certaine. Les valeurs n’ont de sens que comparées sur les mêmes notes : un écart de quelques millièmes est petit.',
      why: 'C’est la mesure principale sur SingPAD, parce qu’elle juge à la fois si le modèle classe bien les notes et s’il annonce des probabilités honnêtes.'
    },
    mae: {
      name: 'Erreur absolue moyenne', short: 'MAE', better: 'lower',
      what: 'L’écart moyen, en valeur absolue, entre le score prévu et le score observé (scores entre 0 et 1).',
      read: 'Plus bas = mieux. Une MAE de 0,09 signifie qu’en moyenne la prévision se trompe de 9 points sur une échelle de 0 à 100.',
      why: 'Mesure principale pour Yousician et AMME, dont la cible est un score continu et non une réussite oui/non.'
    },
    brier: {
      name: 'Score de Brier', short: 'Brier', better: 'lower',
      what: 'L’erreur quadratique moyenne entre la probabilité annoncée et le résultat (1 = réussi, 0 = raté).',
      read: 'Plus bas = mieux. Repère utile : un prédicteur qui annoncerait toujours le taux moyen de réussite obtient la composante « incertitude » publiée (0,1889 sur le test SingPAD graine 42).',
      why: 'Plus lisible que la log-loss car elle ne s’envole pas sur une erreur confiante ; elle se compare bien à une référence « je ne sais rien ».'
    },
    auc: {
      name: 'AUC ROC', short: 'AUC', better: 'higher',
      what: 'Tirez une note réussie et une note ratée au hasard : l’AUC est la probabilité que le modèle donne la prévision la plus haute à la note réussie.',
      read: 'Plus haut = mieux. 0,5 = hasard, 1 = classement parfait. Autour de 0,70, la discrimination est réelle mais modeste.',
      why: 'Isole la capacité à distinguer les notes qui seront réussies, indépendamment de l’échelle des probabilités.'
    },
    ece: {
      name: 'Erreur de calibration (ECE)', short: 'ECE', better: 'lower',
      what: 'Les prévisions sont regroupées par tranches (60–70 %, 70–80 %…). L’ECE est l’écart moyen entre la probabilité annoncée et le taux réellement observé dans chaque tranche.',
      read: 'Plus bas = mieux. 0,01 signifie qu’une prévision « 70 % » se réalise en moyenne entre 69 et 71 % du temps.',
      why: 'Dit si l’on peut lire « 70 % » comme 70 %. Un modèle peut bien classer et être mal calibré, ou l’inverse.'
    },
    delta: {
      name: 'Écart apparié (Δ)', short: 'Δ', better: 'lower',
      what: 'Différence de log-loss entre deux modèles, calculée sur exactement les mêmes notes du test.',
      read: 'Δ négatif = le modèle évalué fait mieux que sa référence. L’écart relatif rapporte Δ à la log-loss de la référence.',
      why: 'Comparer sur les mêmes notes retire le bruit dû au choix des élèves : c’est la comparaison la plus juste disponible ici.'
    },
    ci95: {
      name: 'Intervalle de confiance à 95 %', short: 'IC 95 %', better: null,
      what: 'Plage de valeurs plausibles pour Δ, obtenue en rééchantillonnant les élèves du test 1 500 fois (bootstrap).',
      read: 'Si l’intervalle contient 0, on ne peut pas distinguer l’effet de zéro. S’il est entièrement d’un côté, l’écart est robuste pour ce découpage.',
      why: 'Un Δ seul ne dit pas s’il tient au hasard des élèves tirés ; l’intervalle le dit.'
    },
    seed: {
      name: 'Graine / découpage', short: 'Graine', better: null,
      what: 'Un tirage différent des élèves en entraînement, validation et test (graines 42, 17 et 83).',
      read: 'Un résultat qui tient sur les trois découpages est plus crédible. Attention : les trois tirages viennent du même corpus et se recouvrent ; ce ne sont pas trois populations indépendantes.',
      why: 'Montre si la conclusion dépend de quels élèves sont tombés dans le test.'
    }
  };

  // ---------- Statuts : règles écrites, affichées à l'utilisateur ----------
  // Écart apparié avec intervalle : la règle ne regarde que la position de l'intervalle par rapport à 0.
  function pairedStatus(delta, ci, reference) {
    const rel = finite(reference) && reference ? delta / reference : null;
    if (!ci || ci.length !== 2) return {key: 'uncertain', label: 'Incertain', rel};
    if (ci[1] < 0) return Math.abs(rel || 0) < 0.002 ? {key: 'weak', label: 'Gain robuste mais minime', rel} : {key: 'good', label: 'Gain robuste', rel};
    if (ci[0] > 0) return {key: 'bad', label: 'Dégradation robuste', rel};
    return {key: 'uncertain', label: 'Indiscernable de zéro', rel};
  }
  // Bancs Phase 7 : pas d'intervalle publié. On s'appuie sur le nombre de découpages gagnés et la taille de l'écart moyen.
  function benchStatus(neural, control, wins, total) {
    const rel = (neural - control) / control; // < 0 : le réseau a l'erreur la plus basse
    const size = Math.abs(rel);
    if (wins === total && rel < 0) return {key: size >= 0.03 ? 'good' : 'moderate', label: size >= 0.03 ? 'Avantage net du réseau' : 'Avantage modeste du réseau', rel};
    if (wins === 0 && rel > 0) return {key: 'bad', label: 'Le contrôle fait mieux', rel};
    if (size < 0.01) return {key: 'uncertain', label: 'Égalité pratique', rel};
    return rel > 0 ? {key: 'bad', label: 'Le contrôle fait mieux en moyenne', rel} : {key: 'uncertain', label: 'Avantage incertain', rel};
  }

  // ---------- DOM ----------
  function h(tag, attrs, ...children) {
    const n = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs || {})) {
      if (v === null || v === undefined || v === false) continue;
      if (k === 'class') n.className = v; else if (k === 'text') n.textContent = v;
      else if (k === 'html') n.innerHTML = v; // réservé aux chaînes statiques de ce fichier
      else if (k.startsWith('on')) n.addEventListener(k.slice(2), v); else n.setAttribute(k, v);
    }
    for (const c of children.flat(Infinity)) if (c !== null && c !== undefined && c !== false) n.append(c instanceof Node ? c : document.createTextNode(String(c)));
    return n;
  }
  const SVGNS = 'http://www.w3.org/2000/svg';
  function s(tag, attrs, ...children) {
    const n = document.createElementNS(SVGNS, tag);
    for (const [k, v] of Object.entries(attrs || {})) if (v !== null && v !== undefined && v !== false) {
      if (k === 'text') n.textContent = v; else n.setAttribute(k, v);
    }
    for (const c of children.flat(Infinity)) if (c) n.append(c);
    return n;
  }

  const chip = (status) => h('span', {class: 'status status-' + status.key}, status.label);
  const direction = (key) => {
    const m = METRICS[key];
    if (!m || !m.better) return null;
    return h('span', {class: 'dir', title: m.better === 'lower' ? 'Plus bas = mieux' : 'Plus haut = mieux'}, m.better === 'lower' ? '↓ plus bas = mieux' : '↑ plus haut = mieux');
  };
  // Lien vers la définition de la métrique dans le glossaire de la page.
  const term = (key, text) => h('a', {class: 'term', href: '#metric-' + key, title: METRICS[key] ? METRICS[key].what : ''}, text || (METRICS[key] ? METRICS[key].short : key));

  function glossary(target, keys) {
    target.replaceChildren(h('dl', {class: 'glossary'}, keys.map(k => {
      const m = METRICS[k];
      return h('div', {class: 'gloss', id: 'metric-' + k},
        h('dt', {}, h('span', {class: 'gloss-name'}, m.name), direction(k)),
        h('dd', {}, h('p', {}, m.what), h('p', {class: 'gloss-read'}, m.read),
          h('details', {class: 'gloss-more'}, h('summary', {}, 'Pourquoi elle compte'), h('p', {}, m.why))));
    })));
  }

  // ---------- Infobulle unique, au survol comme au clavier ----------
  let tip;
  function tooltip(node, text) {
    node.setAttribute('tabindex', '0');
    node.setAttribute('aria-label', text);
    node.append(s('title', {text}));
    const show = (e) => {
      if (!tip) { tip = h('div', {class: 'viz-tip', role: 'presentation'}); document.body.append(tip); }
      tip.textContent = text; tip.hidden = false;
      const r = node.getBoundingClientRect();
      const x = e && e.clientX ? e.clientX : r.left + r.width / 2, y = e && e.clientY ? e.clientY : r.top;
      const w = tip.offsetWidth;
      tip.style.left = Math.max(8, Math.min(innerWidth - w - 8, x - w / 2)) + 'px';
      tip.style.top = (y + scrollY - tip.offsetHeight - 12) + 'px';
    };
    const hide = () => { if (tip) tip.hidden = true; };
    node.addEventListener('pointerenter', show); node.addEventListener('pointermove', show);
    node.addEventListener('pointerleave', hide); node.addEventListener('focus', () => show()); node.addEventListener('blur', hide);
  }

  // Libellé tronqué à la largeur disponible (le texte complet reste dans l'infobulle et la table).
  function fit(text, px, size = 13) {
    const max = Math.floor(px / (size * 0.54));
    return text.length <= max ? text : text.slice(0, Math.max(1, max - 1)).trimEnd() + '…';
  }

  // ---------- Graphique : intervalle autour de zéro (forest plot) ----------
  // rows : [{label, sub, delta, ci, status, tip, emphasis}] ; tous partagent la même échelle.
  function forest(rows, opts = {}) {
    const width = opts.width || 640, rowH = opts.rowH || 34, labelW = Math.min(opts.labelW || 210, Math.round(width * .36)), right = 16, bottom = 30;
    const narrow = width - labelW < 340, top = narrow && opts.leftNote && opts.rightNote ? 42 : 26;
    const height = top + rows.length * rowH + bottom;
    let lo = Math.min(0, ...rows.flatMap(r => r.ci || [r.delta])), hi = Math.max(0, ...rows.flatMap(r => r.ci || [r.delta]));
    if (opts.domain) [lo, hi] = opts.domain;
    const pad = (hi - lo) * 0.08 || 0.001; lo -= pad; hi += pad;
    const x = (v) => labelW + (width - labelW - right) * (v - lo) / (hi - lo);
    const svg = s('svg', {class: 'viz forest', viewBox: `0 0 ${width} ${height}`, role: 'img', 'aria-label': opts.label || ''});
    const ticks = niceTicks(lo, hi, width < 480 ? 3 : 5);
    for (const t of ticks) {
      svg.append(s('line', {x1: x(t), x2: x(t), y1: top - 6, y2: height - bottom + 4, class: t === 0 ? 'zero' : 'grid'}));
      svg.append(s('text', {x: x(t), y: height - 10, class: 'tick', 'text-anchor': 'middle', text: opts.tickFormat ? opts.tickFormat(t) : signed(t, 3)}));
    }
    if (opts.leftNote) svg.append(s('text', {x: x(lo) + 2, y: 14, class: 'axis-note', text: opts.leftNote}));
    if (opts.rightNote) svg.append(s('text', {x: x(hi) - 2, y: narrow ? 30 : 14, class: 'axis-note', 'text-anchor': 'end', text: opts.rightNote}));
    rows.forEach((r, i) => {
      const y = top + i * rowH + rowH / 2;
      if (r.group) svg.append(s('line', {x1: 0, x2: width, y1: top + i * rowH, y2: top + i * rowH, class: 'sep'}));
      svg.append(s('text', {x: 0, y: y + 4, class: 'row-label' + (r.emphasis ? ' is-em' : ''), text: fit(r.label, labelW - 10)}));
      const g = s('g', {class: 'mark st-' + (r.status ? r.status.key : 'uncertain') + (r.emphasis ? ' is-em' : '')});
      if (r.ci) g.append(s('line', {x1: x(r.ci[0]), x2: x(r.ci[1]), y1: y, y2: y, class: 'ci'}),
        s('line', {x1: x(r.ci[0]), x2: x(r.ci[0]), y1: y - 5, y2: y + 5, class: 'ci'}), s('line', {x1: x(r.ci[1]), x2: x(r.ci[1]), y1: y - 5, y2: y + 5, class: 'ci'}));
      g.append(s('circle', {cx: x(r.delta), cy: y, r: r.emphasis ? 6 : 5, class: 'pt'}));
      g.append(s('rect', {x: labelW - 4, y: y - rowH / 2, width: width - labelW, height: rowH, class: 'hit'}));
      if (r.tip) tooltip(g, r.tip);
      svg.append(g);
    });
    return svg;
  }

  // ---------- Graphique : haltères réseau / contrôle par découpage ----------
  // rows : [{label, a, b}] ; a = réseau (bleu), b = contrôle (or). Échelle resserrée sur les valeurs, signalée.
  function dumbbell(rows, opts = {}) {
    const width = opts.width || 520, rowH = 30, labelW = Math.min(opts.labelW || 92, Math.round(width * .3)), right = 14, top = 8, bottom = 28;
    const height = top + rows.length * rowH + bottom;
    const vals = rows.flatMap(r => [r.a, r.b]);
    let lo = Math.min(...vals), hi = Math.max(...vals); const pad = (hi - lo) * 0.18 || hi * 0.01; lo -= pad; hi += pad;
    const x = (v) => labelW + (width - labelW - right) * (v - lo) / (hi - lo);
    const svg = s('svg', {class: 'viz dumbbell', viewBox: `0 0 ${width} ${height}`, role: 'img', 'aria-label': opts.label || ''});
    for (const t of niceTicks(lo, hi, 4)) {
      svg.append(s('line', {x1: x(t), x2: x(t), y1: top, y2: height - bottom + 4, class: 'grid'}));
      svg.append(s('text', {x: x(t), y: height - 9, class: 'tick', 'text-anchor': 'middle', text: num(t, opts.digits || 3)}));
    }
    rows.forEach((r, i) => {
      const y = top + i * rowH + rowH / 2, win = r.a < r.b;
      svg.append(s('text', {x: 0, y: y + 4, class: 'row-label' + (r.emphasis ? ' is-em' : ''), text: r.label}));
      const g = s('g', {class: 'mark' + (r.emphasis ? ' is-em' : '')});
      g.append(s('line', {x1: x(r.a), x2: x(r.b), y1: y, y2: y, class: 'link ' + (win ? 'link-a' : 'link-b')}));
      g.append(s('circle', {cx: x(r.b), cy: y, r: 5.5, class: 'pt-b'}), s('circle', {cx: x(r.a), cy: y, r: 5.5, class: 'pt-a'}));
      g.append(s('rect', {x: labelW - 4, y: y - rowH / 2, width: width - labelW, height: rowH, class: 'hit'}));
      if (r.tip) tooltip(g, r.tip);
      svg.append(g);
    });
    return svg;
  }

  // ---------- Barres horizontales sur une échelle commune partant de zéro ----------
  function hbars(rows, opts = {}) {
    const width = opts.width || 560, rowH = opts.rowH || 30, labelW = Math.min(opts.labelW || 200, Math.round(width * .3)), valueW = opts.valueW || 70, top = 4, bottom = 6;
    const height = top + rows.length * rowH + bottom;
    const max = opts.max || Math.max(...rows.map(r => r.value)) || 1;
    const x = (v) => (width - labelW - valueW) * v / max;
    const svg = s('svg', {class: 'viz hbars', viewBox: `0 0 ${width} ${height}`, role: 'img', 'aria-label': opts.label || ''});
    rows.forEach((r, i) => {
      const y = top + i * rowH;
      svg.append(s('text', {x: 0, y: y + rowH / 2 + 4, class: 'row-label' + (r.emphasis ? ' is-em' : ''), text: fit(r.label, labelW - 8)}));
      const g = s('g', {class: 'mark ' + (r.cls || '')});
      g.append(s('rect', {x: labelW, y: y + 8, width: Math.max(2, x(r.value)), height: rowH - 16, rx: 2, class: 'bar'}));
      g.append(s('text', {x: labelW + Math.max(2, x(r.value)) + 8, y: y + rowH / 2 + 4, class: 'value', text: r.text}));
      g.append(s('rect', {x: labelW, y, width: width - labelW, height: rowH, class: 'hit'}));
      if (r.tip) tooltip(g, r.tip);
      svg.append(g);
    });
    return svg;
  }

  // ---------- Graphes à la largeur réelle de leur conteneur ----------
  // Un SVG agrandi par viewBox grossit aussi son texte ; on redessine plutôt à la largeur disponible.
  function chart(draw, cls) {
    const box = h('div', {class: 'viz-box' + (cls ? ' ' + cls : '')});
    box.__draw = draw;
    requestAnimationFrame(() => refresh(box.parentNode ? box.ownerDocument : document));
    return box;
  }
  function refresh(scope) {
    for (const box of (scope || document).querySelectorAll('.viz-box')) {
      const w = Math.floor(box.clientWidth);
      if (!w || w === box.__w) continue;
      box.__w = w; box.replaceChildren(box.__draw(w));
    }
  }
  let resizeTimer;
  addEventListener('resize', () => { clearTimeout(resizeTimer); resizeTimer = setTimeout(() => refresh(document), 120); });
  document.addEventListener('toggle', () => refresh(document), true);

  function niceTicks(lo, hi, n) {
    const span = hi - lo, step0 = span / n, mag = Math.pow(10, Math.floor(Math.log10(step0)));
    const step = [1, 2, 2.5, 5, 10].map(m => m * mag).find(st => span / st <= n) || 10 * mag;
    const out = [];
    for (let t = Math.ceil(lo / step) * step; t <= hi + 1e-12; t += step) out.push(Math.abs(t) < step / 1e6 ? 0 : +t.toPrecision(12));
    return out;
  }

  root.DeclicExplain = {chart, refresh, METRICS, num, signed, pct, signedPct, int, finite, pairedStatus, benchStatus, h, s, chip, direction, term, glossary, tooltip, forest, dumbbell, hbars, niceTicks};
})(window);
