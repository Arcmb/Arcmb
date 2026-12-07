"use strict";
// === AVISOS EM POP-UP PARA OS ALUNOS V3.39.0 ===
// Aluno: ao entrar, os avisos pendentes abrem um de cada vez. Gestão: aba "Avisos aos alunos", com quem já leu.
(function(){
const KIND={
 comunicado:{label:'Comunicado',icon:'📢',help:'Abre uma vez. Depois que o aluno confirma a leitura, não volta.'},
 lembrete:{label:'Lembrete',icon:'⏰',help:'Abre a cada acesso durante o período. O aluno confirma a leitura e pode escolher não ver de novo.'},
 ciencia:{label:'Aviso com ciência',icon:'✍️',help:'Abre a cada acesso durante o período, até o aluno clicar em "Estou ciente".'}
};
const isStudent=()=>typeof ME!=='undefined'&&ME&&!ME._studentView&&!ME.must_change&&['aluno','user'].includes(ME.role);
const isManager=()=>typeof ME!=='undefined'&&ME&&!ME._studentView&&['master','coordenador'].includes(ME.role);
const fmt=iso=>{const d=new Date(iso);return !iso||isNaN(d)?'—':d.toLocaleDateString('pt-BR')+' '+d.toLocaleTimeString('pt-BR',{hour:'2-digit',minute:'2-digit'});};
const plain=v=>String(v||'').normalize('NFD').replace(/[̀-ͯ]/g,'').toLowerCase();
function dialog(id,cls){let d=document.getElementById(id);if(!d){d=document.createElement('dialog');d.id=id;d.className='ag-dialog '+cls;document.body.appendChild(d);d.addEventListener('input',e=>e.stopPropagation());}return d;}

// ---------- aluno ----------
const q={items:[],loaded:'',shown:0,total:0,timer:0};
// Um acesso = um login, uma nova aba ou um novo dia (no celular a aba pode ficar aberta por dias).
const sessionKey=()=>'qi:avisos:'+(typeof S!=='undefined'&&S?S.serverDate:'')+':'+(typeof CSRF!=='undefined'&&CSRF?CSRF.slice(0,16):'');
const seenNow=()=>{try{return JSON.parse(sessionStorage.getItem(sessionKey())||'[]');}catch(_){return [];}};
const markNow=id=>{try{sessionStorage.setItem(sessionKey(),JSON.stringify([...new Set([...seenNow(),id])]));}catch(_){}};
async function loadMine(){
 if(!isStudent()||q.loaded===ME.id)return;q.loaded=ME.id;
 try{const d=await api('/api/notices/mine',{}),done=seenNow();q.items=(d.items||[]).filter(x=>!done.includes(x.id));q.total=q.items.length;q.shown=0;window.qiNoticePending=q.total>0;next();}
 catch(_){q.loaded='';}
}
// Espera o primeiro acesso, o passeio e qualquer janela aberta terminarem.
function busy(){
 if(document.querySelector('#ob-overlay,#ag-overlay,#cg-overlay,#tour-card,dialog[open],.qg-overlay.open'))return true;
 const u=typeof P!=='undefined'&&P&&P.settings;return !u;
}
function firstAccess(){const pending=window.qiNoticePending;window.qiNoticePending=false;try{return typeof window.qiOnboardingPending==='function'&&window.qiOnboardingPending();}finally{window.qiNoticePending=pending;}}
function next(){
 clearTimeout(q.timer);
 if(!q.items.length){window.qiNoticePending=false;return;}
 if(!isStudent()){q.items=[];q.loaded='';window.qiNoticePending=false;return;}
 if(busy()||firstAccess()){q.timer=setTimeout(next,1200);return;}
 show(q.items.shift());
}
const answer=(id,action)=>api('/api/notices/answer',{id,action});
// preview: a gestão vê a janela como o aluno, sem registrar nada.
function show(x,preview){
 const k=KIND[x.kind],d=dialog('nt-dialog','nt-dialog');d.setAttribute('aria-labelledby','nt-title');if(!preview)q.shown++;
 const buttons=x.kind==='comunicado'?'<button type="button" class="ag-primary" data-nt="read">Confirmo que li</button>'
  :x.kind==='ciencia'?'<button type="button" data-nt="later">Ver depois</button><button type="button" class="ag-primary" data-nt="read">Estou ciente</button>'
  :(x.allowHide?'<button type="button" data-nt="hide">Li, não mostrar de novo</button>':'')+'<button type="button" class="ag-primary" data-nt="read">'+(x.allowHide?'Li, pode lembrar de novo':'Confirmo que li')+'</button>';
 d.innerHTML=`<div class="nt-head nt-${x.kind}"><span class="nt-icon" aria-hidden="true">${k.icon}</span><span>${k.label}${!preview&&q.total>1?` · ${q.shown} de ${q.total}`:''}${preview?' · pré-visualização':''}</span></div>
 <h2 id="nt-title">${esc(x.title)}</h2><p class="nt-body">${esc(x.body)}</p>${x.link?`<p><a class="button secondary" href="${esc(x.link)}" target="_blank" rel="noopener noreferrer">Abrir link</a></p>`:''}
 <p class="micro">${preview?'':'Enviado por '+esc(x.by)+'. '}${x.kind==='comunicado'?'':'Aparece até '+br(x.end)+(x.kind==='ciencia'?' ou até você dar ciência.':'.')}</p>
 <p class="ag-error" role="alert" hidden></p><div class="ag-actions nt-actions">${buttons}</div>`;
 // Só fecha com uma resposta: o navegador deixa o segundo Esc (e o "voltar" do celular) fechar a janela mesmo assim, então ela reabre.
 let answered=false;const finish=()=>{answered=true;d.close();};
 d.oncancel=e=>{if(!preview)e.preventDefault();};
 d.onkeydown=e=>{if(!preview&&e.key==='Escape')e.preventDefault();};
 d.onclose=()=>{if(!preview&&!answered)d.showModal();};
 d.querySelectorAll('[data-nt]').forEach(b=>b.addEventListener('click',async()=>{
  if(preview){d.close();return;}
  const all=d.querySelectorAll('[data-nt]');all.forEach(y=>{y.disabled=true;});
  try{if(b.dataset.nt!=='later')await answer(x.id,b.dataset.nt);markNow(x.id);finish();next();}
  catch(e){if(e&&e.status===400){markNow(x.id);finish();next();return;}const er=d.querySelector('.ag-error');er.textContent=(e&&e.message)||'Não foi possível registrar. Tente de novo.';er.hidden=false;all.forEach(y=>{y.disabled=false;});}
 }));
 d.showModal();d.querySelector('#nt-title').scrollIntoView({block:'nearest'});
 if(!preview)answer(x.id,'seen').catch(()=>{});
}
if(typeof render==='function'){const base=render;render=function(){const out=base.apply(this,arguments);if(isStudent())loadMine();return out;};}

// ---------- gestão ----------
const ad={data:null,loading:false,error:''};
const STATUS={active:['No ar','done'],scheduled:['Agendado','warning'],ended:['Encerrado','']};
async function loadAdmin(){
 if(ad.loading)return;ad.loading=true;ad.error='';
 try{ad.data=await api('/api/notices/list',{});}catch(e){ad.error=e.message||'Não foi possível carregar os avisos.';}
 finally{ad.loading=false;if(view==='notices')render();}
}
const audience=r=>r.scope==='all'?'Todos os alunos':(r.scope==='class'?'Turma: ':'Aluno: ')+r.targets.map(x=>x.name).join(', ');
window.noticesView=function(){
 if(!isManager())return head('Avisos aos alunos','Área reservada à coordenação e ao Master.');
 if(!ad.data&&!ad.error)loadAdmin();
 const d=ad.data,at=r=>`data-id="${esc(r.id)}"`;
 const body=ad.error?`<div class="notice danger">${esc(ad.error)}</div>${button('Tentar de novo','notice-reload','secondary')}`:!d?'<section class="card"><p>Carregando avisos…</p></section>':
 d.rows.length?`<section class="nt-list">${d.rows.map(r=>`<article class="card nt-card"><div class="nt-card-main"><p class="nt-tags">${tag(KIND[r.kind].icon+' '+KIND[r.kind].label)} ${tag(STATUS[r.status][0],STATUS[r.status][1])}</p><h2>${esc(r.title)}</h2><p class="nt-excerpt">${esc(r.body.length>160?r.body.slice(0,160)+'…':r.body)}</p><p class="micro">${esc(audience(r))} · ${r.end?'de '+br(r.start)+' a '+br(r.end):'desde '+br(r.start)+', até cada aluno ler'} · por ${esc(r.by)}</p></div>
 <div class="nt-count"><strong>${r.read} de ${r.total}</strong><span>${r.kind==='ciencia'?'deram ciência':'confirmaram'}</span><small>${r.seen} abriram</small></div>
 <div class="nt-buttons">${button('Quem leu','notice-receipts','secondary',at(r))}${button('Ver como o aluno','notice-preview','secondary',at(r))}${button(r.status==='ended'?'Editar e reenviar':'Editar','notice-edit','secondary',at(r))}${r.status!=='ended'?button('Encerrar','notice-end','secondary',at(r)):''}${button('Apagar','notice-delete','secondary danger-text',at(r))}</div></article>`).join('')}</section>`:'<section class="card"><p>Nenhum aviso enviado ainda. Use "Criar aviso" para enviar o primeiro.</p></section>';
 return head('Avisos aos alunos','Crie um pop-up que abre quando o aluno entra no programa e acompanhe quem já leu.',button('Criar aviso','notice-new','primary'))+body;
};
async function openForm(row){
 if(!ad.data){try{ad.data=await api('/api/notices/list',{});}catch(e){toast(e.message||'Não foi possível abrir.',true);return;}}
 const o=ad.data,x=row||{title:'',body:'',link:'',kind:'comunicado',start:o.today,end:'',allowHide:true,scope:'all',targets:[]},chosen=new Set(x.targets.map(t=>t.id));
 const d=dialog('nt-form-dialog','act-form-dialog nt-form-dialog');d.setAttribute('aria-labelledby','nt-form-title');
 const checks=(list,kind)=>list.map(t=>`<label data-name="${esc(plain(t.name+' '+(t.classes||[]).join(' ')))}"><input type="checkbox" name="${kind}" value="${esc(t.id)}" ${chosen.has(t.id)?'checked':''}> ${esc(t.name)}${t.classes&&t.classes.length?`<small>${esc(t.classes.join(', '))}</small>`:''}</label>`).join('')||'<p class="micro">Nada cadastrado.</p>';
 d.innerHTML=`<h2 id="nt-form-title">${row?'Editar aviso':'Criar aviso'}</h2><form id="nt-form" class="ag-form">
 <fieldset class="nt-kinds"><legend>Tipo</legend>${Object.entries(KIND).map(([k,v])=>`<label><input type="radio" name="kind" value="${k}" ${x.kind===k?'checked':''}><span><b>${v.icon} ${v.label}</b><small>${v.help}</small></span></label>`).join('')}</fieldset>
 <label>Título<input name="title" required maxlength="120" value="${esc(x.title)}" placeholder="Ex.: Simulado no sábado"></label>
 <label>Mensagem<textarea name="body" rows="5" required maxlength="3000">${esc(x.body)}</textarea></label>
 <label>Link (opcional)<input name="link" type="url" maxlength="500" value="${esc(x.link)}" placeholder="https://"></label>
 <div class="act-when-grid"><label>Começa em<input name="start" type="date" required value="${x.start}"></label><label><span id="nt-end-label"></span><input name="end" type="date" value="${x.end}"></label></div>
 <label class="rv-check" id="nt-hide"><input type="checkbox" name="allowHide" ${x.kind!=='lembrete'||x.allowHide?'checked':''}> O aluno pode escolher não ver de novo</label>
 <label>Para quem?<select name="scope"><option value="all" ${x.scope==='all'?'selected':''}>Todos os alunos</option><option value="class" ${x.scope==='class'?'selected':''}>Turmas</option><option value="student" ${x.scope==='student'?'selected':''}>Alunos escolhidos</option></select></label>
 <fieldset data-scope="class"><legend>Turmas</legend><div class="act-checks">${checks(o.classes,'class')}</div></fieldset>
 <fieldset data-scope="student"><legend>Alunos</legend><input type="search" id="nt-search" placeholder="Buscar por nome ou turma" aria-label="Buscar aluno"><div class="act-checks">${checks(o.students,'student')}</div></fieldset>
 ${row?'<label class="rv-check"><input type="checkbox" name="resend"> Mostrar de novo para quem já confirmou (zera as confirmações)</label>':''}
 <p class="ag-error" id="nt-error" role="alert" hidden></p>
 <div class="ag-actions"><button type="button" id="nt-cancel">Cancelar</button><button type="button" id="nt-preview">Pré-visualizar</button><button class="ag-primary" id="nt-save">${row?'Salvar aviso':'Enviar aviso'}</button></div></form>`;
 const f=d.querySelector('#nt-form'),el=f.elements;
 const read=()=>{const scope=el.scope.value;return {id:row?row.id:'',kind:el.kind.value,title:el.title.value,body:el.body.value,link:el.link.value,start:el.start.value,end:el.end.value,allowHide:el.allowHide.checked,resend:!!(el.resend&&el.resend.checked),scope,targets:scope==='all'?[]:[...f.querySelectorAll(`input[name="${scope}"]:checked`)].map(i=>i.value)};};
 const sync=()=>{const once=el.kind.value==='comunicado';d.querySelectorAll('[data-scope]').forEach(b=>{b.hidden=b.dataset.scope!==el.scope.value;});d.querySelector('#nt-hide').hidden=el.kind.value!=='lembrete';d.querySelector('#nt-end-label').textContent=once?'Termina em (opcional)':'Fica abrindo até';el.end.required=!once;if(!once&&!el.end.value&&el.start.value)el.end.value=add(el.start.value,7);};
 let auto=!x.end;el.end.addEventListener('change',()=>{auto=false;});
 sync();f.addEventListener('change',e=>{if(e.target.name==='kind'&&el.kind.value==='comunicado'&&auto)el.end.value='';sync();});
 d.querySelector('#nt-cancel').addEventListener('click',()=>d.close());
 d.querySelector('#nt-preview').addEventListener('click',()=>{if(f.reportValidity())show(read(),true);});
 d.querySelector('#nt-search').addEventListener('input',e=>{const t=plain(e.target.value).trim();d.querySelectorAll('[data-scope="student"] label').forEach(l=>{l.hidden=!!t&&!l.dataset.name.includes(t);});});
 f.addEventListener('submit',async ev=>{
  ev.preventDefault();ev.stopPropagation();const err=d.querySelector('#nt-error'),btn=d.querySelector('#nt-save'),label=btn.textContent;err.hidden=true;btn.disabled=true;btn.textContent='Enviando…';
  try{ad.data=await api('/api/notices/save',read());d.close();render();toast(row?'Aviso salvo.':'Aviso enviado. Ele abre quando o aluno entrar no programa.');}
  catch(e){err.textContent=e.message||'Não foi possível enviar.';err.hidden=false;btn.disabled=false;btn.textContent=label;}
 });
 d.showModal();el.title.focus();
}
const rowOf=el=>ad.data&&ad.data.rows.find(x=>x.id===el.dataset.id);
acts['notice-new']=()=>openForm(null);
acts['notice-edit']=el=>{const r=rowOf(el);if(r)return openForm(r);};
acts['notice-preview']=el=>{const r=rowOf(el);if(r)show(r,true);};
acts['notice-reload']=()=>{ad.error='';ad.data=null;render();};
acts['notice-end']=async el=>{const r=rowOf(el);if(!r||!confirm('Encerrar "'+r.title+'"? Ele para de abrir para os alunos; as confirmações ficam guardadas.'))return;ad.data=await api('/api/notices/end',{id:r.id});render();toast('Aviso encerrado.');};
acts['notice-delete']=async el=>{const r=rowOf(el);if(!r||!confirm('Apagar "'+r.title+'" e as confirmações de leitura? Não dá para desfazer.'))return;ad.data=await api('/api/notices/delete',{id:r.id});render();toast('Aviso apagado.');};
acts['notice-receipts']=async el=>{
 const r=await api('/api/notices/receipts',{id:el.dataset.id}),d=dialog('nt-receipts','dialog-wide nt-receipts'),read=r.rows.filter(x=>x.readAt).length;d.setAttribute('aria-labelledby','nt-rc-title');
 const state=x=>x.readAt?['Confirmou','done']:x.views?['Abriu, sem confirmar','warning']:['Ainda não abriu','danger'];
 d.innerHTML=`<div class="dialog-head"><h2 id="nt-rc-title">Quem leu: ${esc(r.title)}</h2><form method="dialog"><button class="secondary">Fechar</button></form></div><p>${read} de ${r.rows.length} aluno(s) ${r.kind==='ciencia'?'deram ciência':'confirmaram a leitura'}.</p><div class="actions"><button type="button" class="secondary" id="nt-csv">Exportar CSV</button></div>
 <div class="table-wrap"><table><thead><tr><th>Aluno</th><th>Turma</th><th>Situação</th><th>Vezes que abriu</th><th>Confirmou em</th></tr></thead><tbody>${r.rows.map(x=>`<tr><td>${esc(x.name)}</td><td>${esc(x.classes.join(', ')||'Sem turma')}</td><td>${tag(...state(x))}${x.hidden?' '+tag('Não quer ver de novo'):''}</td><td>${x.views}</td><td>${fmt(x.readAt)}</td></tr>`).join('')}</tbody></table></div>`;
 d.querySelector('#nt-csv').addEventListener('click',()=>{
  const c=v=>{const s=String(v??'');return '"'+(/^[=+\-@]/.test(s)?"'":'')+s.replace(/"/g,'""')+'"';},lines=[['Aluno','Turma','Situação','Vezes que abriu','Confirmou em'].map(c).join(';')].concat(r.rows.map(x=>[x.name,x.classes.join(', '),state(x)[0],x.views,x.readAt?fmt(x.readAt):''].map(c).join(';')));
  const a=document.createElement('a');a.href=URL.createObjectURL(new Blob(['﻿'+lines.join('\r\n')],{type:'text/csv;charset=utf-8'}));a.download='leitura-do-aviso.csv';document.body.appendChild(a);a.click();setTimeout(()=>{URL.revokeObjectURL(a.href);a.remove();},500);
 });
 d.showModal();
};
})();
