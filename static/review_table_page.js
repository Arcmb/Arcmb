"use strict";
// === REVIEW TABLE DIRECT RENDERER V2 ===
// === REVIEW MATRIX AND HISTORY LAYOUT V3 ===
// === CHRONOLOGICAL REVIEW ORDER V4 ===
// === REVIEW START DATE V1 ===
(function(){
 const sourceReviewView=typeof reviewsView==='function'?reviewsView:null;
 let reviewTableSort='discipline';
 let reviewTableDate='';
 let reviewTableDiscipline='ALL';
 let applyingReviewPage=false;
 const asArray=value=>Array.isArray(value)?value:[];
 const escapeHtml=value=>typeof esc==='function'?esc(String(value??'')):String(value??'').replace(/[&<>"']/g,ch=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[ch]));
 const pad=value=>String(value).padStart(2,'0');
 function currentServerDate(){return (typeof S!=='undefined'&&S.serverDate)||new Date().toISOString().slice(0,10);}
 function validDate(value){return /^\d{4}-\d{2}-\d{2}$/.test(String(value||''))?String(value):'';}
 function dateObject(value){const iso=validDate(value);return iso?new Date(iso+'T12:00:00'):null;}
 function formatDate(value){const d=dateObject(value);return d?d.toLocaleDateString('pt-BR'):'—';}
 function formatDateShort(value){const d=dateObject(value);return d?d.toLocaleDateString('pt-BR',{day:'2-digit',month:'2-digit'}):'—';}
 function addDays(value,days){const d=dateObject(value);if(!d)return '';d.setDate(d.getDate()+Number(days||0));return d.toISOString().slice(0,10);}
 function state(){return typeof P==='object'&&P?P:{subjects:[],contents:[],sessions:[],feedback:[],settings:{}};}
 function reviewCycleStartDate(){return validDate(state().settings?.reviewStartDate||'');}
 function subjectById(id){return asArray(state().subjects).find(item=>String(item.id)===String(id))||null;}
 function disciplineName(subjectId,fallback){return String(fallback||subjectById(subjectId)?.name||'Sem disciplina');}
 function cleanSessionTitle(session,discipline){let title=String(session.title||'Conteúdo de revisão');const prefix=discipline+' · ';if(title.startsWith(prefix))title=title.slice(prefix.length);title=title.replace(/^Revisão de teoria:\s*/i,'').replace(/^Exercícios:\s*/i,'').replace(/^Revisar:\s*/i,'').trim();return title||'Conteúdo de revisão';}
 function alpha(a,b){return String(a||'').localeCompare(String(b||''),'pt-BR',{sensitivity:'base'});}
 function unique(values){return [...new Set(values.filter(Boolean))];}
 function suggestedTechnique(item){const labels={questoes:'Questões',correcao:'Caderno de erros',resumo:'Resumo ou fichamento',flashcards:'Flashcards com evocação',releitura:'Releitura orientada',videoaula:'Videoaula',explicacao:'Autoexplicação passo a passo',mapa:'Mapa mental',monitoria:'Monitoria',outro:'Outro'};const methods=asArray(item?.methods).map(method=>labels[method]||method).filter(Boolean);if(item?.monitoring&&!methods.includes('Monitoria'))methods.push('Monitoria');return methods.join(' · ')||String(item?.reviewDescription||item?.detail||item?.notes||'—');}
 function reviewRows(){
  const profile=state(),rows=[],byId=new Map();
  // profile.contents is the authoritative content base.
  asArray(profile.contents).filter(content=>content&&['studied','planned'].includes(content.status)).forEach(content=>{const copy={...content,_rowId:String(content.id||'content:'+rows.length),_synthetic:false};rows.push(copy);if(content.id)byId.set(String(content.id),copy);});
  // profile.sessions also contributes scheduled reviews not yet linked to content.
  asArray(profile.sessions).filter(session=>session&&session.kind==='review').forEach(session=>{const linked=String(session.reviewContentId||session.contentId||'');if(linked&&byId.has(linked))return;const discipline=disciplineName(session.subjectId,session.subjectName),title=cleanSessionTitle(session,discipline),key=linked||['session',session.subjectId||'',title].join(':');if(byId.has(key))return;const synthetic={id:key,_rowId:key,_synthetic:true,subjectId:session.subjectId||'',sourceDiscipline:discipline,title,topic:'',status:'planned',studiedOn:'',nextDue:session.date||'',stage:0,sourceType:'scheduled_review',errorCount:0};rows.push(synthetic);byId.set(key,synthetic);});
  return rows;
 }
 function linkedSessions(row){const ids=new Set([row.id,row._rowId].filter(Boolean).map(String));return asArray(state().sessions).filter(session=>session&&session.kind==='review'&&(ids.has(String(session.reviewContentId||''))||ids.has(String(session.contentId||''))||(row._synthetic&&String(session.subjectId||'')===String(row.subjectId||'')&&cleanSessionTitle(session,disciplineName(row.subjectId,row.sourceDiscipline))===String(row.title||'')))).slice().sort((a,b)=>String(a.date||'').localeCompare(String(b.date||''))||Number(a.start||0)-Number(b.start||0));}
 function linkedFeedback(row){const ids=new Set([row.id,row._rowId].filter(Boolean).map(String));return asArray(state().feedback).filter(item=>item&&ids.has(String(item.contentId||''))).slice().sort((a,b)=>String(a.date||'').localeCompare(String(b.date||''))||String(a.at||'').localeCompare(String(b.at||'')));}
 function putEvent(events,date,event){date=validDate(date);if(!date)return;(events[date]||(events[date]=[])).push(event);}
 function reviewModel(row){
  const events={},feedback=linkedFeedback(row),sessions=linkedSessions(row),studyDate=validDate(row.studiedOn||row.createdOn||row.date||''),floor=reviewCycleStartDate();
  if(studyDate)putEvent(events,studyDate,{kind:'study',label:'Início',detail:'Primeiro estudo',contentId:row.id||row._rowId});
  const currentFeedback=feedback.filter(item=>['done','partial','missed'].includes(item.status)&&(!floor||String(item.date||'')>=floor));
  const historicalFeedback=feedback.filter(item=>['done','partial','missed'].includes(item.status));
  const currentSessions=sessions.filter(item=>item.status==='planned'&&(!floor||String(item.date||'')>=floor));
  const reviewByDate=new Map();
  function remember(date,event,priority){
   date=validDate(date);if(!date)return;if(floor&&date<floor)return;
   const current=reviewByDate.get(date),incoming={...event,_priority:priority};
   if(!current||priority>=current._priority)reviewByDate.set(date,incoming);
  }
  currentFeedback.forEach(item=>{
   const kind=item.status==='done'?'done':item.status==='partial'?'partial':'overdue';
   remember(item.date,{kind,detail:item.status==='done'?'Feita':item.status==='partial'?'Parcial':'Atrasada',contentId:row.id||row._rowId},30);
  });
  const plannedByDate=new Map();
  currentSessions.forEach(session=>{
   const date=validDate(session.date);if(!date)return;
   const group=plannedByDate.get(date)||[];group.push(session);plannedByDate.set(date,group);
  });
  plannedByDate.forEach((group,date)=>{
   const past=date<currentServerDate(),parts=unique(group.map(session=>session.reviewPart==='theory'?'Teoria':session.reviewPart==='exercise'?'Exercícios':'Revisão'));
   remember(date,{kind:past?'overdue':'planned',detail:past?'Atrasada':parts.join(' + ')||'Programada',contentId:row.id||row._rowId,sessionId:group[0]?.id||''},20);
  });
  let dueDate=validDate(row.nextDue);
  if(floor&&(!dueDate||dueDate<floor))dueDate=floor;
  if(dueDate)remember(dueDate,{kind:dueDate<currentServerDate()?'overdue':'planned',detail:dueDate<currentServerDate()?'Atrasada':'Programada',contentId:row.id||row._rowId},10);
  const intervals=asArray(state().settings?.intervals).map(Number).filter(value=>Number.isFinite(value)&&value>0),baseDates=[...reviewByDate.keys()].sort();
  let cursor=baseDates.at(-1)||dueDate||floor||studyDate||'';
  const stage=floor?0:Math.max(0,Math.min(Math.max(0,intervals.length-1),Number(row.stage||0)));
  const startIndex=Math.max(stage+1,baseDates.length),projected=[];
  for(let index=startIndex;index<intervals.length&&cursor&&projected.length<4;index++){
   cursor=addDays(cursor,intervals[index]);if(!cursor)break;if(reviewByDate.has(cursor))continue;
   projected.push(cursor);remember(cursor,{kind:cursor<currentServerDate()?'overdue':'planned',detail:cursor<currentServerDate()?'Atrasada':'Prevista',contentId:row.id||row._rowId,projection:true},0);
  }
  const orderedReviews=[...reviewByDate.entries()].sort((a,b)=>a[0].localeCompare(b[0]));
  orderedReviews.forEach(([date,event],index)=>{
   const clean={...event,label:(index+1)+'ª revisão'};delete clean._priority;putEvent(events,date,clean);
  });
  const eventDates=Object.keys(events).sort(),next=orderedReviews.find(([date,event])=>date>=currentServerDate()&&event.kind==='planned')?.[0]||dueDate||'',lastCompleted=historicalFeedback.filter(item=>item.status==='done'||item.status==='partial').at(-1)||null;
  return {row,events,eventDates,feedback,sessions,currentFeedback,currentSessions,completed:historicalFeedback,projected,next,lastCompleted,discipline:disciplineName(row.subjectId,row.sourceDiscipline),subject:String(row.title||'Conteúdo')};
 }
 function models(){return reviewRows().map(reviewModel);}
 function firstReviewDate(model){return model.eventDates.find(date=>model.events[date].some(event=>event.kind!=='study'))||'';}
 function sortModels(rows){const sorted=rows.slice();if(reviewTableSort==='subject')return sorted.sort((a,b)=>alpha(a.subject,b.subject)||alpha(a.discipline,b.discipline));if(reviewTableSort==='next')return sorted.sort((a,b)=>String(a.next||'9999').localeCompare(String(b.next||'9999'))||alpha(a.discipline,b.discipline)||alpha(a.subject,b.subject));if(reviewTableSort==='first-review')return sorted.sort((a,b)=>String(firstReviewDate(a)||'9999').localeCompare(String(firstReviewDate(b)||'9999'))||alpha(a.discipline,b.discipline));return sorted.sort((a,b)=>alpha(a.discipline,b.discipline)||alpha(a.subject,b.subject));}
 function filteredModels(allModels){return sortModels(allModels.filter(model=>(reviewTableDiscipline==='ALL'||model.discipline===reviewTableDiscipline)&&(!reviewTableDate||model.events[reviewTableDate]?.length)));}
 function relevantDates(allModels){if(reviewTableDate)return [reviewTableDate];return unique(allModels.flatMap(model=>model.eventDates)).sort();}
 function eventClass(event,date){if(date===currentServerDate())return 'today';return event.kind;}
 function eventButton(event,date){const action=event.sessionId?'edit-session':'feedback-content',interactive=event.contentId&&!String(event.contentId).startsWith('session:'),tag=interactive?'button':'span',attrs=interactive?` type="button" data-act="${action}" data-id="${escapeHtml(event.sessionId||event.contentId)}"`:'';return `<${tag}${attrs} class="rt-event rt-${escapeHtml(eventClass(event,date))}" title="${escapeHtml(event.detail||event.label)}"><strong>${escapeHtml(event.label)}</strong><small>${escapeHtml(event.detail||'')}</small></${tag}>`;}
 function monthlyTable(allModels){
  const rows=filteredModels(allModels),dates=relevantDates(rows.length?rows:allModels),disciplines=unique(allModels.map(model=>model.discipline)).sort(alpha),headers=dates.map(date=>`<th class="${date===currentServerDate()?'rt-today-col':''}"><span>${formatDateShort(date)}</span><small>${date.slice(0,4)}</small></th>`).join(''),body=rows.map(model=>`<tr><td class="rt-subject"><strong>${escapeHtml(model.subject)}</strong><small>${escapeHtml(model.discipline)}</small></td>${dates.map(date=>`<td class="${date===currentServerDate()?'rt-today-col':''}">${(model.events[date]||[]).map(event=>eventButton(event,date)).join('')}</td>`).join('')}</tr>`).join(''),dateOptions=unique(allModels.flatMap(model=>model.eventDates)).sort().map(date=>`<option value="${date}" ${reviewTableDate===date?'selected':''}>${formatDate(date)}</option>`).join(''),disciplineOptions=disciplines.map(name=>`<option value="${escapeHtml(name)}" ${reviewTableDiscipline===name?'selected':''}>${escapeHtml(name)}</option>`).join(''),summary=`${rows.length} conteúdo(s) · ${dates.length} data(s) com atividade ou previsão. Datas sem ocorrência foram omitidas para facilitar a leitura.`;
  return `<section class="card rt-matrix-card"><details class="rt-start-card rt-settings"><summary>Ajustes: data de início das revisões</summary><div class="rt-start-copy"><strong>Iniciar minhas revisões em</strong><small>Define a data-base do ciclo atual. O histórico anterior é preservado, mas pendências anteriores a essa data deixam de acumular e o sistema volta a calcular as revisões a partir dela.</small></div><div class="rt-start-actions"><label>Data de início<input id="rt-review-start" type="date" value="${escapeHtml(reviewCycleStartDate())}"></label><button type="button" class="primary" id="rt-review-start-save">Aplicar e recalcular</button><button type="button" class="secondary" id="rt-review-start-clear">Usar ciclo original</button></div></details><div class="rt-panel-head"><div><h2>Tabela de revisões</h2><p>Assuntos nas linhas e somente as datas de estudo ou revisão nas colunas.</p></div><span class="rt-count">${rows.length} conteúdo(s)</span></div><div class="rt-controls"><label>Ordenar por<select id="rt-sort"><option value="discipline" ${reviewTableSort==='discipline'?'selected':''}>Disciplina</option><option value="subject" ${reviewTableSort==='subject'?'selected':''}>Assunto</option><option value="next" ${reviewTableSort==='next'?'selected':''}>Próxima revisão</option><option value="first-review" ${reviewTableSort==='first-review'?'selected':''}>Data da 1ª revisão</option></select></label><label>Disciplina<select id="rt-discipline"><option value="ALL">Todas</option>${disciplineOptions}</select></label><label>Revisões do dia<select id="rt-date"><option value="">Todas as datas</option>${dateOptions}</select></label><button type="button" class="secondary" id="rt-today">Hoje</button><button type="button" class="secondary" id="rt-clear">Limpar filtros</button></div><div class="rt-legend"><span class="study">Primeiro estudo</span><span class="done">Revisão feita</span><span class="planned">Próxima revisão programada</span><span class="overdue">Revisão atrasada</span><span class="today">Hoje</span></div><p class="rt-summary">${escapeHtml(summary)}</p><div class="rt-scroll"><table class="rt-matrix"><thead><tr><th>ASSUNTO / DISCIPLINA</th>${headers}</tr></thead><tbody>${body||`<tr><td colspan="${dates.length+1}" class="empty">Nenhum conteúdo corresponde aos filtros selecionados.</td></tr>`}</tbody></table></div><div class="rt-actions"><button type="button" class="secondary" id="rt-csv">Baixar quadro (CSV)</button><button type="button" class="secondary" id="rt-print">Imprimir quadro</button><small>Toque em uma marcação para consultar detalhes ou registrar uma nova revisão.</small></div></section>`;
 }
 function nextAfter(model,date){return model.eventDates.find(value=>value>date&&model.events[value].some(event=>['planned','overdue'].includes(event.kind)))||model.next||'';}
 function historyRows(allModels){const output=[];allModels.forEach(model=>model.feedback.forEach(item=>output.push({model,item,next:nextAfter(model,item.date)})));return output.sort((a,b)=>String(b.item.date||'').localeCompare(String(a.item.date||''))||String(b.item.at||'').localeCompare(String(a.item.at||'')));}
 function historyTable(allModels){const entries=historyRows(allModels),rows=entries.map(({model,item,next})=>{const total=Number(item.total||0),correct=Number(item.correct||0),rate=total?Math.round(100*correct/total):null,perception=item.perceivedDifficulty?`${Number(item.perceivedDifficulty)}/5`:'—';return `<tr><td>${formatDate(item.date)}</td><td><strong>${escapeHtml(model.subject)}</strong><small>${escapeHtml(model.discipline)}${model.row.topic?' · '+escapeHtml(model.row.topic):''}</small></td><td>${total?`${correct}/${total} (${rate}%)`:'—'}</td><td>${perception}${item.needsAttention?'<small>Precisa de atenção</small>':''}</td><td>${escapeHtml(suggestedTechnique(item))}</td><td>${formatDate(next)}</td></tr>`;}).join('');return `<section class="card rt-history-card"><div class="rt-panel-head"><div><h2>Histórico de revisões e experiências</h2><p>Acompanhe como os acertos e a percepção mudam em cada conteúdo.</p></div><span class="rt-count">${entries.length} registro(s)</span></div><div class="rt-history-scroll"><table class="rt-history"><thead><tr><th>DATA</th><th>DISCIPLINA E ASSUNTO</th><th>ACERTOS</th><th>PERCEPÇÃO</th><th>TÉCNICA</th><th>PRÓXIMA REVISÃO</th></tr></thead><tbody>${rows||'<tr><td colspan="6" class="empty">Nenhuma revisão foi registrada ainda.</td></tr>'}</tbody></table></div><details class="rt-help"><summary>Sobre os intervalos e a exportação</summary><p>As próximas datas usam os intervalos configurados no perfil e são recalculadas quando uma revisão é registrada.</p></details></section>`;}
 function directTablesHtml(){try{const allModels=models();return monthlyTable(allModels)+historyTable(allModels);}catch(error){console.error('Falha no renderizador direto da tabela de revisões.',error);return `<section class="card review-table-error"><h2>Não foi possível montar a tabela</h2><p>${escapeHtml(error?.message||'Erro de visualização não identificado.')}</p></section>`;}}
 globalThis.reviewTableDirectHtml=directTablesHtml;
 function viewHtml(){return head('Tabela de revisões','Cada conteúdo com as datas em que você estudou e as próximas revisões.')+'<div class="review-table-page">'+directTablesHtml()+'</div>';}
 globalThis.reviewTableView=viewHtml;
 function csvText(){const allModels=filteredModels(models()),lines=[['Assunto','Disciplina','Data','Etapa','Situação','Detalhe']];allModels.forEach(model=>Object.keys(model.events).sort().forEach(date=>model.events[date].forEach(event=>lines.push([model.subject,model.discipline,date,event.label,event.kind,event.detail||'']))));const quote=value=>'"'+String(value??'').replace(/"/g,'""')+'"';return '\ufeff'+lines.map(line=>line.map(quote).join(';')).join('\r\n');}
 function downloadCsv(){const blob=new Blob([csvText()],{type:'text/csv;charset=utf-8'}),url=URL.createObjectURL(blob),link=document.createElement('a');link.href=url;link.download='tabela_revisoes.csv';document.body.appendChild(link);link.click();link.remove();URL.revokeObjectURL(url);}
 function refreshPage(){const page=document.querySelector('.review-table-page');if(page)page.innerHTML=directTablesHtml();bindPageActions();if(typeof globalThis.applyDisciplineColors==='function')globalThis.applyDisciplineColors();}
 async function persistReviewStartDate(value){
  value=String(value||'').trim();if(value&&!validDate(value))return;
  const next={...(state().settings||{}),reviewStartDate:value};
  try{
   if(typeof save!=='function')throw new Error('Função de salvamento indisponível.');
   await save('settings',next);
   if(state().settings)state().settings.reviewStartDate=value;
   reviewTableDate='';refreshPage();
   if(typeof toast==='function')toast(value?'Novo ciclo de revisões iniciado em '+formatDate(value)+'.':'Data-base removida. Ciclo original restaurado.');
  }catch(error){console.error(error);if(typeof toast==='function')toast(error?.message||'Não foi possível salvar a data.');else alert(error?.message||'Não foi possível salvar a data.');}
 }
 function bindPageActions(){const sort=document.getElementById('rt-sort'),discipline=document.getElementById('rt-discipline'),date=document.getElementById('rt-date');if(sort)sort.onchange=()=>{reviewTableSort=sort.value;refreshPage();};if(discipline)discipline.onchange=()=>{reviewTableDiscipline=discipline.value;refreshPage();};if(date)date.onchange=()=>{reviewTableDate=date.value;refreshPage();};const today=document.getElementById('rt-today'),clear=document.getElementById('rt-clear'),csv=document.getElementById('rt-csv'),print=document.getElementById('rt-print');if(today)today.onclick=()=>{reviewTableDate=currentServerDate();refreshPage();};if(clear)clear.onclick=()=>{reviewTableDate='';reviewTableDiscipline='ALL';reviewTableSort='discipline';refreshPage();};if(csv)csv.onclick=downloadCsv;if(print)print.onclick=()=>window.print();const startInput=document.getElementById('rt-review-start'),startSave=document.getElementById('rt-review-start-save'),startClear=document.getElementById('rt-review-start-clear');if(startSave)startSave.onclick=()=>persistReviewStartDate(startInput?.value||'');if(startClear)startClear.onclick=()=>persistReviewStartDate('');}
 function installNavigation(){if(typeof navItems==='undefined'||!Array.isArray(navItems))return;if(navItems.some(item=>item&&item[0]==='review-table'))return;const index=navItems.findIndex(item=>item&&item[0]==='reviews');navItems.splice(index>=0?index+1:navItems.length,0,['review-table','Tabela de revisões']);}
 function stripTables(html){const template=document.createElement('template');template.innerHTML=String(html||'');template.content.querySelectorAll('.review-calendar-card,.review-history-global,.qi-review-overview').forEach(node=>node.remove());return template.innerHTML;}
 installNavigation();
 if(typeof reviewsView==='function'&&sourceReviewView)reviewsView=function(){try{return stripTables(sourceReviewView());}catch(error){return sourceReviewView();}};
 function isReviewView(){return (typeof view!=='undefined'&&view==='review-table')||!!document.querySelector('[data-view="review-table"].active,button.active[data-view="review-table"]');}
 function forceReviewPage(){if(applyingReviewPage||!isReviewView())return;const main=document.querySelector('#main');if(!main)return;applyingReviewPage=true;try{if(!main.querySelector('.review-table-page'))main.innerHTML=viewHtml();bindPageActions();if(typeof renderNav==='function')renderNav();if(typeof globalThis.applyDisciplineColors==='function')globalThis.applyDisciplineColors();}finally{applyingReviewPage=false;}}
 if(typeof render==='function'){const baseRender=render;render=function(){installNavigation();const result=baseRender.apply(this,arguments);if(typeof view!=='undefined'&&view==='review-table')queueMicrotask(forceReviewPage);return result;};}
 document.addEventListener('click',event=>{if(event.target.closest?.('[data-view="review-table"]'))setTimeout(forceReviewPage,0);});
 document.addEventListener('DOMContentLoaded',()=>{installNavigation();if(typeof renderNav==='function')renderNav();setTimeout(forceReviewPage,0);const main=document.querySelector('#main');if(main)new MutationObserver(()=>{if(isReviewView()&&!main.querySelector('.review-table-page'))queueMicrotask(forceReviewPage);}).observe(main,{childList:true});},{once:true});
})();
