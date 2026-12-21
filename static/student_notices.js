"use strict";
// === AVISOS EM POP-UP PARA OS ALUNOS V3.39.0 ===
// Aluno: ao entrar, os avisos pendentes abrem um de cada vez. Gestão: aba "Avisos aos alunos", com quem já leu.
(function(){
const KIND={
 comunicado:{label:'Comunicado',icon:'📢',help:'Abre uma vez. Depois que o aluno confirma a leitura, não volta.'},
 lembrete:{label:'Lembrete',icon:'⏰',help:'Abre a cada acesso durante o período. O aluno confirma a leitura e pode escolher não ver de novo.'},
 ciencia:{label:'Aviso com ciência',icon:'✍️',help:'Abre a cada acesso durante o período, até o aluno clicar em "Estou ciente".'},
 inscricao:{label:'Inscrição em atividade',icon:'🎯',help:'O aluno escolhe uma das datas, e a atividade entra na rotina dele naquele dia. Abre a cada acesso até ele escolher.'}
};
// Atividades do QI: [nome, início, fim, dias da semana (0 = domingo)]. Horário vazio = variado, a coordenação preenche.
const ACTIVITIES=[['Simulado ENEM 1º dia','12:00','19:00',[6,0]],['Simulado ENEM 2º dia','12:00','18:30',[6,0]],['Treino de tempo','','',[1,5]],['Teste de coerência','','',[1,5]],['Teste de aprendizagem','','',[1,5]]];
const WEEKDAYS=['domingo','segunda-feira','terça-feira','quarta-feira','quinta-feira','sexta-feira','sábado'];
const weekday=iso=>iso?WEEKDAYS[new Date(iso+'T12:00:00').getDay()]:'';
const when=o=>weekday(o.day)+', '+br(o.day)+', das '+o.start+' às '+o.end;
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
 if(x.kind==='inscricao')return choose(x,{preview});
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

// ---------- inscrição: escolher a data ----------
// opts.preview: pré-visualização da gestão. opts.change: aberta pelo Quadro, para trocar a data já escolhida.
function choose(x,opts={}){
 const d=dialog('nt-dialog','nt-dialog'),free=opts.preview||opts.change;if(!free)q.shown++;
 d.setAttribute('aria-labelledby','nt-title');
 let answered=false,asked=false,picked=opts.change?x.current:'';
 const finish=()=>{answered=true;d.close();if(!free)next();};
 const header=`<div class="nt-head nt-inscricao"><span class="nt-icon" aria-hidden="true">${KIND.inscricao.icon}</span><span>${KIND.inscricao.label}${!free&&q.total>1?` · ${q.shown} de ${q.total}`:''}${opts.preview?' · pré-visualização':''}</span></div>`;
 d.oncancel=e=>{if(!free)e.preventDefault();};
 d.onkeydown=e=>{if(!free&&e.key==='Escape')e.preventDefault();};
 d.onclose=()=>{if(!free&&!answered)d.showModal();};
 const error=text=>{const e=d.querySelector('.ag-error');e.textContent=text;e.hidden=!text;};
 // v3.44.0: antes das datas, pergunta se o aluno já se inscreveu (a inscrição é feita no aplicativo da escola).
 const article=/^(simulado|treino|teste)\b/i.test(x.title)?'no ':'na atividade ';
 function reply(title,text,extra){
  d.innerHTML=`${header}<h2 id="nt-title">${title}</h2><p class="nt-say">${text}</p>${extra||''}<p class="ag-error" role="alert" hidden></p>`;
 }
 function ask(){
  reply(`Você já fez sua inscrição ${article}<span class="nt-act">${esc(x.title)}</span> dessa semana?`,esc(x.body),
   `${x.link?`<p><a class="button secondary" href="${esc(x.link)}" target="_blank" rel="noopener noreferrer">Abrir link</a></p>`:''}
   <div class="nt-ask"><button type="button" class="ag-primary" data-ask="yes">Sim, já fiz</button><button type="button" data-ask="later">Não, ainda não</button><button type="button" data-ask="no">Não, não vou fazer</button></div>`);
  d.querySelector('[data-ask=yes]').addEventListener('click',()=>{asked=true;list();});
  d.querySelector('[data-ask=later]').addEventListener('click',()=>{
   reply('Então aproveita e já se inscreve lá e volta aqui 😉','Assim que fizer a inscrição, volte aqui para marcar o dia no seu calendário.',
    `${x.link?`<p><a class="button secondary" href="${esc(x.link)}" target="_blank" rel="noopener noreferrer">Abrir inscrição</a></p>`:''}<div class="ag-actions nt-actions"><button type="button" id="nt-later">Fechar</button><button type="button" class="ag-primary" id="nt-did">Já me inscrevi</button></div>`);
   d.querySelector('#nt-did').addEventListener('click',()=>{asked=true;list();});
   d.querySelector('#nt-later').addEventListener('click',()=>{if(!free)markNow(x.id);finish();});
  });
  d.querySelector('[data-ask=no]').addEventListener('click',async e=>{
   const all=d.querySelectorAll('.nt-ask button');all.forEach(b=>{b.disabled=true;});
   try{if(!opts.preview)await answer(x.id,'decline');}
   catch(err){if(!(err&&err.status===400)){error((err&&err.message)||'Não foi possível registrar. Tente de novo.');all.forEach(b=>{b.disabled=false;});return;}}
   if(!free)markNow(x.id);answered=true;
   reply('Tudo bem, espero que você participe na próxima 💪','Este aviso não vai aparecer de novo.','<div class="ag-actions nt-actions"><button type="button" class="ag-primary" id="nt-close">Fechar</button></div>');
   d.querySelector('#nt-close').addEventListener('click',finish);
  });
 }
 function list(){
  const intro=asked?`<h2 id="nt-title">Beleza! Agora me diz qual dia você escolheu?</h2><p class="nt-say">Vamos marcar no seu calendário dessa semana para você não esquecer.</p><p class="nt-act-line">${KIND.inscricao.icon} <b>${esc(x.title)}</b></p>`
   :`<h2 id="nt-title">${esc(x.title)}</h2><p class="nt-body">${esc(x.body)}</p>${x.link?`<p><a class="button secondary" href="${esc(x.link)}" target="_blank" rel="noopener noreferrer">Abrir link</a></p>`:''}`;
  d.innerHTML=`${header}${intro}
  <fieldset class="nt-options"><legend>${asked?'Dia e horário da sua inscrição':'Escolha a data e o horário'}</legend>${x.options.map(o=>`<label><input type="radio" name="nt-option" value="${esc(o.id)}" ${o.id===picked?'checked':''}><span><b>${esc(when(o))}</b>${o.place?`<small>${esc(o.place)}</small>`:''}${opts.change&&o.id===x.current?'<small>Sua escolha atual</small>':''}</span></label>`).join('')}</fieldset>
  <p class="micro">O horário escolhido entra na sua rotina desse dia.${x.end?' Inscrições até '+br(x.end)+'.':''}</p><p class="ag-error" role="alert" hidden></p>
  <div class="ag-actions nt-actions"><button type="button" id="nt-later">${opts.change?'Cancelar':asked?'Voltar':'Ver depois'}</button><button type="button" class="ag-primary" id="nt-go" ${picked&&!opts.change?'':'disabled'}>${opts.change?'Trocar a data':'Marcar no meu calendário'}</button></div>`;
  d.querySelectorAll('[name=nt-option]').forEach(r=>r.addEventListener('change',()=>{picked=r.value;d.querySelector('#nt-go').disabled=opts.change&&picked===x.current;}));
  d.querySelector('#nt-later').addEventListener('click',()=>{if(asked&&!opts.change){asked=false;ask();return;}if(!free)markNow(x.id);finish();});
  d.querySelector('#nt-go').addEventListener('click',()=>send(false));
 }
 function conflict(r,o){
  const many=x.options.length>1,names=r.conflicts.map(c=>c.title);
  d.innerHTML=`${header}<h2 id="nt-title">${r.blocked?'Você já marcou outra atividade nesse horário':'Você já tem um compromisso nesse dia'}</h2>
  <p>Em <b>${esc(when(o))}</b>, a sua rotina já tem:</p><ul class="nt-conflicts">${r.conflicts.map(c=>`<li><b>${c.start}–${c.end}</b> ${esc(c.title)}</li>`).join('')}</ul>
  <p>${r.blocked?'As duas atividades são no mesmo horário. '+(many?'Escolha outra data.':'Fale com a coordenação.'):`Você pode manter ${names.length>1?'esses compromissos':'esse compromisso'}${many?' e escolher outra data':''}, ou colocar <b>${esc(x.title)}</b> no lugar, só nesse dia. Nas outras semanas nada muda.`}</p>
  <p class="ag-error" role="alert" hidden></p><div class="ag-actions nt-actions"><button type="button" id="nt-keep">${r.blocked?'Voltar às datas':many?'Manter meu compromisso e escolher outra data':'Manter meu compromisso'}</button>${r.blocked?'':'<button type="button" class="ag-primary" id="nt-swap">Trocar só nesse dia</button>'}</div>`;
  d.querySelector('#nt-keep').addEventListener('click',()=>{picked=opts.change?x.current:'';list();});
  d.querySelector('#nt-swap')?.addEventListener('click',()=>send(true));
 }
 function done(o){
  answered=true;
  d.innerHTML=`${header}<h2 id="nt-title">${opts.change?'Dia atualizado no seu calendário!':'Pronto, marcamos no seu calendário! 📅'}</h2><p>${opts.change?'':'Obrigado por avisar. '}<b>${esc(x.title)}</b> está na sua rotina para você não esquecer:</p><p class="nt-done">${esc(when(o))}${o.place?'<br>'+esc(o.place):''}</p><p class="micro">Para ver os detalhes ou trocar a data, toque na atividade no Quadro semanal.</p>
  <div class="ag-actions nt-actions"><button type="button" id="nt-board">Ver no Quadro</button><button type="button" class="ag-primary" id="nt-close">Fechar</button></div>`;
  d.querySelector('#nt-close').addEventListener('click',finish);
  d.querySelector('#nt-board').addEventListener('click',async()=>{week=weekOf(o.day);view='calendar';try{await loadCalendar();}catch(_){}render();window.scrollTo(0,0);finish();});
 }
 async function send(override){
  const o=x.options.find(y=>y.id===picked);if(!o)return;
  if(opts.preview){done(o);return;}
  const buttons=d.querySelectorAll('.nt-actions button');buttons.forEach(b=>{b.disabled=true;});error('');
  try{
   const r=await api('/api/notices/answer',{id:x.id,action:'enroll',option:o.id,override});
   if(!r.ok){conflict(r,o);return;}
   markNow(x.id);await refresh(o,r.moved);done(o);
  }catch(e){error((e&&e.message)||'Não foi possível confirmar. Tente de novo.');buttons.forEach(b=>{b.disabled=false;});}
 }
 if(opts.change)list();else ask();if(!d.open)d.showModal();
 if(!free)answer(x.id,'seen').catch(()=>{});
}
// A rotina mudou no servidor: recarrega e, se algum estudo saiu do horário, reorganiza aquela semana.
async function refresh(o,moved){
 try{
  await window.load();
  if(moved){const r=await api('/api/action',{user:target,version:S.version,op:'generate',data:{week:weekOf(o.day)}});S=r;P=r.profile;await loadCalendar();render();}
 }catch(_){}
}
// No Quadro, a atividade da inscrição aparece uma vez, com cor própria, e abre os detalhes.
if(typeof calendarView==='function'){
 const prev=calendarView;
 calendarView=function(){
  if(typeof calendar==='undefined'||!Array.isArray(calendar)||!calendar.some(x=>x.enrollment))return prev.apply(this,arguments);
  const saved=calendar,found=[];let html;
  calendar=saved.flatMap(x=>{
   if(!x.enrollment)return [x];
   // v3.41.0: um bloco só, do início ao fim, na grade e na lista.
   const i=found.push(x)-1;return [{...x,title:'INS|'+i}];
  });
  try{html=prev.apply(this,arguments);}finally{calendar=saved;}
  const attrs=x=>`data-act="enrollment-open" data-id="${esc(x.enrollment)}"`;
  return html.replace(/<div class="grid-event fixed">[^<]*<br>INS\|(\d+)(\+?)<\/div>/g,(_,i,more)=>{const x=found[i];return more?`<div class="grid-event enroll cont" ${attrs(x)} aria-hidden="true"></div>`:`<button type="button" class="grid-event enroll" ${attrs(x)}><span aria-hidden="true">🎯</span> ${hm(x.start)}–${hm(x.end)}<br><b>${esc(x.title)}</b>${x.place?'<br>'+esc(x.place):''}</button>`;})
   .replace(/<div class="item fixed-row">(<div class="time">(?:(?!<\/div>).)*<\/div><div class="item-main">)<strong>INS\|(\d+)<\/strong>/g,(_,a,i)=>{const x=found[i];return `<div class="item enroll-row">${a}<button type="button" class="enroll-line" ${attrs(x)}><span aria-hidden="true">🎯</span> ${esc(x.title)}${x.place?' · '+esc(x.place):''}</button>`;})
   .replace('<span class="lg free">','<span class="lg enroll">Inscrição</span><span class="lg free">');
 };
}
acts['enrollment-open']=async el=>{
 const item=(calendar||[]).find(x=>x.enrollment===el.dataset.id);let x=null;
 try{x=await api('/api/notices/enrollment',{id:el.dataset.id,user:target});}catch(e){if(!e||e.status!==400)throw e;}
 const d=dialog('nt-enrollment','act-dialog');d.setAttribute('aria-labelledby','nt-en-title');
 d.innerHTML=`<p class="act-kicker">🎯 Inscrição em atividade</p><h2 id="nt-en-title">${esc(item?item.title:x?x.title:'')}</h2>${item?`<p class="act-when">${esc(when({day:item.date,start:hm(item.start),end:hm(item.end)}))}${item.place?' · '+esc(item.place):''}</p>`:''}
 ${x&&x.body?`<p class="act-details">${esc(x.body)}</p>`:''}${x&&x.link?`<p><a class="button secondary" href="${esc(x.link)}" target="_blank" rel="noopener noreferrer">Abrir link</a></p>`:''}
 <p class="micro">${x&&x.canChange?'Você pode trocar a data até '+br(x.end)+'.':'Para mudar a data, fale com a coordenação.'}</p>
 <div class="ag-actions">${x&&x.canChange&&x.options.length>1?'<button type="button" id="nt-en-change">Trocar a data</button>':''}<button type="button" class="ag-primary" id="nt-en-close">Fechar</button></div>`;
 d.querySelector('#nt-en-close').addEventListener('click',()=>d.close());
 d.querySelector('#nt-en-change')?.addEventListener('click',()=>{d.close();choose(x,{change:true});});
 d.showModal();
};
if(typeof render==='function'){const base=render;render=function(){const out=base.apply(this,arguments);if(isStudent())loadMine();return out;};}

// ---------- gestão ----------
const ad={data:null,loading:false,error:''};
const STATUS={active:['No ar','done'],scheduled:['Agendado','warning'],ended:['Encerrado','']};
async function loadAdmin(){
 if(ad.loading)return;ad.loading=true;ad.error='';
 try{ad.data=await api('/api/notices/list',{});}catch(e){ad.error=e.message||'Não foi possível carregar os avisos.';}
 finally{ad.loading=false;if(view==='notices')render();}
}
const audience=r=>r.scope==='all'?'Todos os alunos':(r.scope==='class'?'Turma: ':r.scope==='mix'?'Turmas e alunos: ':'Aluno: ')+r.targets.map(x=>x.name).join(', ');
window.noticesView=function(){
 if(!isManager())return head('Avisos aos alunos','Área reservada à coordenação e ao Master.');
 if(!ad.data&&!ad.error)loadAdmin();
 const d=ad.data,at=r=>`data-id="${esc(r.id)}"`;
 const body=ad.error?`<div class="notice danger">${esc(ad.error)}</div>${button('Tentar de novo','notice-reload','secondary')}`:!d?'<section class="card"><p>Carregando avisos…</p></section>':
 d.rows.length?`<section class="nt-list">${d.rows.map(r=>`<article class="card nt-card"><div class="nt-card-main"><p class="nt-tags">${tag(KIND[r.kind].icon+' '+KIND[r.kind].label)} ${tag(STATUS[r.status][0],STATUS[r.status][1])}</p><h2>${esc(r.title)}</h2><p class="nt-excerpt">${esc(r.body.length>160?r.body.slice(0,160)+'…':r.body)}</p><p class="micro">${esc(audience(r))} · ${r.end?'de '+br(r.start)+' a '+br(r.end):'desde '+br(r.start)+', até cada aluno ler'} · por ${esc(r.by)}</p>${r.options.length?`<ul class="nt-dates">${r.options.map(o=>`<li><b>${o.count}</b> ${esc(when(o))}${o.place?' · '+esc(o.place):''}</li>`).join('')}</ul>`:''}</div>
 <div class="nt-count"><strong>${r.read} de ${r.total}</strong><span>${r.kind==='ciencia'?'deram ciência':r.kind==='inscricao'?'informaram o dia':'confirmaram'}</span><small>${r.seen} abriram</small></div>
 <div class="nt-buttons">${button(r.kind==='inscricao'?'Quem informou o dia':'Quem leu','notice-receipts','secondary',at(r))}${button('Ver como o aluno','notice-preview','secondary',at(r))}${button(r.status==='ended'?'Editar e reenviar':'Editar','notice-edit','secondary',at(r))}${r.status!=='ended'?button('Encerrar','notice-end','secondary',at(r)):''}${button('Apagar','notice-delete','secondary danger-text',at(r))}</div></article>`).join('')}</section>`:'<section class="card"><p>Nenhum aviso enviado ainda. Use "Criar aviso" para enviar o primeiro.</p></section>';
 return head('Avisos aos alunos','Crie um pop-up que abre quando o aluno entra no programa e acompanhe quem já leu.',button('Criar aviso','notice-new','primary'))+body;
};
// v3.41.0: "Destinatários" numa seção só, em três níveis: Todas as turmas → turma → aluno.
// A caixa da turma marca ou desmarca os alunos dela (estado parcial quando só alguns estão marcados);
// clicar no nome da turma abre ou fecha a lista. Turmas inteiras viajam como turma (quem entrar depois também recebe).
function destGroups(o){
 const groups=o.classes.map(c=>({id:c.id,name:c.name,students:o.students.filter(s=>(s.classes||[]).includes(c.name))}));
 const loose=o.students.filter(s=>!(s.classes||[]).length);
 if(loose.length)groups.push({id:'',name:'Sem turma',students:loose});
 return groups.filter(g=>g.students.length);
}
function destMarkup(o){
 const groups=destGroups(o);
 return `<fieldset class="nt-dest"><legend>Destinatários</legend>
 <input type="search" id="nt-search" placeholder="Buscar aluno ou turma" aria-label="Buscar aluno ou turma">
 <div class="nt-dest-head"><label class="nt-all"><input type="checkbox" id="nt-all"> <b>Todas as turmas</b></label><small id="nt-dest-count" aria-live="polite"></small></div>
 <ul class="nt-tree">${groups.map((g,gi)=>`<li class="nt-group" data-name="${esc(plain(g.name))}"><div class="nt-group-row"><input type="checkbox" class="nt-class" data-g="${gi}" aria-label="Selecionar todos de ${esc(g.name)}"><button type="button" class="nt-toggle" data-g="${gi}" aria-expanded="false" aria-controls="nt-g${gi}"><span class="nt-caret" aria-hidden="true"></span>${esc(g.name)} <small>${g.students.length} aluno(s)</small></button><small class="nt-sel" data-g="${gi}"></small></div>
 <ul class="nt-students" id="nt-g${gi}" hidden>${g.students.map(s=>`<li data-name="${esc(plain(s.name))}"><label><input type="checkbox" class="nt-student" value="${esc(s.id)}" data-g="${gi}"> ${esc(s.name)}</label></li>`).join('')}</ul></li>`).join('')||'<li class="micro">Nenhum aluno cadastrado no ano letivo.</li>'}</ul></fieldset>`;
}
function destBind(d,o,x){
 const groups=destGroups(o),all=d.querySelector('#nt-all'),boxes=[...d.querySelectorAll('.nt-student')];
 const ids=[...new Set(o.students.map(s=>s.id))],picked=new Set();
 const t=x.targets||[],classIds=new Set(t.filter(z=>x.scope==='class'||z.kind==='class').map(z=>z.id)),classNames=new Set(t.filter(z=>x.scope==='class'||z.kind==='class').map(z=>z.name));
 if(x.scope==='all'&&x.id)ids.forEach(i=>picked.add(i)); // aviso novo começa sem ninguém marcado
 t.filter(z=>x.scope==='student'||z.kind==='student').forEach(z=>picked.add(z.id));
 o.students.forEach(s=>{if((s.classes||[]).some(n=>classNames.has(n))||o.classes.some(c=>classIds.has(c.id)&&(s.classes||[]).includes(c.name)))picked.add(s.id);});
 const paint=()=>{
  boxes.forEach(b=>{b.checked=picked.has(b.value);});
  groups.forEach((g,gi)=>{const n=g.students.filter(s=>picked.has(s.id)).length,c=d.querySelector(`.nt-class[data-g="${gi}"]`),sel=d.querySelector(`.nt-sel[data-g="${gi}"]`);
   c.checked=n===g.students.length;c.indeterminate=n>0&&n<g.students.length;sel.textContent=n&&n<g.students.length?n+' de '+g.students.length:'';});
  const n=ids.filter(i=>picked.has(i)).length;all.checked=!!ids.length&&n===ids.length;all.indeterminate=n>0&&n<ids.length;
  d.querySelector('#nt-dest-count').textContent=n+' de '+ids.length+' aluno(s) selecionado(s)';
 };
 all.addEventListener('change',()=>{ids.forEach(i=>all.checked?picked.add(i):picked.delete(i));paint();});
 d.querySelectorAll('.nt-class').forEach(c=>c.addEventListener('change',()=>{groups[Number(c.dataset.g)].students.forEach(s=>c.checked?picked.add(s.id):picked.delete(s.id));paint();}));
 boxes.forEach(b=>b.addEventListener('change',()=>{b.checked?picked.add(b.value):picked.delete(b.value);paint();}));
 const open=(gi,on)=>{const btn=d.querySelector(`.nt-toggle[data-g="${gi}"]`),list=d.querySelector('#nt-g'+gi);list.hidden=!on;btn.setAttribute('aria-expanded',String(on));btn.closest('.nt-group').classList.toggle('open',on);};
 d.querySelectorAll('.nt-toggle').forEach(b=>b.addEventListener('click',()=>open(b.dataset.g,b.getAttribute('aria-expanded')!=='true')));
 d.querySelector('#nt-search').addEventListener('input',e=>{
  const q=plain(e.target.value).trim();
  d.querySelectorAll('.nt-group').forEach((li,gi)=>{
   const byGroup=!!q&&li.dataset.name.includes(q);let any=false;
   li.querySelectorAll('.nt-students li').forEach(s=>{const hit=!q||byGroup||s.dataset.name.includes(q);s.hidden=!hit;any=any||hit;});
   li.hidden=!!q&&!any&&!byGroup;open(gi,!!q&&any&&!byGroup);
  });
 });
 paint();
 return {audience(){
  const chosen=ids.filter(i=>picked.has(i));
  if(ids.length&&chosen.length===ids.length)return {scope:'all',targets:[]};
  const full=groups.filter(g=>g.id&&g.students.every(s=>picked.has(s.id))),covered=new Set(full.flatMap(g=>g.students.map(s=>s.id)));
  const loose=chosen.filter(i=>!covered.has(i));
  if(full.length&&!loose.length)return {scope:'class',targets:full.map(g=>g.id)};
  if(!full.length)return {scope:'student',targets:loose};
  return {scope:'mix',targets:[...full.map(g=>'c:'+g.id),...loose.map(i=>'s:'+i)]};
 }};
}
async function openForm(row){
 if(!ad.data){try{ad.data=await api('/api/notices/list',{});}catch(e){toast(e.message||'Não foi possível abrir.',true);return;}}
 const o=ad.data,x=row||{title:'',body:'',link:'',kind:'comunicado',start:o.today,end:'',allowHide:true,scope:'all',targets:[],options:[]},chosen=new Set(x.targets.map(t=>t.id));
 const d=dialog('nt-form-dialog','act-form-dialog nt-form-dialog');d.setAttribute('aria-labelledby','nt-form-title');
 const checks=(list,kind)=>list.map(t=>`<label data-name="${esc(plain(t.name+' '+(t.classes||[]).join(' ')))}"><input type="checkbox" name="${kind}" value="${esc(t.id)}" ${chosen.has(t.id)?'checked':''}> ${esc(t.name)}${t.classes&&t.classes.length?`<small>${esc(t.classes.join(', '))}</small>`:''}</label>`).join('')||'<p class="micro">Nada cadastrado.</p>';
 d.innerHTML=`<h2 id="nt-form-title">${row?'Editar aviso':'Criar aviso'}</h2><form id="nt-form" class="ag-form">
 <fieldset class="nt-kinds"><legend>Tipo</legend>${Object.entries(KIND).map(([k,v])=>`<label><input type="radio" name="kind" value="${k}" ${x.kind===k?'checked':''}><span><b>${v.icon} ${v.label}</b><small>${v.help}</small></span></label>`).join('')}</fieldset>
 <div class="nt-activities" data-enroll><span>Atividade</span>${ACTIVITIES.map((a,i)=>`<button type="button" data-activity-preset="${i}">${a[0]}</button>`).join('')}</div>
 <label><span id="nt-title-label"></span><input name="title" required maxlength="120" value="${esc(x.title)}" placeholder="Ex.: Simulado no sábado"></label>
 <label>Mensagem<textarea name="body" rows="5" required maxlength="3000">${esc(x.body)}</textarea></label>
 <label>Link (opcional)<input name="link" type="url" maxlength="500" value="${esc(x.link)}" placeholder="https://"></label>
 <fieldset data-enroll class="nt-slots"><legend>Datas e horários que o aluno pode escolher</legend><div id="nt-slots"></div><button type="button" id="nt-add-slot">Adicionar data</button></fieldset>
 <div class="act-when-grid"><label>Começa em<input name="start" type="date" required value="${x.start}"></label><label><span id="nt-end-label"></span><input name="end" type="date" value="${x.end}"></label></div>
 <label class="rv-check" id="nt-hide"><input type="checkbox" name="allowHide" ${x.kind!=='lembrete'||x.allowHide?'checked':''}> O aluno pode escolher não ver de novo</label>
 ${destMarkup(o)}
 ${row?'<label class="rv-check" id="nt-resend"><input type="checkbox" name="resend"> Mostrar de novo para quem já confirmou (zera as confirmações)</label>':''}
 <p class="ag-error" id="nt-error" role="alert" hidden></p>
 <div class="ag-actions"><button type="button" id="nt-cancel">Cancelar</button><button type="button" id="nt-preview">Pré-visualizar</button><button class="ag-primary" id="nt-save">${row?'Salvar aviso':'Enviar aviso'}</button></div></form>`;
 const f=d.querySelector('#nt-form'),el=f.elements;
 // Datas da inscrição.
 const box=d.querySelector('#nt-slots');let pattern=null,touched=!!x.options.length;
 const slots=()=>[...box.children].map(r=>({id:r.dataset.id||'',day:r.querySelector('[data-f=day]').value,start:r.querySelector('[data-f=start]').value,end:r.querySelector('[data-f=end]').value,place:r.querySelector('[data-f=place]').value}));
 const addSlot=(o,count)=>{
  const r=document.createElement('div');r.className='nt-slot';r.dataset.id=o.id||'';
  r.innerHTML=`<label>Data<input type="date" data-f="day" value="${esc(o.day)}" ${count?'disabled':''}><small></small></label><label>Início<input type="time" data-f="start" value="${esc(o.start)}" ${count?'disabled':''}></label><label>Fim<input type="time" data-f="end" value="${esc(o.end)}" ${count?'disabled':''}></label><label>Local (opcional)<input data-f="place" maxlength="120" value="${esc(o.place||'')}" ${count?'disabled':''}></label>${count?`<span class="micro">${count} aluno(s) marcaram</span>`:'<button type="button" aria-label="Tirar esta data">Tirar</button>'}`;
  const day=r.querySelector('[data-f=day]'),name=()=>{r.querySelector('small').textContent=weekday(day.value);};name();day.addEventListener('change',name);
  r.querySelector('button')?.addEventListener('click',()=>{touched=true;r.remove();sync();});r.addEventListener('input',()=>{touched=true;});box.append(r);
 };
 const nextDay=(from,days)=>{let k=add(from,1);while(days&&!days.includes(new Date(k+'T12:00:00').getDay()))k=add(k,1);return k;};
 x.options.forEach(o=>addSlot(o,o.count));
 pattern=ACTIVITIES.find(a=>a[0]===x.title)||null;
 d.querySelectorAll('[data-activity-preset]').forEach(b=>b.addEventListener('click',()=>{
  pattern=ACTIVITIES[Number(b.dataset.activityPreset)];el.title.value=pattern[0];if(!el.body.value.trim())el.body.value='Escolha a data e o horário em que você vai participar.';
  if(!touched){box.replaceChildren();let k=o.today;for(let i=0;i<2;i++){k=nextDay(k,pattern[3]);addSlot({day:k,start:pattern[1],end:pattern[2]});}}
  sync();
 }));
 d.querySelector('#nt-add-slot').addEventListener('click',()=>{const all=slots(),last=all[all.length-1];touched=true;addSlot({day:nextDay(last&&last.day||o.today,pattern&&pattern[3]),start:last?last.start:pattern?pattern[1]:'',end:last?last.end:pattern?pattern[2]:'',place:last?last.place:''});sync();});
 const dest=destBind(d,o,x);
 const read=()=>({options:el.kind.value==='inscricao'?slots():[],id:row?row.id:'',kind:el.kind.value,title:el.title.value,body:el.body.value,link:el.link.value,start:el.start.value,end:el.end.value,allowHide:el.allowHide.checked,resend:!!(el.resend&&el.resend.checked),...dest.audience()});
 const sync=()=>{const once=el.kind.value==='comunicado',enrolling=el.kind.value==='inscricao';d.querySelectorAll('[data-enroll]').forEach(b=>{b.hidden=!enrolling;});d.querySelectorAll('.nt-slot input:not([data-f=place])').forEach(i=>{i.required=enrolling;});d.querySelectorAll('[data-activity-preset]').forEach(b=>b.classList.toggle('on',ACTIVITIES[Number(b.dataset.activityPreset)][0]===el.title.value));d.querySelector('#nt-title-label').textContent=enrolling?'Nome da atividade (aparece na rotina do aluno)':'Título';d.querySelector('#nt-resend')?.toggleAttribute('hidden',enrolling);d.querySelectorAll('[data-scope]').forEach(b=>{b.hidden=b.dataset.scope!==el.scope.value;});d.querySelector('#nt-hide').hidden=el.kind.value!=='lembrete';d.querySelector('#nt-end-label').textContent=once?'Termina em (opcional)':enrolling?'Inscrições até':'Fica abrindo até';el.end.required=!once;if(!once&&!el.end.value&&el.start.value)el.end.value=add(el.start.value,7);};
 let auto=!x.end;el.end.addEventListener('change',()=>{auto=false;});
 sync();f.addEventListener('change',e=>{if(e.target.name==='kind'&&el.kind.value==='comunicado'&&auto)el.end.value='';sync();});
 d.querySelector('#nt-cancel').addEventListener('click',()=>d.close());
 d.querySelector('#nt-preview').addEventListener('click',()=>{if(!f.reportValidity())return;const p=read();p.options.forEach((s,i)=>{s.id=s.id||'p'+i;});show(p,true);});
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
acts['notice-delete']=async el=>{const r=rowOf(el);if(!r||!confirm('Apagar "'+r.title+'" e as respostas dos alunos? '+(r.kind==='inscricao'?'A atividade sai da rotina de quem informou o dia. ':'')+'Não dá para desfazer.'))return;ad.data=await api('/api/notices/delete',{id:r.id});render();toast('Aviso apagado.');};
acts['notice-receipts']=async el=>receiptsWindow(await api('/api/notices/receipts',{id:el.dataset.id}));
function receiptsWindow(r){
 const en=r.kind==='inscricao',d=dialog('nt-receipts','dialog-wide nt-receipts'),read=r.rows.filter(x=>en?x.choice:x.readAt).length;d.setAttribute('aria-labelledby','nt-rc-title');
 const state=x=>en&&x.choice?['Informou o dia','done']:en&&x.hidden?['Não vai participar','warning']:!en&&x.readAt?['Confirmou','done']:x.views?['Abriu, sem confirmar','warning']:['Ainda não abriu','danger'];
 d.innerHTML=`<div class="dialog-head"><h2 id="nt-rc-title">${en?'Quem informou o dia':'Quem leu'}: ${esc(r.title)}</h2><form method="dialog"><button class="secondary">Fechar</button></form></div><p>${read} de ${r.rows.length} aluno(s) ${r.kind==='ciencia'?'deram ciência':en?'informaram o dia':'confirmaram a leitura'}.</p><div class="actions"><button type="button" class="secondary" id="nt-csv">Exportar CSV</button></div>
 <div class="table-wrap"><table><thead><tr><th>Aluno</th><th>Turma</th><th>Situação</th><th>Vezes que abriu</th>${en?'<th>Dia informado</th><th><span class="sr-only">Ações</span></th>':'<th>Confirmou em</th>'}</tr></thead><tbody>${r.rows.map(x=>`<tr><td>${esc(x.name)}</td><td>${esc(x.classes.join(', ')||'Sem turma')}</td><td>${tag(...state(x))}${x.hidden&&!en?' '+tag('Não quer ver de novo'):''}</td><td>${x.views}</td>${en?`<td>${x.choice?esc(when(x.choice)):'—'}</td><td>${x.choice?`<button type="button" class="secondary danger-text" data-cancel="${esc(x.id)}">Tirar do calendário</button>`:''}</td>`:`<td>${fmt(x.readAt)}</td>`}</tr>`).join('')}</tbody></table></div>`;
 d.querySelector('#nt-csv').addEventListener('click',()=>{
  const c=v=>{const s=String(v??'');return '"'+(/^[=+\-@]/.test(s)?"'":'')+s.replace(/"/g,'""')+'"';},lines=[['Aluno','Turma','Situação','Vezes que abriu',en?'Dia informado':'Confirmou em'].map(c).join(';')].concat(r.rows.map(x=>[x.name,x.classes.join(', '),state(x)[0],x.views,en?(x.choice?when(x.choice)+(x.choice.place?' · '+x.choice.place:''):''):x.readAt?fmt(x.readAt):''].map(c).join(';')));
  const a=document.createElement('a');a.href=URL.createObjectURL(new Blob(['﻿'+lines.join('\r\n')],{type:'text/csv;charset=utf-8'}));a.download=en?'dias-informados.csv':'leitura-do-aviso.csv';document.body.appendChild(a);a.click();setTimeout(()=>{URL.revokeObjectURL(a.href);a.remove();},500);
 });
 d.querySelectorAll('[data-cancel]').forEach(b=>b.addEventListener('click',async()=>{
  const who=r.rows.find(y=>y.id===b.dataset.cancel);if(!confirm('Tirar o dia informado por '+who.name+'? A atividade sai da rotina dele e o aviso volta a abrir para ele informar o dia.'))return;
  b.disabled=true;try{const fresh=await api('/api/notices/cancel-enrollment',{id:r.id,user:who.id});ad.data=await api('/api/notices/list',{});render();receiptsWindow(fresh);toast('Dia retirado do calendário do aluno.');}catch(e){b.disabled=false;toast(e.message||'Não foi possível cancelar.',true);}
 }));
 if(!d.open)d.showModal();
}
})();
