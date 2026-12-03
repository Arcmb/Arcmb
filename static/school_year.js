'use strict';
// === MEU CRONOGRAMA: ANO LETIVO DA ESCOLA, LOGIN E EDIÇÃO DE ALUNOS V3.20.0 ===
// - Visão geral: ano letivo vigente, consulta de anos anteriores, início do ano novo com a
//   confirmação de duas contas (prazo de 1 dia útil) e validade da senha provisória.
// - Minha senha: cada usuário pode trocar o próprio login.
// - Alunos: coordenação e Master editam nome, login e turmas e geram uma nova senha.
// - Cadastro individual: escolha de uma ou mais turmas.
(function(){
 let schoolYear=null,schoolYearLoading=false,classList=null;
 const isManager=()=>typeof ME!=='undefined'&&ME&&['master','coordenador'].includes(ME.role);
 const studentAccount=a=>a&&(a.role==='user'||a.role==='aluno');

 async function loadSchoolYear(force=false){
  if(!isManager()||schoolYearLoading||(schoolYear&&!force))return;
  schoolYearLoading=true;
  try{schoolYear=await api('/api/school-year');}
  catch(e){schoolYear={error:e.message||'Não foi possível carregar o ano letivo.'};}
  finally{schoolYearLoading=false;render();}
  if(!autoLink&&!autoLinkBusy&&schoolYear&&!schoolYear.error)runAutoLink();
 }

 // --- v3.24.0: vínculo automático com os resultados do ano anterior ---
 // Ao abrir a Visão geral, os alunos do ano vigente sem vínculo recebem os resultados do único
 // cadastro do ano anterior com o mesmo nome. Nomes repetidos ficam para o vínculo manual.
 let autoLink=null,autoLinkBusy=false;
 async function runAutoLink(){
  autoLinkBusy=true;
  try{autoLink=await api('/api/school-year/link-previous',{});}
  catch(e){autoLink={error:e.message||'Não foi possível vincular os resultados.'};}
  finally{autoLinkBusy=false;if(view==='home')render();}
 }
 function autoLinkBlock(d){
  const year=Number(d.current)-1;
  if(autoLinkBusy||!autoLink)return '<div><h3>Resultados de '+year+'</h3><p>Vinculando os resultados de '+year+'…</p></div>';
  const r=autoLink;
  if(r.error)return '<div><h3>Resultados de '+year+'</h3><div class="notice warning">'+esc(r.error)+'</div>'+button('Vincular de novo','school-year-autolink','secondary')+'</div>';
  const now=(r.linked||[]).length,amb=r.ambiguous||[];
  const names=(r.linked||[]).slice(0,8).map(x=>esc(x.name)).join(', ')+(now>8?' e mais '+(now-8):'');
  const ambList=amb.slice(0,10).map(x=>'<li><strong>'+esc(x.name)+'</strong>: '+x.options.map(esc).join(', ')+'</li>').join('');
  return '<div><h3>Resultados de '+r.year+'</h3><p>'+(now?'<strong>'+now+' aluno(s) vinculado(s) agora</strong>: '+names+'. ':'')+
   '<strong>'+(r.alreadyLinked+now)+'</strong> aluno(s) de '+d.current+' com os resultados de '+r.year+' vinculados. '+
   r.withoutPrevious+' sem cadastro em '+r.year+'.</p>'+
   (amb.length?'<div class="notice warning"><strong>'+amb.length+' aluno(s) com mais de um cadastro de mesmo nome em '+r.year+'.</strong> Escolha o cadastro certo no vínculo do aluno:<ul>'+ambList+'</ul></div>':'')+
   '<p class="micro">Novos cadastros já entram vinculados quando há um único cadastro de '+r.year+' com o mesmo nome.</p>'+
   button('Vincular de novo','school-year-autolink','secondary')+'</div>';
 }

 // --- Visão geral: cartão do ano letivo ---
 function newYearBlock(d){
  const p=d.pending;
  if(p){
   const who=esc(p.requestedBy?.name||'')+(p.requestedBy?.username?' ('+esc(p.requestedBy.username)+')':'');
   const id='data-id="'+esc(p.id)+'"';
   if(p.mine)return '<div class="notice warning"><strong>Aguardando confirmação de outra conta.</strong><p>Você solicitou o início do ano letivo '+p.year+'. Outra conta da coordenação ou do Master precisa confirmar até <strong>'+esc(p.expiresLabel)+'</strong>. Sem confirmação no prazo, a solicitação expira e o ano não muda.</p></div><div class="actions">'+button('Cancelar solicitação','school-year-cancel','secondary',id)+'</div>';
   return '<div class="notice warning"><strong>'+who+' solicitou o início do ano letivo '+p.year+'.</strong><p>Para ativar, confirme até <strong>'+esc(p.expiresLabel)+'</strong> (1 dia útil). Os alunos já cadastrados continuam no ano deles; os novos cadastros passam a ir para '+p.year+'.</p></div><div class="actions">'+button('Confirmar início de '+p.year,'school-year-confirm','primary',id)+button('Cancelar solicitação','school-year-cancel','secondary',id)+'</div>';
  }
  let html='';
  if(d.last&&d.last.status==='expired'&&Number(d.last.year)===Number(d.next))html+='<div class="notice warning">A última solicitação de '+d.last.year+' expirou sem a confirmação de uma segunda conta. Faça uma nova solicitação.</div>';
  if(d.canRequest)return html+'<p>O ano letivo <strong>'+d.next+'</strong> já pode ser iniciado. Depois da sua solicitação, <strong>outra conta</strong> da coordenação ou do Master precisa confirmar em até <strong>1 dia útil</strong>. Os alunos já cadastrados continuam no ano deles.</p><div class="actions">'+button('Solicitar início do ano letivo '+d.next,'school-year-request','primary','data-year="'+d.next+'"')+'</div>';
  return html+'<p class="micro">A opção de iniciar '+d.next+' aparece em '+esc(d.opensOn)+'.</p>';
 }
 function schoolYearCard(){
  if(!isManager())return '';
  if(!schoolYear&&!schoolYearLoading)queueMicrotask(()=>loadSchoolYear());
  const d=schoolYear;
  if(!d)return '<section class="card school-year-card"><h2>Ano letivo</h2><p>Carregando…</p></section>';
  if(d.error)return '<section class="card school-year-card"><h2>Ano letivo</h2><div class="notice warning">'+esc(d.error)+'</div>'+button('Tentar novamente','school-year-refresh','secondary')+'</section>';
  const current=Number(d.current),viewing=Number(d.viewYear);
  const years=(d.years||[]).map(Number).sort((a,b)=>b-a).map(y=>'<option value="'+y+'" '+(y===viewing?'selected':'')+'>'+y+(y===current?' — vigente':' — consulta')+'</option>').join('');
  return '<section class="card school-year-card" id="school-year-card"><p class="eyebrow">ANO LETIVO</p><h2>Ano letivo vigente: '+current+'</h2><p>'+(viewing!==current?'Você está consultando <strong>'+viewing+'</strong>, só para ver resultados e arquivos. Os cadastros continuam indo para '+current+'.':'Cadastros e importações matriculam os alunos em '+current+'.')+'</p>'+
   '<div class="school-year-grid">'+
   '<div><h3>Consultar ano</h3><div class="academic-year-control"><label>Ano em exibição<select id="school-year-view">'+years+'</select></label>'+button('Ver este ano','school-year-view','secondary')+'</div><p class="micro">Muda só o que você vê. Nada muda para os alunos.</p></div>'+
   '<div><h3>Ano letivo novo</h3>'+newYearBlock(d)+'</div>'+
   autoLinkBlock(d)+
   '<div><h3>Senha provisória</h3><div class="academic-year-control"><label>Validade (dias)<input id="school-year-days" type="number" min="1" max="60" value="'+esc(d.provisionalDays)+'"></label>'+button('Salvar validade','school-year-days','secondary')+'</div><p class="micro">Vale para as senhas provisórias criadas a partir de agora. Senha padrão dos alunos cadastrados pela importação: <strong>'+esc(d.defaultPassword)+'</strong>.</p></div>'+
   '</div></section>';
 }
 if(typeof managementDashboardView==='function'){
  const base=managementDashboardView;
  managementDashboardView=function(){
   const html=base();
   const marker='<section class="management-filter-card">';
   return html.includes(marker)?html.replace(marker,schoolYearCard()+marker):schoolYearCard()+html;
  };
 }
 // O filtro de ano lista os anos com dados; não existe "Todos" (cada ano conta seus alunos).
 if(typeof managementFiltersHtml==='function'){
  const base=managementFiltersHtml;
  managementFiltersHtml=function(d){return base(d).replace('<select id="management-year"><option value="">Todos</option>','<select id="management-year">');};
 }

 // --- Olhinho: mostrar/ocultar em todo campo de senha (v3.20.1) ---
 const eyeOpen='<svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true" focusable="false"><path fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M2 12s3.6-7 10-7 10 7 10 7-3.6 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3" fill="none" stroke="currentColor" stroke-width="2"/></svg>';
 const eyeClosed='<svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true" focusable="false"><path fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M3 3l18 18M10.6 5.1A9.8 9.8 0 0 1 12 5c6.4 0 10 7 10 7a17.6 17.6 0 0 1-3.2 4.1M6.6 6.6C3.9 8.4 2 12 2 12s3.6 7 10 7a9.6 9.6 0 0 0 5.4-1.6M9.9 9.9a3 3 0 0 0 4.2 4.2"/></svg>';
 function addPasswordEyes(root){
  for(const field of (root||document).querySelectorAll('input[type=password]:not([data-eye])')){
   if(field.closest('.password-wrap,.bulk-password-row'))continue; // já têm o próprio botão Mostrar
   field.dataset.eye='1';
   const wrap=document.createElement('span');wrap.className='password-eye';
   field.parentNode.insertBefore(wrap,field);wrap.appendChild(field);
   const toggle=document.createElement('button');
   toggle.type='button';toggle.className='eye-toggle';toggle.innerHTML=eyeOpen;
   toggle.setAttribute('aria-label','Mostrar senha');toggle.setAttribute('aria-pressed','false');toggle.title='Mostrar senha';
   wrap.appendChild(toggle);
  }
 }
 document.addEventListener('click',e=>{
  const toggle=e.target.closest('.eye-toggle');if(!toggle)return;
  e.preventDefault();e.stopPropagation();
  const field=toggle.parentNode.querySelector('input');if(!field)return;
  const show=field.type==='password';field.type=show?'text':'password';
  toggle.innerHTML=show?eyeClosed:eyeOpen;
  const label=show?'Ocultar senha':'Mostrar senha';
  toggle.setAttribute('aria-label',label);toggle.title=label;toggle.setAttribute('aria-pressed',String(show));
  field.focus();
 },true);
 if(typeof modal==='function'){const base=modal;modal=function(...args){const r=base(...args);addPasswordEyes(document.getElementById('dialog'));return r;};}

 // Aviso de consulta em todas as telas da gestão.
 const baseRender=render;
 render=function(){
  baseRender();
  addPasswordEyes(document.getElementById('main'));
  if(!isManager())return;
  if(!schoolYear&&!schoolYearLoading){queueMicrotask(()=>loadSchoolYear());return;}
  const d=schoolYear,main=document.getElementById('main');
  if(!d||d.error||!main||Number(d.viewYear)===Number(d.current))return;
  main.insertAdjacentHTML('afterbegin','<div class="notice warning school-year-consult"><span>Consultando <strong>'+esc(d.viewYear)+'</strong>: resultados e arquivos desse ano. Cadastros e importações vão para '+esc(d.current)+'.</span>'+button('Voltar para '+esc(d.current),'school-year-back','secondary','data-year="'+esc(d.current)+'"')+'</div>');
 };

 async function viewYear(year){
  await api('/api/academic-year/self',{year:Number(year)});
  toast('Exibindo '+year+'.');location.reload();
 }
 acts['school-year-refresh']=()=>loadSchoolYear(true);
 acts['school-year-view']=()=>viewYear(document.getElementById('school-year-view')?.value);
 acts['school-year-back']=el=>viewYear(el.dataset.year);
 acts['school-year-request']=async el=>{
  const year=Number(el.dataset.year);
  if(!confirm('Solicitar o início do ano letivo '+year+'?\n\nOutra conta da coordenação ou do Master precisará confirmar em até 1 dia útil. Sem confirmação, a solicitação expira.'))return;
  await api('/api/school-year/request',{year});
  await loadSchoolYear(true);toast('Solicitação registrada. Falta a confirmação de outra conta.');
 };
 acts['school-year-confirm']=async el=>{
  const year=schoolYear?.pending?.year;
  if(!confirm('Confirmar o início do ano letivo '+year+'?\n\nA partir de agora os cadastros vão para '+year+'. Os alunos já cadastrados continuam no ano deles.'))return;
  await api('/api/school-year/confirm',{id:el.dataset.id});
  toast('Ano letivo '+year+' iniciado.');location.reload();
 };
 acts['school-year-cancel']=async el=>{
  if(!confirm('Cancelar a solicitação do ano letivo novo?'))return;
  await api('/api/school-year/cancel',{id:el.dataset.id});
  await loadSchoolYear(true);toast('Solicitação cancelada.');
 };
 acts['school-year-autolink']=async()=>{await runAutoLink();toast('Vínculos com o ano anterior conferidos.');};
 acts['school-year-days']=async()=>{
  const days=Number(document.getElementById('school-year-days')?.value||0);
  if(!Number.isInteger(days)||days<1||days>60)throw new Error('A validade deve ficar entre 1 e 60 dias.');
  await api('/api/school-year/provisional-days',{days});
  await loadSchoolYear(true);toast('Senhas provisórias novas valerão '+days+' dia(s).');
 };

 // --- Minha senha: trocar o próprio login ---
 if(typeof passwordView==='function'){
  const base=passwordView;
  passwordView=function(required){
   const html=base(required);
   if(required||!ME||ME.username==='arcmb')return html;
   return html+'<form class="card" id="own-login-form"><h2>Meu login</h2><p>Login atual: <strong>'+esc(ME.username)+'</strong>. Sua conta, senha, rotina e resultados continuam os mesmos.</p><div class="form-grid">'+
    input('Novo login','username','','text','required minlength="3" maxlength="40" pattern="[A-Za-z0-9_.-]{3,40}" autocapitalize="none" spellcheck="false" autocomplete="off"')+
    input('Senha atual','current','','password','required autocomplete="current-password" maxlength="128"')+
    '</div><p class="micro">Use letras sem acento, números, ponto, hífen ou sublinhado. O sistema confere se o login está livre antes de salvar.</p><div class="actions"><button class="primary" type="submit">Alterar login</button></div></form>';
  };
 }
 document.addEventListener('submit',async e=>{
  if(e.target.id!=='own-login-form')return;
  e.preventDefault();
  const f=e.target;if(!f.reportValidity())return;
  const b=f.querySelector('button[type=submit]');b.disabled=true;
  try{
   const r=await api('/api/me/login',{username:f.elements.username.value,current:f.elements.current.value});
   ME.username=r.username;dirty=false;render();toast('Login alterado para '+r.username+'.');
  }catch(err){toast(err.message,true);}
  finally{if(b.isConnected)b.disabled=false;}
 });

 // --- Turmas: seleção no cadastro e na edição ---
 async function loadClasses(){
  if(classList)return classList;
  try{const d=await api('/api/model-data/classes');classList=(d.classes||[]).filter(x=>x.active);}
  catch(_){classList=[];}
  return classList;
 }
 function classPicker(selectedNames){
  const chosen=new Set(selectedNames||[]);
  if(!classList?.length)return '<p class="micro">Nenhuma turma cadastrada. Cadastre em Visão geral → Cadastro de turmas.</p>';
  return '<div class="class-picker-list">'+classList.map(c=>'<label class="check"><input type="checkbox" data-class-pick value="'+esc(c.id)+'" '+(chosen.has(c.name)?'checked':'')+'>'+esc(c.name)+'</label>').join('')+'</div>';
 }
 async function fillPickers(selectedNames){
  await loadClasses();
  for(const el of document.querySelectorAll('[data-class-picker]'))el.innerHTML='<fieldset class="class-picker"><legend>Turmas (opcional; marque uma ou mais)</legend>'+classPicker(selectedNames)+'</fieldset>';
 }
 const pickedClasses=()=>[...document.querySelectorAll('[data-class-pick]:checked')].map(x=>x.value);
 if(acts['new-account']){const base=acts['new-account'];acts['new-account']=()=>{base();fillPickers([]);};}

 // Cadastro individual pela coordenação, agora com turmas.
 acts['coordinator-new-student']=()=>{
  if(ME?.role!=='coordenador')throw new Error('Utilize o painel correspondente ao seu perfil.');
  if(!safeLeave())return;
  modalForm('Cadastrar aluno','<div class="notice">Perfil fixo: <strong>Aluno</strong>. O aluno é matriculado no ano letivo vigente e troca a senha no primeiro acesso.</div><div class="form-grid">'+input('Nome completo','name','','text','required maxlength="150" autocomplete="off"')+input('Login do aluno','username','','text','required minlength="3" maxlength="40" pattern="[A-Za-z0-9_.-]{3,40}" autocapitalize="none" spellcheck="false" autocomplete="off"')+input('Senha provisória','password','','password','required minlength="8" maxlength="128" autocomplete="new-password"')+'</div><div data-class-picker></div><p class="micro">Login: letras sem acento, números, ponto, hífen ou sublinhado. Senha: de 8 a 128 caracteres. Informe o acesso ao aluno por um canal privado; a senha não será exibida depois de salva.</p>',async(form,data)=>{
   const history=await historyForNewStudent(data.name);
   const created=await api('/api/coordinator/accounts',{name:data.name,username:data.username,password:data.password,role:'aluno',classIds:pickedClasses(),...history});
   form.elements.password.value='';dirty=false;
   try{await refreshAccounts();await load();toast('Aluno cadastrado. Login: '+created.username+(created.turmas?.length?' · Turmas: '+created.turmas.join(', '):'')+'.');}
   catch(_){toast('Aluno cadastrado com login '+created.username+'. Recarregue a página para atualizar a lista.');}
  },'Cadastrar aluno');
  fillPickers([]);
 };

 // --- Edição do aluno pela coordenação e pelo Master ---
 if(typeof directoryRow==='function'){
  const base=directoryRow;
  directoryRow=function(a){
   const html=base(a);
   if(!isManager()||!studentAccount(a))return html;
   const edit=button('Editar aluno','student-edit','secondary','data-id="'+esc(a.id)+'"');
   for(const marker of ['<button class="primary" data-act="open-account"','<button class="secondary" data-act="edit-account"']){
    if(html.includes(marker))return html.replace(marker,edit+marker);
   }
   return html;
  };
 }
 acts['student-edit']=async el=>{
  const a=accounts.find(x=>x.id===el.dataset.id);if(!a)return;
  await loadClasses();
  modalForm('Editar aluno','<p class="micro">O cadastro, a rotina e os resultados continuam os mesmos.</p><div class="form-grid">'+input('Nome completo','name',a.name,'text','required maxlength="150"')+input('Login','username',a.username,'text','required minlength="3" maxlength="40" pattern="[A-Za-z0-9_.-]{3,40}" autocapitalize="none" spellcheck="false"')+'</div><fieldset class="class-picker"><legend>Turmas</legend>'+classPicker(a.turmas||[])+'</fieldset><div class="actions">'+button('Gerar nova senha','student-new-password','secondary','type="button" data-id="'+esc(a.id)+'"')+'</div>',async(f,d)=>{
   const r=await api('/api/accounts/student-update',{id:a.id,name:d.name,username:d.username,classIds:pickedClasses()});
   await refreshAccounts();if(target===a.id)await load();else render();
   toast('Aluno atualizado: '+r.username+'.');
  },'Salvar alterações');
 };
 acts['student-new-password']=async el=>{
  const a=accounts.find(x=>x.id===el.dataset.id);if(!a)return;
  if(!confirm('Gerar uma nova senha para '+a.name+'?\n\nA senha atual deixa de valer e o aluno será desconectado.'))return;
  const r=await api('/api/accounts/student-password',{id:a.id});
  closeModal(true);await refreshAccounts();render();
  modal('Nova senha de '+r.name,'<p>Login: <strong>'+esc(r.username)+'</strong></p><p>Senha provisória: <strong class="new-password">'+esc(r.password)+'</strong></p><p class="micro">Válida até '+esc(r.expiresAt)+' ('+r.days+' dia(s)). O aluno troca a senha no primeiro acesso. Anote agora: ela não será exibida de novo.</p>',null);
 };
})();
