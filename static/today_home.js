'use strict';
// v3.27.0: a Visão geral do aluno abre respondendo "o que eu faço hoje?".
// - Semana ainda não montada: os 3 passos (horários, disciplinas, gerar a semana) no lugar
//   dos contadores zerados e do cartão de boas-vindas.
// - Semana montada: os blocos de hoje (com "Registrar resultado"), as revisões do dia e,
//   sem nada hoje, a próxima atividade.
(function(){
 if(typeof homeView!=='function')return;
 const baseHome=homeView;

 function todayLabel(day){
  const text=date(day).toLocaleDateString('pt-BR',{weekday:'long',day:'numeric',month:'long'});
  return text.charAt(0).toUpperCase()+text.slice(1);
 }
 function weekdayShort(day){
  return date(day).toLocaleDateString('pt-BR',{weekday:'long'});
 }
 function setupState(){
  const current=weekOf(S.serverDate),end=add(current,6);
  return {
   hours:!(P.availability||[]).every(x=>x.status==='unknown'),
   subjects:(P.subjects||[]).some(x=>x.active!==false),
   week:(P.sessions||[]).some(x=>x.kind!=='fixed'&&x.date>=current&&x.date<=end),
  };
 }
 function stepsHtml(state){
  const steps=[
   ['hours','Informe seus horários livres','Diga quando você tem aula, trabalho e tempo livre. Tempo não informado não é usado para estudo.','routine','Informar horários'],
   ['subjects','Cadastre suas disciplinas','Escolha o que vai estudar e quanto tempo por semana para cada disciplina.','subjects','Cadastrar disciplinas'],
   ['week','Gere sua semana','Com os horários e as disciplinas, o sistema distribui os estudos e as revisões na semana.','calendar','Gerar minha semana'],
  ];
  const next=steps.find(([key])=>!state[key]);
  const list=steps.map(([key,title,text],i)=>{
   const done=state[key],current=next&&next[0]===key;
   return `<li class="today-step ${done?'is-done':''} ${current?'is-current':''}"><span class="today-step-mark" aria-hidden="true">${done?'✓':i+1}</span><div><strong>${esc(title)}</strong>${done?' <span class="sr-only">(feito)</span>':''}<p>${esc(text)}</p></div></li>`;
  }).join('');
  const action=next?button(next[4],'today-go','primary',`data-view="${next[3]}"`):'';
  return `<h2>Vamos montar sua semana</h2><p>Faltam ${steps.filter(([key])=>!state[key]).length} passo(s) para o sistema organizar seus estudos.</p><ol class="today-steps">${list}</ol><div class="actions">${action}</div>`;
 }
 function sessionRow(x){
  const canRegister=x.status==='planned';
  return `<li class="today-session status-${esc(x.status)}"><div class="today-time">${hm(x.start)}–${hm(x.end)}</div><div class="today-what"><strong>${esc(x.title)}</strong><p>${tag(names[x.kind]||x.kind,x.kind)} ${tag(names[x.status]||x.status,x.status)}</p></div>${canRegister?`<div class="today-act">${button('Registrar resultado','feedback','primary',`data-id="${esc(x.id)}"`)}</div>`:''}</li>`;
 }
 function todayHtml(){
  const today=S.serverDate,state=setupState();
  const due=(P.contents||[]).filter(x=>x.status==='studied'&&!x.paused&&x.nextDue&&x.nextDue<=today);
  const reviews=due.length?`<div class="today-reviews"><p><strong>${due.length} revisão(ões)</strong> para hoje ou atrasada(s).</p>${button('Ver revisões','today-go','secondary','data-view="review-table"')}</div>`:'';
  let body;
  if(!state.week){
   body=stepsHtml(state);
  }else{
   const sessions=(P.sessions||[]).filter(x=>x.date===today&&x.kind!=='fixed').sort((a,b)=>a.start-b.start);
   const finished=sessions.filter(x=>x.status==='done'||x.status==='partial').length;
   if(sessions.length){
    body=`<h2>${esc(todayLabel(today))}</h2><p>${finished} de ${sessions.length} bloco(s) de hoje registrado(s).</p><ol class="today-sessions">${sessions.map(sessionRow).join('')}</ol>`;
   }else{
    const next=(P.sessions||[]).filter(x=>x.kind!=='fixed'&&x.status==='planned'&&x.date>today).sort((a,b)=>a.date.localeCompare(b.date)||a.start-b.start)[0];
    body=`<h2>${esc(todayLabel(today))}</h2><p>Nenhum estudo planejado para hoje.</p>`+(next?`<p class="today-next">Próximo: <strong>${esc(weekdayShort(next.date))}, ${hm(next.start)}</strong> · ${esc(next.title)}</p>`:'');
   }
   body+=`<div class="actions">${button('Ver minha semana','today-go','secondary','data-view="calendar"')}${button('Registrar conteúdo','new-content','secondary')}</div>`;
  }
  return `<section class="card today-card" aria-labelledby="today-title"><p class="eyebrow" id="today-title">HOJE</p>${body}${reviews}</section>`;
 }

 homeView=function(){
  const html=baseHome();
  if(typeof managementDashboardAllowed==='function'&&managementDashboardAllowed())return html;
  if(typeof P==='undefined'||!P||!S)return html;
  const state=setupState();
  let out=html;
  // O cartão de boas-vindas repetia o que o bloco Hoje mostra; sem a semana montada, os contadores
  // zerados também saem (os passos dizem o que fazer).
  out=out.replace(/<div class="card hero">[\s\S]*?<div class="actions">[\s\S]*?<\/div><\/div>/,'');
  if(!state.week){
   out=out.replace(/<div class="stats">(?:<div class="stat">[\s\S]*?<\/div>){4}<\/div>/,'');
  }
  const block=todayHtml();
  // Sempre logo depois do cabeçalho da página (v3.32.0: antes ia para o primeiro "stats", que podia
  // estar dentro do cartão "Média do ano anterior").
  // Logo depois do cabeçalho da página: <div class="page-head"><div>…</div><div class="actions">…</div></div>
  const start=out.indexOf('<div class="page-head">'),actions=start>=0?out.indexOf('<div class="actions">',start):-1;
  const end=actions>=0?out.indexOf('</div></div>',actions):-1;
  return end>=0?out.slice(0,end+12)+block+out.slice(end+12):block+out;
 };

 acts['today-go']=el=>{view=el.dataset.view||'home';render();window.scrollTo(0,0);};

 // Quadro semanal sem nenhum estudo na semana em exibição: diz o que falta, em vez da grade vazia sozinha.
 function afterHead(html,block){
  const start=html.indexOf('<div class="page-head">'),actions=start>=0?html.indexOf('<div class="actions">',start):-1;
  const end=actions>=0?html.indexOf('</div></div>',actions):-1;
  return end>=0?html.slice(0,end+12)+block+html.slice(end+12):block+html;
 }
 if(typeof calendarView==='function'){
  const baseCalendar=calendarView;
  calendarView=function(){
   const html=baseCalendar();
   if(typeof P==='undefined'||!P||typeof week==='undefined')return html;
   const empty=!(P.sessions||[]).some(x=>x.kind!=='fixed'&&x.date>=week&&x.date<=add(week,6));
   if(!empty)return html;
   const state=setupState();
   const missing=[!state.hours&&['routine','Informar horários','seus horários livres'],!state.subjects&&['subjects','Cadastrar disciplinas','suas disciplinas']].filter(Boolean);
   const text=missing.length
    ?`Para montar a semana, falta informar ${missing.map(x=>x[2]).join(' e ')}.`
    :'Seus horários e disciplinas estão prontos. Clique em <strong>Gerar / recalcular</strong> para distribuir os estudos e as revisões nesta semana.';
   const buttons=missing.map(([v,label])=>button(label,'today-go','primary',`data-view="${v}"`)).join('');
   return afterHead(html,`<section class="card calendar-empty" role="status"><h2>Esta semana ainda está vazia</h2><p>${text}</p>${buttons?`<div class="actions">${buttons}</div>`:''}</section>`);
  };
 }
})();
