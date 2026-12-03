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

function missingClassesPanel(){
 if(typeof manages==='function'&&!manages())return '';
 if(!missingClassesData){queueMicrotask(()=>loadMissingClasses());return '<section class="card missing-classes-panel" data-missing-classes-panel><h2>Alunos sem turma</h2><p>Carregando…</p></section>';}
 const d=missingClassesData,students=d.students||[],classes=d.classes||[];
 const status=missingClassesStatus?`<p class="bulk-account-status" role="status" aria-live="polite">${esc(missingClassesStatus)}</p>`:'';
 if(d.error)return `<section class="card missing-classes-panel" data-missing-classes-panel><h2>Alunos sem turma</h2><div class="notice danger">${esc(d.error)}</div></section>`;
 if(!students.length)return `<section class="card missing-classes-panel" data-missing-classes-panel><h2>Alunos sem turma</h2><p>Todos os alunos de ${esc(String(d.year||''))} têm turma vinculada.</p>${status}</section>`;
 if(!classes.length)return `<section class="card missing-classes-panel" data-missing-classes-panel><h2>Alunos sem turma (${students.length})</h2><div class="notice warning">Cadastre as turmas no Painel de bordo para poder vinculá-las aos alunos.</div></section>`;
 const rows=students.map(s=>`<tr><td>${esc(s.name)}</td><td>${esc(s.username)}</td><td><select data-missing-class="${esc(s.id)}" aria-label="Turma de ${esc(s.name)}" ${missingClassesBusy?'disabled':''}>${missingClassesOptions(classes,'')}</select></td></tr>`).join('');
 return `<section class="card missing-classes-panel" data-missing-classes-panel id="missing-classes-panel"><h2>Alunos sem turma (${students.length})</h2>`+
  `<p>Alunos matriculados em ${esc(String(d.year||''))} sem turma, porque o arquivo não informava a turma. Escolha a turma de cada um e clique em <strong>Salvar turmas</strong>. Os resultados desses alunos sem turma passam a contar na turma escolhida.</p>`+
  `<div class="missing-classes-all"><label>Mesma turma para todos<select name="missing-classes-all" ${missingClassesBusy?'disabled':''}>${missingClassesOptions(classes,'')}</select></label>${button('Aplicar a todos','missing-classes-apply-all','secondary',missingClassesBusy?'disabled':'')}</div>`+
  `<div class="table-wrap"><table><thead><tr><th>Aluno</th><th>Login</th><th>Turma</th></tr></thead><tbody>${rows}</tbody></table></div>`+
  `<div class="actions">${button(missingClassesBusy?'Salvando…':'Salvar turmas','missing-classes-save','primary',missingClassesBusy?'disabled':'')}${button('Atualizar lista','missing-classes-refresh','secondary',missingClassesBusy?'disabled':'')}</div>${status}</section>`;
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
acts['missing-classes-open']=()=>{missingClassesData=null;view='accounts';render();setTimeout(()=>document.getElementById('missing-classes-panel')?.scrollIntoView({block:'start'}),400);};
acts['missing-classes-refresh']=async()=>{missingClassesStatus='';await loadMissingClasses(true);};
acts['missing-classes-save']=async()=>{
 const items=[...document.querySelectorAll('[data-missing-class]')].filter(s=>s.value).map(s=>({id:s.dataset.missingClass,classId:s.value}));
 if(!items.length)throw new Error('Escolha a turma de pelo menos um aluno.');
 missingClassesBusy=true;missingClassesRerender();
 try{
  const data=await api('/api/accounts/without-class',{items});
  missingClassesData=data;
  missingClassesStatus=`${data.saved.length} aluno(s) vinculado(s) à turma.`+(data.results?` ${data.results} resultado(s) sem turma passaram a contar na turma escolhida.`:'');
  toast(missingClassesStatus);
 }finally{missingClassesBusy=false;if(view==='accounts')missingClassesRerender();}
};

// Novos cadastros (importação, planilha simples, cadastro individual) podem criar alunos sem turma.
document.addEventListener('click',e=>{
 const act=e.target.closest?.('[data-act]')?.dataset.act||'';
 if(/create|confirm|new-account|bulk|save/.test(act)&&!act.startsWith('missing-classes'))missingClassesData=null;
},true);
