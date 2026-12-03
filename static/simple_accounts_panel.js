"use strict";
// Cadastro simples de alunos: nome + matrícula -> login e senha provisória.
// Turma (opcional) vincula o aluno; um aluno pode estar em várias turmas.
// Ação: Matrícula (padrão) ou Cancelamento. Não depende de simulado nem relatórios.
let simpleAccountsSource=null;   // {file,filename} ou {text}
let simpleAccountsPreview=null;
let simpleAccountsResult=null;
let simpleAccountsPassword='';
let simpleAccountsBusy=false;
let simpleAccountsText='';
let simpleAccountsStatus='';
let simpleAccountsStatusKind='';

const SIMPLE_ACCOUNTS_LABELS={new:'Será cadastrado',link:'Vincular à turma',cancel:'Cancelar matrícula',existing:'Sem mudança',duplicate:'Repetido na lista',conflict:'Revisar'};
const SIMPLE_ACCOUNTS_ACTIONS={enroll:'Matrícula',cancel:'Cancelamento'};
function simpleAccountsPending(p){const s=p?.summary||{};return (s.new||0)+(s.link||0)+(s.cancel||0);}

function simpleAccountsPreviewHtml(){
 const p=simpleAccountsPreview;
 if(!p)return '';
 const s=p.summary||{};
 const order={conflict:0,new:1,link:2,cancel:3,duplicate:4,existing:5};
 const items=[...(p.items||[])].sort((a,b)=>((order[a.status]??9)-(order[b.status]??9))||((a.line||0)-(b.line||0)));
 const rows=items.slice(0,300).map(x=>`<tr class="simple-acc-${esc(x.status)}"><td>${esc(x.line??'')}</td><td>${esc(x.name||'')}</td><td>${esc(x.matricula||'')}</td><td>${esc(x.turma||'—')}</td><td>${esc(SIMPLE_ACCOUNTS_ACTIONS[x.action]||'Matrícula')}</td><td><strong>${esc(x.login||'—')}</strong></td><td>${esc(SIMPLE_ACCOUNTS_LABELS[x.status]||x.status)}${x.reason?`<br><span class="micro">${esc(x.reason)}</span>`:''}</td></tr>`).join('');
 const classIssue=(p.items||[]).some(x=>x.status==='conflict'&&/^Turma ".*" não está cadastrada/.test(x.reason||''));
 const classes=classIssue?`<p>Turmas cadastradas: ${(p.classes||[]).length?esc(p.classes.join(', ')):'nenhuma. Cadastre as turmas em Visão geral → Cadastro de turmas.'}</p>`:'';
 return `<div class="notice ${s.conflict?'warning':''}"><strong>${s.rows||0} linha(s): ${s.new||0} aluno(s) novo(s), ${s.link||0} vínculo(s) a nova turma, ${s.cancel||0} cancelamento(s), ${s.existing||0} sem mudança, ${s.duplicate||0} repetida(s), ${s.conflict||0} para revisar.</strong>${s.conflict?'<p>As linhas marcadas como <strong>Revisar</strong> não serão aplicadas. Corrija a planilha e confira de novo, se quiser incluí-las.</p>':''}${classes}</div><div class="table-wrap simple-acc-table"><table><thead><tr><th>Linha</th><th>Nome</th><th>Matrícula</th><th>Turma</th><th>Ação</th><th>Login</th><th>Situação</th></tr></thead><tbody>${rows}</tbody></table></div>${items.length>300?`<p class="micro">Mostrando 300 de ${items.length} linhas.</p>`:''}`;
}

function simpleAccountsResultHtml(){
 const r=simpleAccountsResult;
 if(!r)return '';
 const s=r.summary||{};
 const conflicts=(r.conflicts||[]).slice(0,30).map(x=>`<li><strong>${esc(x.name)}</strong>: ${esc(x.reason)}</li>`).join('');
 const any=(r.created||[]).length+(r.linked||[]).length+(r.canceled||[]).length;
 return `<div class="notice ${s.conflicts?'warning':'success'}"><strong>${s.created||0} aluno(s) cadastrado(s); ${s.linked||0} vinculado(s) a nova turma; ${s.canceled||0} cancelamento(s); ${s.existing||0} sem mudança; ${s.conflicts||0} não aplicado(s).</strong>${conflicts?`<details><summary>Não aplicados</summary><ul>${conflicts}</ul></details>`:''}<div class="actions">${any?button((r.created||[]).length?'Baixar lista de acessos':'Baixar relatório','simple-accounts-download','primary'):''}${button('Enviar outra lista','simple-accounts-reset','secondary')}</div></div>`;
}

function simpleAccountsPanel(){
 if(!manages())return '';
 const p=simpleAccountsPreview;
 const toCreate=p?.summary?.new||0;
 const toApply=simpleAccountsPending(p);
 const fileName=simpleAccountsSource?.filename||'';
 const status=simpleAccountsStatus?`<p class="bulk-account-status ${simpleAccountsStatusKind}" role="status" aria-live="polite">${esc(simpleAccountsStatus)}</p>`:'';
 const passwordStep=toCreate?`<h3>2. Senha provisória</h3><label>Senha provisória comum para os novos alunos<div class="bulk-password-row"><input id="simple-accounts-password" type="password" minlength="8" maxlength="128" autocomplete="new-password" placeholder="De 8 a 128 caracteres"><button type="button" class="secondary" data-act="simple-accounts-toggle-password" aria-label="Mostrar senha provisória">Mostrar</button></div></label><p class="micro">Vale pelo prazo definido pela gestão em Visão geral. O aluno troca a senha no primeiro acesso.</p>`:'';
 const createStep=p&&!simpleAccountsResult?`${passwordStep}<div class="actions">${button(simpleAccountsBusy?'Aplicando…':`Aplicar ${toApply} alteração(ões)`,'simple-accounts-create','primary',toApply&&!simpleAccountsBusy?'':'disabled')}</div>`:'';
 return `<section class="card simple-accounts-panel" data-simple-accounts-panel id="simple-accounts-panel"><h2>Cadastrar alunos (login e senha)</h2><p>Cria o acesso dos alunos ao site e os vincula às turmas, sem simulado nem relatório. Use uma planilha com as colunas <strong>Nome</strong>, <strong>Matrícula</strong>, <strong>Turma</strong> e <strong>Ação</strong>. O login é montado assim: <strong>primeironome.ultimonome.matricula</strong> (ex.: Ana Carolina Souza, matrícula 2024015 → <strong>ana.souza.2024015</strong>).</p><ul class="micro simple-acc-rules"><li><strong>Ação = Matrícula</strong> (ou vazia): aluno novo é cadastrado na turma; aluno já cadastrado em outra turma é vinculado também a esta; se já estiver nela, a linha é ignorada.</li><li>Aluno em 2 ou mais turmas: repita o aluno em uma linha para cada turma.</li><li><strong>Ação = Cancelamento</strong>: cancela a matrícula do aluno naquela turma (sem turma, cancela todas). O login continua ativo.</li><li>A turma precisa existir no Cadastro de turmas (nome oficial ou alias).</li></ul><h3>1. Lista de alunos</h3><div class="actions">${button('Baixar planilha modelo','simple-accounts-template','secondary')}</div><label>Planilha (.xlsx ou .csv)<input id="simple-accounts-file" type="file" accept=".xlsx,.csv"></label>${fileName?`<p class="micro">Arquivo: ${esc(fileName)}</p>`:''}<label>Ou cole a lista (um aluno por linha: Nome; Matrícula; Turma; Ação)<textarea id="simple-accounts-text" rows="5" placeholder="Ana Carolina Souza; 2024015; Qi Med 01; Matrícula&#10;Ana Carolina Souza; 2024015; Qi Med 02; Matrícula&#10;Bruno Lima; 2024016; Qi Med 01; Cancelamento">${esc(simpleAccountsText)}</textarea></label><div class="actions">${button(simpleAccountsBusy&&!p?'Conferindo…':'Conferir lista','simple-accounts-preview','secondary',simpleAccountsBusy?'disabled':'')}${p||simpleAccountsSource||simpleAccountsText?button('Limpar','simple-accounts-reset','secondary',simpleAccountsBusy?'disabled':''):''}</div>${status}<div id="simple-accounts-preview">${simpleAccountsResult?'':simpleAccountsPreviewHtml()}</div>${createStep}<div id="simple-accounts-result">${simpleAccountsResultHtml()}</div></section>`;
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

acts['simple-accounts-template']=()=>csv('Modelo_cadastro_alunos.csv',[['Nome','Matrícula','Turma','Ação'],['Ana Carolina Souza','2024015','Qi Med 01','Matrícula'],['Ana Carolina Souza','2024015','Qi Med 02','Matrícula'],['Bruno Lima','2024016','Qi Med 01','Cancelamento']]);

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
  const pending=simpleAccountsPending(simpleAccountsPreview);
  simpleAccountsStatus=pending?`${pending} alteração(ões) prontas para aplicar. Confira a lista abaixo.`:'Nada a alterar nesta lista.';
  simpleAccountsStatusKind=pending?'success':'warning';
 }catch(err){simpleAccountsStatus=err.message||'Não foi possível ler a lista.';simpleAccountsStatusKind='error';throw err;}
 finally{simpleAccountsBusy=false;simpleAccountsRerender();}
};

acts['simple-accounts-create']=async()=>{
 const items=(simpleAccountsPreview?.items||[]).filter(x=>['new','link','cancel'].includes(x.status));
 if(!items.length)throw new Error('Nada a alterar nesta lista.');
 const news=items.filter(x=>x.status==='new').length,links=items.filter(x=>x.status==='link').length,cancels=items.filter(x=>x.status==='cancel').length;
 const password=news?(document.getElementById('simple-accounts-password')?.value||''):'';
 if(news&&(password.length<8||password.length>128))throw new Error('A senha provisória deve ter de 8 a 128 caracteres.');
 const parts=[news?`cadastrar ${news} aluno(s) novo(s)`:'',links?`vincular ${links} a nova turma`:'',cancels?`cancelar ${cancels} matrícula(s)`:''].filter(Boolean).join(', ');
 if(!confirm(`Confirma: ${parts}?`))return;
 simpleAccountsBusy=true;simpleAccountsPassword=password;
 const total={created:[],linked:[],canceled:[],existing:[],conflicts:[],summary:{}};
 const sum=()=>({created:total.created.length,linked:total.linked.length,canceled:total.canceled.length,existing:total.existing.length,conflicts:total.conflicts.length});
 const showProgress=done=>{const el=document.querySelector('#simple-accounts-panel .bulk-account-status');if(el){el.textContent=`Aplicando… ${done}/${items.length}`;el.className='bulk-account-status';}};
 const createBtn=document.querySelector('[data-act="simple-accounts-create"]');if(createBtn){createBtn.disabled=true;createBtn.textContent='Aplicando…';}
 try{
  for(let i=0;i<items.length;i+=25){
   showProgress(i);
   const chunk=items.slice(i,i+25).map(x=>({line:x.line,name:x.name,matricula:x.matricula,turma:x.turma||'',acao:x.action==='cancel'?'cancelamento':'matricula'}));
   const part=await api('/api/accounts/simple-create',{students:chunk,password});
   for(const student of part.created||[]){
    if(!(student.historyCandidates||[]).length||typeof chooseHistory!=='function')continue;
    const history=await chooseHistory(student.name,part.historyYear,student.historyCandidates);
    if(history.historySource)await api('/api/history/link-profile',{target:student.id,...history});
   }
   for(const key of ['created','linked','canceled','existing','conflicts'])total[key].push(...(part[key]||[]));
  }
  total.summary=sum();
  simpleAccountsResult=total;
  simpleAccountsStatus=`Concluído: ${total.summary.created} cadastrado(s), ${total.summary.linked} vinculado(s) a nova turma, ${total.summary.canceled} cancelamento(s).`+(total.summary.created?' Baixe a lista de acessos para entregar aos alunos.':'');
  simpleAccountsStatusKind=total.summary.conflicts?'warning':'success';
  try{await refreshAccounts();}catch(_){}
  toast('Lista aplicada.');
 }catch(err){
  const done=total.created.length+total.linked.length+total.canceled.length;
  if(done){total.summary=sum();simpleAccountsResult=total;}
  simpleAccountsStatus=(err.message||'Não foi possível aplicar a lista.')+(done?` ${done} alteração(ões) já foram aplicadas antes do erro.`:'');
  simpleAccountsStatusKind='error';throw err;
 }finally{simpleAccountsBusy=false;simpleAccountsRerender();}
};

acts['simple-accounts-download']=()=>{
 const r=simpleAccountsResult||{};
 const until=new Date(Date.now()+7*864e5).toLocaleDateString('pt-BR');
 const rows=[
  ...(r.created||[]).map(x=>[x.name,x.matricula,x.turma||'','Cadastrado',x.username,simpleAccountsPassword,simpleAccountsPassword?until:'']),
  ...(r.linked||[]).map(x=>[x.name,x.matricula,x.turma,'Vinculado à turma',x.username,'','']),
  ...(r.canceled||[]).map(x=>[x.name,x.matricula,x.turma,'Matrícula cancelada',x.username,'','']),
 ];
 if(!rows.length)throw new Error('Nenhuma alteração foi aplicada nesta lista.');
 if((r.created||[]).length&&!simpleAccountsPassword)throw new Error('A senha provisória não está mais disponível nesta sessão.');
 csv('Acessos_alunos.csv',[['Nome','Matrícula','Turma','Movimento','Login','Senha provisória','Válida até'],...rows]);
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
