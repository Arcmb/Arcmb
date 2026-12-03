'use strict';
// v3.22.0: alunos matriculados sem turma (arquivo sem a coluna TURMA ou com a célula vazia).
// A coordenação escolhe a turma de cada um e salva tudo de uma vez.
let missingClassesData=null;
let missingClassesLoading=false;
let missingClassesBusy=false;
let missingClassesStatus='';

async function loadMissingClasses(force=false){
 if(missingClassesLoading||(missingClassesData&&!force))return;
 missingClassesLoading=true;
 try{missingClassesData=await api('/api/accounts/without-class');}
 catch(err){missingClassesData={students:[],classes:[],error:err.message||'Falha ao carregar.'};}
 finally{missingClassesLoading=false;if(view==='accounts')missingClassesRerender();}
}

function missingClassesRerender(){const y=window.scrollY;render();window.scrollTo(0,y);}

function missingClassesOptions(classes,value){
 return '<option value="">Escolher turma…</option>'+classes.map(x=>`<option value="${esc(x.id)}" ${x.id===value?'selected':''}>${esc(x.name)}</option>`).join('');
}

// v3.25.0: na página fica só um resumo; a lista abre numa janela para não ocupar a tela.
function missingClassesListHtml(){
 const d=missingClassesData||{},students=d.students||[],classes=d.classes||[];
 const status=missingClassesStatus?`<p class="bulk-account-status" role="status" aria-live="polite">${esc(missingClassesStatus)}</p>`:'';
 if(!students.length)return `<p>Todos os alunos de ${esc(String(d.year||''))} têm turma vinculada.</p>${status}`;
 if(!classes.length)return '<div class="notice warning">Cadastre as turmas no Painel de bordo para poder vinculá-las aos alunos.</div>';
 const rows=students.map(s=>`<tr><td>${esc(s.name)}</td><td>${esc(s.username)}</td><td><select data-missing-class="${esc(s.id)}" aria-label="Turma de ${esc(s.name)}" ${missingClassesBusy?'disabled':''}>${missingClassesOptions(classes,'')}</select></td></tr>`).join('');
 return `<p class="micro">Alunos matriculados em ${esc(String(d.year||''))} sem turma. Escolha a turma de cada um e clique em <strong>Salvar turmas</strong>. Os resultados deles sem turma passam a contar na turma escolhida.</p>`+
  `<div class="missing-classes-all"><label>Mesma turma para todos<select name="missing-classes-all" ${missingClassesBusy?'disabled':''}>${missingClassesOptions(classes,'')}</select></label>${button('Aplicar a todos','missing-classes-apply-all','secondary',missingClassesBusy?'disabled':'')}</div>`+
  `<div class="table-wrap missing-classes-scroll"><table><thead><tr><th>Aluno</th><th>Login</th><th>Turma</th></tr></thead><tbody>${rows}</tbody></table></div>`+
  `<div class="actions">${button(missingClassesBusy?'Salvando…':'Salvar turmas','missing-classes-save','primary',missingClassesBusy?'disabled':'')}</div>${status}`;
}

function missingClassesPanel(){
 if(typeof manages==='function'&&!manages())return '';
 if(!missingClassesData){queueMicrotask(()=>loadMissingClasses());return '<section class="card missing-classes-panel" data-missing-classes-panel id="missing-classes-panel"><h2>Alunos sem turma</h2><p>Carregando…</p></section>';}
 const d=missingClassesData,count=(d.students||[]).length;
 if(d.error)return `<section class="card missing-classes-panel" data-missing-classes-panel id="missing-classes-panel"><h2>Alunos sem turma</h2><div class="notice danger">${esc(d.error)}</div></section>`;
 if(!count)return `<section class="card missing-classes-panel compact" data-missing-classes-panel id="missing-classes-panel"><p><strong>Alunos sem turma:</strong> nenhum. Todos os alunos de ${esc(String(d.year||''))} têm turma vinculada.</p></section>`;
 return `<section class="card missing-classes-panel compact" data-missing-classes-panel id="missing-classes-panel"><div class="missing-classes-summary"><p><strong>${count} aluno(s) sem turma</strong> em ${esc(String(d.year||''))}. Indique a turma deles para entrarem na análise por turma.</p>${button('Indicar turmas','missing-classes-open-window','primary')}</div></section>`;
}

function missingClassesWindowRefresh(){
 const body=document.getElementById('missing-classes-window');
 if(body)body.innerHTML=missingClassesListHtml();
}

function missingClassesInsert(html){
 if(!html||html.includes('data-missing-classes-panel'))return html;
 const panel=missingClassesPanel();
 for(const marker of ['<section class="card simple-accounts-panel"','<section class="card bulk-accounts-panel"','<div class="card">','<section class="card">']){
  if(html.includes(marker))return html.replace(marker,panel+marker);
 }
 return html+panel;
}

if(typeof accountsView==='function'){
 const missingClassesBaseAccounts=accountsView;
 accountsView=function(){return missingClassesInsert(missingClassesBaseAccounts());};
}
if(typeof coordinatorView==='function'){
 const missingClassesBaseCoordinator=coordinatorView;
 coordinatorView=function(){return missingClassesInsert(missingClassesBaseCoordinator());};
}

acts['missing-classes-apply-all']=()=>{
 const value=document.querySelector('[name=missing-classes-all]')?.value||'';
 if(!value)throw new Error('Escolha a turma que será aplicada a todos.');
 for(const select of document.querySelectorAll('[data-missing-class]'))select.value=value;
};
acts['missing-classes-open-window']=async()=>{
 missingClassesStatus='';
 if(!missingClassesData)await loadMissingClasses(true);
 modal('Alunos sem turma ('+((missingClassesData?.students||[]).length)+')','<div id="missing-classes-window">'+missingClassesListHtml()+'</div>');
};
acts['missing-classes-open']=async()=>{missingClassesData=null;view='accounts';render();await loadMissingClasses(true);await acts['missing-classes-open-window']();};
acts['missing-classes-refresh']=async()=>{missingClassesStatus='';await loadMissingClasses(true);};
acts['missing-classes-save']=async()=>{
 const items=[...document.querySelectorAll('[data-missing-class]')].filter(s=>s.value).map(s=>({id:s.dataset.missingClass,classId:s.value}));
 if(!items.length)throw new Error('Escolha a turma de pelo menos um aluno.');
 const button=document.querySelector('[data-act="missing-classes-save"]');if(button){button.disabled=true;button.textContent='Salvando…';}
 try{
  const data=await api('/api/accounts/without-class',{items});
  missingClassesData=data;
  missingClassesStatus=`${data.saved.length} aluno(s) vinculado(s) à turma.`+(data.results?` ${data.results} resultado(s) sem turma passaram a contar na turma escolhida.`:'');
  toast(missingClassesStatus);
  const title=document.getElementById('dialog-title');if(title)title.textContent='Alunos sem turma ('+(data.students||[]).length+')';
 }finally{missingClassesWindowRefresh();if(view==='accounts')missingClassesRerender();}
};

// Novos cadastros (importação, planilha simples, cadastro individual) podem criar alunos sem turma.
document.addEventListener('click',e=>{
 const act=e.target.closest?.('[data-act]')?.dataset.act||'';
 if(/create|confirm|new-account|bulk|save/.test(act)&&!act.startsWith('missing-classes'))missingClassesData=null;
},true);
