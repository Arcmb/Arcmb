"use strict";
// === ROTINA, QUADRO E TÉCNICAS DE ESTUDO V3.34.0 ===
// - Rotina e horários: "Editar horários" no topo e as Sugestões de rotina numa seção própria, em cards compactos.
// - Quadro semanal: compromissos, períodos livres e blocos de estudo/revisão com cores diferentes; botão "Editar horários".
// - Visão geral: "Editar horários" e as técnicas de estudo sugeridas pelo questionário do primeiro acesso.
(function(){
const toMin=t=>{const [h,m]=String(t).split(':').map(Number);return h*60+m;};
const studentScreen=()=>typeof ME!=='undefined'&&ME&&(['aluno','user','especial'].includes(ME.role)||ME._studentView);
const after=(html,block)=>typeof window.qiAfterHead==='function'?window.qiAfterHead(html,block):block+html;
function freeWeekMinutes(){return (P&&P.availability||[]).reduce((n,a)=>n+(a.status==='available'?(a.ranges||[]).reduce((m,r)=>m+toMin(r.end)-toMin(r.start),0):0),0);}
function hoursText(min){const h=Math.floor(min/60),m=min%60;return h?h+'h'+(m?' '+m+'min':''):m+'min';}

// ---------- técnicas de estudo ----------
const TIPS={
 pomodoro15:{title:'Blocos curtos com pausa (Pomodoro)',why:'Seu foco dura pouco tempo seguido. Blocos curtos e pausas marcadas rendem mais do que forçar uma hora inteira.',example:'15 minutos de Química, 3 minutos de pausa. Toda semana, aumente o bloco em 5 minutos.'},
 pomodoro25:{title:'Blocos com pausa (Pomodoro)',why:'Blocos de cerca de 25 minutos aproveitam bem o seu tempo de foco.',example:'25 minutos de Matemática e 5 de pausa. A cada 4 blocos, uma pausa de 15 minutos.'},
 deep:{title:'Blocos longos com uma meta clara',why:'Você sustenta o foco por bastante tempo: use isso para assuntos que pedem mais raciocínio.',example:'50 minutos para resolver uma lista de Física, com a meta escrita antes de começar: "10 questões de MUV".'},
 recall:{title:'Recuperação ativa (perguntas de memória)',why:'Reler dá a impressão de que você sabe. Tentar lembrar sem consultar é o que fixa o conteúdo.',example:'Depois da aula de Biologia, feche o caderno e escreva 3 perguntas sobre o assunto. Responda de memória e só então confira.'},
 spaced:{title:'Revisão espaçada',why:'Você entende na hora, mas esquece depois. Voltar ao conteúdo em dias espaçados segura a memória.',example:'Responda às mesmas perguntas de memória 1, 3 e 7 dias depois da aula. As revisões do Meu Cronograma seguem esse ritmo.'},
 firststep:{title:'Primeiro passo definido',why:'O difícil é começar. Deixar o primeiro passo pronto tira a decisão do caminho.',example:'Na véspera, anote "fazer a questão 1 da página 42" e deixe o livro aberto. Na hora, comece só por ela.'},
 worked:{title:'Exemplo resolvido e depois um parecido',why:'Você entende a teoria, mas trava nos exercícios. Ver a resolução e logo tentar um parecido sozinho cria a ponte.',example:'Estude um exercício resolvido de estequiometria. Em seguida, faça um parecido sem olhar e compare os passos.'},
 interleave:{title:'Exercícios misturados (intercalação)',why:'Você já pratica com exercícios. Misturar tipos de questão treina escolher o método certo, como na prova.',example:'Numa lista de Matemática, alterne função afim, quadrática e exponencial em vez de fazer 10 iguais seguidas.'},
 habit:{title:'Horário e lugar fixos',why:'Manter a constância fica mais fácil quando o estudo vira parte do dia, sempre no mesmo momento.',example:'Estude sempre logo depois do almoço, no mesmo lugar. Marque cada dia cumprido no Quadro semanal.'},
 start:{title:'Comece pela revisão do dia',why:'Você quase não revisa. Começar o estudo pela revisão garante que ela aconteça.',example:'Abra o Meu Cronograma, faça a revisão marcada para hoje (10 a 20 minutos) e só depois passe para o conteúdo novo.'}
};
function studyTips(h){
 h=h||{};const ids=[];const add=id=>{if(!ids.includes(id))ids.push(id);};
 if(h.focus==='15')add('pomodoro15');else if(h.focus==='25')add('pomodoro25');else if(h.focus==='40'||h.focus==='60')add('deep');
 if(h.hard==='start')add('firststep');if(h.hard==='remember'){add('recall');add('spaced');}if(h.hard==='apply')add('worked');if(h.hard==='constancy')add('habit');
 if(h.review==='reread')add('recall');if(h.review==='none')add('start');if(h.review==='exercises')add('interleave');if(h.review==='recall')add('spaced');
 return ids.slice(0,4).map(id=>({id,...TIPS[id]}));
}
window.qiStudyTips=studyTips;

// ---------- Visão geral ----------
// v3.41.0: faixa colorida da disponibilidade semanal (regra em onboarding_agenda.js).
const bandOf=min=>min&&window.qiAgenda&&typeof window.qiAgenda.bandHtml==='function'?window.qiAgenda.bandHtml(min):'';
function routineStrip(){
 const free=freeWeekMinutes();
 return `<section class="card rp-strip"><div><h2>Meus horários</h2><p class="muted">${free?`<strong>${hoursText(free)}</strong> livres por semana para estudar.`:'Você ainda não marcou horários livres para estudo.'}</p></div>${button('Editar horários','agenda-open','secondary')}${bandOf(free)}</section>`;
}
function tipsCard(){
 const h=P&&P.settings&&P.settings.studyHabits;if(!h)return '';
 const tips=studyTips(h);if(!tips.length)return '';
 return `<section class="card rp-tips"><h2>Técnicas de estudo</h2><p class="muted">Sugestões a partir do seu questionário do primeiro acesso. Use as que fizerem sentido para você.</p>
 ${tips.map(t=>`<details class="rp-tip"><summary><strong>${esc(t.title)}</strong></summary><p>${esc(t.why)}</p><p class="rp-tip-ex"><b>Exemplo:</b> ${esc(t.example)}</p></details>`).join('')}</section>`;
}
if(typeof homeView==='function'){
 const baseHome=homeView;
 homeView=function(){
  const html=baseHome.apply(this,arguments);
  if(!studentScreen()||!P||!P.settings)return html;
  return after(html,routineStrip())+tipsCard();
 };
}

// ---------- Rotina e horários ----------
const openCards=new Set();
function profileCards(presets){
 return (presets||[]).map((item,i)=>{
  const g=typeof learnerProfileInfo==='function'?learnerProfileInfo(item):{forWhom:item.description||'',why:'',attention:''};
  const rec=typeof learnerProfileRecommendation!=='undefined'&&learnerProfileRecommendation===item.id,open=openCards.has(item.id);
  const c=item.config||{},plan=typeof studyReviewPlans!=='undefined'?studyReviewPlans[c.defaultReviewPlan]||'':'';
  return `<article class="rs-card ${open?'open':''} ${rec?'recommended':''}"><button type="button" class="rs-toggle" data-act="rs-toggle" data-id="${esc(item.id)}" aria-expanded="${open}" aria-controls="rs-d-${i}">
  <span class="rs-head"><strong>${esc(item.name)}</strong>${rec?tag('Recomendado','done'):''}${item.custom?tag('Personalizado'):''}</span><span class="rs-brief">${esc(g.why||g.forWhom)}</span><span class="rs-chev" aria-hidden="true"></span></button>
  <div class="rs-details" id="rs-d-${i}"><div class="rs-inner"><p><strong>Para quem é indicada:</strong> ${esc(g.forWhom)}</p><p><strong>Como funciona:</strong> ${esc(g.why)}</p>
  <p><strong>Carga de estudo:</strong> blocos de ${c.sessionMin}–${c.sessionMax} min · até ${minutes(c.dailyMax)} por dia · meta de ${minutes(c.weeklyGoal)} por semana · ${c.reservePct}% de folga para imprevistos${plan?' · '+esc(plan):''}.</p>
  ${g.attention?`<p class="micro"><strong>Atenção:</strong> ${esc(g.attention)}</p>`:''}</div></div></article>`;
 }).join('');
}
if(typeof learnerProfileCards==='function')learnerProfileCards=profileCards;
function suggestionsSection(){
 if(typeof studyPresetPanel!=='function')return '';
 let html=studyPresetPanel();
 html=html.replace('<p class="eyebrow">CONFIGURAÇÃO OPERACIONAL</p><h2>Perfil-base de organização</h2>','<p class="eyebrow">ROTINA</p><h2>Sugestões de rotina</h2>')
  .replace('<h2>Perfil-base de organização</h2><p>Carregando perfis…</p>','<h2>Sugestões de rotina</h2><p>Carregando sugestões…</p>')
  .replace('<details open><summary>Para qual aluno cada perfil é indicado?</summary><div class="learner-profile-grid">','<p class="micro">Toque em uma sugestão para ver para quem é indicada, como funciona e a carga de estudo.</p><div class="rs-grid">')
  .replace(/<\/div><\/details><\/section>$/,'</div></section>');
 return html.replace('<section class="card learner-profile-section">','<section class="card learner-profile-section routine-suggestions" id="routine-suggestions">');
}
function agendaCard(){
 const saved=P&&P.settings&&P.settings.weekAgenda,free=freeWeekMinutes();
 return `<section class="card ag-card"><div><h2>Meus horários</h2><p class="muted">${free?`Escola, compromissos e <strong>${hoursText(free)}</strong> livres por semana para estudar.`:'Marque a escola, os compromissos e os horários livres para estudo.'}${saved?'':' Os horários abaixo continuam valendo e aparecem na agenda.'}</p></div>
 ${button('Editar horários','agenda-open','primary')}${bandOf(free)}</section>`;
}
if(typeof routineView==='function'){
 const prevRoutine=routineView;
 routineView=function(){
  // Sem o painel de perfis no topo: ele vira a seção "Sugestões de rotina", no fim da página.
  const base=typeof studyBaseRoutineView==='function'?studyBaseRoutineView():prevRoutine.apply(this,arguments);
  return after(base,agendaCard())+suggestionsSection();
 };
}
acts['rs-toggle']=el=>{
 const card=el.closest('.rs-card'),id=el.dataset.id,open=!card.classList.contains('open');
 card.classList.toggle('open',open);el.setAttribute('aria-expanded',String(open));
 if(open)openCards.add(id);else openCards.delete(id);
};

// ---------- Quadro semanal: períodos livres e "Editar horários" ----------
const FREE_TITLE='Livre para estudo';
function subtract(ranges,blocks){
 let out=ranges.slice();
 blocks.forEach(([a,b])=>{out=out.flatMap(([s,e])=>b<=s||a>=e?[[s,e]]:[...(a>s?[[s,a]]:[]),...(b<e?[[b,e]]:[])]);});
 return out;
}
// v3.38.0: a pausa entre um bloco e o próximo aparece escrita, para ficar claro que um terminou e outro vai começar.
const PAUSE='Pausa';
function pausesOn(d,fixed){
 const limit=Math.max(20,Number(P.settings&&P.settings.breakMin)||0);
 const events=[...fixed.filter(x=>x.date===d&&!x.indicated).map(x=>({s:Number(x.start),e:Number(x.end),study:false})),...(P.sessions||[]).filter(x=>x.date===d&&x.status!=='missed').map(x=>({s:Number(x.start),e:Number(x.end),study:true}))].sort((a,b)=>a.s-b.s||a.e-b.e);
 const out=[];let last=null;
 events.forEach(ev=>{if(last&&ev.s>last.e&&ev.s-last.e<=limit&&(ev.study||last.study))out.push([last.e,ev.s]);if(!last||ev.e>=last.e)last=ev;});
 return out;
}
function pauseItems(fixed){
 if(typeof week==='undefined'||!week||!P)return [];
 const out=[];
 // v3.41.0: o Quadro desenha cada período inteiro, do início ao fim (sem pedaços por hora).
 for(let i=0;i<7;i++){const d=add(week,i);pausesOn(d,fixed).forEach(([s,e])=>out.push({id:'pause-'+d+'-'+s,kind:'fixed',status:'planned',date:d,start:s,end:e,title:PAUSE+'|'+hm(s)+'–'+hm(e)}));}
 return out;
}
function freeItems(fixed){
 if(typeof week==='undefined'||!week||!P||!Array.isArray(P.availability))return [];
 const out=[];
 for(let i=0;i<7;i++){
  const d=add(week,i),day=(new Date(d+'T12:00:00').getDay()+6)%7,a=P.availability.find(x=>x.day===day);
  if(!a||a.status!=='available'||(typeof S!=='undefined'&&S&&S.serverDate&&d<S.serverDate))continue; // dias que já passaram não mostram tempo livre
  const busy=[...pausesOn(d,fixed).map(([start,end])=>({start,end})),...fixed.filter(x=>x.date===d&&!x.indicated),...(P.sessions||[]).filter(x=>x.date===d&&x.status!=='missed')].map(x=>[Number(x.start),Number(x.end)]);
  subtract((a.ranges||[]).map(r=>[toMin(r.start),toMin(r.end)]),busy).filter(([s,e])=>e-s>=15)
   .forEach(([s,e],k)=>{
    const item={id:'free-'+d+'-'+k,kind:'fixed',date:d,status:'planned'};
    if(typeof mode!=='undefined'&&mode==='list'){out.push({...item,start:s,end:e,title:FREE_TITLE});return;}
    // v3.41.0: na grade, um bloco só, do início ao fim.
    out.push({...item,start:s,end:e,title:FREE_TITLE+'|'+hm(s)+'–'+hm(e)});
   });
 }
 return out;
}
if(typeof calendarView==='function'){
 const prevCalendar=calendarView;
 calendarView=function(){
  if(typeof calendar==='undefined'||!Array.isArray(calendar)||!P)return prevCalendar.apply(this,arguments);
  const saved=calendar;let html;
  calendar=saved.concat(freeItems(saved),pauseItems(saved));
  try{html=prevCalendar.apply(this,arguments);}finally{calendar=saved;}
  html=html.replace(/<div class="grid-event fixed">[^<]*<br>Pausa\|([^<]*)<\/div>/g,'<div class="grid-event pause">'+PAUSE+' · $1</div>')
   .replace(/<div class="item fixed-row">(<div class="time">(?:(?!<\/div>).)*<\/div><div class="item-main"><strong>Pausa)\|[^<]*<\/strong>/g,'<div class="item pause-row">$1</strong>');
  html=html.replace(/<div class="grid-event fixed">[^<]*<br>Livre para estudo\|([^<]*)<\/div>/g,(_,range)=>range==='+'?'<div class="grid-event free-time cont" aria-hidden="true"></div>':'<div class="grid-event free-time">'+range+'<br>'+FREE_TITLE+'</div>')
   .replace(/<div class="item fixed-row">(<div class="time">(?:(?!<\/div>).)*<\/div><div class="item-main"><strong>Livre para estudo<\/strong>)/g,'<div class="item free-row">$1');
  const legend='<p class="cal-legend" aria-label="Legenda"><span class="lg fixed">Compromisso</span><span class="lg free">Livre para estudo</span><span class="lg pause">Pausa</span><span class="lg study">Estudo</span><span class="lg review">Revisão</span><span class="lg done">Concluído</span></p>';
  html=html.replace(/(<button[^>]*data-act="generate"[^>]*>[^<]*<\/button>)/,'$1'+button('Editar horários','agenda-open','secondary'));
  html=html.replace(/(<button[^>]*data-act="print"[^>]*>[^<]*<\/button><\/div>)/,'$1'+legend);
  return html;
 };
}

// ---------- "Quero revisar um conteúdo" nas páginas de Revisões (v3.36.1) ----------
const REVIEW_VIEWS=['reviews','review-table'];
function reviewButton(){
 if(typeof view==='undefined'||!REVIEW_VIEWS.includes(view)||!P)return;
 const main=document.getElementById('main');if(!main||main.querySelector('.rv-add'))return;
 const head=main.querySelector('.page-head');if(!head)return;
 let actions=head.querySelector('.actions');
 if(!actions){actions=document.createElement('div');actions.className='actions';head.appendChild(actions);}
 const b=document.createElement('button');b.type='button';b.className='primary rv-add';b.dataset.act='review-request';b.textContent='Quero revisar um conteúdo';
 actions.prepend(b);
}
function reviewDialog(){
 let d=document.getElementById('rv-dialog');
 if(d)return d;
 d=document.createElement('dialog');d.id='rv-dialog';d.className='ag-dialog rv-dialog';d.setAttribute('aria-labelledby','rv-title');
 document.body.appendChild(d);
 d.addEventListener('input',e=>e.stopPropagation());
 return d;
}
acts['review-request']=()=>{
 const d=reviewDialog(),subjects=(P.subjects||[]).filter(x=>x.active&&x.kind==='study').map(x=>x.name).sort((a,b)=>a.localeCompare(b,'pt-BR'));
 const today=S.serverDate,tomorrow=add(today,1);
 d.innerHTML=`<h2 id="rv-title">Quero revisar um conteúdo</h2><p class="micro">O conteúdo entra nas suas revisões na data escolhida, com teoria e exercícios, e segue o ritmo das revisões (depois de 1, 7 e 30 dias).</p>
 <form id="rv-form" class="ag-form">
 <label>Disciplina<select name="discipline">${subjects.map(n=>`<option>${esc(n)}</option>`).join('')}<option value="__other">Outra disciplina…</option></select></label>
 <label class="rv-other" hidden>Nome da disciplina<input name="other" maxlength="150" placeholder="Ex.: Espanhol"></label>
 <label>Conteúdo<input name="title" required maxlength="300" placeholder="Ex.: Equilíbrio químico"></label>
 <fieldset class="rv-when"><legend>Quando revisar?</legend>
 <label><input type="radio" name="when" value="${today}" checked> Hoje</label><label><input type="radio" name="when" value="${tomorrow}"> Amanhã</label>
 <label><input type="radio" name="when" value="pick"> Escolher data <input type="date" name="date" min="${today}" value="${tomorrow}"></label></fieldset>
 <label class="rv-check"><input type="checkbox" name="schedule" checked> Colocar no Quadro semanal agora</label>
 <p class="ag-error" id="rv-error" role="alert" hidden></p>
 <div class="ag-actions"><button type="button" id="rv-cancel">Cancelar</button><button class="ag-primary" id="rv-save">Incluir revisão</button></div></form>`;
 const f=d.querySelector('#rv-form'),other=d.querySelector('.rv-other');
 if(!subjects.length){f.discipline.value='__other';other.hidden=false;}
 f.discipline.addEventListener('change',()=>{other.hidden=f.discipline.value!=='__other';if(!other.hidden)f.other.focus();});
 d.querySelector('#rv-cancel').addEventListener('click',()=>d.close());
 f.addEventListener('submit',async ev=>{
  ev.preventDefault();ev.stopPropagation();
  const err=d.querySelector('#rv-error'),btn=d.querySelector('#rv-save');err.hidden=true;
  const discipline=f.discipline.value==='__other'?f.other.value.trim():f.discipline.value,title=f.title.value.trim();
  const when=f.when.value==='pick'?f.date.value:f.when.value;
  if(!discipline){err.textContent='Informe a disciplina.';err.hidden=false;return;}
  btn.disabled=true;btn.textContent='Incluindo…';
  try{
   let r=await api('/api/action',{user:target,version:S.version,op:'review_request',data:{discipline,title,date:when}});S=r;P=r.profile;
   if(f.schedule.checked&&typeof weekOf==='function'){
    const wk=weekOf(when);
    try{r=await api('/api/action',{user:target,version:S.version,op:'generate',data:{week:wk}});S=r;P=r.profile;}catch(_){}
    try{if(typeof loadCalendar==='function')await loadCalendar();}catch(_){}
   }
   d.close();render();
   const [y,m,dd]=when.split('-');toast(`Revisão de ${title} marcada para ${when===today?'hoje':dd+'/'+m}.`);
  }catch(e){err.textContent=e.message||'Não foi possível incluir.';err.hidden=false;btn.disabled=false;btn.textContent='Incluir revisão';}
 },true);
 d.showModal();f.title.focus();
};
if(typeof render==='function'){const baseRv=render;render=function(){const out=baseRv.apply(this,arguments);setTimeout(reviewButton,0);return out;};}
new MutationObserver(()=>{clearTimeout(window.__rvBtn);window.__rvBtn=setTimeout(reviewButton,60);}).observe(document.documentElement,{childList:true,subtree:true});

})();
