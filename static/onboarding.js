"use strict";
// === PRIMEIRO ACESSO GUIADO V3.14.0 · agenda semanal V3.33.0 · cursos, assuntos e hábitos V3.34.0 ===
// Para o aluno no próprio usuário, enquanto não informou nenhum horário livre e não concluiu este passo a passo.
// Passos: boas-vindas → objetivo (cursos UFPA/UEPA) → "Vamos montar sua semana": horários, dificuldade (1 a 5),
// assuntos (dos simulados ou da série anterior) → jeito de estudar → semana pronta.
const OB_ENERGY=[['manha','Manhã','Rendo melhor cedo'],['tarde','Tarde','Depois do almoço'],['noite','Noite','Quando a casa acalma'],['qualquer','Tanto faz','Me adapto']];
const OB_DISC=['Matemática','Física','Química','Biologia','Português','Literatura','Redação','História','Geografia','Filosofia','Sociologia','Inglês','Espanhol'];
const OB_LEVELS=['','Muito fácil','Fácil','Moderada','Difícil','Muito difícil'];
const OB_LEVEL_HELP=['','Entendo o conteúdo e resolvo exercícios com autonomia.','Tenho poucas dúvidas e geralmente consigo avançar sozinho.','Entendo parte do conteúdo e preciso de mais prática e revisão.','Tenho dúvidas frequentes e preciso retomar vários conceitos.','Tenho dificuldade com os conceitos básicos e preciso de mais tempo e orientação.'];
const OB_HABITS=[
 ['focus','Por quanto tempo você costuma manter o foco?',[['15','Até 15 minutos'],['25','Cerca de 25 minutos'],['40','Cerca de 40 minutos'],['60','1 hora ou mais']]],
 ['review','Como você revisa o que estudou?',[['reread','Releio o caderno ou o livro'],['exercises','Faço exercícios'],['recall','Respondo perguntas sem consultar'],['none','Quase não reviso']]],
 ['hard','Em que etapa você sente mais dificuldade?',[['start','Começar a estudar'],['remember','Lembrar do conteúdo depois'],['apply','Aplicar a teoria nos exercícios'],['constancy','Manter a constância']]]
];
const OB={WELCOME:0,GOAL:1,TIME:2,CHECK:3,HARD:4,TOPICS:5,HABITS:6,FINAL:7,DONE:8};
// v3.35.0: conferência dos horários (3 perguntas) depois da agenda e confirmação final antes de montar.
const OB_CHECKS=[['routine','Você já informou sua rotina e seus compromissos fixos?',''],['extra','Você já informou seus cursos extras e outras atividades, como academia, caso tenha alguma?','Se você não tem cursos extras nem outras atividades, confira essa parte da rotina e marque Sim.'],['free','Você já marcou os horários que estão livres para a montagem do seu cronograma?','']];
const ob={open:false,step:0,courses:null,energy:'',agenda:null,hard:new Map(),topics:null,marks:new Map(),grade:'',habits:{},checks:{},custom:[],nextWeek:'',result:null,busy:false,error:''};
const obH=k=>typeof window.qiHelpBtn==='function'?window.qiHelpBtn(k):'';
function obKey(v){return String(v||'').normalize('NFKD').replace(/[̀-ͯ]/g,'').toLowerCase().trim();}
function obEligible(){
 try{
  if(typeof ME==='undefined'||!ME||ME._studentView||ME.must_change)return false;
  if(!['aluno','user','especial'].includes(ME.role))return false;
  if(typeof P==='undefined'||!P||!P.settings||!Array.isArray(P.availability))return false;
  if(P.settings.onboardedAt)return false;
  if(P.availability.some(a=>a.status!=='unknown'))return false;
  return sessionStorage.getItem('qi:onboarding:later:'+ME.id)!=='1';
 }catch(_){return false;}
}
function obAgenda(){if(!ob.agenda)ob.agenda=window.qiAgenda?qiAgenda.fromSettings(P.settings):{entries:[],schoolConfig:null};return ob.agenda;}
function obCourses(){if(!ob.courses)ob.courses=window.qiCourses?qiCourses.fromSettings(P.settings):{choices:[],deciding:false,query:''};return ob.courses;}
function obMinutes(){return window.qiAgenda?qiAgenda.freeMinutes(obAgenda().entries):0;}
function obHours(min){const h=Math.floor(min/60),m=min%60;return h+'h'+(m?String(m).padStart(2,'0'):'');}
function obName(){return String((typeof P!=='undefined'&&P&&P.name)||ME.name||'').split(' ')[0];}
function obWeekLabel(n,text){return `<p class="ob-step-label">Vamos montar sua semana · ${n} de 4 · ${text}</p>`;}
function obStepWelcome(){
 return `<div class="ob-hero"><div class="ob-badge">Primeiro acesso</div><h1>Oi, ${esc(obName())}!</h1><p>Em poucos minutos o seu cronograma fica pronto. É só tocar nas opções.</p></div>
 <div class="ob-perks"><div class="ob-perk"><span class="ob-ico">🎓</span><strong>Seu curso em vista</strong><small>As notas de corte das suas opções na UFPA e na UEPA.</small></div>
 <div class="ob-perk"><span class="ob-ico">🗓️</span><strong>Semana montada</strong><small>Os estudos encaixados nos horários que você tem.</small></div>
 <div class="ob-perk"><span class="ob-ico">🎯</span><strong>Foco no que falta</strong><small>Os assuntos que você ainda não domina vêm primeiro.</small></div></div>`;
}
function obStepGoal(){
 const picker=window.qiCourses?qiCourses.pickerHtml(obCourses()):'';
 return `<h2>Qual é o seu objetivo? ${obH('courses')}</h2><p class="ob-sub">Escolha até 3 opções de curso e a modalidade de cada uma. Dá para mudar depois em <strong>Meus cursos</strong>, na Visão geral.</p>
 ${picker}
 <h2 class="ob-mt">Quando você rende mais? ${obH('energy')}</h2>
 <div class="ob-cards">${OB_ENERGY.map(([k,l,s])=>`<button type="button" class="ob-card ${ob.energy===k?'on':''}" data-act="ob-energy" data-v="${k}"><strong>${l}</strong><small>${s}</small></button>`).join('')}</div>`;
}
// v3.42.0: a série é perguntada no começo da semana. Quem ainda está no Ensino Médio recebe a indicação de
// cadastrar o horário da escola; quem já concluiu pula esse passo. A mesma resposta escolhe os conteúdos
// de revisão na etapa de assuntos, quando o aluno ainda não tem simulado.
const OB_GRADES=[['1em','1º ano'],['2em','2º ano'],['3em','3º ano'],['concluido','Já concluí o Ensino Médio']];
const obGradeLabel=g=>({'1em':'1º ano do Ensino Médio','2em':'2º ano do Ensino Médio','3em':'3º ano do Ensino Médio','concluido':'Ensino Médio concluído'})[g]||'';
const obInSchool=()=>!!ob.grade&&ob.grade!=='concluido';
function obStepTime(){
 if(!ob.grade&&P&&P.settings&&OB_GRADES.some(g=>g[0]===P.settings.schoolGrade))ob.grade=P.settings.schoolGrade;
 const tip=!ob.grade?'':obInSchool()
  ?`<p class="ob-grade-tip school" role="status"><span aria-hidden="true">🏫</span> Você está no <strong>${obGradeLabel(ob.grade)}</strong>: comece por <strong>Cadastrar horário escolar</strong>. As aulas entram na semana e o cronograma não marca estudos nesses horários.</p>`
  :`<p class="ob-grade-tip done" role="status"><span aria-hidden="true">🎓</span> Como você já concluiu o Ensino Médio, não precisa cadastrar horário escolar. Marque seus compromissos (cursinho, trabalho, academia) e os horários <strong>livres para estudo</strong>.</p>`;
 return `${obWeekLabel(1,'Horários')}<h2>Como é a sua semana? ${obH('agenda')}</h2>
 <section class="ob-grade-ask"><h3>Você ainda está no Ensino Médio?</h3><div class="ob-chips" role="group" aria-label="Sua série">${OB_GRADES.map(([k,l])=>`<button type="button" class="ob-chip ${ob.grade===k?'on':''}" data-act="ob-school-grade" data-v="${k}" aria-pressed="${ob.grade===k}">${l}</button>`).join('')}</div>${tip}</section>
 <p class="ob-sub">${obInSchool()||!ob.grade?'Comece pelo <strong>horário da escola</strong>. Depois toque':'Toque'} nos espaços vazios para marcar ${obInSchool()||!ob.grade?'outros ':''}<strong>compromissos</strong> e os horários <strong>livres para estudo</strong>. Os estudos e as revisões vão para os horários livres.</p>
 <div class="ob-time ${!ob.grade?'':obInSchool()?'in-school':'no-school'}">${window.qiAgenda?qiAgenda.markup():'<p class="ob-error">Não foi possível abrir a agenda. Recarregue a página.</p>'}</div>`;
}
function obHardList(){
 const own=(P.subjects||[]).filter(s=>s.kind==='study').map(s=>s.name);
 const school=window.qiAgenda?qiAgenda.schoolSubjects(obAgenda()):[];
 const seen=new Set();
 return [...school,...OB_DISC,...own].filter(n=>{const k=obKey(n);if(!k||seen.has(k))return false;seen.add(k);return true;});
}
function obStepHard(){
 const list=obHardList();
 return `${obWeekLabel(2,'Dificuldade')}<h2>Como você se sente em cada disciplina? ${obH('difficulty')}</h2><p class="ob-sub">Dê uma nota de <strong>1 a 5</strong> para quantas quiser. As mais difíceis ganham mais espaço na semana.</p>
 <details class="ob-scale" open><summary>O que significa cada nota</summary><ol class="ob-scale-list">${[1,2,3,4,5].map(v=>`<li><strong>${v} — ${OB_LEVELS[v]}</strong><span>${OB_LEVEL_HELP[v]}</span></li>`).join('')}</ol></details>
 <div class="ob-levels" role="list">${list.map(n=>{const lv=ob.hard.get(n)||0;return `<div class="ob-level-row ${lv?'on':''}" role="listitem"><div><strong>${esc(n)}</strong><small>${lv?esc(lv+' — '+OB_LEVELS[lv]+': '+OB_LEVEL_HELP[lv]):'Sem nota'}</small></div>
  <div class="ob-level-btns" role="group" aria-label="Nota de dificuldade em ${esc(n)}">${[1,2,3,4,5].map(v=>`<button type="button" class="ob-lv ${lv===v?'on':''}" data-act="ob-level" data-v="${esc(n)}" data-lv="${v}" aria-pressed="${lv===v}" aria-label="${esc(n)}: nota ${v}, ${OB_LEVELS[v]}" title="${v} — ${OB_LEVELS[v]}">${v}</button>`).join('')}</div></div>`;}).join('')}</div>
 <div class="ob-level-tools"><button type="button" class="ob-link" data-act="ob-level-all">Dar nota 3 às que faltam</button><button type="button" class="ob-link" data-act="ob-level-clear">Limpar</button></div>
 <p class="ob-count">${ob.hard.size} de ${list.length} com nota</p>`;
}
// ---------- assuntos ----------
function obTopicKey(d,t,year){return d+'|'+(year||'')+'|'+t;}
async function obLoadTopics(){
 ob.topics={loading:true};obRender();
 try{const d=await api('/api/first-access/topics',{user:target,grade:ob.grade});ob.topics=d;}
 catch(e){ob.topics={error:e.message||'Não foi possível carregar os assuntos.'};}
 obRender();
}
function obLevelOf(name){let lv=0;ob.hard.forEach((v,k)=>{if(obKey(k)===obKey(name))lv=v;});return lv;}
// v3.35.0: assuntos que o próprio aluno quer revisar ou estudar.
function obCustomBox(){
 const names=[...new Set([...obHardList(),...((ob.topics&&ob.topics.disciplines)||[]).map(d=>d.name)])];
 return `<section class="ob-custom"><h3>Quer incluir outro assunto? ${obH('custom')}</h3>
 <div class="ob-custom-form"><label>Disciplina<select id="ob-custom-disc">${names.map(n=>`<option>${esc(n)}</option>`).join('')}</select></label>
 <label class="ob-custom-title">Assunto<input id="ob-custom-title" maxlength="120" placeholder="Ex.: Equilíbrio químico"></label>
 <label>Quero<select id="ob-custom-state"><option value="difficult">Revisar</option><option value="not_studied">Estudar pela primeira vez</option></select></label>
 <button type="button" class="secondary" data-act="ob-custom-add">Adicionar</button></div>
 ${ob.custom.length?`<ul class="ob-custom-list">${ob.custom.map((c,i)=>`<li><span><strong>${esc(c.title)}</strong> · ${esc(c.discipline)} · ${c.state==='not_studied'?'estudar':'revisar'}</span><button type="button" class="cg-remove" data-act="ob-custom-del" data-i="${i}" aria-label="Tirar ${esc(c.title)}">Tirar</button></li>`).join('')}</ul>`:''}</section>`;
}
function obSortedDisciplines(list){return list.slice().sort((a,b)=>obLevelOf(b.name)-obLevelOf(a.name)||a.name.localeCompare(b.name,'pt-BR'));}
function obStepTopics(){
 const t=ob.topics,head=obWeekLabel(3,'Assuntos');
 if(!t)return head+'<p>Carregando…</p>';
 if(t.loading)return head+'<h2>Quais assuntos precisam de atenção?</h2><p class="ob-sub">Carregando os assuntos…</p>';
 if(t.error)return head+`<h2>Quais assuntos precisam de atenção?</h2><p class="ob-error">${esc(t.error)}</p><button type="button" class="ob-link" data-act="ob-topics-retry">Tentar de novo</button>`;
 if(t.source==='exams'){
  const wrongTotal=t.disciplines.reduce((n,d)=>n+d.topics.filter(x=>x.wrong).length,0);
  return `${head}<h2>Quais assuntos você já estudou? ${obH('topicsExams')}</h2><p class="ob-sub">Estes são os assuntos das questões dos seus simulados do QI. Marque <strong>Já estudei</strong> ou <strong>Ainda não estudei</strong>. ${wrongTotal?`Os ${wrongTotal} assuntos com <span class="ob-wrong-mark">erro</span> vêm primeiro: mesmo já estudados, merecem revisão.`:''}</p>
  <div class="ob-topics">${obSortedDisciplines(t.disciplines).map((d,i)=>{const done=d.topics.filter(x=>ob.marks.has(obTopicKey(d.name,x.title,x.year))).length;
   return `<details class="ob-topic-group" ${i<2?'open':''}><summary><strong>${esc(d.name)}</strong><span>${done} de ${d.topics.length} marcados${d.topics.some(x=>x.wrong)?` · ${d.topics.filter(x=>x.wrong).length} com erro`:''}</span></summary>
   <ul>${d.topics.map(x=>{const k=obTopicKey(d.name,x.title,x.year),m=ob.marks.get(k);return `<li class="ob-topic ${x.wrong?'has-error':''}"><div><strong>${esc(x.title)}</strong>${x.wrong?`<span class="ob-wrong-mark">Errou ${x.wrong} de ${x.asked} ${x.asked>1?'questões':'questão'}</span>`:`<small>${x.asked} ${x.asked>1?'questões':'questão'}, sem erro</small>`}</div>
    <div class="ob-topic-btns" role="group" aria-label="${esc(x.title)}"><button type="button" class="ob-tp ${m==='studied'?'on':''}" data-act="ob-topic" data-k="${esc(k)}" data-s="studied" aria-pressed="${m==='studied'}">Já estudei</button><button type="button" class="ob-tp ${m==='not_studied'?'on':''}" data-act="ob-topic" data-k="${esc(k)}" data-s="not_studied" aria-pressed="${m==='not_studied'}">Ainda não estudei</button></div></li>`;}).join('')}</ul></details>`;}).join('')}</div>${obCustomBox()}`;
 }
 const grades=(t.grades||[]).map(g=>`<button type="button" class="ob-chip ${ob.grade===g.id?'on':''}" data-act="ob-grade" data-v="${esc(g.id)}">${esc(g.label)}</button>`).join('');
 const list=ob.grade&&t.grade===ob.grade?`<p class="ob-sub ob-mt">Conteúdos do <strong>${esc(t.previousLabel)}</strong>. Toque nos assuntos em que você teve dificuldade: eles entram como revisão inicial. ${obH('topicsGrade')}</p>
  <div class="ob-topics">${obSortedDisciplines(t.disciplines).map((d,i)=>{const n=d.topics.filter(x=>ob.marks.has(obTopicKey(d.name,x.title,x.year))).length;return `<details class="ob-topic-group" ${i<3?'open':''}><summary><strong>${esc(d.name)}</strong><span>${n?n+' marcado(s)':'Nenhum marcado'}</span></summary>
  ${[...new Set(d.topics.map(x=>x.year||''))].map(year=>`${year?`<p class="ob-year">${esc(year)}</p>`:''}<div class="ob-chips">${d.topics.filter(x=>(x.year||'')===year).map(x=>{const k=obTopicKey(d.name,x.title,x.year),on=ob.marks.has(k);return `<button type="button" class="ob-chip ${on?'on':''}" data-act="ob-topic" data-k="${esc(k)}" data-s="difficult" aria-pressed="${on}">${esc(x.title)}</button>`;}).join('')}</div>`).join('')}</details>`;}).join('')}</div>`:'';
 if(ob.grade)return `${head}<h2>Quais conteúdos merecem revisão? ${obH('grade')}</h2><p class="ob-sub">Ainda não há resultados de simulados na sua conta. Como você informou <strong>${esc(obGradeLabel(ob.grade))}</strong>, mostramos os conteúdos ${ob.grade==='concluido'?'dos três anos':'das séries anteriores'} para você apontar onde teve dificuldade.</p><details class="ob-grade-change"><summary>Trocar a série</summary><div class="ob-chips">${grades}</div></details>${list}${obCustomBox()}`;
 return `${head}<h2>Em qual série você está atualmente? ${obH('grade')}</h2><p class="ob-sub">Ainda não há resultados de simulados na sua conta. Com a série, mostramos os conteúdos das séries anteriores para você apontar onde teve dificuldade. Quem já concluiu o Ensino Médio vê os três anos.</p><div class="ob-chips">${grades}</div>${list}${ob.grade?obCustomBox():''}`;
}
function obStepHabits(){
 const tips=typeof window.qiStudyTips==='function'?window.qiStudyTips(ob.habits):[];
 return `<p class="ob-step-label">Seu jeito de estudar</p><h2>Como você costuma estudar? ${obH('habits')}</h2><p class="ob-sub">Três perguntas rápidas. Com as respostas, sugerimos técnicas de estudo. Usar ou não é escolha sua.</p>
 ${OB_HABITS.map(([k,q,opts])=>`<fieldset class="ob-habit"><legend>${q}</legend><div class="ob-chips">${opts.map(([v,l])=>`<button type="button" class="ob-chip ${ob.habits[k]===v?'on':''}" data-act="ob-habit" data-k="${k}" data-v="${v}" aria-pressed="${ob.habits[k]===v}">${l}</button>`).join('')}</div></fieldset>`).join('')}
 ${tips.length?`<div class="ob-tips"><h3>Sugestões para você</h3>${tips.map(t=>`<div class="ob-tip"><strong>${esc(t.title)}</strong><p>${esc(t.why)}</p><p class="ob-tip-ex"><b>Exemplo:</b> ${esc(t.example)}</p></div>`).join('')}<p class="micro">Elas ficam em <strong>Técnicas de estudo</strong>, na Visão geral, para consultar quando quiser.</p></div>`:''}`;
}
function obStepDone(){
 const total=obMinutes(),r=ob.result||{};
 return `<div class="ob-hero ob-done"><div class="ob-burst" aria-hidden="true">${Array.from({length:14},(_,i)=>`<i data-i="${i}"></i>`).join('')}</div><p class="ob-badge">Vamos montar sua semana · 4 de 4</p><h1>Sua semana está pronta!</h1>
 <p>${total?`${obHours(total)} livres por semana`:'Horários a definir'}${obFocus().length?' · foco em '+esc(obFocus().join(', ')):''}.</p></div>
 ${ob.nextWeek?`<p class="ob-total on">Esta semana não tem mais horários livres pela frente, então já montamos a <strong>semana que começa na segunda-feira, ${esc(ob.nextWeek)}</strong>.</p>`:''}
 <ul class="ob-next"><li><strong>Quadro semanal:</strong> ${r.sessions?`${r.sessions} bloco(s) de estudo e revisão já distribuídos nos seus horários livres.`:'seus horários já aparecem lá.'}${r.reviews?` ${r.reviews} revisão(ões) de assuntos marcados.`:''}${r.studies?` ${r.studies} assunto(s) novo(s) para estudar.`:''}</li>
 <li><strong>Editar horários:</strong> na Visão geral e no Quadro semanal, quando a rotina mudar.</li><li><strong>Técnicas de estudo e Meus cursos:</strong> na Visão geral.</li></ul>
 <div class="ob-tour-offer"><div><strong>Conhecendo o Meu Cronograma</strong><small>Um passeio rápido que mostra cada aba e como usar.</small></div><button type="button" class="secondary" data-act="ob-tour">Fazer o passeio</button></div>`;
}
function obFocus(){return [...ob.hard].filter(([,lv])=>lv>=4).sort((a,b)=>b[1]-a[1]).map(([n])=>n);}
function obStepCheck(){
 const total=obMinutes();
 return `${obWeekLabel(1,'Conferir horários')}<h2>Antes de seguir, confira seus horários ${obH('check')}</h2><p class="ob-sub">Marque <strong>Sim</strong> nas três perguntas para avançar. ${total?`Você marcou <strong>${obHours(total)}</strong> livres por semana.`:''}</p>${total&&window.qiAgenda&&qiAgenda.bandHtml?qiAgenda.bandHtml(total):''}
 <ol class="ob-confirms">${OB_CHECKS.map(([k,q,hint])=>`<li class="ob-confirm ${ob.checks[k]?'on':''}"><div><strong>${q}</strong>${hint?`<small>${hint}</small>`:''}</div><button type="button" class="ob-tp ${ob.checks[k]?'on':''}" data-act="ob-check" data-k="${k}" aria-pressed="${!!ob.checks[k]}">Sim</button></li>`).join('')}</ol>
 ${total?'':'<p class="ob-error" role="alert">Nenhum período está marcado como <strong>Livre para estudo</strong>. Volte e cadastre pelo menos um antes de avançar.</p>'}`;
}
function obStepFinal(){
 const total=obMinutes();
 return `${obWeekLabel(4,'Montar')}<h2>Posso montar seu cronograma? ${obH('final')}</h2><p class="ob-sub">Vou usar somente os períodos que você marcou como <strong>Livre para estudo</strong>${total?` (${obHours(total)} por semana)`:''}.</p>
 <div class="ob-example"><p class="ob-example-title">Exemplo de horário disponível no sistema</p>
 <p class="ob-example-text">Segunda-feira, das 14h às 15h30 · Livre para estudo</p>
 <div class="ob-example-grid" aria-hidden="true"><div class="ob-example-day">Segunda</div><div class="grid-event free-time">14:00–15:30<br>Livre para estudo</div><div class="ob-example-blank">15:30–17:00<br><small>em branco</small></div></div>
 <p class="ob-example-note">Se esse mesmo período estiver em branco, ele fica fora do cronograma.</p></div>`;
}
const OB_STEPS=[obStepWelcome,obStepGoal,obStepTime,obStepCheck,obStepHard,obStepTopics,obStepHabits,obStepFinal,obStepDone];
function obCanNext(){if(ob.step===OB.TIME)return obMinutes()>0&&!!ob.grade;if(ob.step===OB.CHECK)return obMinutes()>0&&OB_CHECKS.every(([k])=>ob.checks[k]);if(ob.step===OB.FINAL)return obMinutes()>0;return true;}
function obRender(){
 let box=document.getElementById('ob-overlay');
 if(!ob.open){if(box)box.remove();document.body.classList.remove('ob-lock');if(window.qiCourses)qiCourses.bind(null,()=>{});return;}
 if(!box){box=document.createElement('div');box.id='ob-overlay';box.setAttribute('role','dialog');box.setAttribute('aria-modal','true');box.setAttribute('aria-label','Primeiro acesso');document.body.appendChild(box);document.body.classList.add('ob-lock');}
 const last=OB_STEPS.length-1,s=ob.step;
 const nextLabel=s===OB.WELCOME?'Vamos lá':s===OB.FINAL?'Montar meu cronograma':s===last?'Ver minha semana':'Continuar';
 const scrollBox=box.querySelector('.ob-panel'),keep=scrollBox&&Number(scrollBox.dataset.step)===s?scrollBox.scrollTop:0;
 box.innerHTML=`<div class="ob-panel ${s===OB.TIME?'ob-wide':''}" data-step="${s}">
  <div class="ob-progress" aria-hidden="true"><span data-w="${Math.round(100*s/last)}"></span></div>
  <div class="ob-body" data-step="${s}">${OB_STEPS[s]()}</div>
  ${ob.error?`<p class="ob-error" role="alert">${esc(ob.error)}</p>`:''}
  <div class="ob-actions">${s===OB.CHECK||s===OB.FINAL?'<button type="button" class="ob-back" data-act="ob-edit-times">Voltar e editar horários</button>':s>0&&s<last?'<button type="button" class="ob-back" data-act="ob-back">Voltar</button>':s===0?'<button type="button" class="ob-back" data-act="ob-later">Fazer depois</button>':'<span></span>'}
  <button type="button" class="ob-next" data-act="ob-next" ${obCanNext()&&!ob.busy?'':'disabled'}>${ob.busy?'Montando…':nextLabel}</button></div></div>`;
 const panel=box.querySelector('.ob-panel');if(keep)panel.scrollTop=keep;
 box.querySelectorAll('[data-w]').forEach(e=>{e.style.width=e.dataset.w+'%';});
 box.querySelectorAll('.ob-burst i').forEach(e=>{e.style.setProperty('--i',e.dataset.i);});
 if(s===OB.GOAL&&window.qiCourses){qiCourses.bind(obCourses(),obRender);qiCourses.whenLoaded(()=>{if(ob.open&&ob.step===OB.GOAL&&!box.querySelector('.cg-picker'))obRender();});}
 if(s===OB.TIME&&window.qiAgenda)qiAgenda.attach(obAgenda(),min=>{const n=box.querySelector('.ob-next');if(n){n.disabled=!min||!ob.grade||ob.busy;n.title=!ob.grade?'Responda se você ainda está no Ensino Médio':min?'':'Marque pelo menos um horário livre para estudo';}});
 if(!keep){const focus=box.querySelector(s===OB.TIME?(ob.grade?(obInSchool()?'.ag-school-open':'.ob-next'):'[data-act="ob-school-grade"]'):'.ob-next');if(focus&&!ob.busy)focus.focus({preventScroll:true});}
}
async function obCall(op,data){const r=await api('/api/action',{user:target,version:S.version,op,data});S=r;P=r.profile;return r;}
function obPlanned(from,to){return (P.sessions||[]).filter(x=>x.status==='planned'&&x.date>=from&&x.date<=to).length;}
function obDayMonth(iso){const [y,m,d]=String(iso).split('-');return d+'/'+m;}
function obTopicsPayload(){
 const out=[],t=ob.topics;if(!t||!t.disciplines)return out;
 t.disciplines.forEach(d=>d.topics.forEach(x=>{const m=ob.marks.get(obTopicKey(d.name,x.title,x.year));if(!m)return;
  out.push({discipline:d.name,title:x.title,topic:x.topic||(x.year?'Conteúdo do '+x.year:''),state:m,wrong:x.wrong||0,contentId:x.contentId||''});}));
 ob.custom.forEach(c=>out.push({discipline:c.discipline,title:c.title,topic:'Incluído pelo aluno',state:c.state,wrong:0,contentId:''}));
 return out;
}
async function obFinish(){
 ob.busy=true;ob.error='';obRender();
 try{
  if(window.qiCourses)await obCall('course_goals',qiCourses.payload(obCourses()));
  const settings={};
  if(ob.energy)settings.preferred=ob.energy;
  const total=obMinutes(),current=Number(P.settings&&P.settings.weeklyGoal)||0;
  if(total&&current>Math.round(total*0.8))settings.weeklyGoal=Math.max(60,Math.round(total*0.8/10)*10);
  // A agenda vira disponibilidade (blocos livres) e compromissos semanais (escola e outros compromissos).
  await obCall('week_agenda',{...qiAgenda.payload(obAgenda()),settings});
  const topics=obTopicsPayload();
  await obCall('first_week',{levels:Object.fromEntries(ob.hard),topics,habits:ob.habits,grade:ob.grade,finish:true});
  ob.nextWeek='';
  const result={reviews:topics.filter(x=>x.state!=='not_studied'&&(x.state==='difficult'||x.wrong)).length,studies:topics.filter(x=>x.state==='not_studied').length,sessions:0};
  if((P.subjects||[]).some(s=>s.active&&s.kind==='study')&&typeof weekOf==='function'){
   const thisWeek=weekOf(S.serverDate);
   try{await obCall('generate',{week:thisWeek});}catch(_){/* a semana pode ser gerada depois no Quadro semanal */}
   result.sessions=obPlanned(S.serverDate,add(thisWeek,6));
   // Sem horário livre pela frente nesta semana (ex.: primeiro acesso numa sexta à noite): já monta a próxima.
   if(!result.sessions){
    const next=add(thisWeek,7);
    try{await obCall('generate',{week:next});result.sessions=obPlanned(next,add(next,6));if(result.sessions){week=next;ob.nextWeek=obDayMonth(add(next,1));}}catch(_){}
   }
  }
  ob.result=result;
  try{if(typeof loadCalendar==='function')await loadCalendar();}catch(_){}
  ob.step=OB.DONE;
 }catch(e){ob.error=(e&&e.message)||'Não foi possível salvar. Tente de novo.';}
 finally{ob.busy=false;obRender();}
}
acts['ob-energy']=el=>{ob.energy=el.dataset.v;obRender();};
function obKeepScroll(fn,sel){const box=document.querySelector('#ob-overlay '+sel),top=box?box.scrollTop:0;fn();obRender();const again=document.querySelector('#ob-overlay '+sel);if(again)again.scrollTop=top;}
acts['ob-level']=el=>obKeepScroll(()=>{const n=el.dataset.v,lv=Number(el.dataset.lv);if(ob.hard.get(n)===lv)ob.hard.delete(n);else ob.hard.set(n,lv);},'.ob-levels');
acts['ob-level-all']=()=>obKeepScroll(()=>{obHardList().forEach(n=>{if(!ob.hard.has(n))ob.hard.set(n,3);});},'.ob-levels');
acts['ob-level-clear']=()=>obKeepScroll(()=>ob.hard.clear(),'.ob-levels');
acts['ob-topic']=el=>{
 const k=el.dataset.k,s=el.dataset.s,open=[...document.querySelectorAll('#ob-overlay .ob-topic-group')].map(d=>d.open),box=document.querySelector('#ob-overlay .ob-topics'),top=box?box.scrollTop:0;
 if(ob.marks.get(k)===s)ob.marks.delete(k);else ob.marks.set(k,s);
 obRender();document.querySelectorAll('#ob-overlay .ob-topic-group').forEach((d,i)=>{if(i<open.length)d.open=open[i];});
 const again=document.querySelector('#ob-overlay .ob-topics');if(again)again.scrollTop=top;
};
acts['ob-grade']=el=>{if(ob.grade===el.dataset.v)return;ob.grade=el.dataset.v;ob.marks.clear();obLoadTopics();};
acts['ob-school-grade']=el=>{const first=!ob.grade;if(ob.grade!==el.dataset.v){ob.grade=el.dataset.v;ob.marks.clear();ob.topics=null;}obRender();
 if(window.qiAgenda&&qiAgenda.introOptions)qiAgenda.introOptions({school:obInSchool()}); // o "?" reabre com os passos certos
 if(first&&window.qiAgenda)qiAgenda.intro(false,{school:obInSchool()});};
acts['ob-topics-retry']=()=>obLoadTopics();
acts['ob-habit']=el=>{const k=el.dataset.k,v=el.dataset.v;if(ob.habits[k]===v)delete ob.habits[k];else ob.habits[k]=v;obRender();};
acts['ob-back']=()=>{ob.error='';ob.step=Math.max(0,ob.step-1);obRender();};
acts['ob-later']=()=>{try{sessionStorage.setItem('qi:onboarding:later:'+ME.id,'1');}catch(_){}ob.open=false;obRender();};
acts['ob-next']=async()=>{
 if(ob.busy||!obCanNext())return;
 if(ob.step===OB.FINAL)return obFinish();
 if(ob.step===OB.DONE){ob.open=false;obRender();view='calendar';try{if(typeof loadCalendar==='function')await loadCalendar();}catch(_){}render();return;}
 ob.error='';ob.step++;
 if(ob.step===OB.TOPICS&&!ob.topics)return obLoadTopics();
 obRender();
 if(ob.step===OB.TIME&&window.qiAgenda&&ob.grade)qiAgenda.intro(false,{school:obInSchool()});
};
acts['ob-tour']=async()=>{ob.open=false;obRender();view='home';try{if(typeof loadCalendar==='function')await loadCalendar();}catch(_){}render();if(typeof window.qiTourStart==='function')setTimeout(window.qiTourStart,200);};
acts['ob-custom-add']=()=>{const t=(document.getElementById('ob-custom-title')?.value||'').trim(),d=document.getElementById('ob-custom-disc')?.value||'',st=document.getElementById('ob-custom-state')?.value||'difficult';
 if(!t){document.getElementById('ob-custom-title')?.focus();return;}
 if(!ob.custom.some(c=>obKey(c.title)===obKey(t)&&c.discipline===d))ob.custom.push({discipline:d,title:t.slice(0,120),state:st==='not_studied'?'not_studied':'difficult'});
 const box=document.querySelector('#ob-overlay .ob-panel'),top=box?box.scrollTop:0;obRender();const again=document.querySelector('#ob-overlay .ob-panel');if(again)again.scrollTop=top;document.getElementById('ob-custom-title')?.focus();};
acts['ob-custom-del']=el=>{ob.custom.splice(Number(el.dataset.i),1);obRender();};
acts['ob-check']=el=>{const k=el.dataset.k;ob.checks[k]=!ob.checks[k];obRender();};
acts['ob-edit-times']=()=>{ob.error='';ob.step=OB.TIME;obRender();};
document.addEventListener('keydown',e=>{if(ob.open&&e.key==='Escape'&&ob.step===0)acts['ob-later']();});
// O guia rápido de cada aba espera o primeiro acesso terminar, para não abrir duas janelas ao mesmo tempo.
window.qiOnboardingPending=()=>ob.open||obEligible()||!!window.qiTourActive||!!window.qiNoticePending;
(function obInstall(){
 if(typeof render!=='function'||typeof acts==='undefined')return;
 const baseRender=render;
 render=function(){const out=baseRender.apply(this,arguments);try{if(!ob.open&&obEligible()){ob.open=true;ob.step=0;obRender();}}catch(_){}return out;};
})();
