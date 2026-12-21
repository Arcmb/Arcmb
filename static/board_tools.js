// Meu Cronograma v3.43.0: Quadro semanal
// 1) Horas de estudo planejadas na semana, com o nível (Insuficiente, Moderado, Dentro do padrão), para o aluno e a gestão.
// 2) Pendências em horas, não em minutos.
// 3) A coordenação e o Master, no quadro de um aluno, clicam num compromisso (Escola, Trabalho…) para mudar o horário:
//    "Só neste dia" (na semana seguinte volta o horário de sempre) ou "Sempre" (horário fixo). Servidor: fixed_adjust.py.
(function(){
// Mesmas faixas de STUDY em performance_levels.py.
const LEVELS=[['insuficiente','Insuficiente','danger',1200],['moderado','Moderado','warning',1800],['padrao','Dentro do padrão','done',Infinity]];
const fmtH=m=>{m=Math.max(0,Math.round(Number(m)||0));const h=Math.floor(m/60),r=m%60;return h+'h'+(r?String(r).padStart(2,'0'):'');};
const toMin=t=>{const [h,m]=String(t||'0:0').split(':').map(Number);return h*60+(m||0);};
const iso=br=>{const m=/^(\d\d)\/(\d\d)\/(\d{4})$/.exec(br||'');return m?`${m[3]}-${m[2]}-${m[1]}`:'';};
const weekday=d=>(new Date(d+'T12:00:00').getDay()+6)%7;
function realUser(){try{if(typeof ME!=='undefined'&&ME&&ME._studentView&&typeof svRealUser==='function')return svRealUser();}catch(_){}return typeof ME!=='undefined'?ME:null;}
// Gestão no quadro de um aluno: pelo "ver como aluno" ou pelo "Abrir quadro" da lista de alunos (target de outra conta).
const managerOnStudent=()=>{const u=realUser();return !!(u&&['master','coordenador'].includes(u.role)&&ME&&(ME._studentView||(typeof target!=='undefined'&&target&&target!==u.id)));};

// ---------- 1) Horas de estudo da semana ----------
function weekStudy(){
 const end=add(week,6),list=(P.sessions||[]).filter(x=>x.date>=week&&x.date<=end&&(x.kind==='study'||x.kind==='review'));
 const minutes=list.filter(x=>x.status!=='missed').reduce((t,x)=>t+Math.max(0,x.end-x.start),0);
 const goals=(P.subjects||[]).filter(x=>x.active&&x.kind==='study').reduce((t,x)=>t+(Number(x.weeklyMin)||0),0);
 return {planned:list.length>0,minutes,goals,level:LEVELS.find(l=>minutes<l[3])};
}
function hoursCard(){
 const w=weekStudy(),own=!managerOnStudent();
 const legend='<p class="micro wk-legend">Insuficiente: menos de 20h de estudo por semana · Moderado: de 20h a 30h · Dentro do padrão: 30h ou mais.</p>';
 if(!w.planned)return `<section class="card wk-hours wk-none" aria-label="Horas de estudo da semana"><div class="wk-main"><span class="wk-label">Estudo planejado nesta semana</span><strong class="wk-num">—</strong>${tag('Sem plano nesta semana')}</div><p>${own?'Use <strong>Gerar / recalcular</strong> para montar os estudos da semana.':'O aluno ainda não tem estudos planejados nesta semana. Use <strong>Gerar / recalcular</strong> para montar.'}</p>${legend}</section>`;
 const [key,label,cls]=w.level,pct=Math.min(100,Math.round(w.minutes/2400*100));
 const tip=key==='insuficiente'?(own?'Para estudar mais, libere horários em <strong>Editar horários</strong> ou ajuste as metas em Disciplinas e metas.':'Abaixo do esperado: confira os horários livres e as metas do aluno.'):key==='moderado'?'Perto do esperado. Mais alguns horários livres levam ao padrão.':'Dentro do esperado para a preparação.';
 return `<section class="card wk-hours wk-${key}" aria-label="Horas de estudo da semana"><div class="wk-main"><span class="wk-label">Estudo planejado nesta semana</span><strong class="wk-num">${fmtH(w.minutes)}</strong>${tag(label,cls)}${w.goals?`<span class="wk-goal">Metas das disciplinas: <strong>${fmtH(w.goals)}</strong></span>`:''}</div>
 <div class="wk-bar" role="img" aria-label="${fmtH(w.minutes)} de estudo; o padrão começa em 30h"><span class="wk-fill" data-w="${pct}"></span><i class="wk-mark wk-m20" title="20h"></i><i class="wk-mark wk-m30" title="30h"></i></div>
 <div class="wk-scale" aria-hidden="true"><span>0h</span><span class="wk-s20">20h</span><span class="wk-s30">30h</span><span>40h</span></div>
 <p>${tip}</p>${legend}</section>`;
}
new MutationObserver(()=>document.querySelectorAll('.wk-fill[data-w]:not([data-set])').forEach(x=>{x.dataset.set='1';x.style.width=x.dataset.w+'%';})).observe(document.documentElement,{childList:true,subtree:true});

// ---------- 3) Compromisso editável pela gestão ----------
const PEN='<span class="fx-pen" aria-hidden="true">✏️</span>';
function editable(html){
 html=html.replace(/<div class="grid-event fixed">([^<]*)<br>([^<]*)<\/div>/g,(_,time,title)=>`<button type="button" class="grid-event fixed fx-edit" data-act="fx-edit" title="Editar o horário deste compromisso"><span class="fx-text">${time}<br>${title}</span>${PEN}<span class="sr-only"> · editar horário</span></button>`);
 return html.replace(/<div class="item fixed-row">(<div class="time">(\d\d:\d\d)–(\d\d:\d\d)<small>([\d/]+)<\/small><\/div><div class="item-main">)/g,(_,a,s,e,d)=>`<div class="item fixed-row fx-row">${a}<button type="button" class="secondary fx-list-edit" data-act="fx-edit" data-date="${iso(d)}" data-s="${toMin(s)}" data-e="${toMin(e)}">✏️ Editar horário</button>`);
}
function itemFrom(el){
 const slot=el.closest('.tl-slot'),day=el.closest('.tl-day');
 const date=el.dataset.date||(day&&day.dataset.date),s=Number(el.dataset.s||(slot&&slot.dataset.s)),e=Number(el.dataset.e||(slot&&slot.dataset.e));
 const title=(el.closest('.item')?.querySelector('.item-main strong')?.textContent||el.querySelector('.fx-text')?.innerHTML.split('<br>')[1]?.replace(/<[^>]*>.*$/,'')||'').trim();
 const found=(calendar||[]).filter(x=>x.date===date&&x.start===s&&x.end===e&&x.kind==='fixed'&&!x.enrollment);
 return found.find(x=>esc(x.title).trim()===title||x.title.trim()===title)||found[0];
}
function dialog(){
 let d=document.getElementById('fx-dialog');
 if(!d){d=document.createElement('dialog');d.id='fx-dialog';d.className='ag-dialog fx-dialog';d.setAttribute('aria-labelledby','fx-title');document.body.appendChild(d);}
 return d;
}
function openEditor(el){
 const x=itemFrom(el);if(!x)return toast('Não encontrei esse compromisso. Atualize a página.',true);
 const exc=(P.exceptions||[]).find(y=>y.id===x.id),f=exc?null:(P.fixed||[]).find(y=>y.id===x.id);
 if(!exc&&!f)return toast('Não encontrei esse compromisso. Atualize a página.',true);
 const src=exc||f,date=x.date,wd=weekday(date),dayName=days[wd],when=`${dayName}, ${br(date)}`;
 const recurring=!!f&&f.recurrence!=='once',others=recurring?f.days.filter(k=>k!==wd).map(k=>days[k].toLowerCase()):[];
 const original=exc&&exc.replaces?`${exc.replaces.start}–${exc.replaces.end}`:'';
 const d=dialog();
 d.innerHTML=`<p class="act-kicker">Compromisso do aluno</p><h2 id="fx-title">${esc(src.title)}</h2><p class="micro">${when}</p>
 <form class="ag-form" id="fx-form" novalidate>
  <div class="form-grid"><label>Início<input type="time" name="start" value="${esc(src.start)}" required></label><label>Fim<input type="time" name="end" value="${esc(src.end)}" required></label></div>
  ${recurring?`<fieldset class="fx-scope"><legend>Essa mudança vale para:</legend>
   <label class="fx-opt"><input type="radio" name="scope" value="day"><span><strong>Só neste dia (${br(date)})</strong><small>Na semana seguinte volta o horário de sempre (${esc(f.start)}–${esc(f.end)}).</small></span></label>
   <label class="fx-opt"><input type="radio" name="scope" value="always"><span><strong>Sempre: horário fixo</strong><small>Vale toda ${dayName.toLowerCase()}${dayName==='Sábado'||dayName==='Domingo'?'':'-feira'}, a partir de agora.</small></span></label>
   ${others.length?`<label class="fx-all" hidden><input type="checkbox" name="allDays"> <span>Mudar também nos outros dias deste compromisso (${esc(others.join(', '))})</span></label>`:''}
  </fieldset>`:exc&&exc.replaces?`<p class="fx-info">Ajuste só deste dia. O horário de sempre é ${esc(original)}.</p>`:''}
  <p class="form-error" id="fx-error" role="alert" hidden></p>
  <div class="ag-actions">${exc&&exc.replaces?'<button type="button" id="fx-restore" class="fx-restore">Voltar ao horário de sempre</button>':''}<button type="button" id="fx-cancel">Cancelar</button><button class="ag-primary" id="fx-save">Salvar horário</button></div>
 </form>`;
 const form=d.querySelector('#fx-form'),err=d.querySelector('#fx-error'),all=d.querySelector('.fx-all');
 const fail=m=>{err.textContent=m;err.hidden=false;};
 form.addEventListener('change',()=>{if(all)all.hidden=form.scope.value!=='always';err.hidden=true;});
 d.querySelector('#fx-cancel').addEventListener('click',()=>d.close());
 d.querySelector('#fx-restore')?.addEventListener('click',async e=>{e.target.disabled=true;try{await save('delete',{collection:'exceptions',id:exc.id});d.close();toast('O horário de sempre voltou para '+br(date)+'.');}catch(x){e.target.disabled=false;fail(x.message);}});
 form.addEventListener('submit',async e=>{
  e.preventDefault();const start=form.start.value,end=form.end.value;
  if(!start||!end)return fail('Informe o início e o fim.');
  if(toMin(end)<=toMin(start))return fail('O fim precisa ser depois do início.');
  const scope=recurring?form.scope.value:'';
  if(recurring&&!scope)return fail('Escolha se a mudança vale só neste dia ou sempre.');
  const b=d.querySelector('#fx-save');b.disabled=true;b.textContent='Salvando…';
  try{await save('fixed_adjust',{id:src.id,date,start,end,scope,allDays:!!(form.allDays&&form.allDays.checked&&scope==='always')});d.close();
   toast(scope==='day'?'Horário alterado só em '+br(date)+'.':scope==='always'?'Horário fixo alterado.':'Horário alterado.');}
  catch(x){b.disabled=false;b.textContent='Salvar horário';fail(x.message||'Não foi possível salvar.');}
 });
 d.showModal();form.start.focus();
}
acts['fx-edit']=el=>openEditor(el);

// ---------- Quadro ----------
if(typeof calendarView==='function'){
 const prev=calendarView;
 calendarView=function(){
  let html=prev.apply(this,arguments);
  if(typeof P==='undefined'||!P)return html;
  // Antes do cartão com a escolha da semana (outros módulos mudam o começo dele, por isso a âncora é o campo).
  const top=html.lastIndexOf('<div class="card">',html.indexOf('id="week-input"'));
  const extra=hoursCard()+(managerOnStudent()?'<p class="fx-hint"><span aria-hidden="true">✏️</span> Para mudar o horário de um compromisso do aluno (Escola, Trabalho…), clique nele no quadro.</p>':'');
  if(top>=0)html=html.slice(0,top)+extra+html.slice(top);
  // 2) Pendências em horas.
  const k=html.indexOf('<h2>Pendências e limites</h2>');
  if(k>=0)html=html.slice(0,k)+html.slice(k).replace(/(\d+) min\b/g,(_,m)=>fmtH(m));
  if(managerOnStudent()){
   html=editable(html);
  }
  return html;
 };
}
})();
