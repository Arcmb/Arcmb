"use strict";
// === ATIVIDADES INDICADAS PELA COORDENAÇÃO E PELO MASTER V3.38.0 ===
// Aluno: no Quadro semanal, o horário com atividade ganha um sinal (📌). Passar o mouse mostra um resumo; clicar abre a janela.
// Gestão: aba "Atividades indicadas" e, na visão do aluno, o botão "Indicar atividade" no Quadro.
(function(){
const MANAGERS=['master','coordenador'];
const realUser=()=>{try{if(typeof svRealUser==='function')return svRealUser();}catch(_){}return typeof ME!=='undefined'?ME:null;};
const isManager=()=>{const u=realUser();return !!u&&MANAGERS.includes(u.role);};
const DISCIPLINES=['Matemática','Física','Química','Biologia','Português','Literatura','Redação','Artes','Educação Física','Inglês','Espanhol','História','Geografia','Filosofia','Sociologia'];
const WEEKDAYS=['domingo','segunda-feira','terça-feira','quarta-feira','quinta-feira','sexta-feira','sábado'];
const dayText=iso=>WEEKDAYS[new Date(iso+'T12:00:00').getDay()]+', '+br(iso);
const plain=v=>String(v||'').normalize('NFD').replace(/[̀-ͯ]/g,'').toLowerCase();

// ---------- dados da semana do aluno ----------
const wk={key:'',items:[],at:0,loading:''};
const weekKey=()=>String(target||'')+'|'+week;
async function loadWeek(force){
 const key=weekKey();
 if(!target||!week||wk.loading===key||(!force&&wk.key===key&&Date.now()-wk.at<120000))return;
 wk.loading=key;
 try{const d=await api('/api/activities/week',{user:target,week});if(weekKey()===key){const before=JSON.stringify(wk.key===key?wk.items:null);wk.key=key;wk.items=d.items||[];wk.at=Date.now();if(view==='calendar'&&JSON.stringify(wk.items)!==before&&(wk.items.length||before!=='null'))render();}}
 catch(_){wk.key=key;wk.items=[];wk.at=Date.now();}
 finally{if(wk.loading===key)wk.loading='';}
}
const current=()=>wk.key===weekKey()?wk.items:[];
const ref=x=>x.id+'@'+x.date;
const byRef=r=>current().find(x=>ref(x)===r);

// ---------- sinal no Quadro ----------
const MARK='📌';
const overlapping=x=>(P.sessions||[]).filter(s=>s.date===x.date&&s.status!=='missed'&&s.start<x.endMin&&s.end>x.startMin);
if(typeof calendarView==='function'){
 const prev=calendarView;
 calendarView=function(){
  if(typeof calendar==='undefined'||!Array.isArray(calendar)||!P)return prev.apply(this,arguments);
  loadWeek();
  const list=mode==='list',saved=calendar;
  // Na grade, a atividade que cai num bloco de estudo vira um sinal dentro do bloco; as outras têm um cartão próprio.
  const extra=current().filter(x=>list||!overlapping(x).length).map(x=>({id:'act-'+ref(x),kind:'fixed',indicated:true,status:'planned',date:x.date,start:x.startMin,
   end:x.endMin,title:'ATV|'+ref(x)}));
  let html;calendar=saved.concat(extra);
  try{html=prev.apply(this,arguments);}finally{calendar=saved;}
  const chip=(r,cls)=>{const x=byRef(r);return x?`<button type="button" class="${cls}" data-act="activity-open" data-activity="${esc(r)}" aria-label="Atividade indicada das ${x.start} às ${x.end}: ${esc(x.title)}"><span aria-hidden="true">${MARK}</span> ${cls==='act-line'?'Atividade indicada: '+esc(x.title):x.start+'–'+x.end+'<br>Atividade indicada'}</button>`:'';};
  html=html.replace(/<div class="grid-event fixed">[^<]*<br>ATV\|([^<]*)<\/div>/g,(_,r)=>chip(r,'grid-event act-chip'))
   .replace(/<div class="item fixed-row">(<div class="time">(?:(?!<\/div>).)*<\/div><div class="item-main">)<strong>ATV\|([^<]*)<\/strong>/g,(_,a,r)=>'<div class="item activity-row">'+a+chip(r,'act-line'));
  if(isManager()&&typeof ME!=='undefined'&&ME&&ME._studentView)html=html.replace(/(<button[^>]*data-act="generate"[^>]*>[^<]*<\/button>)/,'$1'+button(MARK+' Indicar atividade','activity-new','secondary'));
  if(current().length)html=html.replace('<span class="lg study">','<span class="lg act">Atividade indicada</span><span class="lg study">');
  return html;
 };
}
function badges(){
 if(typeof view==='undefined'||view!=='calendar'||mode==='list')return;
 const main=document.getElementById('main');if(!main)return;
 current().forEach(x=>overlapping(x).forEach(s=>{
  main.querySelectorAll('.week-grid button[data-act="session-detail"][data-id="'+CSS.escape(String(s.id))+'"]').forEach(node=>{
   const refs=(node.dataset.activity||'').split(' ').filter(Boolean);if(refs.includes(ref(x)))return;
   refs.push(ref(x));node.dataset.activity=refs.join(' ');node.classList.add('has-activity');
   const b=document.createElement('span');b.className='act-badge';b.dataset.act='activity-open';b.dataset.activity=ref(x);b.textContent=MARK+' Atividade';b.setAttribute('role','button');b.setAttribute('aria-label','Ver a atividade indicada: '+x.title);
   node.append(b);
  });
 }));
}
if(typeof render==='function'){const base=render;render=function(){const out=base.apply(this,arguments);hidePop();setTimeout(()=>{badges();markFree();},0);return out;};}

// Resumo ao passar o mouse (ou ao focar com o teclado).
function pop(){let d=document.getElementById('act-pop');if(!d){d=document.createElement('div');d.id='act-pop';d.setAttribute('role','tooltip');d.hidden=true;document.body.appendChild(d);}return d;}
function hidePop(){const d=document.getElementById('act-pop');if(d)d.hidden=true;}
function summary(x){const t=x.details||'';return `<div class="act-pop-item"><strong>${esc(x.title)}</strong><small>${x.start}–${x.end}${x.discipline?' · '+esc(x.discipline):''}</small>${t?`<p>${esc(t.length>180?t.slice(0,180)+'…':t)}</p>`:''}<small>Indicada por ${esc(x.by)}</small></div>`;}
function showPop(node){
 const items=(node.dataset.activity||'').split(' ').map(byRef).filter(Boolean);if(!items.length)return;
 const d=pop();d.innerHTML='<b class="act-pop-title">'+MARK+' Atividade indicada</b>'+items.map(summary).join('')+'<small class="act-pop-hint">Clique no '+MARK+' para abrir.</small>';d.hidden=false;
 const r=node.getBoundingClientRect(),w=d.offsetWidth,h=d.offsetHeight;
 let left=r.right+8;if(left+w>innerWidth-8)left=Math.max(8,r.left-w-8);
 d.style.left=left+'px';d.style.top=Math.max(8,Math.min(r.top,innerHeight-h-8))+'px';
}
const holder=e=>e.target&&e.target.closest?e.target.closest('#main button[data-activity]'):null;
document.addEventListener('mouseover',e=>{const n=holder(e);if(n)showPop(n);});
document.addEventListener('mouseout',e=>{const n=holder(e);if(n&&!n.contains(e.relatedTarget))hidePop();});
document.addEventListener('focusin',e=>{const n=holder(e);if(n&&n.matches(':focus-visible'))showPop(n);});
document.addEventListener('focusout',e=>{if(holder(e))hidePop();});
document.addEventListener('scroll',hidePop,true);

function dialog(id,cls){let d=document.getElementById(id);if(!d){d=document.createElement('dialog');d.id=id;d.className='ag-dialog '+cls;document.body.appendChild(d);d.addEventListener('input',e=>e.stopPropagation());}return d;}
acts['activity-open']=el=>{
 const x=byRef((el.dataset.activity||'').split(' ')[0]);if(!x)return;hidePop();
 const d=dialog('act-dialog','act-dialog');d.setAttribute('aria-labelledby','act-title');
 d.innerHTML=`<p class="act-kicker">${MARK} Atividade indicada</p><h2 id="act-title">${esc(x.title)}</h2><p class="act-when">${esc(dayText(x.date))}, das ${x.start} às ${x.end}${x.discipline?' · '+esc(x.discipline):''}</p>
 ${x.details?`<p class="act-details">${esc(x.details)}</p>`:''}${x.link?`<p><a class="button primary" href="${esc(x.link)}" target="_blank" rel="noopener noreferrer">Abrir material</a></p>`:''}
 <p class="micro">Indicada por ${esc(x.by)}.</p><form method="dialog" class="ag-form"><div class="ag-actions">${isManager()?`<button type="button" class="ag-remove" data-act="activity-board-delete" data-id="${esc(x.id)}">Apagar</button><button type="button" data-act="activity-board-edit" data-id="${esc(x.id)}">Editar</button>`:''}<button class="ag-primary">Fechar</button></div></form>`;
 d.showModal();
};
// v3.41.0: a gestão edita ou apaga a atividade pela janela aberta no quadro do aluno.
async function adminRow(id){try{ad.data=await api('/api/activities/list',{});}catch(e){toast(e.message||'Não foi possível abrir.',true);return null;}return ad.data.rows.find(r=>r.id===id)||null;}
acts['activity-board-edit']=async el=>{const r=await adminRow(el.dataset.id);document.getElementById('act-dialog')?.close();if(r)openForm(r);else toast('Esta atividade não pode ser editada daqui.',true);};
acts['activity-board-delete']=async el=>{const r=await adminRow(el.dataset.id);if(!r)return toast('Esta atividade não pode ser apagada daqui.',true);if(!confirm('Apagar a atividade "'+r.title+'"? Ela some do Quadro'+(r.scope==='student'&&r.targets.length<2?' do aluno.':' de todos que a recebem.')))return;ad.data=await api('/api/activities/delete',{id:r.id});document.getElementById('act-dialog')?.close();await loadWeek(true);render();toast('Atividade apagada.');};
// Na visão do aluno, a gestão clica num horário livre do Quadro para indicar uma atividade nele.
const studentBoard=()=>isManager()&&typeof ME!=='undefined'&&ME&&ME._studentView;
document.addEventListener('click',e=>{
 const chip=e.target&&e.target.closest?e.target.closest('.tl-slot>.grid-event.free-time'):null;if(!chip||!studentBoard())return;
 const slot=chip.parentElement,day=slot.closest('.tl-day')?.dataset.date;if(!day)return;
 openForm(null,target,{day,start:hm(Number(slot.dataset.s)),end:hm(Number(slot.dataset.e))});
});
function markFree(){if(!studentBoard())return;document.querySelectorAll('#main .tl-slot>.grid-event.free-time:not(.can-indicate)').forEach(n=>{n.classList.add('can-indicate');n.setAttribute('role','button');n.tabIndex=0;n.title='Clique para indicar uma atividade neste horário';n.setAttribute('aria-label','Indicar atividade: '+n.textContent.trim());});}
document.addEventListener('keydown',e=>{if((e.key==='Enter'||e.key===' ')&&e.target&&e.target.classList&&e.target.classList.contains('can-indicate')){e.preventDefault();e.target.click();}});

// ---------- gestão ----------
const ad={data:null,loading:false,error:''};
async function loadAdmin(){
 if(ad.loading)return;ad.loading=true;ad.error='';
 try{ad.data=await api('/api/activities/list',{});}catch(e){ad.error=e.message||'Não foi possível carregar as atividades.';}
 finally{ad.loading=false;if(view==='activities')render();}
}
const audience=r=>r.scope==='all'?'Todos os alunos':(r.scope==='class'?'Turma: ':'Aluno: ')+r.targets.map(x=>x.name).join(', ');
window.activitiesView=function(){
 if(typeof ME==='undefined'||!ME||!MANAGERS.includes(ME.role)||ME._studentView)return head('Atividades indicadas','Área reservada à coordenação e ao Master.');
 if(!ad.data&&!ad.error)loadAdmin();
 const d=ad.data,ended=r=>(r.until||r.day)<d.today;
 const table=rows=>`<div class="table-wrap"><table><thead><tr><th>Atividade</th><th>Quando</th><th>Para quem</th><th>Indicada por</th><th><span class="sr-only">Ações</span></th></tr></thead><tbody>${rows.map(r=>`<tr><td><strong>${esc(r.title)}</strong>${r.discipline?`<small class="ac-login">${esc(r.discipline)}</small>`:''}</td><td>${esc(dayText(r.day))}<small class="ac-login">${r.start}–${r.end}${r.until?' · toda semana até '+br(r.until):''}</small></td><td>${esc(audience(r))}</td><td>${esc(r.by)}</td><td class="cg-row-actions">${button('Editar','activity-edit','secondary',`data-id="${esc(r.id)}"`)}${button('Apagar','activity-delete','secondary danger-text',`data-id="${esc(r.id)}"`)}</td></tr>`).join('')}</tbody></table></div>`;
 const body=ad.error?`<div class="notice danger">${esc(ad.error)}</div>${button('Tentar de novo','activity-reload','secondary')}`:!d?'<section class="card"><p>Carregando atividades…</p></section>':(()=>{
  const next=d.rows.filter(r=>!ended(r)).reverse(),old=d.rows.filter(ended);
  return `<section class="card"><h2>Atuais e próximas</h2>${next.length?table(next):'<p class="micro">Nenhuma atividade marcada. Use "Indicar atividade" para criar a primeira.</p>'}</section>${old.length?`<details class="card"><summary>Encerradas nos últimos 60 dias (${old.length})</summary>${table(old)}</details>`:''}`;})();
 return head('Atividades indicadas','Indique uma atividade para todos, para uma turma ou para alunos. No Quadro semanal do aluno, o horário ganha um sinal '+MARK+' que abre os detalhes.',button('Indicar atividade','activity-new','primary'))+body;
};
async function openForm(row,preset,when){
 if(!ad.data){try{ad.data=await api('/api/activities/list',{});}catch(e){toast(e.message||'Não foi possível abrir.',true);return;}}
 const o=ad.data,x=row||{title:'',details:'',discipline:'',link:'',day:o.today,start:'14:00',end:'15:00',until:'',scope:preset?'student':'all',targets:preset?[{id:preset}]:[],...(when||{})};
 // v3.41.0: sem a aba própria, a indicação é feita pelo quadro do aluno: o destinatário é o aluno aberto.
 const fixedAudience=!!preset||!!row;
 const chosen=new Set((x.targets||[]).map(t=>t.id)),d=dialog('act-form-dialog','act-form-dialog');d.setAttribute('aria-labelledby','act-form-title');
 const checks=(list,kind)=>list.map(t=>`<label data-name="${esc(plain(t.name+' '+(t.classes||[]).join(' ')))}"><input type="checkbox" name="${kind}" value="${esc(t.id)}" ${chosen.has(t.id)?'checked':''}> ${esc(t.name)}${t.classes&&t.classes.length?`<small>${esc(t.classes.join(', '))}</small>`:''}</label>`).join('')||'<p class="micro">Nada cadastrado.</p>';
 d.innerHTML=`<h2 id="act-form-title">${row?'Editar atividade':'Indicar atividade'}</h2><form id="act-form" class="ag-form">
 <label>Atividade<input name="title" required maxlength="120" value="${esc(x.title)}" placeholder="Ex.: Lista 3 de Equilíbrio químico"></label>
 <label>O que o aluno deve fazer (opcional)<textarea name="details" rows="6" placeholder="Ex.: resolver as questões 1 a 10 e anotar as dúvidas.">${esc(x.details)}</textarea></label>
 <div class="ag-times"><label>Disciplina (opcional)<input name="discipline" maxlength="80" list="act-disciplines" value="${esc(x.discipline)}"></label><label>Link do material (opcional)<input name="link" type="url" maxlength="500" value="${esc(x.link)}" placeholder="https://"></label></div>
 <datalist id="act-disciplines">${DISCIPLINES.map(n=>`<option>${n}</option>`).join('')}</datalist>
 <div class="act-when-grid"><label>Data<input name="day" type="date" required value="${x.day}"></label><label>Início<input name="start" type="time" required value="${x.start}"></label><label>Fim<input name="end" type="time" required value="${x.end}"></label><label>Repetir toda semana até (opcional)<input name="until" type="date" value="${x.until}"></label></div>
 <div class="act-audience"${fixedAudience?' hidden':''}><label>Para quem?<select name="scope"><option value="all" ${x.scope==='all'?'selected':''}>Todos os alunos</option><option value="class" ${x.scope==='class'?'selected':''}>Turmas</option><option value="student" ${x.scope==='student'?'selected':''}>Alunos escolhidos</option></select></label>
 <fieldset data-scope="class"><legend>Turmas</legend><div class="act-checks">${checks(o.classes,'class')}</div></fieldset>
 <fieldset data-scope="student"><legend>Alunos</legend><input type="search" id="act-search" placeholder="Buscar por nome ou turma" aria-label="Buscar aluno"><div class="act-checks">${checks(o.students,'student')}</div></fieldset></div>${fixedAudience?`<p class="micro act-for">${row&&row.scope!=='student'?'Para: '+esc(audience(row)):'Só para este aluno.'}</p>`:''}
 <p class="micro">É uma indicação: não ocupa o horário do aluno nem muda o cronograma dele.</p><p class="ag-error" id="act-error" role="alert" hidden></p>
 <div class="ag-actions"><button type="button" id="act-cancel">Cancelar</button><button class="ag-primary" id="act-save">${row?'Salvar alteração':'Indicar atividade'}</button></div></form>`;
 const f=d.querySelector('#act-form'),el=f.elements,sync=()=>d.querySelectorAll('[data-scope]').forEach(b=>{b.hidden=fixedAudience||b.dataset.scope!==el.scope.value;});
 sync();el.scope.addEventListener('change',sync);
 d.querySelector('#act-cancel').addEventListener('click',()=>d.close());
 d.querySelector('#act-search').addEventListener('input',e=>{const q=plain(e.target.value).trim();d.querySelectorAll('[data-scope="student"] label').forEach(l=>{l.hidden=!!q&&!l.dataset.name.includes(q);});});
 f.addEventListener('submit',async ev=>{
  ev.preventDefault();ev.stopPropagation();
  const err=d.querySelector('#act-error'),btn=d.querySelector('#act-save'),label=btn.textContent,scope=el.scope.value;err.hidden=true;btn.disabled=true;btn.textContent='Salvando…';
  const data={id:row?row.id:'',scope,targets:scope==='all'?[]:[...f.querySelectorAll(`input[name="${scope}"]:checked`)].map(i=>i.value)};
  ['title','details','discipline','link','day','start','end','until'].forEach(k=>{data[k]=el[k].value;});
  try{ad.data=await api('/api/activities/save',data);d.close();toast(row?'Atividade atualizada.':'Atividade indicada.');if(view==='calendar')await loadWeek(true);render();}
  catch(e){err.textContent=e.message||'Não foi possível salvar.';err.hidden=false;btn.disabled=false;btn.textContent=label;}
 });
 d.showModal();el.title.focus();
}
acts['activity-new']=()=>openForm(null,typeof ME!=='undefined'&&ME&&ME._studentView?target:'');
acts['activity-edit']=el=>{const r=ad.data&&ad.data.rows.find(x=>x.id===el.dataset.id);if(r)return openForm(r);};
acts['activity-reload']=()=>{ad.error='';ad.data=null;render();};
acts['activity-delete']=async el=>{const r=ad.data&&ad.data.rows.find(x=>x.id===el.dataset.id);if(!r||!confirm('Apagar a atividade "'+r.title+'"? Ela some do Quadro dos alunos.'))return;ad.data=await api('/api/activities/delete',{id:r.id});render();toast('Atividade apagada.');};
})();
