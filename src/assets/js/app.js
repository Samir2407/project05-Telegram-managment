(() => {
const $=s=>document.querySelector(s),$$=s=>[...document.querySelectorAll(s)];
const RUBRICS=['Promotions','Prices','Basket','Review','Life hack','News'],slug=s=>s.toLowerCase().replace(/\s+/g,'-');
const P=[['Dairy products −20% at Korzinka','Promotions','Kokand','Today 12:00','scheduled'],['Where is the weekly basket cheapest in Kokand?','Basket','Kokand','Today 15:30','scheduled'],['New Havas store opened in Andijan','News','Andijan','Today 19:00','scheduled'],['Flour prices in Margilan','Prices','Margilan','Failed 08:00','failed'],['Sugar prices across 4 stores','Prices','Namangan','Tomorrow 09:00','scheduled'],['5 ways to keep fresh herbs longer','Life hack','Fergana','No date','draft'],['Review: Sarbon cooking oil, 5 L','Review','Kokand','Yesterday','published']];
$('#post-list').innerHTML=P.map((p,i)=>`<button class="post-item${i==1?' is-active':''}"><b>${p[0]}</b><small><span class="status-dot status-${p[4]}"></span>${p[3]} · ${p[2]}</small></button>`).join('');
const cities={Kokand:'#qoqon',Fergana:'#fargona',Andijan:'#andijon',Namangan:'#namangan',Margilan:'#margilon'},tags={Promotions:'#chegirma',Prices:'#narxlar',Basket:'#arzon_savat',Review:'#obzor','Life hack':'#maslahat',News:'#yangilik'};
$('#rubric-options').innerHTML=RUBRICS.map(r=>`<button class="option-chip rubric-${slug(r)}${r=='Basket'?' is-active':''}">${r}</button>`).join('');
$('#city-options').innerHTML=Object.keys(cities).map(c=>`<button class="option-chip${c=='Kokand'?' is-active':''}">${c}</button>`).join('');
function pv(){
  const t=$('#post-text').value,r=$('#rubric-options .is-active'),h=[r&&tags[r.textContent],...$$('#city-options .is-active').map(x=>cities[x.textContent])].filter(Boolean);
  const e=s=>s.replace(/&/g,'&amp;').replace(/</g,'&lt;');
  $('#telegram-text').innerHTML=e(t).split(/\n\n/).map((p,i)=>'<p>'+(i?p:'<b>'+p+'</b>').replace(/\n/g,'<br>')+'</p>').join('')+'<p>'+h.map(x=>'<a>'+x+'</a>').join(' ')+'</p>';
  const n=t.length+h.join(' ').length;$('#character-count').textContent=n+' / 1,024';
  $('#caption-meter-fill').style.width=Math.min(100,n/10.24)+'%';$('#caption-meter-fill').className=n>1024?'is-over':n>900?'is-warn':'';
}
$('#post-text').oninput=pv;pv();
const S=[{n:'Korzinka',c:'#7ee6a6',d:[10800,10900,10850,10700,10600,10650,10500,10450,10400,10400]},{n:'Makro',c:'#6f8dff',d:[11200,11400,11350,11300,11250,11150,11050,11100,10900,10900]},{n:'Havas',c:'#ffd96b',d:[11800,11900,11850,11800,11700,11700,11600,11650,11500,11500]}],off=new Set(),X=['10 Nov','13 Nov','16 Nov','19 Nov','22 Nov','25 Nov','28 Nov','2 Dec','5 Dec','9 Dec'];
$('#store-legend').innerHTML=S.map((s,i)=>`<button class="is-active" style="--entity-color:${s.c}" data-series="${i}"><i></i>${s.n}</button>`).join('');
const ch=$('#price-history-chart');let anim=true;
function draw(){
  const W=ch.clientWidth,H=ch.clientHeight;if(W<50)return;
  const l=48,r=14,t=10,b=28,x=i=>l+i*(W-l-r)/9,y=v=>t+(12000-v)/2000*(H-t-b);
  const sm=d=>d.map((v,i)=>i?`C${x(i-.5)} ${y(d[i-1])} ${x(i-.5)} ${y(v)} ${x(i)} ${y(v)}`:`M${x(0)} ${y(v)}`).join('');
  let s=`<defs><linearGradient id="chart-area-gradient" x1="0" y1="0" x2="0" y2="1"><stop class="line-chart__area-top" offset="0"/><stop class="line-chart__area-bottom" offset="1"/></linearGradient></defs>`;
  [10000,10500,11000,11500,12000].forEach(v=>s+=`<path class="line-chart__grid" d="M${l} ${y(v)}H${W-r}"/><text x="0" y="${y(v)+4}">${(v/1000).toFixed(1)}k</text>`);
  [0,3,6,9].forEach(i=>s+=`<text x="${x(i)}" y="${H-6}" text-anchor="${i?i==9?'end':'middle':'start'}">${X[i]}</text>`);
  if(!off.has(0))s+=`<path d="${sm(S[0].d)}V${y(10000)}H${x(0)}Z" fill="url(#chart-area-gradient)" stroke="none"/>`;
  S.forEach((q,i)=>{if(!off.has(i))s+=`<path class="line-chart__series${anim?' is-drawing':''}" d="${sm(q.d)}" stroke="${q.c}"${anim?' pathLength="1"':''}/>`});
  s+=`<line class="line-chart__guide" id="chart-guide" y1="${t}" y2="${H-b}" opacity="0"/><g id="chart-points"></g>`;
  ch.innerHTML=`<svg>${s}</svg><div class="line-chart__tooltip" id="chart-tooltip"></div>`;
  const svg=ch.firstChild;
  svg.onmousemove=e=>{const px=e.clientX-svg.getBoundingClientRect().left,i=Math.max(0,Math.min(9,Math.round((px-l)/((W-l-r)/9))));
    $('#chart-guide').setAttribute('x1',x(i));$('#chart-guide').setAttribute('x2',x(i));$('#chart-guide').setAttribute('opacity',1);
    $('#chart-points').innerHTML=S.map((q,k)=>off.has(k)?'':`<circle class="line-chart__point" cx="${x(i)}" cy="${y(q.d[i])}" r="5" fill="${q.c}"/>`).join('');
    const tp=$('#chart-tooltip');tp.innerHTML=`<b>${X[i]}</b>`+S.map((q,k)=>off.has(k)?'':`<div><span><i style="--entity-color:${q.c}"></i>${q.n}</span>${q.d[i].toLocaleString()}</div>`).join('');
    tp.style.opacity=1;tp.style.left=Math.min(W-150,x(i)+14)+'px';tp.style.top='14px'};
  svg.onmouseleave=()=>{$('#chart-guide').setAttribute('opacity',0);$('#chart-points').innerHTML='';$('#chart-tooltip').style.opacity=0};
  anim=false;
}
new ResizeObserver(draw).observe(ch);
function go(id,t){
  $$('.view').forEach(v=>v.classList.toggle('is-active',v.id===id));
  $$('.nav-item').forEach(n=>n.classList.toggle('is-active',n.dataset.section===id&&(id!=='empty'||n.dataset.sectionTitle===t)));
  if(t)$('#empty-title').textContent=t;if(id==='product'){anim=true;draw()}
}
document.addEventListener('click',e=>{
  let b=e.target.closest('[data-section]');if(b)go(b.dataset.section,b.dataset.sectionTitle);
  b=e.target.closest('.option-chip');if(b){if(b.parentElement.id==='rubric-options')$$('#rubric-options .option-chip').forEach(x=>x.classList.remove('is-active'));b.classList.toggle('is-active',b.parentElement.id==='rubric-options'||!b.classList.contains('is-active'));pv()}
  b=e.target.closest('#comments-toggle');if(b){b.classList.toggle('is-active');$('#telegram-comments').classList.toggle('is-hidden',!b.classList.contains('is-active'))}
  b=e.target.closest('.post-item');if(b){$$('.post-item').forEach(x=>x.classList.remove('is-active'));b.classList.add('is-active')}
  b=e.target.closest('.filter-tabs button,.segmented-control button');if(b){[...b.parentElement.children].forEach(x=>x.classList.remove('is-active'));b.classList.add('is-active')}
  b=e.target.closest('#preview-tabs button');if(b)b.closest('.card').querySelector('.editor-split').dataset.pane=b.dataset.pane;
  b=e.target.closest('#store-legend button');if(b){const k=+b.dataset.series;off.has(k)?off.delete(k):off.add(k);b.classList.toggle('is-active');draw()}
});
})();
