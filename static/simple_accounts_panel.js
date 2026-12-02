"use strict";
// Cadastro simples de alunos: só nome + matrícula -> login e senha provisória.
// Não depende de simulado, respostas nem relatórios.
let simpleAccountsSource=null;   // {file,filename} ou {text}
let simpleAccountsPreview=null;
let simpleAccountsResult=null;
let simpleAccountsPassword='';
let simpleAccountsBusy=false;
let simpleAccountsText='';
let simpleAccountsStatus='';
let simpleAccountsStatusKind='';

const SIMPLE_ACCOUNTS_LABELS={new:'Será cadastrado',existing:'Já cadastrado',duplicate:'Repetido na lista',conflict:'Revisar'};

function simpleAccountsPreviewHtml(){
 const p=simpleAccountsPreview;
 if(!p)return '';
 const s=p.summary||{};
 const order={conflict:0,new:1,duplicate:2,existing:3};
 const items=[...(p.items||[])].sort((a,b)=>(order[a.status]-order[b.status])||((a.line||0)-(b.line||0)));
 const rows=items.slice(0,300).map(x=>`<tr class="simple-acc-${esc(x.status)}"><td>${esc(x.line??'')}</td><td>${esc(x.name||'')}</td><td>${esc(x.matricula||'')}</td><td><strong>${esc(x.login||'—')}</strong></td><td>${esc(SIMPLE_ACCOUNTS_LABELS[x.status]||x.status)}${x.reason&&x.status!=='existing'?`<br><span class="micro">${esc(x.reason)}</span>`:''}</td></tr>`).join('');
 return `<div class="notice ${s.conflict?'warning':''}"><strong>${s.rows||0} aluno(s) na lista: ${s.new||0} novo(s), ${s.existing||0} já cadastrado(s), ${s.duplicate||0} repetido(s), ${s.conflict||0} para revisar.</strong>${s.conflict?'<p>As linhas marcadas como <strong>Revisar</strong> não serão cadastradas. Corrija a planilha e confira de novo, se quiser incluí-las.</p>':''}</div><div class="table-wrap simple-acc-table"><table><thead><tr><th>Linha</th><th>Nome</th><th>Matrícula</th><th>Login</th><th>Situação</th></tr></thead><tbody>${rows}</tbody></table></div>${items.length>300?`<p class="micro">Mostrando 300 de ${items.length} linhas.</p>`:''}`;
}

function simpleAccountsResultHtml(){
 const r=simpleAccountsResult;
 if(!r)return '';
 const s=r.summary||{};
 const conflicts=(r.conflicts||[]).slice(0,30).map(x=>`<li><strong>${esc(x.name)}</strong>: ${esc(x.reason)}</li>`).join('');
 return `<div class="notice ${s.conflicts?'warning':'success'}"><strong>${s.created||0} aluno(s) cadastrado(s); ${s.existing||0} já tinham acesso; ${s.conflicts||0} não cadastrado(s).</strong>${conflicts?`<details><summary>Não cadastrados</summary><ul>${conflicts}</ul></details>`:''}<div class="actions">${(r.created||[]).length?button('Baixar lista de acessos','simple-accounts-download','primary'):''}${button('Cadastrar outra lista','simple-accounts-reset','secondary')}</div></div>`;
}

function simpleAccountsPanel(){
 if(!manages())return '';
 const p=simpleAccountsPreview;
 const toCreate=p?.summary?.new||0;
 const fileName=simpleAccountsSource?.filename||'';
 const status=simpleAccountsStatus?`<p class="bulk-account-status ${simpleAccountsStatusKind}" role="status" aria-live="polite">${esc(simpleAccountsStatus)}</p>`:'';
 const createStep=p&&!simpleAccountsResult?`<h3>2. Senha provisória</h3><label>Senha provisória comum para os novos alunos<div class="bulk-password-row"><input id="simple-accounts-password" type="password" minlength="8" maxlength="128" autocomplete="new-password" placeholder="De 8 a 128 caracteres"><button type="button" class="secondary" data-act="simple-accounts-toggle-password" aria-label="Mostrar senha provisória">Mostrar</button></div></label><p class="micro">Vale por 7 dias. O aluno troca a senha no primeiro acesso.</p><div class="actions">${button(simpleAccountsBusy?'Cadastrando…':`Cadastrar ${toCreate} aluno(s)`,'simple-accounts-create','primary',toCreate&&!simpleAccountsBusy?'':'disabled')}</div>`:'';
 return `<section class="card simple-accounts-panel" data-simple-accounts-panel id="simple-accounts-panel"><h2>Cadastrar alunos (login e senha)</h2><p>Cria só o acesso dos alunos ao site, sem simulado nem relatório. Use uma planilha com as colunas <strong>Nome</strong> e <strong>Matrícula</strong>. O login é montado assim: <strong>primeironome.ultimonome.matricula</strong> (ex.: Ana Carolina Souza, matrícula 2024015 → <strong>ana.souza.2024015</strong>).</p><h3>1. Lista de alunos</h3><div class="actions">${button('Baixar planilha modelo','simple-accounts-template','secondary')}</div><label>Planilha (.xlsx ou .csv)<input id="simple-accounts-file" type="file" accept=".xlsx,.csv"></label>${fileName?`<p class="micro">Arquivo: ${esc(fileName)}</p>`:''}<label>Ou cole a lista (um aluno por linha: Nome; Matrícula)<textarea id="simple-accounts-text" rows="5" placeholder="Ana Carolina Souza; 2024015&#10;Bruno Lima; 2024016">${esc(simpleAccountsText)}</textarea></label><div class="actions">${button(simpleAccountsBusy&&!p?'Conferindo…':'Conferir lista','simple-accounts-preview','secondary',simpleAccountsBusy?'disabled':'')}${p||simpleAccountsSource||simpleAccountsText?button('Limpar','simple-accounts-reset','secondary',simpleAccountsBusy?'disabled':''):''}</div>${status}<div id="simple-accounts-preview">${simpleAccountsResult?'':simpleAccountsPreviewHtml()}</div>${createStep}<div id="simple-accounts-result">${simpleAccountsResultHtml()}</div></section>`;
}

function simpleAccountsInsertPanel(html){
 if(!html||html.includes('data-simple-accounts-panel'))return html;
 const panel=simpleAccountsPanel();
 for(const marker of ['<section class="card bulk-accounts-panel"','<div class="card">','<section class="card">']){
  if(html.includes(marker))return html.replace(marker,panel+marker);
 }
 return html+panel;
}

const simpleAccountsOriginalAccountsView=accountsView;
accountsView=function(){return simpleAccountsInsertPanel(simpleAccountsOriginalAccountsView());};
if(typeof coordinatorView==='function'){
 const simpleAccountsOriginalCoordinatorView=coordinatorView;
 coordinatorView=function(){return simpleAccountsInsertPanel(simpleAccountsOriginalCoordinatorView());};
}

function simpleAccountsRerender(){
 const y=window.scrollY;render();window.scrollTo(0,y);
}

acts['simple-accounts-template']=()=>csv('Modelo_cadastro_alunos.csv',[['Nome','Matrícula'],['Ana Carolina Souza','2024015'],['Bruno Lima','2024016']]);

acts['simple-accounts-toggle-password']=el=>{
 const field=document.getElementById('simple-accounts-password');if(!field)return;
 const show=field.type==='password';field.type=show?'text':'password';
 el.textContent=show?'Ocultar':'Mostrar';el.setAttribute('aria-label',show?'Ocultar senha provisória':'Mostrar senha provisória');
};

acts['simple-accounts-preview']=async()=>{
 const typed=(document.getElementById('simple-accounts-text')?.value||'').trim();
 simpleAccountsText=typed;
 let payload;
 if(typed)payload={text:typed};
 else if(simpleAccountsSource?.file)payload={file:simpleAccountsSource.file,filename:simpleAccountsSource.filename};
 else throw new Error('Selecione a planilha ou cole a lista de alunos.');
 simpleAccountsBusy=true;simpleAccountsResult=null;simpleAccountsPreview=null;simpleAccountsStatus='Conferindo a lista…';simpleAccountsStatusKind='';simpleAccountsRerender();
 try{
  simpleAccountsPreview=await api('/api/accounts/simple-preview',payload);
  const s=simpleAccountsPreview.summary||{};
  simpleAccountsStatus=s.new?`${s.new} aluno(s) prontos para cadastrar. Confira os logins abaixo.`:'Nenhum aluno novo para cadastrar nesta lista.';
  simpleAccountsStatusKind=s.new?'success':'warning';
 }catch(err){simpleAccountsStatus=err.message||'Não foi possível ler a lista.';simpleAccountsStatusKind='error';throw err;}
 finally{simpleAccountsBusy=false;simpleAccountsRerender();}
};

acts['simple-accounts-create']=async()=>{
 const items=(simpleAccountsPreview?.items||[]).filter(x=>x.status==='new');
 if(!items.length)throw new Error('Nenhum aluno novo para cadastrar.');
 const password=document.getElementById('simple-accounts-password')?.value||'';
 if(password.length<8||password.length>128)throw new Error('A senha provisória deve ter de 8 a 128 caracteres.');
 if(!confirm(`Cadastrar ${items.length} aluno(s) com a senha provisória informada?`))return;
 simpleAccountsBusy=true;simpleAccountsPassword=password;
 const total={created:[],existing:[],conflicts:[],summary:{created:0,existing:0,conflicts:0}};
 const showProgress=done=>{const el=document.querySelector('#simple-accounts-panel .bulk-account-status');if(el){el.textContent=`Cadastrando… ${done}/${items.length}`;el.className='bulk-account-status';}};
 const createBtn=document.querySelector('[data-act="simple-accounts-create"]');if(createBtn){createBtn.disabled=true;createBtn.textContent='Cadastrando…';}
 try{
  for(let i=0;i<items.length;i+=25){
   showProgress(i);
   const chunk=items.slice(i,i+25).map(x=>({line:x.line,name:x.name,matricula:x.matricula}));
   const part=await api('/api/accounts/simple-create',{students:chunk,password});
   for(const student of part.created||[]){
    if(!(student.historyCandidates||[]).length||typeof chooseHistory!=='function')continue;
    const history=await chooseHistory(student.name,part.historyYear,student.historyCandidates);
    if(history.historySource)await api('/api/history/link-profile',{target:student.id,...history});
   }
   total.created.push(...(part.created||[]));total.existing.push(...(part.existing||[]));total.conflicts.push(...(part.conflicts||[]));
  }
  total.summary={created:total.created.length,existing:total.existing.length,conflicts:total.conflicts.length};
  simpleAccountsResult=total;
  simpleAccountsStatus=`Concluído: ${total.summary.created} aluno(s) cadastrado(s). Baixe a lista de acessos para entregar aos alunos.`;
  simpleAccountsStatusKind=total.summary.conflicts?'warning':'success';
  try{await refreshAccounts();}catch(_){}
  toast(`${total.summary.created} aluno(s) cadastrado(s).`);
 }catch(err){
  if(total.created.length){total.summary={created:total.created.length,existing:total.existing.length,conflicts:total.conflicts.length};simpleAccountsResult=total;}
  simpleAccountsStatus=(err.message||'Não foi possível cadastrar.')+(total.created.length?` ${total.created.length} aluno(s) já foram cadastrados antes do erro.`:'');
  simpleAccountsStatusKind='error';throw err;
 }finally{simpleAccountsBusy=false;simpleAccountsRerender();}
};

acts['simple-accounts-download']=()=>{
 const rows=simpleAccountsResult?.created||[];
 if(!rows.length)throw new Error('Nenhum aluno foi cadastrado nesta lista.');
 if(!simpleAccountsPassword)throw new Error('A senha provisória não está mais disponível nesta sessão.');
 const until=new Date(Date.now()+7*864e5).toLocaleDateString('pt-BR');
 csv('Acessos_alunos.csv',[['Nome','Matrícula','Login','Senha provisória','Válida até'],...rows.map(x=>[x.name,x.matricula,x.username,simpleAccountsPassword,until])]);
};

acts['simple-accounts-reset']=()=>{
 simpleAccountsSource=null;simpleAccountsPreview=null;simpleAccountsResult=null;simpleAccountsPassword='';simpleAccountsText='';simpleAccountsStatus='';simpleAccountsStatusKind='';simpleAccountsBusy=false;simpleAccountsRerender();
};

document.addEventListener('input',event=>{
 if(event.target.id==='simple-accounts-text')simpleAccountsText=event.target.value;
});

document.addEventListener('change',async event=>{
 if(event.target.id!=='simple-accounts-file')return;
 const file=event.target.files?.[0];event.target.value='';if(!file)return;
 try{
  if(!/\.(xlsx|csv)$/i.test(file.name))throw new Error('Selecione um arquivo .xlsx ou .csv.');
  if(file.size>3000000)throw new Error('O arquivo excede o limite de 3 MB.');
  const encoded=typeof bulkAccountsFileBase64==='function'?await bulkAccountsFileBase64(file):await file.arrayBuffer().then(b=>{const u=new Uint8Array(b);let s='';for(let i=0;i<u.length;i+=0x8000)s+=String.fromCharCode(...u.subarray(i,i+0x8000));return btoa(s);});
  simpleAccountsSource={file:encoded,filename:file.name};simpleAccountsText='';simpleAccountsPreview=null;simpleAccountsResult=null;
  simpleAccountsStatus='Arquivo selecionado. Clique em Conferir lista.';simpleAccountsStatusKind='success';
  simpleAccountsRerender();
 }catch(err){simpleAccountsStatus=err.message||'Arquivo inválido.';simpleAccountsStatusKind='error';simpleAccountsRerender();toast(err.message,true);}
});
