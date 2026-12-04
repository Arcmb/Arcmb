"use strict";
// === MOTOR DE ESTUDOS E NÍVEIS DE DESEMPENHO EM CONFIGURAÇÕES V3.36.0 ===
// A coordenação e o Master veem o nível de cada aluno (Fraco, Médio, Mediano, Alto) pela média dos simulados,
// no geral, por turma e por aluno, e abrem as regras do Motor de estudos a partir daqui.
(function(){
const lv={data:null,loading:false,error:'',cls:'',level:''};
const LABEL={fraco:'Fraco',medio:'Médio',mediano:'Mediano',alto:'Alto','':'Sem simulado'};
const CLS={fraco:'danger',medio:'warning',mediano:'',alto:'done','':''};
const isManager=()=>typeof ME!=='undefined'&&ME&&['master','coordenador'].includes(ME.role)&&!ME._studentView;
const num=v=>v===null||v===undefined?'—':Number(v).toLocaleString('pt-BR',{maximumFractionDigits:1});
async function load(){
 if(lv.loading)return;lv.loading=true;lv.error='';
 try{lv.data=await api('/api/levels',{});}catch(e){lv.error=e.message||'Não foi possível calcular os níveis.';}
 finally{lv.loading=false;if(view==='settings')render();}
}
function rowsHtml(){
 const d=lv.data;
 const rows=d.rows.filter(r=>(!lv.cls||r.classes.includes(lv.cls))&&(lv.level===''||lv.level===null||r.level===lv.level||(lv.level==='sem'&&!r.level)));
 if(!rows.length)return '<p class="micro">Nenhum aluno com esse filtro.</p>';
 return `<div class="table-wrap lv-table"><table><thead><tr><th>Aluno</th><th>Turma</th><th>Nível</th><th>Média ENEM</th><th>Acerto</th><th>Simulados</th><th>Perfil do motor</th></tr></thead><tbody>
 ${rows.slice(0,400).map(r=>`<tr><td><strong>${esc(r.name)}</strong><small class="ac-login">${esc(r.username)}</small></td><td>${esc(r.classes.join(', '))}</td><td>${tag(LABEL[r.level],CLS[r.level])}</td><td>${num(r.media)}</td><td>${r.accuracy===null?'—':num(r.accuracy)+'%'}</td><td>${r.sims}</td><td>${esc(r.motor||'—')}</td></tr>`).join('')}</tbody></table></div>`;
}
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
 <div class="lv-filters"><label>Turma<select id="lv-class"><option value="">Todas</option>${d.classes.map(x=>`<option ${x.name===lv.cls?'selected':''}>${esc(x.name)}</option>`).join('')}</select></label></div>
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
acts['lv-filter']=el=>{lv.level=lv.level===el.dataset.v?'':el.dataset.v;const box=document.getElementById('lv-rows');if(box)box.innerHTML=rowsHtml();document.querySelectorAll('[data-act="lv-filter"]').forEach(b=>b.classList.toggle('on',b.dataset.v===lv.level));};
acts['lv-motor']=()=>{view='motor';render();window.scrollTo(0,0);};
acts['lv-back']=()=>{view='settings';render();setTimeout(()=>document.getElementById('lv-card')?.scrollIntoView({block:'start'}),50);};
document.addEventListener('change',e=>{if(e.target?.id==='lv-class'){lv.cls=e.target.value;const box=document.getElementById('lv-rows');if(box)box.innerHTML=rowsHtml();}});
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
  if(view==='motor'){const main=document.getElementById('main');if(main&&!main.querySelector('.lv-back')){const b=document.createElement('button');b.type='button';b.className='secondary lv-back';b.dataset.act='lv-back';b.textContent='← Voltar para Configurações';main.prepend(b);}}
 },0);return out;};
}
})();
