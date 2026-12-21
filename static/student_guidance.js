'use strict';
// === LEARNER GUIDANCE AND PRIORITY V1 ===
let learnerSubjectOrder=localStorage.getItem('meucronograma:subject-order')||'priority';
let learnerProfileRecommendation=localStorage.getItem('meucronograma:profile-recommendation:'+String(typeof target!=='undefined'?target:''))||'';

const learnerProfileGuidance={
 'builtin:guided':{forWhom:'Aluno iniciante, irregular ou que ainda depende de orientação para começar e concluir as tarefas.',why:'Blocos curtos, mais previsibilidade, revisões frequentes e carga diária moderada.',attention:'Não é necessário manter este perfil quando o aluno já executa a rotina com autonomia.'},
 'builtin:restart':{forWhom:'Aluno que ficou um período sem estudar, está sobrecarregado ou precisa reconstruir o hábito sem uma carga inicial alta.',why:'Começa com pouca carga, maior reserva para imprevistos e progressão conservadora.',attention:'Perfil de transição; deve ser revisto quando a regularidade melhorar.'},
 'builtin:strategy':{forWhom:'Aluno que já estuda, mas ainda precisa organizar melhor teoria, exercícios, revisões e acompanhamento semanal.',why:'Equilibra compreensão, prática e controle da execução.',attention:'É o perfil geral mais indicado quando ainda não há evidências suficientes para uma configuração mais específica.'},
 'builtin:autonomous':{forWhom:'Aluno regular, responsável pelos próprios registros e capaz de sustentar blocos maiores com pouca supervisão.',why:'Permite blocos mais longos, maior prática independente e menor intervenção externa.',attention:'Não é indicado quando há muitos blocos não realizados ou dificuldade para iniciar.'},
 'builtin:exam':{forWhom:'Aluno em período temporário de prova, simulado, ENEM ou vestibular nas próximas semanas.',why:'Aumenta a prática de recuperação e prioriza exercícios e correção.',attention:'Deve ser usado por período limitado; não é uma rotina permanente.'},
 'builtin:short':{forWhom:'Aluno com escola integral, trabalho, cursos ou pouca disponibilidade diária.',why:'Usa sessões objetivas e aproveita janelas menores, sem tentar preencher todo o dia.',attention:'A meta precisa ser compatível com o tempo real; não deve acumular carga inviável.'},
 'builtin:math':{forWhom:'Aluno que precisa dar prioridade especial a Matemática e Exatas ou que apresenta dificuldade recorrente nessas áreas.',why:'Prioriza resolução progressiva, correção dos erros e prática frequente, mantendo teoria e exercícios separados.',attention:'As demais disciplinas continuam ativas; o foco em Exatas não deve eliminá-las.'}
};

function learnerSuggestedPriority(subject){
 const importance=Math.max(1,Math.min(5,Number(subject?.importance||3)));
 const difficulty=Math.max(1,Math.min(5,Number(subject?.difficulty||3)));
 const score=.60*importance+.40*difficulty;
 return score>=4.5?1:score>=3.5?2:score>=2.5?3:score>=1.5?4:5;
}
function learnerEffectivePriority(subject){return subject?.priorityManual?Number(subject.priority||3):learnerSuggestedPriority(subject);}
function learnerPriorityName(value){return ({1:'Prioridade máxima',2:'Alta',3:'Regular',4:'Baixa',5:'Mínima'})[Number(value)]||'Regular';}

subjectForm=function(id){
 const found=P.subjects.find(x=>x.id===id);
 const x=found||{name:'',kind:'study',action:'Estudar e praticar',weeklyMin:120,difficulty:3,importance:3,priority:3,priorityManual:false,examDate:'',active:true,reviewPlan:P.settings.defaultReviewPlan||'both',theoryReviewMin:P.settings.defaultTheoryMin||10,exerciseReviewMin:P.settings.defaultExerciseMin||20,preferredReviewDay:-1};
 const suggested=learnerSuggestedPriority(x);
 const mode=x.priorityManual?'manual':'automatic';
 modalForm(id?'Editar disciplina ou ação':'Nova disciplina ou ação',`<div class="form-grid">${input('Nome','name',x.name,'text','required maxlength="150"')}${select('Tipo','kind',x.kind,[['study','Disciplina / estudo'],['personal','Ação pessoal']])}${input('Ação exibida no quadro','action',x.action,'text','maxlength="300"')}${input('Meta semanal (min)','weeklyMin',x.weeklyMin,'number','min="0" max="3000" required')}${select('Definição da prioridade','priorityMode',mode,[['automatic','Automática — calcular por importância e dificuldade'],['manual','Manual — definida pelo aluno']])}${select('Prioridade','priority',x.priorityManual?(x.priority||3):suggested,studyPriorityOptions)}${select('Dificuldade percebida','difficulty',x.difficulty,[1,2,3,4,5].map(n=>[n,n+' / 5']))}${select('Importância','importance',x.importance,[1,2,3,4,5].map(n=>[n,n+' / 5']))}${input('Data de avaliação ou prazo','examDate',x.examDate,'date')}${select('Plano padrão de revisão','reviewPlan',x.reviewPlan||'both',studyReviewPlanOptions)}${input('Tempo de teoria (min)','theoryReviewMin',x.theoryReviewMin||10,'number','min="5" max="180" required')}${input('Tempo de exercícios (min)','exerciseReviewMin',x.exerciseReviewMin||20,'number','min="5" max="240" required')}${select('Dia preferencial para revisar','preferredReviewDay',x.preferredReviewDay??-1,studyDayOptions)}${check('Meta ativa','active',x.active)}</div><div class="notice"><strong>Prioridade sugerida atualmente: ${suggested} — ${learnerPriorityName(suggested)}</strong><p>O cálculo usa 60% da importância e 40% da dificuldade percebida. No modo manual, a escolha do aluno prevalece. Revisões vencidas, prazos e erros recorrentes ainda refinam o encaixe.</p></div>`,async(f,d)=>{const automatic=d.priorityMode==='automatic';const calculated=learnerSuggestedPriority({difficulty:+d.difficulty,importance:+d.importance});const payload={...d,...(id?{id}:{}),weeklyMin:+d.weeklyMin,priority:automatic?calculated:+d.priority,priorityManual:!automatic,difficulty:+d.difficulty,importance:+d.importance,theoryReviewMin:+d.theoryReviewMin,exerciseReviewMin:+d.exerciseReviewMin,preferredReviewDay:+d.preferredReviewDay,active:f.elements.active.checked};delete payload.priorityMode;await save('subject',payload);});
};

function learnerSortSubjects(list){
 const items=list.slice();
 const alpha=(a,b)=>String(a.name||'').localeCompare(String(b.name||''),'pt-BR',{sensitivity:'base'});
 if(learnerSubjectOrder==='alphabetical')return items.sort(alpha);
 if(learnerSubjectOrder==='importance')return items.sort((a,b)=>Number(b.importance||3)-Number(a.importance||3)||learnerEffectivePriority(a)-learnerEffectivePriority(b)||alpha(a,b));
 if(learnerSubjectOrder==='difficulty')return items.sort((a,b)=>Number(b.difficulty||3)-Number(a.difficulty||3)||learnerEffectivePriority(a)-learnerEffectivePriority(b)||alpha(a,b));
 return items.sort((a,b)=>learnerEffectivePriority(a)-learnerEffectivePriority(b)||Number(b.importance||3)-Number(a.importance||3)||Number(b.difficulty||3)-Number(a.difficulty||3)||alpha(a,b));
}
subjectsView=function(){
 const ordered=learnerSortSubjects(P.subjects||[]);
 const controls=`<section class="card subject-order-card"><div class="page-head"><div><h2>Ordenação das disciplinas</h2><p>A prioridade automática considera importância e dificuldade. O aluno também pode definir manualmente a prioridade de cada disciplina.</p></div><label>Exibir por<select id="learner-subject-order"><option value="priority" ${learnerSubjectOrder==='priority'?'selected':''}>Prioridade</option><option value="importance" ${learnerSubjectOrder==='importance'?'selected':''}>Maior importância</option><option value="difficulty" ${learnerSubjectOrder==='difficulty'?'selected':''}>Maior dificuldade</option><option value="alphabetical" ${learnerSubjectOrder==='alphabetical'?'selected':''}>Ordem alfabética</option></select></label></div></section>`;
 const rows=items(ordered.map(x=>{const priority=learnerEffectivePriority(x);const mode=x.priorityManual?'definida pelo aluno':'calculada automaticamente';return `<div class="item subject-priority-row"><div class="item-main"><strong>${esc(x.name)} ${tag(x.active?'Ativa':'Pausada',x.active?'done':'')} ${tag('Prioridade '+priority,priority<=2?'warning':'')}</strong><p>${minutes(x.weeklyMin)} por semana · dificuldade ${x.difficulty}/5 · importância ${x.importance}/5</p><small>${esc(x.action)}${x.examDate?' · Prova em '+br(x.examDate):''} · revisão: ${esc(studyReviewPlans[x.reviewPlan||'both'])}<br>Prioridade ${mode}: ${priority} — ${learnerPriorityName(priority)}</small></div><div class="item-actions">${button('Editar','edit-subject','secondary',`data-id="${x.id}"`)}${button('Excluir','delete','danger-button',`data-collection="subjects" data-id="${x.id}"`)}</div></div>`;}));
 return head('Disciplinas e metas','Organize por prioridade, importância, dificuldade ou ordem alfabética. A prioridade manual do aluno prevalece.',button('Adicionar','new-subject','primary'))+controls+`<div class="card">${rows}</div><div class="notice"><strong>Ordem utilizada pelo motor</strong><p>1) prioridade declarada ou calculada; 2) revisão vencida ou próxima; 3) prazo; 4) desempenho e erros recorrentes; 5) dificuldade e importância; 6) encaixe real na disponibilidade.</p></div>`;
};
document.addEventListener('change',event=>{if(event.target?.id==='learner-subject-order'){learnerSubjectOrder=event.target.value;localStorage.setItem('meucronograma:subject-order',learnerSubjectOrder);render();}});

function learnerProfileInfo(item){
 const known=learnerProfileGuidance[item.id];
 return known||{forWhom:item.description||'Perfil personalizado criado pela coordenação.',why:'As configurações foram definidas pelo Master ou pela coordenação.',attention:'Revise os limites e a carga antes de aplicar.'};
}
function learnerProfileCards(presets){return (presets||[]).map(item=>{const g=learnerProfileInfo(item);return `<article class="learner-profile-card ${learnerProfileRecommendation===item.id?'recommended':''}"><div class="learner-profile-title"><strong>${esc(item.name)}</strong>${learnerProfileRecommendation===item.id?tag('Recomendado','done'):''}${item.custom?tag('Personalizado'):''}</div><p><strong>Indicado para:</strong> ${esc(g.forWhom)}</p><p><strong>Como funciona:</strong> ${esc(g.why)}</p><p class="micro"><strong>Atenção:</strong> ${esc(g.attention)}</p><small>Blocos ${item.config.sessionMin}–${item.config.sessionMax} min · limite diário ${minutes(item.config.dailyMax)} · meta semanal ${minutes(item.config.weeklyGoal)} · reserva ${item.config.reservePct}% · ${esc(studyReviewPlans[item.config.defaultReviewPlan])}</small></article>`;}).join('');}

studyPresetPanel=function(){
 const d=studyPresetCache?.key===target+':'+S.version?studyPresetCache.data:null;
 if(!d){queueMicrotask(studyLoadPresets);return '<section class="card"><h2>Perfil-base de organização</h2><p>Carregando perfis…</p></section>';}
 const current=d.current?.name||P.settings.studyPresetName||'Configuração individual';
 const options=(d.presets||[]).map(x=>`<option value="${esc(x.id)}" ${learnerProfileRecommendation===x.id?'selected':''}>${esc(x.name)}${x.custom?' · personalizado':''}</option>`).join('');
 return `<section class="card learner-profile-section"><div class="page-head"><div><p class="eyebrow">CONFIGURAÇÃO OPERACIONAL</p><h2>Perfil-base de organização</h2><p>Atual: <strong>${esc(current)}</strong>. O perfil é um ponto de partida ajustável, não um rótulo permanente do aluno.</p></div><div class="actions">${button('Descobrir perfil indicado','learner-profile-questionnaire','secondary')}${d.canManage?button('Criar perfil-base','study-preset-new','primary'):''}</div></div>${d.canManage?`<div class="form-grid"><label>Perfil a associar<select id="study-preset-select">${options}</select></label><label class="check"><input id="study-preset-existing" type="checkbox" checked> Aplicar também aos conteúdos já cadastrados</label></div><div class="actions">${button('Aplicar ao aluno selecionado','study-preset-apply','primary')}</div>`:'<div class="notice">O questionário pode indicar o perfil mais compatível. A associação é feita pelo Master ou pela coordenação, e todas as configurações continuam editáveis.</div>'}<details open><summary>Para qual aluno cada perfil é indicado?</summary><div class="learner-profile-grid">${learnerProfileCards(d.presets)}</div></details></section>`;
};

function learnerProfileQuestionnaire(){
 modal('Questionário de perfil de organização',`<form id="learner-profile-form"><p>Responda com base na rotina real do aluno, não na rotina ideal.</p><div class="form-grid">${select('Como está a regularidade atual?','regularity','irregular',[['none','Não está estudando'],['irregular','Muito irregular'],['some','Estuda alguns dias'],['regular','Regular e constante']])}${select('Quanto tempo livre costuma existir por dia?','time','medium',[['short','Até 60 minutos'],['medium','Entre 60 e 120 minutos'],['long','Mais de 120 minutos']])}${select('Quanto apoio precisa para começar?','guidance','some',[['high','Precisa de orientação frequente'],['some','Precisa de algum acompanhamento'],['low','Começa e se organiza sozinho']])}${select('Está retomando após uma pausa?','restart','no',[['yes','Sim'],['no','Não']])}${select('Há prova importante nas próximas semanas?','exam','no',[['yes','Sim'],['no','Não']])}${select('Matemática e Exatas precisam de atenção especial?','math','no',[['yes','Sim'],['no','Não']])}${select('Por quanto tempo mantém atenção produtiva?','focus','medium',[['short','Até 25 minutos'],['medium','De 25 a 45 minutos'],['long','Mais de 45 minutos']])}</div><button class="primary" type="submit">Calcular perfil indicado</button><div id="learner-profile-result"></div></form>`,null);
 queueMicrotask(()=>$('#learner-profile-form')?.addEventListener('submit',event=>{event.preventDefault();const d=Object.fromEntries(new FormData(event.currentTarget));const score={'builtin:guided':0,'builtin:restart':0,'builtin:strategy':0,'builtin:autonomous':0,'builtin:exam':0,'builtin:short':0,'builtin:math':0};
  if(d.regularity==='none'){score['builtin:restart']+=5;score['builtin:guided']+=2;}else if(d.regularity==='irregular'){score['builtin:guided']+=4;score['builtin:restart']+=2;}else if(d.regularity==='some'){score['builtin:strategy']+=4;}else score['builtin:autonomous']+=5;
  if(d.time==='short'){score['builtin:short']+=6;score['builtin:guided']+=1;}else if(d.time==='medium')score['builtin:strategy']+=2;else score['builtin:autonomous']+=3;
  if(d.guidance==='high')score['builtin:guided']+=5;else if(d.guidance==='some')score['builtin:strategy']+=3;else score['builtin:autonomous']+=5;
  if(d.restart==='yes')score['builtin:restart']+=6;
  if(d.exam==='yes')score['builtin:exam']+=7;
  if(d.math==='yes')score['builtin:math']+=7;
  if(d.focus==='short'){score['builtin:guided']+=3;score['builtin:short']+=2;}else if(d.focus==='medium'){score['builtin:strategy']+=2;score['builtin:math']+=1;}else score['builtin:autonomous']+=3;
  const ranked=Object.entries(score).sort((a,b)=>b[1]-a[1]);learnerProfileRecommendation=ranked[0][0];localStorage.setItem('meucronograma:profile-recommendation:'+String(target),learnerProfileRecommendation);const preset=(studyPresetCache?.data?.presets||[]).find(x=>x.id===learnerProfileRecommendation);const info=learnerProfileInfo(preset||{id:learnerProfileRecommendation,name:'Perfil indicado'});const alternative=(studyPresetCache?.data?.presets||[]).find(x=>x.id===ranked[1][0]);const result=$('#learner-profile-result');if(result)result.innerHTML=`<div class="notice learner-profile-result"><strong>Perfil indicado: ${esc(preset?.name||learnerProfileRecommendation)}</strong><p>${esc(info.forWhom)}</p>${alternative?`<p><strong>Alternativa próxima:</strong> ${esc(alternative.name)}</p>`:''}<p class="micro">A recomendação orienta o ponto de partida. O Master, a coordenação e o aluno devem conferir disponibilidade, cumprimento e resultados antes de manter o perfil.</p></div>`;const selectBox=$('#study-preset-select');if(selectBox)selectBox.value=learnerProfileRecommendation;}));
}
acts['learner-profile-questionnaire']=learnerProfileQuestionnaire;

// Bring the monthly spreadsheet table to the top of Minhas revisões.
if(typeof reviewsView==='function'){
 const learnerBaseReviewsView=reviewsView;
 reviewsView=function(){let html=learnerBaseReviewsView();if(typeof reviewCalendarSection==='function'){const calendar=reviewCalendarSection();while(html.includes(calendar))html=html.replace(calendar,'');const anchor='<div class="notice">';const at=html.indexOf(anchor);html=at>=0?html.slice(0,at)+calendar+html.slice(at):calendar+html;}return html;};
}

function learnerCalendarDiscipline(){
 if(typeof view==='undefined'||view!=='calendar'||!Array.isArray(P?.sessions))return;
 const root=document.querySelector('main')||document.body;
 P.sessions.forEach(session=>{const discipline=sub(session.subjectId)||'Disciplina não informada';let targets=[];try{targets=[...root.querySelectorAll(`[data-id="${CSS.escape(String(session.id))}"]`)];}catch(e){}
  if(!targets.length){const time=typeof hm==='function'?hm(session.start):'';targets=[...root.querySelectorAll('div,article,button')].filter(el=>{const text=String(el.textContent||'');return text.length<500&&text.includes(session.title)&&(!time||text.includes(time));}).sort((a,b)=>String(a.textContent||'').length-String(b.textContent||'').length).slice(0,1);}
  targets.forEach(node=>{let box=node.closest('.calendar-event,.calendar-session,.session-card,.week-session,.slot-card,.item')||node.parentElement||node;if(box.querySelector?.('.learner-session-discipline'))return;const label=document.createElement('div');label.className='learner-session-discipline';label.textContent='Disciplina: '+discipline;box.insertBefore(label,box.firstChild);});
 });
}
if(typeof render==='function'){const learnerBaseRender=render;render=function(){const out=learnerBaseRender.apply(this,arguments);queueMicrotask(learnerCalendarDiscipline);return out;};queueMicrotask(learnerCalendarDiscipline);}


// === FINAL PRIORITY REVIEW BRANDING V1 ===
(function(){
 'use strict';
 const qiPriorityLabel={1:'Máxima',2:'Alta',3:'Regular',4:'Baixa',5:'Mínima'};
 function qiNum(value,fallback){const n=Number(value);return Number.isFinite(n)?n:fallback;}
 function qiSuggestedPriority(subject){
  const importance=Math.max(1,Math.min(5,qiNum(subject&&subject.importance,3)));
  const difficulty=Math.max(1,Math.min(5,qiNum(subject&&subject.difficulty,3)));
  const score=.60*importance+.40*difficulty;
  return score>=4.5?1:score>=3.5?2:score>=2.5?3:score>=1.5?4:5;
 }
 function qiEffectivePriority(subject){
  if(subject&&subject.priorityManual===true)return Math.max(1,Math.min(5,qiNum(subject.priority,3)));
  return qiSuggestedPriority(subject||{});
 }
 // Replace previous helpers so every later call sees the correct priority.
 try{learnerSuggestedPriority=qiSuggestedPriority;learnerEffectivePriority=qiEffectivePriority;}catch(e){}

 function qiAlpha(a,b){return String(a&&a.name||'').localeCompare(String(b&&b.name||''),'pt-BR',{sensitivity:'base'});}
 function qiSortSubjects(list){
  const order=(typeof learnerSubjectOrder!=='undefined'&&learnerSubjectOrder)||localStorage.getItem('meucronograma:subject-order')||'priority';
  const rows=(list||[]).slice();
  if(order==='alphabetical')return rows.sort(qiAlpha);
  if(order==='importance')return rows.sort((a,b)=>qiNum(b.importance,3)-qiNum(a.importance,3)||qiEffectivePriority(a)-qiEffectivePriority(b)||qiAlpha(a,b));
  if(order==='difficulty')return rows.sort((a,b)=>qiNum(b.difficulty,3)-qiNum(a.difficulty,3)||qiEffectivePriority(a)-qiEffectivePriority(b)||qiAlpha(a,b));
  return rows.sort((a,b)=>qiEffectivePriority(a)-qiEffectivePriority(b)||qiNum(b.importance,3)-qiNum(a.importance,3)||qiNum(b.difficulty,3)-qiNum(a.difficulty,3)||qiAlpha(a,b));
 }

 if(typeof subjectsView==='function'){
  subjectsView=function(){
   const ordered=qiSortSubjects(P.subjects||[]);
   const currentOrder=(typeof learnerSubjectOrder!=='undefined'&&learnerSubjectOrder)||localStorage.getItem('meucronograma:subject-order')||'priority';
   const controls=`<section class="card subject-order-card qi-priority-explainer"><div class="page-head"><div><h2>Ordem das disciplinas</h2><p>A prioridade automática usa <strong>60% da importância</strong> e <strong>40% da dificuldade</strong>. Se o aluno escolher prioridade manual, essa escolha prevalece.</p></div><label>Exibir por<select id="learner-subject-order"><option value="priority" ${currentOrder==='priority'?'selected':''}>Prioridade</option><option value="importance" ${currentOrder==='importance'?'selected':''}>Maior importância</option><option value="difficulty" ${currentOrder==='difficulty'?'selected':''}>Maior dificuldade</option><option value="alphabetical" ${currentOrder==='alphabetical'?'selected':''}>Ordem alfabética</option></select></label></div></section>`;
   const rows=items(ordered.map(x=>{
    const priority=qiEffectivePriority(x),automatic=x.priorityManual!==true;
    const score=(.60*qiNum(x.importance,3)+.40*qiNum(x.difficulty,3)).toFixed(1).replace('.',',');
    const origin=automatic?`calculada automaticamente · índice ${score}`:'definida manualmente pelo aluno';
    // v3.35.0: uma linha por disciplina; os detalhes ficam na dica (title) e no Editar.
    const detail=`${x.action||''}${x.examDate?' · Prova em '+br(x.examDate):''} · revisão: ${studyReviewPlans[x.reviewPlan||'both']} · prioridade ${origin}`;
    return `<div class="item subject-priority-row sp-line" title="${esc(detail)}"><div class="item-main"><strong>${esc(x.name)}</strong><span class="sp-cell" data-label="Prioridade">${tag(priority+' · '+qiPriorityLabel[priority],priority<=2?'warning':'')}</span><span class="sp-cell" data-label="Por semana">${minutes(x.weeklyMin)}</span><span class="sp-cell" data-label="Dificuldade">${x.difficulty}/5</span><span class="sp-cell" data-label="Importância">${x.importance}/5</span><span class="sp-cell" data-label="Situação">${tag(x.active?'Ativa':'Pausada',x.active?'done':'')}</span></div><div class="item-actions">${button('Editar','edit-subject','secondary',`data-id="${x.id}"`)}${button('Excluir','delete','danger-button',`data-collection="subjects" data-id="${x.id}"`)}</div></div>`;
   }));
   const header='<div class="sp-head" aria-hidden="true"><span>Disciplina</span><span>Prioridade</span><span>Por semana</span><span>Dificuldade</span><span>Importância</span><span>Situação</span><span></span></div>';
   return head('Disciplinas e metas','A prioridade define a ordem inicial; prazos, revisões vencidas, desempenho e disponibilidade refinam a programação.',button('Adicionar','new-subject','primary'))+controls+`<div class="card sp-card">${header}${rows}</div><div class="notice"><strong>Exemplo:</strong> dificuldade 1 e importância 1 resultam em prioridade 5; dificuldade 5 e importância 5 resultam em prioridade 1. Portanto, Inglês e Matemática não permanecem iguais quando seus atributos são diferentes.</div>`;
  };
 }

 let qiReviewMonth=((typeof S!=='undefined'&&S?.serverDate)||new Date().toISOString().slice(0,10)).slice(0,7)+'-01';
 function qiISODate(value){return /^\d{4}-\d{2}-\d{2}$/.test(String(value||''))?String(value):'';}
 function qiDate(value){const iso=qiISODate(value);return iso?new Date(iso+'T12:00:00'):null;}
 function qiAddDays(value,days){const d=qiDate(value);if(!d)return '';d.setDate(d.getDate()+Number(days||0));return d.toISOString().slice(0,10);}
 function qiMonthShift(value,delta){const d=qiDate(value)||new Date();d.setDate(1);d.setMonth(d.getMonth()+delta);return d.toISOString().slice(0,7)+'-01';}
 function qiMonthLabel(value){const d=qiDate(value)||new Date();const label=d.toLocaleDateString('pt-BR',{month:'long',year:'numeric'});return label.charAt(0).toUpperCase()+label.slice(1);}
 function qiDays(value){const d=qiDate(value)||new Date();return new Date(d.getFullYear(),d.getMonth()+1,0).getDate();}
 function qiDiscipline(content){return content.sourceDiscipline||(typeof sub==='function'?sub(content.subjectId):'')||'Sem disciplina';}
 function qiFeedback(content){return (P.feedback||[]).filter(f=>f.contentId===content.id).slice().sort((a,b)=>String(a.date||'').localeCompare(String(b.date||'')));}
 function qiSessions(content){return (P.sessions||[]).filter(s=>s.kind==='review'&&(s.contentId===content.id||s.reviewContentId===content.id)).slice().sort((a,b)=>String(a.date||'').localeCompare(String(b.date||''))||qiNum(a.start,0)-qiNum(b.start,0));}
 function qiReviewData(content){
  const events={},put=(date,item)=>{date=qiISODate(date);if(!date)return;(events[date]||(events[date]=[])).push(item);};
  const feedback=qiFeedback(content),completed=feedback.filter(f=>['done','partial','missed'].includes(f.status));
  let ordinal=0;
  completed.forEach(f=>{ordinal++;put(f.date,{label:ordinal+'ª revisão',kind:f.status==='done'?'done':f.status==='partial'?'partial':'missed',contentId:content.id,title:f.status==='done'?'Concluída':f.status==='partial'?'Parcial':'Não realizada'});});
  const planned=qiSessions(content).filter(s=>s.status==='planned');
  const cycles=new Map();
  planned.forEach(s=>{const key=s.reviewCycleId||('session:'+s.id);if(!cycles.has(key))cycles.set(key,++ordinal);const number=cycles.get(key),part=s.reviewPart==='theory'?'Teoria':s.reviewPart==='exercise'?'Exercícios':'Revisão';put(s.date,{label:number+'ª · '+part,kind:s.reviewPart==='exercise'?'exercise':'planned',contentId:content.id,sessionId:s.id,title:(typeof hm==='function'?hm(s.start)+'–'+hm(s.end):'Programada')});});
  if(content.nextDue&&!planned.some(s=>s.date===content.nextDue)){ordinal++;put(content.nextDue,{label:ordinal+'ª revisão',kind:content.nextDue<((S&&S.serverDate)||'')?'overdue':'due',contentId:content.id,title:'Próxima revisão'});}
  const intervals=Array.isArray(P.settings&&P.settings.intervals)?P.settings.intervals:[];
  let cursor=(planned.length?planned[planned.length-1].date:content.nextDue)||'';
  let stage=Math.max(0,Math.min(Math.max(0,intervals.length-1),qiNum(content.stage,0)));
  const projected=[];
  for(let i=stage+1;i<intervals.length&&cursor&&projected.length<3;i++){
   cursor=qiAddDays(cursor,intervals[i]);if(!cursor)break;ordinal++;projected.push(cursor);put(cursor,{label:ordinal+'ª revisão',kind:'projection',contentId:content.id,title:'Data projetada'});
  }
  const last=completed.length?completed[completed.length-1].date:'';
  const next=(planned[0]&&planned[0].date)||content.nextDue||'';
  return {events,feedback,planned,last,next,projected};
 }
 function qiContents(){return (P.contents||[]).filter(c=>c.status==='studied'||c.status==='planned').slice().sort((a,b)=>qiDiscipline(a).localeCompare(qiDiscipline(b),'pt-BR',{sensitivity:'base'})||String(a.title||'').localeCompare(String(b.title||''),'pt-BR',{sensitivity:'base'}));}
 function qiStatus(content,data){if(content.paused)return 'Pausada';if(data.next&&data.next<((S&&S.serverDate)||''))return 'Atrasada';if(data.next)return 'Programada';if(data.feedback.length)return 'Em acompanhamento';return 'Sem data';}
 function qiReviewOverviewHtml(){
  const contents=qiContents(),monthKey=qiReviewMonth.slice(0,7),days=qiDays(qiReviewMonth);
  const headers=Array.from({length:days},(_,i)=>{const day=i+1,date=`${monthKey}-${String(day).padStart(2,'0')}`;const d=qiDate(date);return `<th><span>${day}</span><small>${d.toLocaleDateString('pt-BR',{weekday:'short'}).replace('.','')}</small></th>`;}).join('');
  const monthlyRows=contents.map(content=>{const data=qiReviewData(content);const cells=Array.from({length:days},(_,i)=>{const date=`${monthKey}-${String(i+1).padStart(2,'0')}`,events=data.events[date]||[];return `<td>${events.map(e=>`<button type="button" class="qi-review-chip qi-review-${e.kind}" data-act="${e.sessionId?'edit-session':'feedback-content'}" data-id="${esc(e.sessionId||e.contentId)}" title="${esc(e.title)}">${esc(e.label)}</button>`).join('')}</td>`;}).join('');return `<tr><td class="qi-sticky qi-discipline"><strong>${esc(qiDiscipline(content))}</strong></td><td class="qi-sticky qi-content"><strong>${esc(content.title||'Conteúdo')}</strong>${content.topic?`<small>${esc(content.topic)}</small>`:''}${content.sourceType==='exam_error'?`<small>${content.errorCount||0} erro(s) de avaliação</small>`:''}</td><td class="qi-study-date">${content.studiedOn?br(content.studiedOn):'—'}</td>${cells}</tr>`;}).join('');
  const globalRows=contents.map(content=>{const data=qiReviewData(content),future=[data.next,...data.projected].filter(Boolean);return `<tr><td><strong>${esc(qiDiscipline(content))}</strong></td><td><strong>${esc(content.title||'Conteúdo')}</strong>${content.topic?`<small>${esc(content.topic)}</small>`:''}</td><td>${content.studiedOn?br(content.studiedOn):'—'}</td><td>${data.last?br(data.last):'—'}</td><td>${data.next?br(data.next):'—'}</td><td>${future.length?future.map((x,i)=>`<span class="qi-date-pill">${i+1}ª: ${br(x)}</span>`).join(' '):'—'}</td><td>${data.feedback.length}</td><td>${esc(qiStatus(content,data))}</td><td>${button('Registrar','feedback-content','secondary',`data-id="${content.id}"`)}</td></tr>`;}).join('');
  return `<section class="card qi-review-overview"><div class="qi-review-head"><div><p class="eyebrow">PLANEJAMENTO E HISTÓRICO</p><h2>Calendário mensal de revisões</h2><p>Visão global por disciplina, conteúdo e data, no formato da planilha de acompanhamento.</p></div><div class="actions"><button type="button" class="secondary" id="qi-review-prev">← Mês anterior</button><button type="button" class="secondary" id="qi-review-current">Mês atual</button><button type="button" class="secondary" id="qi-review-next">Próximo mês →</button></div></div><h3>${esc(qiMonthLabel(qiReviewMonth))}</h3><div class="qi-review-legend"><span class="planned">Programada</span><span class="exercise">Exercícios</span><span class="done">Concluída</span><span class="partial">Parcial</span><span class="overdue">Atrasada/não realizada</span><span class="projection">Projeção</span></div><div class="qi-review-scroll"><table class="qi-review-matrix"><thead><tr><th class="qi-sticky qi-discipline">Disciplina</th><th class="qi-sticky qi-content">Assunto / conteúdo</th><th>Estudado em</th>${headers}</tr></thead><tbody>${monthlyRows||`<tr><td colspan="${days+3}" class="empty">Nenhum conteúdo estudado ou programado neste perfil.</td></tr>`}</tbody></table></div><details open class="qi-global-history"><summary>Visão global e histórico das revisões</summary><div class="table-wrap"><table><thead><tr><th>Disciplina</th><th>Conteúdo</th><th>Data do estudo</th><th>Última revisão</th><th>Próxima revisão</th><th>Próximas datas</th><th>Registros</th><th>Situação</th><th>Ação</th></tr></thead><tbody>${globalRows||'<tr><td colspan="9" class="empty">Nenhuma revisão registrada ou programada.</td></tr>'}</tbody></table></div></details></section>`;
 }
 function qiInstallReviewOverview(){
  const main=document.querySelector('main')||document.querySelector('.main')||document.body;
  const heading=[...main.querySelectorAll('h1,h2')].find(el=>String(el.textContent||'').trim()==='Minhas revisões');
  if(!heading)return;
  main.querySelectorAll('.review-calendar-card,.qi-review-overview').forEach(el=>el.remove());
  const anchor=heading.closest('.page-head')||heading.parentElement;
  anchor.insertAdjacentHTML('afterend',qiReviewOverviewHtml());
  const prev=document.getElementById('qi-review-prev'),current=document.getElementById('qi-review-current'),next=document.getElementById('qi-review-next');
  if(prev)prev.onclick=()=>{qiReviewMonth=qiMonthShift(qiReviewMonth,-1);qiInstallReviewOverview();};
  if(current)current.onclick=()=>{qiReviewMonth=((S&&S.serverDate)||new Date().toISOString().slice(0,10)).slice(0,7)+'-01';qiInstallReviewOverview();};
  if(next)next.onclick=()=>{qiReviewMonth=qiMonthShift(qiReviewMonth,1);qiInstallReviewOverview();};
 }
 if(typeof render==='function'){
  const qiBaseRender=render;
  render=function(){const result=qiBaseRender.apply(this,arguments);queueMicrotask(qiInstallReviewOverview);return result;};
  queueMicrotask(qiInstallReviewOverview);
 }
})();

