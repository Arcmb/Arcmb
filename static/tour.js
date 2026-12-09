"use strict";
// === AJUDA "?" E PASSEIO "CONHECENDO O MEU CRONOGRAMA" V3.35.0 ===
// - qiHelpBtn(chave): botão "?" que explica uma opção (usado no primeiro acesso).
// - Passeio: abre cada aba do aluno, destaca o item do menu e explica para que serve e como usar.
(function(){
// ---------- ajuda "?" ----------
const HELP={
 courses:['Cursos de interesse','Escolha até 3 opções de curso na UFPA e na UEPA. Para cada uma você vê as notas de corte cadastradas pela escola. Isso ajuda a acompanhar a sua meta, mas não muda o cronograma. Dá para trocar depois em Meus cursos, na Visão geral.'],
 modality:['Modalidade de concorrência','É a forma como você concorre à vaga: ampla concorrência ou uma das cotas (por exemplo, escola pública). Cada modalidade tem uma nota de corte diferente. Se não souber, escolha Ampla concorrência e troque depois.'],
 cutoff:['Nota de corte','É a menor nota que garantiu vaga naquele curso, campus e modalidade, em cada chamada (1ª chamada, 2ª chamada...). Quando a escola ainda não cadastrou a nota, aparece "Nota de corte indisponível".'],
 deciding:['Ainda estou decidindo','Siga sem escolher um curso agora. O cronograma funciona normalmente, e você pode escolher os cursos quando quiser em Meus cursos.'],
 energy:['Quando você rende mais?','O cronograma coloca os estudos primeiro nesse turno. Se faltar tempo nele, usa os outros horários que você marcar como Livre para estudo. "Tanto faz" distribui sem preferência.'],
 agenda:['Agenda da semana','Compromisso: horário ocupado (aula, curso, academia, trabalho). Livre para estudo: horário em que o cronograma pode colocar estudos e revisões. Horário em branco fica fora do cronograma. Comece pelo horário da escola e depois toque nos espaços vazios.'],
 check:['Por que conferir?','O cronograma só usa o que está na agenda. Conferir antes evita estudos marcados em horário de aula, curso ou academia, e garante que nenhum horário livre ficou de fora.'],
 difficulty:['Nota de dificuldade','De 1 (muito fácil) a 5 (muito difícil). Quanto maior a nota, mais tempo a disciplina ganha na semana (cerca de 1h, 1h30 ou 2h) e mais prioridade ela tem quando falta tempo. Dá para mudar depois em Disciplinas e metas.'],
 topicsExams:['Assuntos dos simulados','São os assuntos das questões dos seus simulados do QI. "Já estudei" com erro vira revisão; "Ainda não estudei" vira um bloco de estudo; "Já estudei" sem erro não acrescenta nada. Os assuntos com erro aparecem destacados.'],
 topicsGrade:['Conteúdos das séries anteriores','A escola cadastra os conteúdos de cada série. Marque os assuntos em que você teve dificuldade: eles entram como revisões no começo do seu cronograma. Quem está no 3º ano vê o 1º e o 2º; quem já concluiu vê os três anos.'],
 custom:['Incluir outro assunto','Escreva um assunto que você quer revisar ou estudar e escolha a disciplina. "Revisar" vira uma revisão logo no começo; "Estudar pela primeira vez" vira um bloco de estudo. Depois, em Conteúdos estudados, você pode cadastrar outros quando quiser.'],
 grade:['Série atual','Serve para mostrar os conteúdos que você já deveria ter visto. Escolha a série que você está cursando agora.'],
 habits:['Seu jeito de estudar','Três perguntas rápidas. As respostas geram sugestões de técnicas de estudo, com exemplo. Usar ou não é escolha sua: elas não mudam o cronograma.'],
 final:['Montar o cronograma','O sistema distribui estudos e revisões só nos horários marcados como Livre para estudo, começando pelo turno em que você rende mais e dando mais espaço às disciplinas com nota mais alta. Dá para refazer depois em Quadro semanal → Gerar / recalcular.']
};
function helpBtn(key){const h=HELP[key];if(!h)return '';return `<button type="button" class="qi-help" data-act="qi-help" data-k="${key}" aria-label="O que é: ${esc(h[0])}" title="O que é isto?">?</button>`;}
function openHelp(key){
 // v3.41.0: o "?" da agenda reabre o tutorial com os dois passos.
 if(key==='agenda'&&window.qiAgenda&&typeof window.qiAgenda.intro==='function')return window.qiAgenda.intro(true);
 const h=HELP[key];if(!h)return;
 let d=document.getElementById('qi-help-dialog');
 if(!d){d=document.createElement('dialog');d.id='qi-help-dialog';d.className='ag-dialog qi-help-dialog';d.setAttribute('aria-labelledby','qi-help-title');
  d.innerHTML='<h2 id="qi-help-title"></h2><p id="qi-help-text"></p><form method="dialog" class="ag-form"><div class="ag-actions"><button class="ag-primary">Entendi</button></div></form>';document.body.appendChild(d);}
 d.querySelector('#qi-help-title').textContent=h[0];d.querySelector('#qi-help-text').textContent=h[1];
 if(!d.open)d.showModal();
}
acts['qi-help']=el=>openHelp(el.dataset.k);
window.qiHelpBtn=helpBtn;window.qiHelpOpen=openHelp;

// ---------- passeio ----------
const STEPS=[
 {views:['home'],title:'Visão geral',why:'Seu ponto de partida: o que fazer hoje e como está a semana.',how:['O bloco Hoje mostra os estudos e as revisões do dia.','Meus horários, Meus cursos e Técnicas de estudo ficam aqui.','Volte aqui todo dia para saber o que vem a seguir.']},
 {views:['calendar'],title:'Quadro semanal',why:'Sua semana inteira, em blocos.',how:['Cinza é compromisso, verde é livre para estudo e os blocos coloridos são estudos e revisões.','Depois de estudar, toque no bloco e marque feito, parcial ou não feito.','Mudou a rotina? Use Editar horários. Para refazer a semana, Gerar / recalcular.']},
 {views:['review-table','reviews'],title:'Revisões',why:'Os conteúdos que precisam voltar, nas datas certas para você não esquecer.',how:['As atrasadas aparecem primeiro: faça as de hoje antes de conteúdo novo.','Cada revisão tem teoria e exercícios.','Não deu tempo? Remarque em vez de acumular.']},
 {views:['performance'],title:'Desempenho',why:'Como você foi nos simulados.',how:['Nota TRI por área, acertos e evolução ao longo do ano.','Veja as disciplinas e os assuntos em que mais errou.','Esses erros já entram nas suas revisões.']},
 {views:['reports'],title:'Meus relatórios',why:'Relatórios que a escola publica para você.',how:['Toque em um relatório para abrir.','Eles aparecem aqui assim que a coordenação publica.']},
 {views:['routine'],title:'Rotina e horários',why:'Onde ficam a escola, os compromissos e os horários livres para estudo.',how:['O cronograma só usa os horários marcados como Livre para estudo.','Use Editar horários sempre que a rotina mudar.','No fim da página, as Sugestões de rotina explicam cada perfil de estudo.']},
 {views:['subjects'],title:'Disciplinas e metas',why:'Suas disciplinas, uma por linha, com dificuldade, importância e tempo por semana.',how:['Quanto mais difícil e importante, mais espaço a disciplina ganha.','Use Editar para mudar a nota, o tempo ou pausar uma disciplina.']},
 {views:['contents'],title:'Conteúdos estudados',why:'O registro do que você estudou e quando.',how:['Registre cada assunto depois de estudar.','É daqui que nascem as revisões espaçadas.','Os erros dos simulados também entram aqui.']},
 {views:['checks'],title:'Histórico',why:'Tudo o que você registrou em cada bloco.',how:['Mostra o tempo, os acertos e se você precisou de ajuda.','Esses registros ajustam as próximas revisões e a carga da semana.']},
 {views:['password'],title:'Minha senha',why:'Troque sua senha quando quiser.',how:['Use pelo menos 12 caracteres e não repita senhas de outros sites.']},
 {views:[],title:'Pronto!',why:'Agora você conhece o Meu Cronograma.',how:['Em cada aba, o botão "? Ajuda" explica a tela.','Em Conhecendo o Meu Cronograma, no menu, você refaz o passeio ou lê a explicação de cada aba.']}
];
const tour={on:false,steps:[],i:0};
const studentScreen=()=>typeof ME!=='undefined'&&ME&&(['aluno','user','especial'].includes(ME.role)||ME._studentView);
function navBtn(view){return document.querySelector(`#nav button[data-view="${view}"]`);}
function stepsAvailable(){return STEPS.map(s=>({...s,view:s.views.find(v=>navBtn(v))})).filter(s=>!s.views.length||s.view);}
function clearFocus(){document.querySelectorAll('.tour-focus').forEach(x=>x.classList.remove('tour-focus'));}
function paint(){
 let card=document.getElementById('tour-card');
 if(!tour.on){if(card)card.remove();clearFocus();window.qiTourActive=false;return;}
 const s=tour.steps[tour.i],n=tour.steps.length,last=tour.i===n-1;
 if(!card){card=document.createElement('section');card.id='tour-card';card.setAttribute('role','dialog');card.setAttribute('aria-label','Conhecendo o Meu Cronograma');card.setAttribute('aria-live','polite');document.body.appendChild(card);}
 card.innerHTML=`<p class="tour-kicker">Conhecendo o Meu Cronograma · ${tour.i+1} de ${n}</p><h2>${esc(s.title)}</h2><p class="tour-why">${esc(s.why)}</p>
 <ul>${s.how.map(x=>`<li>${esc(x)}</li>`).join('')}</ul>
 <div class="tour-progress" aria-hidden="true">${tour.steps.map((_,k)=>`<i class="${k<=tour.i?'on':''}"></i>`).join('')}</div>
 <div class="tour-actions"><button type="button" class="ob-back" data-act="tour-exit">${last?'Fechar':'Sair do passeio'}</button><span>${tour.i>0?'<button type="button" class="secondary" data-act="tour-prev">Voltar</button>':''}<button type="button" class="primary" data-act="tour-next">${last?'Concluir':'Próximo'}</button></span></div>`;
 clearFocus();
 const b=s.view&&navBtn(s.view);if(b){b.classList.add('tour-focus');b.scrollIntoView({block:'nearest'});}
 card.querySelector('[data-act="tour-next"]').focus({preventScroll:true});
}
function go(i){
 tour.i=Math.max(0,Math.min(tour.steps.length-1,i));
 const s=tour.steps[tour.i];
 document.querySelectorAll('.qg-overlay.open').forEach(x=>x.classList.remove('open'));
 if(s.view){const b=navBtn(s.view);if(b)b.click();else{view=s.view;render();}window.scrollTo(0,0);}
 setTimeout(paint,80);
}
function start(){
 if(!studentScreen())return;
 tour.steps=stepsAvailable();if(!tour.steps.length)return;
 tour.on=true;window.qiTourActive=true;
 try{localStorage.setItem('meucronograma:tour:'+(ME&&ME.id),'1');}catch(_){}
 go(0);
}
acts['tour-start']=()=>start();
acts['tour-next']=()=>{if(tour.i>=tour.steps.length-1){tour.on=false;paint();toast('Bom estudo! O passeio fica no menu, em "Conhecendo o Meu Cronograma".');return;}go(tour.i+1);};
acts['tour-prev']=()=>go(tour.i-1);
acts['tour-exit']=()=>{tour.on=false;paint();};
document.addEventListener('keydown',e=>{if(tour.on&&e.key==='Escape'){tour.on=false;paint();}});
// O desenho da página troca o menu: reaplica o destaque.
if(typeof render==='function'){const base=render;render=function(){const out=base.apply(this,arguments);if(tour.on)setTimeout(()=>{const s=tour.steps[tour.i];clearFocus();const b=s&&s.view&&navBtn(s.view);if(b)b.classList.add('tour-focus');},0);return out;};}
// v3.36.0: para o aluno, "Conhecendo o Meu Cronograma" substitui o "Guia de Uso": a página oferece o passeio
// de novo ou a explicação de cada aba, com os mesmos cartões do passeio.
window.tourPageView=function(){
 const steps=stepsAvailable().filter(s=>s.view);
 return head('Conhecendo o Meu Cronograma','Faça o passeio guiado pelas abas ou abra a explicação de cada uma quando precisar.')+
 `<section class="card tour-hero"><div><h2>Passeio guiado</h2><p>Mostra cada aba do menu, para que serve e como usar. Leva uns 2 minutos.</p></div>${button('Fazer o passeio','tour-start','primary')}</section>
 <section class="tour-grid">${steps.map(s=>`<article class="card tour-tab"><h3>${esc(s.title)}</h3><p class="tour-why">${esc(s.why)}</p><ul>${s.how.map(x=>`<li>${esc(x)}</li>`).join('')}</ul>${button('Abrir '+s.title,'tour-open','secondary',`data-view="${s.view}"`)}</article>`).join('')}</section>`;
};
acts['tour-open']=el=>{const b=navBtn(el.dataset.view);if(b)b.click();else{view=el.dataset.view;render();}window.scrollTo(0,0);};
acts['tour-page']=()=>{view='tour';render();window.scrollTo(0,0);};
// Botão no menu: no fim da lista do aluno (o "Guia de Uso" fica só para a gestão).
function installNav(){
 const nav=document.getElementById('nav');if(!nav)return;
 const show=studentScreen();let b=nav.querySelector('.tour-nav-button');
 if(!show){if(b)b.remove();return;}
 nav.querySelectorAll('.guide-use-nav-button:not(.tour-nav-button)').forEach(x=>x.remove());
 if(!b){b=document.createElement('button');b.type='button';b.className='guide-use-nav-button tour-nav-button';b.dataset.act='tour-page';b.innerHTML='<span aria-hidden="true">🧭</span><span>Conhecendo o Meu Cronograma</span>';}
 b.classList.toggle('active',typeof view!=='undefined'&&view==='tour');
 if(nav.lastElementChild!==b)nav.appendChild(b);
}
new MutationObserver(()=>{clearTimeout(window.__tourNav);window.__tourNav=setTimeout(installNav,80);}).observe(document.documentElement,{childList:true,subtree:true});
window.qiTourStart=start;
})();
