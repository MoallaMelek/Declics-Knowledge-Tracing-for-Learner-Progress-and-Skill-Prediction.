// Finalisation checks (Claude, 2026-12-07) on the real server, real files and real checkpoints.
// Complements multimodal_e2e.cjs (Codex), which must keep passing unchanged.
const {chromium} = require('playwright');
const assert = require('node:assert/strict'), fs = require('node:fs'), path = require('node:path');
const root = path.resolve(__dirname, '../..'), out = path.resolve(root, '../evidence/browser');
fs.mkdirSync(out, {recursive: true});
const base = process.env.DECLIC_MM_BASE || 'http://127.0.0.1:8793';

let browser;
(async () => {
  browser = await chromium.launch({headless: true, executablePath: process.env.DECLIC_CHROME || undefined,
    args: ['--autoplay-policy=no-user-gesture-required']});
  const page = await browser.newPage({viewport: {width: 1440, height: 1000}});
  const errors = [], checks = [], failed = [];
  page.on('pageerror', e => errors.push(e.message));
  page.on('response', r => { if (r.status() >= 400 && !r.url().includes('favicon')) failed.push(`${r.status()} ${r.url()}`); });
  const check = name => { checks.push({name, passed: true}); console.log('PASS', name); };

  await page.goto(base + '/web/multimodal.html');
  await page.locator('#forecast .mm-value').filter({hasText: /0\./}).waitFor({timeout: 30000});

  // 1. Score: PNG preview of the original PDF instead of a black iframe, full PDF still linked.
  assert.equal(await page.locator('iframe').count(), 0);
  await page.waitForFunction(() => document.querySelector('#score-preview').complete && document.querySelector('#score-preview').naturalWidth > 0);
  assert.equal(await page.evaluate(() => document.querySelector('#score-preview').naturalWidth), 1190);
  await page.waitForFunction(() => document.querySelector('#score-caption').textContent.includes('Page 1/2'));
  assert.match(await page.locator('#score-caption').innerText(), /pas une sortie OMR/);
  assert.equal((await page.request.get(base + await page.locator('#score-link').getAttribute('href'))).headers()['content-type'], 'application/pdf');
  check('score shown as PNG page 1/2 rendered from the original PDF, full PDF still linked, not called OMR');

  // 2. Audio: metadata preloaded, duration displayed, real playback advances.
  await page.waitForFunction(() => /Durée : \d+ min/.test(document.querySelector('#audio-duration').textContent));
  await page.waitForFunction(() => /Durée : \d+ min/.test(document.querySelector('#expert-duration').textContent));
  const played = await page.evaluate(async () => {
    const a = document.querySelector('#audio'); a.muted = true; await a.play();
    await new Promise(r => setTimeout(r, 900)); const t = a.currentTime; a.pause();
    return {duration: a.duration, time: t};
  });
  assert(played.duration > 60 && played.time > 0.2, JSON.stringify(played));
  check('learner and expert audio durations displayed and learner audio actually plays');

  // 3. Stale values are cleared while a new selection is computed and after a network error.
  await page.route('**/api/multimodal/learner/P003?**', async route => { await new Promise(r => setTimeout(r, 1500)); await route.continue(); });
  await page.selectOption('#learner', 'P003');
  assert.equal(await page.locator('#forecast .mm-value').count(), 0);
  assert.match(await page.locator('#forecast').innerText(), /Calcul/);
  assert(await page.locator('#reveal').isDisabled());
  assert.match(await page.locator('#gru-trace').innerText(), /en attente/);
  assert.equal(await page.locator('#history-table tbody tr').count(), 0);
  assert.equal(await page.locator('#audio').getAttribute('src'), null);
  await page.locator('#forecast .mm-value').waitFor();
  assert.match(await page.locator('#selection-status').innerText(), /P003/);
  await page.unroute('**/api/multimodal/learner/P003?**');
  await page.route('**/api/multimodal/learner/P004?**', route => route.abort('failed'));
  await page.selectOption('#learner', 'P004');
  await page.waitForFunction(() => document.querySelector('#selection-status').textContent.includes('Erreur réseau'));
  assert.equal(await page.locator('#forecast .mm-value').count(), 0);
  assert.match(await page.locator('#forecast').innerText(), /Prévision indisponible/);
  assert.equal(await page.locator('#history-table tbody tr').count(), 0);
  assert(await page.locator('#reveal').isDisabled());
  await page.unroute('**/api/multimodal/learner/P004?**');
  await page.selectOption('#learner', 'P001');
  await page.waitForFunction(() => document.querySelector('#selection-status').textContent.includes('P001 · 3D'));
  await page.locator('#forecast .mm-value').waitFor();
  check('stale forecast, trace, history and audio cleared during recomputation and after a network error');

  // 4. Producer states come from the API, not from static labels.
  const producers = await (await page.request.get(base + '/api/multimodal/producers')).json();
  const expected = producers.producers.coordination.status === 'checkpoint_missing' ? 'Checkpoint coordination manquant' : 'Coordination réelle';
  assert.match(await page.locator('#state-coordination').innerText(), new RegExp(expected));
  assert((await page.locator('#producers tbody tr').count()) >= 6);
  assert.match(await page.locator('#producers').innerText(), /Diagnostic non validé/);
  assert.match(await page.locator('#producers').innerText(), /0\/88 enregistrements vérifiés note à note/);
  check('producer, active dataset, connection attempt and alignment states rendered from live API values');

  // 5. Alignment diagnostic of the selected recording, labelled as an estimate.
  await page.locator('#alignment-record table').waitFor();
  assert.match(await page.locator('#alignment-record').innerText(), /Vérifié note à note\s+non/);
  assert.match(await page.locator('#alignment-record').innerText(), /ni sortie de coordination/);
  check('per-recording chroma/DTW diagnostic shown as unvalidated estimate');

  // 6. Seed variability, post-hoc persistence comparisons, per-participant errors, temporal study.
  await page.locator('#seed-table tbody tr').first().waitFor();
  assert.equal(await page.locator('#seed-table tbody tr').count(), 4);
  assert.match(await page.locator('#seed-table').innerText(), /0\.0360 ± 0\.0064/);
  assert.equal(await page.locator('#posthoc-table tbody tr').count(), 11);
  assert.equal(await page.locator('#participants-table tbody tr').count(), 11);
  assert.match(await page.locator('#analysis-check').innerText(), /écart maximal de 0/);
  await page.locator('#timing-table tbody tr').first().waitFor();
  assert.equal(await page.locator('#timing-table tbody tr').count(), 6);
  assert.match(await page.locator('#timing-reading').innerText(), /Phase 7/);
  assert.equal(await page.locator('#timing-chart circle').count(), 6);
  check('three-seed variability, post-hoc comparisons, 11 participants and six temporal runs displayed');

  // 7. No English status codes left in the visible interface (raw JSON excepted).
  const visible = await page.evaluate(() => { const m = document.querySelector('main').cloneNode(true); m.querySelectorAll('pre').forEach(p => p.remove()); return m.textContent; });
  for (const code of ['exploratory_out_of_participant_prediction', 'checkpoint_missing', 'coordination_unavailable', 'symbolic_connector_ready',
    'blocked: real', '11 independent people', 'diagnostic_estimate_not_validated', 'coarse_estimate_only', 'Calendar dates absent']) {
    assert(!visible.includes(code), `English status left in page: ${code}`);
  }
  await page.selectOption('#information', 'HC');
  await page.waitForFunction(() => document.querySelector('#forecast').innerText.includes('Abstention'));
  assert.match(await page.locator('#forecast').innerText(), /Coordination réelle indisponible/);
  await page.selectOption('#information', 'H');
  await page.locator('#forecast .mm-value').filter({hasText: /0\./}).waitFor();
  check('statuses, limits and abstention reasons displayed in French');

  await page.screenshot({path: path.join(out, 'final-desktop.png'), fullPage: true});
  await page.setViewportSize({width: 390, height: 844});
  await page.waitForTimeout(300);
  assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 2));
  await page.screenshot({path: path.join(out, 'final-mobile.png'), fullPage: true});
  check('mobile layout fits the viewport');

  assert.deepEqual(errors, []);
  assert.deepEqual(failed.filter(u => !u.includes('/learner/P004')), []);
  check('no JavaScript errors and no failed requests except the deliberately aborted one');
  fs.writeFileSync(path.join(out, 'final-results.json'), JSON.stringify({base, checks, errors, failed}, null, 2));
  await browser.close();
})().catch(async e => { console.error(e); process.exitCode = 1; if (browser) await browser.close(); });
