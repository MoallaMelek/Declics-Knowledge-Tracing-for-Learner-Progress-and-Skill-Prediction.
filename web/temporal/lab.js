'use strict';

function renderTemporal(payload) {
  const $=id=>document.getElementById(id);
  const labels={original:'EnhancedGRU original',temporal:'Time-Aware EnhancedGRU',query_gap_only:'Pause de reprise seule',past_gaps:'Dernière pause historique (phase 7)',no_items:'Sans embeddings exercice',no_counts:'Sans cumuls',dkt:'GRU standard (DKT)',classical:'Contrôle classique',attention:'Attention causale',temporal_attention:'Attention causale temporelle',decay:'GRU temporel à décroissance',without_frequency:'Temporel sans fréquence récente',without_skill_age:'Temporel sans ancienneté par compétence'};
  const fm=(x,n=4)=>typeof x==='number'?x.toLocaleString('fr-FR',{minimumFractionDigits:n,maximumFractionDigits:n}):'—';
  const pct=x=>typeof x==='number'?fm(x*100,1)+' %':'—';
  const elapsed=x=>x<1?fm(x*24,2)+' h':fm(x,2)+' j';
  const ci=x=>x?.length?'['+x.map(v=>fm(v)).join(' ; ')+']':'—';
  const rows=(id,entries)=>{const table=$(id).tBodies[0];table.replaceChildren();for(const entry of entries){const tr=table.insertRow();if(entry.focus)tr.className='focus';const th=document.createElement('th');th.scope='row';th.textContent=entry.cells[0];tr.append(th);for(const value of entry.cells.slice(1))tr.insertCell().textContent=value;}};
  function chart(id, ticks, dataset, bar=false, selected=-1){
    const node=$(id), box=node.getBoundingClientRect(), scale=devicePixelRatio||1;
    if(!box.width||!box.height)return;
    const {width:w,height:h}=box;node.width=w*scale;node.height=h*scale;
    const ctx=node.getContext('2d');ctx.scale(scale,scale);
    const tokens=getComputedStyle(document.documentElement), color=name=>tokens.getPropertyValue(name).trim();
    const left=50,right=w-18,top=16,bottom=h-36,px=k=>left+(right-left)*(k+.5)/ticks.length,py=v=>bottom-v*(bottom-top);
    ctx.font='12px system-ui';ctx.fillStyle=color('--ink-2');ctx.strokeStyle=color('--line');ctx.textAlign='right';ctx.textBaseline='middle';
    for(let k=0;k<=4;k++){const v=k/4;ctx.beginPath();ctx.moveTo(left,py(v));ctx.lineTo(right,py(v));ctx.stroke();ctx.fillText(Math.round(v*100)+' %',left-8,py(v));}
    ctx.textAlign='center';ticks.forEach((text,k)=>{if(w>570||k%2===0)ctx.fillText(text,px(k),h-14);});
    if(selected>=0){ctx.strokeStyle=color('--line-strong');ctx.setLineDash([3,4]);ctx.beginPath();ctx.moveTo(px(selected),top);ctx.lineTo(px(selected),bottom);ctx.stroke();ctx.setLineDash([]);}
    for(const series of dataset){ctx.fillStyle=series.color;ctx.strokeStyle=series.color;ctx.lineWidth=2;
      series.values.forEach((v,k)=>{if(v===null)return;if(bar){const width=Math.min(56,(right-left)/ticks.length*.55);ctx.fillRect(px(k)-width/2,py(v),width,bottom-py(v));return;}
        if(k&&series.values[k-1]!==null){ctx.beginPath();ctx.moveTo(px(k-1),py(series.values[k-1]));ctx.lineTo(px(k),py(v));ctx.stroke();}
        ctx.beginPath();ctx.arc(px(k),py(v),k===selected?5:2.3,0,Math.PI*2);ctx.fill();
      });
    }
  }
  function dataView(){
    const source=$('dataset').value, a=payload.audit[source], available=Boolean(a.buckets);
    $('dataChart').hidden=!available;$('dataChart').style.display=available?'block':'none';$('dataTable').hidden=!available;$('dataMetric').disabled=!available;
    $('dataInfo').textContent=source==='singpad'?'Horloge locale sans fuseau. Les enregistrements simultanés sont prédits ensemble. Le poids compte les notes.':source==='yousician'?'Jours relatifs à l’inscription. Le poids compte les jours actifs, chacun représenté par un taux de réussite.':a.status+'.';
    $('dataDetails').textContent=available&&a.gap_days_quantiles.length?'Pause médiane '+elapsed(a.gap_days_quantiles[2])+' · 95e percentile '+elapsed(a.gap_days_quantiles[4])+' · '+fm(a.weekly_groups_quantiles[2],0)+' groupes sur les sept jours précédents (médiane) · '+fm(a.missing_or_invalid_dates,0)+' dates manquantes ou invalides dans les groupes préparés.' : fm(a.learners,0)+' élèves et '+fm(a.groups,0)+' groupes préparés.';
    if(available){rows('dataTable',a.buckets.map(b=>({cells:[b.label,fm(b.learners,0),fm(b.groups,0),fm(b.label_weight,0),pct(b.observed)]})));
      const groupCount=a.buckets.reduce((total,b)=>total+b.groups,0), volume=$('dataMetric').value==='volume';
      chart('dataChart',a.buckets.map(b=>b.label),[{color:getComputedStyle(document.documentElement).getPropertyValue('--reading').trim(),values:a.buckets.map(b=>volume?b.groups/groupCount:b.observed)}],true);}
  }
  function scenarioView(reset=false){
    const s=payload.runs.find(r=>r.scenarios).scenarios[+$('profile').value], input=$('pause');
    input.max=s.curve.length-1;if(reset)input.value=s.curve.findIndex(p=>p.reference);
    const k=+input.value, point=s.curve[k];$('pauseValue').textContent=elapsed(point.days);input.setAttribute('aria-valuetext',elapsed(point.days));
    $('originalP').textContent=pct(point.original);$('temporalP').textContent=pct(point.temporal);
    const notes=[point.reference?'Durée initiale du scénario synthétique.':'Durée alternative calculée par les modèles sur ce profil synthétique.'];
    if(!point.in_training_range)notes.push('Durée hors de la plage observée à l’entraînement.');
    $('scenarioStatus').textContent=notes.join(' ');$('scenarioStatus').classList.toggle('warn',!point.in_training_range);
    chart('scenarioChart',s.curve.map(p=>p.days<1?fm(p.days*24,0)+' h':fm(p.days,0)+' j'),[{color:getComputedStyle(document.documentElement).getPropertyValue('--forecast').trim(),values:s.curve.map(p=>p.original)},{color:getComputedStyle(document.documentElement).getPropertyValue('--reading').trim(),values:s.curve.map(p=>p.temporal)}],false,k);
  }
  function resultsView(){
    const r=payload.runs.find(run=>run.seed===+$('seed').value), ordered=['original','temporal','query_gap_only','past_gaps','no_items','no_counts','dkt','classical'];
    $('split').textContent='Élèves par partition · '+r.splits.train.count+' entraînement, '+r.splits.validation.count+' validation, '+r.splits.test.count+' test. ';
    rows('modelTable',ordered.map(key=>{const v=r.models[key], m=v.test;return {focus:key==='temporal',cells:[labels[key]+(v.name?' · '+v.name:''),fm(v.validation_log_loss),fm(m.log_loss),fm(m.brier),fm(m.roc_auc),fm(m.ece)]}}));
    rows('gapTable',r.gap_buckets.map(b=>{const effect=b.paired_delta_vs_original?.temporal;return {cells:[b.label,fm(b.learners,0),fm(b.time_groups,0),fm(b.note_weight,0),fm(b.log_loss?.original),fm(b.log_loss?.temporal),effect?fm(effect.delta)+' '+ci(effect.ci95):'—']}}));
    rows('ablationTable',['no_items','no_counts','past_gaps','query_gap_only','temporal'].map(key=>{const effect=r.paired.paired_delta_vs_original[key];return {focus:key==='temporal',cells:[labels[key],fm(effect.delta),ci(effect.ci95)]}}));
  }
  const effects=payload.runs.map(r=>r.paired.paired_delta_vs_original.temporal);
  const gains=effects.filter(e=>e.delta<0).length, confident=effects.filter(e=>e.ci95?.[1]<0).length;
  $('headline').textContent=gains===effects.length?'Log-loss plus faible sur chaque découpage':gains===0?'Le modèle temporel ne réduit pas la log-loss':'L’effet varie selon le découpage';
  $('overview').textContent=gains+' sur '+effects.length+' découpages favorisent le modèle temporel. '+confident+' intervalle(s) à 95 % sont entièrement sous zéro.';
  const a=payload.audit.singpad;
  for(const [value,label] of [[a.learners,'élèves SingPAD'],[a.groups,'groupes horodatés'],[payload.runs.length,'découpages SingPAD']]){const slot=document.createElement('span'),strong=document.createElement('strong');strong.textContent=fm(value,0);slot.append(strong,label);$('numbers').append(slot);}
  for(const r of payload.runs){$('seed').add(new Option(String(r.seed),r.seed));const e=r.paired.paired_delta_vs_original.temporal,p=document.createElement('p');p.textContent='Graine '+r.seed+' · Δ log-loss '+fm(e.delta)+' · IC 95 % '+ci(e.ci95)+'.';$('conclusions').append(p);}
  const longEffects=payload.runs.map(r=>r.gap_buckets.at(-1).paired_delta_vs_original?.temporal).filter(Boolean);
  const longGains=longEffects.filter(e=>e.ci95?.[1]<0).length;
  const summary=document.createElement('p');summary.textContent='Après 30 jours ou plus, '+longGains+' intervalle(s) sur '+longEffects.length+' se situent entièrement sous zéro.';$('conclusions').append(summary);
  const displayRun=payload.runs.find(r=>r.scenarios);
  if(displayRun.secondary){
    const extra=displayRun.secondary;$('secondary').hidden=false;
    rows('secondaryTable',Object.entries(extra.comparisons).map(([name,e])=>({cells:[labels[name],labels[e.reference],fm(extra.models[name].test.log_loss),fm(e.delta),ci(e.ci95)]})));
    $('archExtra').textContent='Deux prolongements ont été entraînés sur la graine 42. Le GRU à décroissance réduit son état caché avant la mise à jour avec un taux appris. L’attention temporelle ajoute l’horloge aux entrées de l’attention causale. Cette architecture comporte une couche d’attention.';
  }
  for(const [i,s] of displayRun.scenarios.entries())$('profile').add(new Option(s.label,i));
  $('observed').onclick=()=>scenarioView(true);$('profile').onchange=()=>scenarioView(true);$('pause').oninput=()=>scenarioView();
  $('dataset').onchange=dataView;$('dataMetric').onchange=dataView;$('seed').onchange=resultsView;
  window.addEventListener('resize',()=>{dataView();scenarioView();});dataView();scenarioView(true);resultsView();
}

fetch('/web/temporal/results.json')
  .then(response => {
    if (!response.ok) throw new Error('HTTP ' + response.status);
    return response.json();
  })
  .then(renderTemporal)
  .catch(() => {
    const status = document.getElementById('temporal-load');
    status.textContent = 'Les résultats du laboratoire n’ont pas pu être chargés. Rechargez la page.';
    status.hidden = false;
  });
