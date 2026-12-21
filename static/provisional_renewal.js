"use strict";
// === RENOVAÇÃO DE SENHA PROVISÓRIA V3.7.17 ===
// Master e coordenação renovam a senha provisória (validade definida pela gestão) de alunos
// que ainda não concluíram o primeiro acesso. A autorização é feita no servidor.
let provisionalRenewalResult=null;

function provisionalRenewalPanel(){
 if(typeof manages!=='function'||!manages())return '';
 const result=provisionalRenewalResult?`<div class="notice success" role="status"><strong>Senha provisória renovada.</strong><p>${esc(provisionalRenewalResult.name)} — login <strong>${esc(provisionalRenewalResult.username)}</strong>. Válida até ${esc(provisionalRenewalResult.expiresAt)}.</p></div>`:'';
 return `<section class="card provisional-renewal-panel" data-provisional-renewal-panel id="provisional-renewal-panel"><h2>Renovar senha provisória</h2><p>Senhas provisórias valem pelo prazo definido pela gestão em Visão geral. Se o prazo vencer antes do primeiro acesso, informe o login do aluno e uma nova senha provisória.</p><form id="provisional-renewal-form" class="form-grid"><label>Login do aluno<input name="username" required minlength="3" maxlength="40" autocapitalize="none" autocomplete="off"></label><label>Nova senha provisória<input name="password" type="password" required minlength="8" maxlength="128" autocomplete="new-password"></label><div class="actions"><button class="primary" type="submit">Renovar senha provisória</button></div></form>${result}<p class="micro">Disponível somente para alunos que ainda não trocaram a senha provisória. Depois do primeiro acesso, a redefinição é feita pelo Master.</p></section>`;
}

function provisionalRenewalInsert(html){
 if(!html||html.includes('data-provisional-renewal-panel'))return html;
 const panel=provisionalRenewalPanel();
 if(!panel)return html;
 const marker='<section class="card bulk-accounts-panel"';
 if(html.includes(marker))return html.replace(marker,panel+marker);
 return html+panel;
}

if(typeof accountsView==='function'){
 const provisionalOriginalAccountsView=accountsView;
 accountsView=function(){return provisionalRenewalInsert(provisionalOriginalAccountsView());};
}
if(typeof coordinatorView==='function'){
 const provisionalOriginalCoordinatorView=coordinatorView;
 coordinatorView=function(){return provisionalRenewalInsert(provisionalOriginalCoordinatorView());};
}

document.addEventListener('submit',async event=>{
 if(event.target.id!=='provisional-renewal-form')return;
 event.preventDefault();
 const form=event.target,buttonEl=form.querySelector('button[type="submit"]');
 const username=String(form.elements.username.value||'').trim().toLowerCase();
 const password=String(form.elements.password.value||'');
 if(buttonEl){buttonEl.disabled=true;buttonEl.textContent='Renovando…';}
 try{
  provisionalRenewalResult=await api('/api/provisional/renew',{username,password});
  toast('Senha provisória renovada.');
  render();
 }catch(err){
  toast(err.message||'Não foi possível renovar a senha.',true);
  if(buttonEl){buttonEl.disabled=false;buttonEl.textContent='Renovar senha provisória';}
 }
});

// === SENHA PADRÃO ANTIGA V3.45.0 ===
// Até a v3.44 a importação dava a mesma senha provisória a todos. Quem ainda não entrou continua com ela;
// este aviso gera uma senha diferente para cada um e baixa a lista. Some quando não há mais ninguém.
let exposedPasswords=null,exposedLoading=false,exposedBusy=false,exposedDone=[];
async function loadExposedPasswords(force=false){
 if(exposedLoading||(exposedPasswords&&!force))return;
 exposedLoading=true;
 try{exposedPasswords=(await api('/api/accounts/exposed-passwords')).students||[];}catch(_){exposedPasswords=[];}
 finally{exposedLoading=false;if(view==='accounts'&&exposedPasswords.length){const y=window.scrollY;render();window.scrollTo(0,y);}}
}
function exposedPanel(){
 if(typeof manages!=='function'||!manages())return '';
 if(!exposedPasswords){queueMicrotask(()=>loadExposedPasswords());return '';}
 const n=exposedPasswords.length;
 if(!n&&!exposedDone.length)return '';
 return `<section class="card missing-classes-panel compact" data-exposed-panel id="exposed-panel"><div class="notice ${n?'danger':'success'}"><strong>${n?`${n} aluno(s) ainda estão com a senha provisória antiga`:`${exposedDone.length} senha(s) nova(s) geradas`}</strong><p>${n?'Essa senha era igual para todos e deixou de ser segura. Gere uma senha diferente para cada um e entregue a nova. Quem já entrou e trocou a senha não é afetado.':'Entregue a nova senha a cada aluno. As antigas não funcionam mais.'}</p><div class="actions">${n?button('Gerar senhas novas','exposed-open','primary'):''}${exposedDone.length?button('Baixar lista de acessos','exposed-download','secondary'):''}</div></div></section>`;
}
const exposedUntil=x=>x.expiresAt?new Date(x.expiresAt*1000).toLocaleString('pt-BR',{dateStyle:'short',timeStyle:'short'}):'—';
function exposedWindow(){
 const n=exposedPasswords.length;
 const rows=exposedDone.length?exposedDone:exposedPasswords;
 return `${n?`<p>Vamos trocar a senha de <strong>${n} aluno(s)</strong> que ainda não fizeram o primeiro acesso.</p><ul><li>A senha antiga deixa de funcionar na hora.</li><li>A lista com as senhas novas é baixada no final. Entregue a cada aluno a senha dele.</li><li>O prazo da senha provisória recomeça hoje.</li></ul>`:`<div class="notice success"><strong>Pronto: ${exposedDone.length} senha(s) nova(s).</strong> A lista foi baixada. Por segurança, estas senhas não aparecem de novo depois que você sair desta página.</div>`}
 <p class="micro" id="exposed-status" role="status" aria-live="polite"></p>
 <div class="table-wrap missing-classes-scroll"><table><thead><tr><th>Aluno</th><th>Login</th><th>Turma</th>${exposedDone.length?'<th>Senha nova</th><th>Válida até</th>':''}</tr></thead><tbody>${rows.map(x=>`<tr><td>${esc(x.name)}</td><td>${esc(x.username)}</td><td>${esc(x.turma||'—')}</td>${exposedDone.length?`<td><code class="new-password">${esc(x.password)}</code></td><td>${esc(exposedUntil(x))}</td>`:''}</tr>`).join('')}</tbody></table></div>
 <div class="actions">${n?button(exposedBusy?'Gerando…':`Gerar ${n} senha(s) nova(s)`,'exposed-generate','primary',exposedBusy?'disabled':''):''}${exposedDone.length?button('Baixar lista de acessos','exposed-download',n?'secondary':'primary'):''}</div>`;
}
if(typeof accountsView==='function'){
 const exposedBase=accountsView;
 accountsView=function(){
  const html=exposedBase(),panel=exposedPanel();
  if(!panel||!html||html.includes('data-exposed-panel'))return html;
  for(const marker of ['<section class="card simple-accounts-panel"','<section class="card bulk-accounts-panel"','<section class="card">','<div class="card">'])if(html.includes(marker))return html.replace(marker,()=>panel+marker);
  return html+panel;
 };
}
acts['exposed-open']=()=>modal('Gerar senhas novas',exposedWindow(),null);
acts['exposed-download']=()=>csv('Senhas_novas_alunos.csv',[['Nome','Login','Senha provisória','Turma','Troca obrigatória no primeiro acesso','Válida até'],...exposedDone.map(x=>[x.name,x.username,x.password,x.turma||'','SIM',exposedUntil(x)])]);
acts['exposed-generate']=async()=>{
 if(exposedBusy||!exposedPasswords.length)return;
 exposedBusy=true;const all=exposedPasswords.slice(),body=document.getElementById('dialog-body');
 const b=body?.querySelector('[data-act="exposed-generate"]');if(b){b.disabled=true;b.textContent='Gerando…';}
 try{
  for(let i=0;i<all.length;i+=10){
   const st=document.getElementById('exposed-status');if(st)st.textContent=`Gerando… ${i}/${all.length}`;
   const part=await api('/api/accounts/exposed-passwords',{ids:all.slice(i,i+10).map(x=>x.id)});
   exposedDone.push(...(part.students||[]));
  }
 }finally{
  exposedBusy=false;
  // O que já foi gerado é baixado mesmo se a conexão cair no meio.
  if(exposedDone.length)acts['exposed-download']();
  try{exposedPasswords=(await api('/api/accounts/exposed-passwords')).students||[];}catch(_){const ok=new Set(exposedDone.map(x=>x.id));exposedPasswords=all.filter(x=>!ok.has(x.id));}
  if(body)body.innerHTML=exposedWindow();
  if(view==='accounts')render();
 }
 toast(exposedDone.length+' senha(s) nova(s). Entregue a lista aos alunos.');
};
