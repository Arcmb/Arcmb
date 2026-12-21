"use strict";
// === MOTOR DE ESTUDOS E NÍVEIS DE DESEMPENHO EM CONFIGURAÇÕES V3.36.0 ===
// A coordenação e o Master veem o nível de cada aluno (Fraco, Médio, Mediano, Alto) pela média dos simulados,
// no geral, por turma e por aluno, e abrem as regras do Motor de estudos a partir daqui.
(function(){
const lv={data:null,loading:false,error:'',cls:'',level:'',band:'',q:'',sort:'',study:''};
// v3.41.0: disponibilidade semanal para estudo (mesmas faixas de onboarding_agenda.js e performance_levels.py).
const BAND={red:['Muito pouco tempo','danger'],orange:['Pouco tempo','warning'],blue:['Disponibilidade moderada',''],green:['Disponibilidade excelente','done']};
// v3.43.0: horas de estudo planejadas na semana (mesmas faixas de STUDY em performance_levels.py).
const STUDY={insuficiente:['Insuficiente','danger'],moderado:['Moderado','warning'],padrao:['Dentro do padrão','done'],sem:['Sem plano nesta semana','']};
const hoursOf=m=>{m=Number(m)||0;const h=Math.floor(m/60),r=m%60;return h+'h'+(r?String(r).padStart(2,'0'):'');};
const plainLv=v=>String(v||'').normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase();
const LABEL={fraco:'Fraco',medio:'Médio',mediano:'Mediano',alto:'Alto','':'Sem simulado'};
const CLS={fraco:'danger',medio:'warning',mediano:'',alto:'done','':''};
const isManager=()=>typeof ME!=='undefined'&&ME&&['master','coordenador'].includes(ME.role)&&!ME._studentView;
const num=v=>v===null||v===undefined?'—':Number(v).toLocaleString('pt-BR',{maximumFractionDigits:1});
async function load(){
 if(lv.loading)return;lv.loading=true;lv.error='';
 try{lv.data=await api('/api/levels',{});}catch(e){lv.error=e.message||'Não foi possível calcular os níveis.';}
 finally{lv.loading=false;if(view==='settings')render();}
}
function filtered(){
 const d=lv.data,q=plainLv(lv.q).trim();
 const rows=d.rows.filter(r=>(!q||plainLv(r.name+' '+r.username).includes(q))&&(!lv.cls||r.classes.includes(lv.cls))
  &&(lv.level===''||lv.level===null||r.level===lv.level||(lv.level==='sem'&&!r.level))&&(!lv.band||r.band===lv.band)&&(!lv.study||r.studyLevel===lv.study));
 if(lv.sort==='free-asc'||lv.sort==='free-desc'){const k=lv.sort==='free-asc'?1:-1;rows.sort((a,b)=>k*((a.free||0)-(b.free||0))||a.name.localeCompare(b.name,'pt-BR'));}
 if(lv.sort==='study-asc'||lv.sort==='study-desc'){const k=lv.sort==='study-asc'?1:-1;rows.sort((a,b)=>k*((a.study||0)-(b.study||0))||a.name.localeCompare(b.name,'pt-BR'));}
 return rows;
}
const filters=()=>({q:lv.q,cls:lv.cls,level:lv.level,band:lv.band,sort:lv.sort,study:lv.study});
function tableHtml(rows,print){
 const sortBtn=print?'Tempo livre / semana':`<button type="button" class="lv-sort" data-act="lv-sort" aria-label="Ordenar pelo tempo livre">Tempo livre / semana <span aria-hidden="true">${lv.sort==='free-asc'?'▲':lv.sort==='free-desc'?'▼':'↕'}</span></button>`;
 return `<table><thead><tr><th>Aluno</th><th>Turma</th><th>Nível</th><th>Média ENEM</th><th>Acerto</th><th>Simulados</th><th>Perfil do motor</th><th>${sortBtn}</th><th>Disponibilidade</th><th>Estudo na semana</th>${print?'':'<th><span class="sr-only">Quadro</span></th>'}</tr></thead><tbody>
 ${rows.map(r=>`<tr><td><strong>${esc(r.name)}</strong><small class="ac-login">${esc(r.username)}</small></td><td>${esc(r.classes.join(', '))}</td><td>${tag(LABEL[r.level],CLS[r.level])}</td><td>${num(r.media)}</td><td>${r.accuracy===null?'—':num(r.accuracy)+'%'}</td><td>${r.sims}</td><td>${esc(r.motor||'—')}</td><td class="lv-free">${hoursOf(r.free)}</td><td>${r.band?`<span class="lv-band lv-band-${r.band}">${BAND[r.band][0]}</span>`:'—'}</td><td class="lv-study">${r.studyLevel==='sem'?'':`<strong>${hoursOf(r.study)}</strong> `}${tag(STUDY[r.studyLevel||'sem'][0],STUDY[r.studyLevel||'sem'][1])}</td>${print?'':`<td>${button('Abrir quadro','lv-open','secondary',`data-id="${esc(r.id)}"`)}</td>`}</tr>`).join('')}</tbody></table>`;
}
function rowsHtml(){
 const rows=filtered(),count=document.getElementById('lv-count');
 if(count)count.textContent=rows.length+' aluno(s)';
 if(!rows.length)return '<p class="micro">Nenhum aluno com esses filtros.</p>';
 return `<div class="table-wrap lv-table lv-scroll">${tableHtml(rows,false)}</div>`;
}
function refreshRows(){const box=document.getElementById('lv-rows');if(box)box.innerHTML=rowsHtml();}
function section(){
 if(lv.error)return `<section class="card"><h2>Níveis de desempenho</h2><p class="form-error">${esc(lv.error)}</p>${button('Tentar de novo','lv-reload','secondary')}</section>`;
 if(!lv.data){load();return '<section class="card"><h2>Níveis de desempenho</h2><p>Calculando…</p></section>';}
 const d=lv.data,t=d.thresholds,c=d.counts,total=d.rows.length||1;
 const bar=['fraco','medio','mediano','alto'].map(k=>`<span class="lv-seg lv-${k}" data-w="${Math.round(100*c[k]/total)}" title="${LABEL[k]}: ${c[k]}"></span>`).join('');
 const card=(k,label)=>`<button type="button" class="ac-stat lv-stat-${k||'sem'} ${lv.level===k?'on':''}" data-act="lv-filter" data-v="${k}"><strong>${k==='sem'?c.sem:c[k]}</strong><span>${label}</span></button>`;
 return `<section class="card lv-card" id="lv-card"><div class="page-head"><div><h2>Níveis de desempenho</h2><p>Média ENEM (sem bônus) dos simulados completos dos últimos ${Math.round(d.windowDays/30)} meses, a mesma que o Motor de estudos usa. Ano letivo ${d.year}. O aluno não vê o nível.</p></div><div class="actions">${button('Atualizar','lv-reload','secondary')}</div></div>
 <div class="lv-bar" aria-hidden="true">${bar}</div>
 <div class="ac-stats">${card('fraco','Fraco')}${card('medio','Médio')}${card('mediano','Mediano')}${card('alto','Alto')}${card('sem','Sem simulado')}</div>
 <p class="micro">Média geral da escola: <strong>${num(d.media)}</strong>.</p>
 <form id="lv-form" class="lv-form"><span>Limites (média ENEM):</span>
 <label>Fraco abaixo de<input name="medio" inputmode="decimal" value="${t.medio}"></label>
 <label>Mediano a partir de<input name="mediano" inputmode="decimal" value="${t.mediano}"></label>
 <label>Alto a partir de<input name="alto" inputmode="decimal" value="${t.alto}"></label>
 <button class="secondary">Salvar limites</button></form>
 <details class="lv-classes"><summary>Por turma (${d.classes.length})</summary><div class="table-wrap"><table><thead><tr><th>Turma</th><th>Média</th><th>Fraco</th><th>Médio</th><th>Mediano</th><th>Alto</th><th>Sem simulado</th></tr></thead><tbody>${d.classes.map(x=>`<tr><td>${esc(x.name)}</td><td>${num(x.media)}</td><td>${x.fraco}</td><td>${x.medio}</td><td>${x.mediano}</td><td>${x.alto}</td><td>${x.sem}</td></tr>`).join('')}</tbody></table></div></details>
 <div class="lv-filters"><label class="lv-q">Buscar aluno<input id="lv-q" type="search" value="${esc(lv.q)}" placeholder="Nome ou login"></label>
 <label>Turma<select id="lv-class"><option value="">Todas</option>${d.classes.map(x=>`<option ${x.name===lv.cls?'selected':''}>${esc(x.name)}</option>`).join('')}</select></label>
 <label>Nível<select id="lv-level"><option value="">Todos</option>${['fraco','medio','mediano','alto','sem'].map(k=>`<option value="${k}" ${lv.level===k?'selected':''}>${k==='sem'?'Sem simulado':LABEL[k]}</option>`).join('')}</select></label>
 <label>Disponibilidade<select id="lv-band"><option value="">Todas</option>${Object.entries(BAND).map(([k,v])=>`<option value="${k}" ${lv.band===k?'selected':''}>${v[0]}</option>`).join('')}</select></label>
 <label>Estudo na semana<select id="lv-study"><option value="">Todos</option>${Object.entries(STUDY).map(([k,v])=>`<option value="${k}" ${lv.study===k?'selected':''}>${v[0]}</option>`).join('')}</select></label>
 <label>Ordenar<select id="lv-sort"><option value="">Por nível</option><option value="free-asc" ${lv.sort==='free-asc'?'selected':''}>Menor tempo livre primeiro</option><option value="free-desc" ${lv.sort==='free-desc'?'selected':''}>Maior tempo livre primeiro</option><option value="study-asc" ${lv.sort==='study-asc'?'selected':''}>Menos horas de estudo primeiro</option><option value="study-desc" ${lv.sort==='study-desc'?'selected':''}>Mais horas de estudo primeiro</option></select></label>
 <div class="lv-export"><span id="lv-count" class="micro" aria-live="polite"></span>${button('Exportar Excel','lv-xlsx','secondary')}${button('Exportar PDF','lv-pdf','secondary')}</div></div>
 <div id="lv-rows">${rowsHtml()}</div></section>`;
}
function motorCard(){
 return `<section class="card mp-settings"><div class="page-head"><div><h2>Motor de estudos</h2><p>As regras que escolhem o perfil de estudo de cada aluno pelos simulados (Base Sólida, Prática Ativa, Revisão Intensiva, Precisão): faixas de nota e parâmetros de cada perfil.</p></div><div class="actions">${button('Abrir regras do motor','lv-motor','primary')}</div></div></section>`;
}
function wrap(){
 if(typeof window.settingsView!=='function'||(window.settingsView._flags||{}).lv)return;
 const base=window.settingsView;
 window.settingsView=function(){const html=base.apply(this,arguments);return isManager()?html+motorCard()+section():html;};
 window.settingsView._flags={...(base._flags||{}),lv:true};
}
wrap();document.addEventListener('DOMContentLoaded',wrap);window.addEventListener('load',wrap);
acts['lv-reload']=()=>{lv.data=null;load();render();};
acts['lv-filter']=el=>{lv.level=lv.level===el.dataset.v?'':el.dataset.v;refreshRows();document.querySelectorAll('[data-act="lv-filter"]').forEach(b=>b.classList.toggle('on',b.dataset.v===lv.level));const s=document.getElementById('lv-level');if(s)s.value=lv.level;};
acts['lv-sort']=()=>{lv.sort=lv.sort==='free-asc'?'free-desc':'free-asc';const s=document.getElementById('lv-sort');if(s)s.value=lv.sort;refreshRows();};
acts['lv-open']=async el=>{if(typeof safeLeave==='function'&&!safeLeave())return;target=el.dataset.id;view='calendar';if(typeof refreshAccounts==='function')await refreshAccounts();await load();window.scrollTo(0,0);};
acts['lv-xlsx']=async el=>{const label=el.textContent;el.disabled=true;el.textContent='Gerando…';try{const d=await api('/api/levels/export',filters());const raw=atob(d.content),bytes=new Uint8Array(raw.length);for(let i=0;i<raw.length;i++)bytes[i]=raw.charCodeAt(i);const url=URL.createObjectURL(new Blob([bytes],{type:d.mime}));const a=document.createElement('a');a.href=url;a.download=d.filename;document.body.appendChild(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),60000);toast(d.rows+' aluno(s) exportados para o Excel.');}catch(e){toast(e.message||'Não foi possível exportar.',true);}finally{el.disabled=false;el.textContent=label;}};
// PDF: a impressão do navegador ("Salvar como PDF") com todas as linhas filtradas, não só as visíveis na rolagem.
acts['lv-pdf']=()=>{const rows=filtered();if(!rows.length)return toast('Nada para exportar com esses filtros.',true);let box=document.getElementById('lv-print');if(!box){box=document.createElement('div');box.id='lv-print';document.body.appendChild(box);}
 const parts=[lv.q&&'busca "'+lv.q+'"',lv.cls&&'turma '+lv.cls,lv.level&&'nível '+(lv.level==='sem'?'sem simulado':LABEL[lv.level]),lv.band&&BAND[lv.band][0].toLowerCase(),lv.study&&'estudo: '+STUDY[lv.study][0].toLowerCase()].filter(Boolean);
 box.innerHTML=`<h1>Alunos · níveis e disponibilidade para estudo</h1><p>${rows.length} aluno(s)${parts.length?' · filtros: '+esc(parts.join(', ')):''} · ${new Date().toLocaleDateString('pt-BR')}</p>${tableHtml(rows,true)}`;
 document.body.classList.add('lv-printing');const done=()=>{document.body.classList.remove('lv-printing');window.removeEventListener('afterprint',done);};window.addEventListener('afterprint',done);window.print();setTimeout(done,1500);};
acts['lv-motor']=()=>{view='motor';render();window.scrollTo(0,0);};
acts['lv-back']=()=>{view='settings';render();setTimeout(()=>document.getElementById('lv-card')?.scrollIntoView({block:'start'}),50);};
document.addEventListener('change',e=>{const id=e.target?.id,v=e.target?.value;if(id==='lv-class')lv.cls=v;else if(id==='lv-level'){lv.level=v;document.querySelectorAll('[data-act="lv-filter"]').forEach(b=>b.classList.toggle('on',b.dataset.v===lv.level));}else if(id==='lv-band')lv.band=v;else if(id==='lv-study')lv.study=v;else if(id==='lv-sort')lv.sort=v;else return;refreshRows();});
document.addEventListener('input',e=>{if(e.target?.id==='lv-q'){e.stopPropagation();lv.q=e.target.value;refreshRows();}},true);
document.addEventListener('input',e=>{if(e.target?.closest&&e.target.closest('#lv-form'))e.stopPropagation();},true);
document.addEventListener('submit',async e=>{
 if(!e.target||e.target.getAttribute('id')!=='lv-form')return;
 e.preventDefault();e.stopPropagation();
 try{const f=Object.fromEntries(new FormData(e.target));lv.data=await api('/api/levels/save',f);render();toast('Limites salvos.');}
 catch(err){toast(err.message||'Não foi possível salvar.',true);}
},true);
// Largura das faixas (CSP: só por CSSOM) e botão de volta na tela do motor.
if(typeof render==='function'){
 const base=render;
 render=function(){const out=base.apply(this,arguments);setTimeout(()=>{
  document.querySelectorAll('.lv-seg[data-w]').forEach(x=>{x.style.width=x.dataset.w+'%';});
  if(lv.data&&document.getElementById('lv-count'))document.getElementById('lv-count').textContent=filtered().length+' aluno(s)';
  if(view==='motor'){const main=document.getElementById('main');if(main&&!main.querySelector('.lv-back')){const b=document.createElement('button');b.type='button';b.className='secondary lv-back';b.dataset.act='lv-back';b.textContent='← Voltar para Configurações';main.prepend(b);}}
 },0);return out;};
}
})();
