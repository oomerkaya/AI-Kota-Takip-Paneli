const colors = ['#16845b','#5982d8','#a66ad1'];
const sourceTitles = {claude:'Claude',codex:'ChatGPT · Codex',antigravity:'Gemini · Antigravity'};
const cards = document.querySelector('#cards');
let chart;

function escapeHtml(value) {
  return String(value ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
}
function localTime(iso) {
  if (!iso) return '—';
  const date = new Date(iso);
  return date.toLocaleTimeString('tr-TR',{hour:'2-digit',minute:'2-digit'});
}
function countdown(iso) {
  if (!iso) return '';
  const left = new Date(iso).getTime() - Date.now();
  if (left <= 0) return 'sıfırlanıyor';
  const mins = Math.floor(left/60000), days=Math.floor(mins/1440), hours=Math.floor((mins%1440)/60), rest=mins%60;
  return days ? `${days} g ${hours} sa` : hours ? `${hours} sa ${rest} dk` : `${rest} dk`;
}
function windowHtml(r) {
  if (r.used_percent == null) return '';
  const used=Math.max(0,Math.min(100,Number(r.used_percent))), remain=Math.max(0,100-used);
  const shade=used>=80?'critical':used>=60?'warn':'';
  return `<div class="window"><div class="window-line"><span class="window-name">${escapeHtml(r.label)}</span><span class="percent">%${used.toFixed(1)} kullanıldı</span></div>
    <div class="track"><div class="fill ${shade}" style="width:${used}%"></div></div>
    <div class="details"><span>%${remain.toFixed(1)} kaldı</span><span class="reset" data-reset="${escapeHtml(r.resets_at||'')}">${localTime(r.resets_at)}${r.resets_at?` · ${countdown(r.resets_at)}`:''}</span></div></div>`;
}
function renderCards(sources) {
  const order=['claude','codex','antigravity'];
  cards.innerHTML=order.map(key=>{
    const s=sources.find(x=>x.source===key)||{source:key,status:'stale',message:'Veri bekleniyor',readings:[]};
    const readings=s.readings||[];
    let content='';
    if(key==='antigravity') {
      const groups=[...new Set(readings.map(r=>r.group||'Modeller'))];
      content=groups.map(g=>`<div class="group-name">${escapeHtml(g)}</div>${readings.filter(r=>(r.group||'Modeller')===g).map(windowHtml).join('')}`).join('');
    } else content=readings.map(windowHtml).join('');
    if(s.extra?.breakdown?.length) content+=`<div class="breakdown"><div class="breakdown-title">Haftalık kullanım dağılımı</div>${s.extra.breakdown.map(x=>`<div class="breakdown-row"><span>${escapeHtml(x.name)}</span><span>%${Number(x.percent_of_limit).toFixed(0)}</span></div>`).join('')}</div>`;
    const notice=s.status==='ok'?'':`<div class="notice ${s.status==='error'?'error':''}">${escapeHtml(s.message||'Veri güncel değil')}<span class="stale-time">Son güncelleme: ${s.updated_at?new Date(s.updated_at).toLocaleString('tr-TR'):'henüz yok'}</span></div>`;
    return `<article class="card"><div class="card-head"><div class="provider"><span class="symbol">${key==='claude'?'C':key==='codex'?'◈':'✦'}</span><h2>${sourceTitles[key]}</h2></div><span class="badge">${escapeHtml(s.plan||'Plan —')}</span></div>${notice}${content||(!notice?'<div class="percent">Henüz kota verisi yok</div>':'')}</article>`;
  }).join('');
}
async function refreshStatus() {
  try { const data=await fetch('/api/status').then(r=>r.json()); renderCards(data.sources||[]); document.querySelector('#updated').textContent=`Güncellendi · ${new Date().toLocaleTimeString('tr-TR',{hour:'2-digit',minute:'2-digit'})}`; }
  catch { document.querySelector('#updated').textContent='Sunucuya ulaşılamıyor'; }
}
async function refreshHistory() {
  try {
    const responses=await Promise.all(['claude','codex','antigravity'].map(source=>fetch(`/api/history?source=${source}&days=7`).then(r=>r.json())));
    const entries=[];
    responses.forEach((data,i)=>Object.entries(data.series||{}).forEach(([key,points])=>entries.push({i,label:[sourceTitles[['claude','codex','antigravity'][i]],key.split('|')[1],data.labels[key]].filter(Boolean).join(' · '),points})));
    // Zaman ekseni: her kaynak kendi anlarında ölçer; 15 dk'dan uzun aralık = panel kapalıydı → boşluk.
    const dashes=[[],[6,4],[2,3],[10,3,2,3]], perSource={};
    const datasets=entries.map(e=>{const n=perSource[e.i]=(perSource[e.i]??-1)+1;return {label:e.label,data:e.points.map(p=>({x:new Date(p.t).getTime(),y:p.v})),borderColor:colors[e.i],backgroundColor:colors[e.i],borderDash:dashes[n%dashes.length],pointRadius:0,borderWidth:2,tension:.25,spanGaps:15*60*1000};});
    const fmt=ms=>new Date(ms).toLocaleString('tr-TR',{day:'2-digit',month:'short',hour:'2-digit',minute:'2-digit'});
    const ctx=document.querySelector('#history');
    // Eksen tam olarak son 7 gün: Chart.js doğrusal eksende sınırı geleceğe doğru yuvarlamasın.
    const end=Date.now(), start=end-7*864e5;
    if(chart) {chart.data.datasets=datasets;chart.options.scales.x.min=start;chart.options.scales.x.max=end;chart.update();}
    else chart=new Chart(ctx,{type:'line',data:{datasets},options:{responsive:true,maintainAspectRatio:false,parsing:false,interaction:{mode:'nearest',axis:'x',intersect:false},plugins:{legend:{position:'bottom',labels:{boxWidth:18}},tooltip:{callbacks:{title:items=>items.length?fmt(items[0].parsed.x):''}}},scales:{x:{type:'linear',min:start,max:end,grid:{display:false},ticks:{maxTicksLimit:7,callback:v=>fmt(v)}},y:{min:0,max:100,ticks:{callback:v=>`%${v}`}}}}});
  } catch { /* Grafik, API hazır olduğunda sonraki yenilemede çizilir. */ }
}
refreshStatus(); refreshHistory(); setInterval(refreshStatus,30000); setInterval(refreshHistory,300000); setInterval(()=>document.querySelectorAll('.reset').forEach(el=>{const iso=el.dataset.reset;if(iso)el.textContent=`${localTime(iso)} · ${countdown(iso)}`;}),30000);
