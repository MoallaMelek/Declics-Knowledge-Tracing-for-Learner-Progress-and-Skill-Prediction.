'use strict';
/* Bandeau des vues techniques conservées (anciennes routes). Les calculs, les données et les liens restent identiques ;
   le bandeau indique seulement où se trouve l'espace d'apprentissage. Ce n'est pas un contrôle d'accès. */
(function () {
  const bar = document.createElement('div');
  bar.setAttribute('role', 'region'); bar.setAttribute('aria-label', 'Vue technique du laboratoire');
  bar.style.cssText = 'background:#16171B;color:#F1F0EB;padding:10px 20px;display:flex;flex-wrap:wrap;gap:8px 20px;align-items:center;justify-content:space-between;font:500 15px/1.4 "Atkinson Hyperlegible Next",system-ui,sans-serif';
  const t = document.createElement('span');
  t.textContent = 'Vue technique du laboratoire : le détail des calculs, pas l’espace d’apprentissage.';
  const a = document.createElement('a');
  a.href = '/web/aujourdhui.html'; a.textContent = 'Retour à l’espace d’apprentissage';
  a.style.cssText = 'color:#FF9C80;font-weight:700;text-underline-offset:3px;padding:6px 0';
  bar.append(t, a);
  const skip = document.querySelector('.skip, a[href="#main"], a[href="#contenu"]');
  document.body.insertBefore(bar, skip ? skip.nextSibling : document.body.firstChild);
})();
