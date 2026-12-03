'use strict';
// v3.25.0: coordenação e Master inativam, reativam e excluem cadastros de alunos.
// - "Editar aluno" ganha "Inativar cadastro" e "Excluir cadastro…".
// - Em Meus alunos / Painel Master, um resumo "Alunos inativos" abre a lista numa janela,
//   com "Reativar" e "Excluir…".
let studentStatusInactive=null;
let studentStatusLoading=false;

async function loadInactiveStudents(force=false){
 if(studentStatusLoading||(studentStatusInactive&&!force))return;
 studentStatusLoading=true;
 try{studentStatusInactive=(await api('/api/accounts/inactive')).students||[];}
 catch(_){studentStatusInactive=[];}
 finally{studentStatusLoading=false;if(view==='accounts'){const y=window.scrollY;render();window.scrollTo(0,y);}}
}

function studentStatusPanel(){
 if(typeof manages==='function'&&!manages())return '';
 if(!studentStatusInactive){queueMicrotask(()=>loadInactiveStudents());return '';}
 const count=studentStatusInactive.length;
 if(!count)return '';
 return `<section class="card missing-classes-panel compact" data-student-status-panel><div class="missing-classes-summary"><p><strong>${count} aluno(s) inativo(s).</strong> Eles não acessam o site e não entram nas listas e contagens; o cadastro e os resultados continuam guardados.</p>${button('Ver inativos','student-status-open','secondary')}</div></section>`;
}

function studentStatusInsert(html){
 if(!html||html.includes('data-student-status-panel'))return html;
 const panel=studentStatusPanel();
 if(!panel)return html;
 const marker='<section class="card missing-classes-panel';
 const index=html.indexOf(marker);
 if(index>=0){const end=html.indexOf('</section>',index)+'</section>'.length;return html.slice(0,end)+panel+html.slice(end);}
 return panel+html;
}
if(typeof accountsView==='function'){
 const studentStatusBaseAccounts=accountsView;
 accountsView=function(){return studentStatusInsert(studentStatusBaseAccounts());};
}

function studentStatusListHtml(){
 const rows=(studentStatusInactive||[]).map(s=>{const id='data-id="'+esc(s.id)+'" data-login="'+esc(s.username)+'" data-name="'+esc(s.name)+'"';
  return `<tr><td>${esc(s.name)}</td><td>${esc(s.username)}</td><td class="actions">${button('Reativar','student-reactivate','secondary',id)}${button('Excluir…','student-delete','danger-button',id)}</td></tr>`;}).join('');
 return rows?`<div class="table-wrap missing-classes-scroll"><table><thead><tr><th>Aluno</th><th>Login</th><th>Ações</th></tr></thead><tbody>${rows}</tbody></table></div>`:'<p>Nenhum aluno inativo.</p>';
}

async function studentStatusAfterChange(message){
 toast(message);
 await loadInactiveStudents(true);
 const box=document.getElementById('student-status-window');
 if(box)box.innerHTML=studentStatusListHtml();
 if(typeof refreshAccounts==='function'){try{await refreshAccounts();}catch(_){}}
 if(typeof missingClassesData!=='undefined')missingClassesData=null;
 if(view==='accounts'){const y=window.scrollY;render();window.scrollTo(0,y);}
}

acts['student-status-open']=async()=>{
 await loadInactiveStudents(true);
 modal('Alunos inativos ('+studentStatusInactive.length+')','<div id="student-status-window">'+studentStatusListHtml()+'</div>');
};

// Botões dentro de "Editar aluno".
if(typeof acts['student-edit']==='function'){
 const studentStatusBaseEdit=acts['student-edit'];
 acts['student-edit']=async el=>{
  await studentStatusBaseEdit(el);
  const a=(typeof accounts!=='undefined'?accounts:[]).find(x=>x.id===el.dataset.id);
  const row=document.querySelector('#dialog-body .actions');
  if(!a||!row||row.querySelector('[data-act="student-deactivate"]'))return;
  const id='type="button" data-id="'+esc(a.id)+'" data-login="'+esc(a.username)+'" data-name="'+esc(a.name)+'"';
  row.insertAdjacentHTML('beforeend',button('Inativar cadastro','student-deactivate','secondary',id)+button('Excluir cadastro…','student-delete','danger-button',id));
 };
}

acts['student-deactivate']=async el=>{
 const name=el.dataset.name||'este aluno';
 if(!confirm('Inativar o cadastro de '+name+'?\n\nO aluno deixa de acessar o site e sai das listas e contagens. O cadastro, a rotina e os resultados ficam guardados e podem ser reativados em "Ver inativos".'))return;
 await api('/api/accounts/student-active',{id:el.dataset.id,active:false});
 closeModal(true);
 await studentStatusAfterChange(name+' foi inativado(a).');
};
acts['student-reactivate']=async el=>{
 await api('/api/accounts/student-active',{id:el.dataset.id,active:true});
 await studentStatusAfterChange((el.dataset.name||'Aluno')+' foi reativado(a).');
};
acts['student-delete']=async el=>{
 const name=el.dataset.name||'este aluno',login=el.dataset.login||'';
 const typed=prompt('Excluir o cadastro de '+name+'?\n\nO aluno perde o acesso e o login é liberado. Esta ação não pode ser desfeita pelo site (os resultados ficam guardados no histórico).\n\nPara confirmar, digite o login: '+login);
 if(typed===null)return;
 await api('/api/accounts/student-delete',{id:el.dataset.id,username:typed.trim()});
 if(document.getElementById('student-status-window')===null)closeModal(true);
 await studentStatusAfterChange(name+' foi excluído(a).');
};
