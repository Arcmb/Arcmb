'use strict';
// Importação dedicada do arquivo de duas abas.
let resultImportDraft=null;
let resultImportLastSummary=null;

function resultImportFileBase64(file){
 return file.arrayBuffer().then(buffer=>{
  const bytes=new Uint8Array(buffer),step=0x8000;
  let binary='';
  for(let i=0;i<bytes.length;i+=step)binary+=String.fromCharCode(...bytes.subarray(i,i+step));
  return btoa(binary);
 });
}

function resultImportView(){
 if(!manages())return head('Importar resultados','Acesso reservado ao Master e à coordenação.');
 const completed=resultImportLastSummary?`<div class="notice"><strong>Importação concluída.</strong> ${resultImportLastSummary.new||0} resultado(s) novo(s) e ${resultImportLastSummary.updated||0} atualizado(s). O simulado já pode ser consultado em Exportar resultados.</div>`:'';
 return head('Importar resultados','Envie o Excel com DADOS DOS ALUNOS e DADOS DO SIMULADO. Não é necessário relacionar colunas manualmente.')+
 completed+
 `<div class="notice"><strong>Fluxo correto:</strong> selecionar o arquivo → conferir o simulado → vincular os alunos às contas → confirmar. As alternativas A–E serão comparadas automaticamente com o gabarito.</div>`+
 `<section class="card"><h2>Importar MODELO DADOS.xlsx</h2><p>O arquivo deve possuir exatamente as abas <strong>DADOS DOS ALUNOS</strong> e <strong>DADOS DO SIMULADO</strong>. Use a cópia salva somente com valores, sem fórmulas, macros, proteção ou vínculos externos.</p><label>Arquivo Excel preenchido (até 3 MB)<input id="result-import-file" type="file" accept=".xlsx"></label><p id="result-import-filename">${esc(resultImportDraft?.filename||'Nenhum arquivo selecionado.')}</p><div class="actions">${button('Ler e conferir arquivo','result-import-inspect','primary')}${button('Gerar novo modelo','result-import-model','secondary')}</div><div id="result-import-inspection">${resultImportDraft?.inspection?resultImportInspection(resultImportDraft.inspection):''}</div><div id="result-import-preview" class="workbook-preview">${resultImportDraft?.preview?resultImportPreview(resultImportDraft.preview):''}</div></section>`+
 `<details class="card"><summary>Outros formatos antigos</summary><p>Arquivos antigos com colunas personalizadas continuam disponíveis na página Desempenho. O arquivo atual de duas abas não deve ser enviado pelo mapeamento manual.</p></details>`;
}

// v3.21.0: o resultado conta para o ano letivo escolhido aqui, mesmo com data de outro ano.
function resultImportYearField(d){
 const years=(d.schoolYears||[]).map(String),current=String(d.currentYear||'');
 if(!years.length)return '';
 const value=String(resultImportDraft?.schoolYear||current||years[0]);
 return select('Ano letivo destes resultados','result-import-school-year',value,years.map(y=>[y,y+(y===current?' (ano letivo atual)':'')]));
}
function resultImportYearHint(d){
 const current=String(d.currentYear||''),dateYear=String(resultImportDraft?.date||d.date||'').slice(0,4);
 return current&&dateYear&&dateYear!==current?`<p class="micro">A data de aplicação é de ${esc(dateYear)}. Os resultados contam para o ano letivo escolhido acima, não para o ano da data.</p>`:'<p class="micro">Os resultados contam para o ano letivo escolhido, mesmo quando a data de aplicação é de outro ano.</p>';
}
function resultImportInspection(d){
 const warnings=(d.warnings||[]).map(x=>'<li>'+esc(x)+'</li>').join('');
 return `<hr><h3>Arquivo reconhecido</h3><p><strong>${d.rows}</strong> participantes · <strong>${d.mapRows}</strong> linhas no mapa · questões ${String(d.firstQuestion).padStart(2,'0')}–${String(d.lastQuestion).padStart(2,'0')}.</p><p><strong>Simulado:</strong> ${esc(d.title)} · <strong>Cores:</strong> ${(d.colors||[]).map(esc).join(', ')}</p><div class="form-grid">${resultImportYearField(d)}${input('Data de aplicação','result-import-date',resultImportDraft?.date||d.date||'','date','required')}${check('Substituir respostas/resultados existentes','result-import-replace',!!resultImportDraft?.replace)}${check('Substituir classificações existentes do mapa','result-import-replace-map',!!resultImportDraft?.replaceMap)}</div>${resultImportYearHint(d)}${warnings?'<div class="notice warning"><strong>Conferências necessárias:</strong><ul>'+warnings+'</ul></div>':''}<p class="micro">O sistema recalcula acertos e percentuais pelas respostas e pelo gabarito. A coluna % ACERTOS da planilha, quando existir, é apenas informativa.</p>${resultImportBulkAccountsPanel()}${button('Vincular alunos e gerar prévia','result-import-preview','primary')}`;
}

function resultImportPayload(){
 if(!resultImportDraft?.file)throw new Error('Selecione o Excel preenchido.');
 const schoolYear=document.querySelector('[name=result-import-school-year]')?.value||resultImportDraft.schoolYear||'';
 if(schoolYear)resultImportDraft.schoolYear=schoolYear;
 const bindings=Object.fromEntries($$('[data-result-import-student]').map(e=>[e.dataset.resultImportStudent,e.value]));
 return {schoolYear,file:resultImportDraft.file,filename:resultImportDraft.filename,date:document.querySelector('[name=result-import-date]')?.value||resultImportDraft.date||'',replace:document.querySelector('[name=result-import-replace]')?.checked??resultImportDraft.replace??false,replaceMap:document.querySelector('[name=result-import-replace-map]')?.checked??resultImportDraft.replaceMap??false,mapping:Object.keys(bindings).length?bindings:resultImportDraft.mapping||{}};
}

function resultImportPreview(d){
 const s=d.summary,warnings=(s.warnings||[]).map(x=>'<li>'+esc(x)+'</li>').join('');
 return `<hr><h3>Conferência antes de salvar</h3><p><strong>${esc(s.title)}</strong> · ${br(s.date)}${s.schoolYear?' · <strong>ano letivo '+esc(String(s.schoolYear))+'</strong>':''} · cores: ${(s.colors||[]).map(esc).join(', ')}</p><p>${s.linked} alunos vinculados; ${s.new} resultados novos; ${s.updated} atualizados; ${s.unchanged} sem mudança; ${s.conflicts} divergências preservadas, salvo substituição marcada.</p><p>Mapas: ${s.map.total} questões/versões · ${s.map.new} novas · ${s.map.updated} atualizadas · ${s.map.conflicts} divergências.</p>${warnings?'<div class="notice warning"><ul>'+warnings+'</ul></div>':''}<div class="table-wrap"><table><thead><tr><th>Aluno do arquivo</th><th>Turma</th><th>Cor</th><th>Conta no site</th></tr></thead><tbody>${d.students.map(x=>`<tr><td>${esc(x.name)}</td><td>${esc(x.group)}</td><td>${esc(x.color)}</td><td><select data-result-import-student="${esc(x.key)}"><option value="">Não importar este aluno</option>${d.accounts.map(a=>`<option value="${esc(a.id)}" ${d.mapping[x.key]===a.id?'selected':''}>${esc(a.name)} (${esc(a.username)})</option>`).join('')}</select></td></tr>`).join('')}</tbody></table></div>${s.unresolved?check('Ignorar alunos sem vínculo e importar somente os vinculados','result-import-skip',false):''}${(d.sample||[]).map(x=>'<details><summary>Prévia detalhada de '+esc(x.name)+'</summary>'+workbookAnalysis(x.analysis)+'</details>').join('')}<div class="actions">${button('Atualizar prévia','result-import-preview')}${button('Confirmar importação','result-import-confirm','primary')}</div><p id="result-import-token-state" role="status">Nenhum dado foi gravado até a confirmação.</p>`;
}

acts['result-import-model']=()=>{view='result-model';render();window.scrollTo(0,0);};
acts['model-to-results']=()=>{view='result-import';render();window.scrollTo(0,0);};
acts['result-import-inspect']=async()=>{
 if(!resultImportDraft?.file)throw new Error('Selecione o Excel preenchido.');
 const d=await api('/api/model-data/inspect',{file:resultImportDraft.file,filename:resultImportDraft.filename,date:resultImportDraft.date||''});
 resultImportDraft={...resultImportDraft,inspection:d,date:d.date||resultImportDraft.date||'',token:null,preview:null,mapping:{}};
 $('#result-import-inspection').innerHTML=resultImportInspection(d);$('#result-import-preview').innerHTML='';
};
acts['result-import-preview']=async()=>{
 const p=resultImportPayload(),d=await api('/api/model-data/preview',p);
 resultImportDraft={...p,inspection:resultImportDraft.inspection,preview:d,token:d.token,mapping:d.mapping};
 $('#result-import-preview').innerHTML=resultImportPreview(d);
};
acts['result-import-confirm']=async()=>{
 if(!resultImportDraft?.token)throw new Error('Atualize a prévia após alterar opções ou vínculos.');
 const p=resultImportPayload();p.token=resultImportDraft.token;p.skipUnmapped=document.querySelector('[name=result-import-skip]')?.checked||false;
 if(!confirm('Converter as alternativas pelo gabarito e salvar os resultados nas contas vinculadas?'))return;
 const d=await api('/api/model-data/confirm',p);
 const syncIds=[...new Set(Object.values(p.mapping||{}).filter(Boolean))];
 try{if(syncIds.length)await api('/api/model-data/review-errors-sync-batch',{targetIds:syncIds});}catch(err){console.warn('Falha ao sincronizar revisões de erros',err);}
 resultImportLastSummary=d.summary||{};resultImportDraft=null;
 if(typeof resultExportSimulations!=='undefined')resultExportSimulations=null;
 render();toast('Importação concluída: '+(d.summary.new||0)+' resultados novos; '+(d.summary.updated||0)+' atualizados.');
};

document.addEventListener('change',async e=>{
 if(e.target.id!=='result-import-file')return;
 const file=e.target.files?.[0];e.target.value='';if(!file)return;
 try{
  if(!/\.xlsx$/i.test(file.name))throw new Error('Selecione um arquivo .xlsx.');
  if(file.size>3000000)throw new Error('O arquivo excede o limite de 3 MB.');
  const encoded=await resultImportFileBase64(file);
  resultImportDraft={file:encoded,filename:file.name,date:'',replace:false,replaceMap:false,inspection:null,preview:null,token:null,mapping:{}};
  resultImportLastSummary=null;resultImportBulkResult=null;resultImportReport=null;
  const name=$('#result-import-filename');if(name)name.textContent=file.name;
  const inspection=$('#result-import-inspection');if(inspection)inspection.innerHTML='';
  const preview=$('#result-import-preview');if(preview)preview.innerHTML='';
  toast('Arquivo selecionado. Clique em Ler e conferir arquivo.');
 }catch(err){toast(err.message,true);}
});


// === MEU CRONOGRAMA: CADASTRO AUTOMÁTICO NA IMPORTAÇÃO V3.20.0 ===
// Aluno da lista que ainda não está matriculado no ano vigente é cadastrado, matriculado (com a
// turma do arquivo) e recebe o resultado. Ao final, um relatório lista os alunos novos.
let resultImportBulkResult=null;
let resultImportReport=null;

function resultImportMergeCreated(total,part){
 const merged=total||{created:[],existing:[],conflicts:[],duplicateRows:0};
 merged.created.push(...(part.created||[]));merged.existing.push(...(part.existing||[]));merged.conflicts.push(...(part.conflicts||[]));
 merged.duplicateRows+=(part.duplicateRows||0);merged.academicYear=part.academicYear||merged.academicYear;merged.provisionalDays=part.provisionalDays||merged.provisionalDays;
 return merged;
}

function resultImportUntilLabel(x){return x.expiresAt?new Date(Number(x.expiresAt)*1000).toLocaleString('pt-BR',{dateStyle:'short',timeStyle:'short'}):'—';}

function resultImportBulkResultHtml(){
 const r=resultImportBulkResult;
 if(!r)return '';
 const conflicts=(r.conflicts||[]).slice(0,20).map(x=>`<li><strong>${esc(x.name)}</strong>: ${esc(x.reason)}</li>`).join('');
 return `<div class="notice ${(r.conflicts||[]).length?'warning':''}"><strong>${(r.created||[]).length} aluno(s) cadastrado(s) agora; ${(r.existing||[]).length} já matriculado(s); ${(r.conflicts||[]).length} para revisão.</strong>${conflicts?`<ul>${conflicts}</ul>`:''}${(r.created||[]).length?`<p>Cada aluno recebeu uma senha diferente. Baixe a lista agora: por segurança, estas senhas não aparecem de novo depois que você sair desta página.</p><div class="actions">${button('Baixar lista de acessos','result-import-bulk-download','secondary')}</div>`:''}</div>`;
}

function resultImportBulkAccountsPanel(){
 return `<section class="card" style="margin-top:1rem"><h3>Alunos sem cadastro</h3>${check('Cadastrar automaticamente os alunos não cadastrados ao confirmar a importação','result-import-auto-register',true)}<p class="micro">Cada aluno novo é matriculado no ano letivo vigente, na turma informada no arquivo, com o login <strong>nome.sobrenomeN</strong> (N = número do aluno) e uma <strong>senha provisória só dele</strong>, que aparece na lista de acessos ao final. A troca da senha é obrigatória no primeiro acesso e a senha vale pelo prazo definido pela gestão. Nomes repetidos no mesmo ano ficam para revisão.</p><div class="actions">${button('Cadastrar agora e atualizar a prévia','result-import-bulk-create','secondary')}</div><div id="result-import-bulk-result">${resultImportBulkResultHtml()}</div></section>`;
}

async function resultImportAutoRegister(){
 if(!resultImportDraft?.file)throw new Error('Selecione e leia o arquivo antes de cadastrar os alunos.');
 const base=resultImportPayload();
 const rows=Number(resultImportDraft.inspection?.rows||0)||1;
 let offset=0,aggregate=null;
 // v3.45.0: cada senha só existe nesta resposta; o que já foi criado fica guardado mesmo se uma etapa seguinte falhar.
 const earlier=resultImportBulkResult?.created||[],earlierIds=new Set(earlier.map(x=>x.id));
 while(offset<rows){
  const part=await api('/api/accounts/bulk-from-results',{file:base.file,filename:base.filename,date:base.date,schoolYear:base.schoolYear,offset,limit:25});
  aggregate=resultImportMergeCreated(aggregate,part);
  resultImportBulkResult={...aggregate,created:[...earlier,...aggregate.created],existing:aggregate.existing.filter(x=>!earlierIds.has(x.id))};
  const next=Number(part.batch?.nextOffset);offset=Number.isFinite(next)&&next>offset?next:rows;
  if(part.batch?.done)break;
 }
 // Nova prévia: as contas criadas passam a ser vinculadas pelo nome.
 const inspection=resultImportDraft.inspection;
 const previewPayload={...base,mapping:{}};
 const preview=await api('/api/model-data/preview',previewPayload);
 resultImportDraft={...previewPayload,inspection,preview,token:preview.token,mapping:preview.mapping};
 const inspectionBox=$('#result-import-inspection');if(inspectionBox)inspectionBox.innerHTML=resultImportInspection(inspection);
 const previewBox=$('#result-import-preview');if(previewBox)previewBox.innerHTML=resultImportPreview(preview);
 if(typeof refreshAccounts==='function'){try{await refreshAccounts();}catch(_){}}
 return resultImportBulkResult;
}

// v3.22.0: aluno novo sem turma no arquivo é matriculado assim mesmo; a turma é indicada depois.
function resultImportNoClassHtml(created){
 const without=(created||[]).filter(x=>!x.turma).length;
 return without?`<div class="notice warning"><strong>${without} aluno(s) novo(s) sem turma.</strong> Eles já estão matriculados. Indique a turma em <strong>Alunos sem turma</strong>.<div class="actions">${button('Indicar turmas agora','missing-classes-open','secondary')}</div></div>`:'';
}
function resultImportReportHtml(){
 const r=resultImportReport;
 if(!r)return '';
 const s=r.summary||{},created=r.created||[];
 const registered=Number(s.new||0)+Number(s.updated||0);
 const rows=created.map(x=>`<tr><td>${esc(x.name)}</td><td><strong>${esc(x.username)}</strong></td><td><code class="new-password">${esc(x.password||'—')}</code></td><td>${esc(x.turma||x.groupInFile||'—')}</td><td>${esc(resultImportUntilLabel(x))}</td></tr>`).join('');
 const review=(r.conflicts||[]).map(x=>`<li><strong>${esc(x.name)}</strong>: ${esc(x.reason)}</li>`).join('');
 return `<section class="card result-import-report"><p class="eyebrow">RELATÓRIO DA IMPORTAÇÃO</p><h2>Importação concluída</h2><div class="stats"><div class="stat"><strong>${registered}</strong><span>resultado(s) cadastrado(s)</span></div><div class="stat"><strong>${created.length}</strong><span>aluno(s) novo(s) matriculado(s)${r.academicYear?' em '+esc(r.academicYear):''}</span></div></div>${created.length?`<div class="notice warning"><strong>Cada aluno tem uma senha diferente.</strong> Baixe a lista agora: por segurança, estas senhas não aparecem de novo depois que você sair desta página. A troca é obrigatória no primeiro acesso.</div><div class="table-wrap"><table><thead><tr><th>Nome completo</th><th>Login gerado</th><th>Senha provisória</th><th>Turma</th><th>Senha válida até</th></tr></thead><tbody>${rows}</tbody></table></div><div class="actions">${button('Baixar lista de acessos','result-import-bulk-download','secondary')}</div>`:'<p>Nenhum aluno novo foi cadastrado nesta importação.</p>'}${review?`<div class="notice warning"><strong>Para revisão:</strong><ul>${review}</ul></div>`:''}${resultImportNoClassHtml(created)}</section>`;
}

acts['result-import-bulk-create']=async()=>{
 const rows=resultImportDraft?.inspection?.rows||0;
 if(!confirm(`Cadastrar os alunos ainda não matriculados entre ${rows} participante(s)?`))return;
 const result=await resultImportAutoRegister();
 const box=$('#result-import-bulk-result');if(box)box.innerHTML=resultImportBulkResultHtml();
 toast(`${(result.created||[]).length} aluno(s) cadastrado(s). ${resultImportDraft.preview?.summary?.linked||0} aluno(s) vinculado(s) na nova prévia.`);
};

acts['result-import-bulk-download']=()=>{
 const report=resultImportReport||resultImportBulkResult;
 const rows=report?.created||[];
 if(!rows.length)throw new Error('Nenhum aluno novo foi cadastrado.');
 csv('Acessos_novos_alunos.csv',[
  ['Nome completo','Login','Senha provisória','Turma','Troca obrigatória no primeiro acesso','Senha válida até'],
  ...rows.map(x=>[x.name,x.username,x.password||'',x.turma||x.groupInFile||'','SIM',resultImportUntilLabel(x)])
 ]);
};

const resultImportViewBeforeReport=resultImportView;
resultImportView=function(){
 const html=resultImportViewBeforeReport();
 return resultImportReport?html.replace('<section class="card">',resultImportReportHtml()+'<section class="card">'):html;
};

// === RESULT IMPORT LIVE STATUS V3.7.10 ===
let resultImportLiveTimer=null;

function resultImportLiveStatusHtml(stage,total,message,kind=''){
 const pct={prepare:12,sending:34,processing:68,confirming:88,done:100,error:100}[stage]??0;
 const done=stage==='done',error=stage==='error';
 return '<div class="result-import-live-status '+(kind||'')+'" aria-live="polite">'+
  '<div class="result-import-live-head"><strong>'+esc(message)+'</strong><span>'+Number(total||0)+' resultado(s)</span></div>'+
  '<div class="result-import-live-bar '+(error?'error':'')+'"><span style="width:'+pct+'%"></span></div>'+
  '<p class="micro">'+(
   done?'Importação confirmada pelo servidor.':
   error?'A importação não foi concluída.':
   'Aguarde a confirmação do servidor antes de sair desta página.'
  )+'</p>'+
 '</div>';
}

function resultImportSetLiveStatus(stage,total,message,kind=''){
 const el=document.getElementById('result-import-token-state');
 if(el)el.innerHTML=resultImportLiveStatusHtml(stage,total,message,kind);
}

acts['result-import-confirm']=async()=>{
 if(!resultImportDraft?.token)throw new Error('Atualize a prévia após alterar opções ou vínculos.');
 const p=resultImportPayload();
 p.token=resultImportDraft.token;
 p.skipUnmapped=document.querySelector('[name=result-import-skip]')?.checked||false;
 const summary=resultImportDraft?.preview?.summary||{};
 const total=Number(summary.linked||summary.new+summary.updated+summary.unchanged||resultImportDraft?.inspection?.rows||0);
 if(!confirm('Converter as alternativas pelo gabarito e salvar '+total+' resultado(s) nas contas vinculadas?'))return;

 const button=document.querySelector('[data-act="result-import-confirm"]');
 if(button){button.disabled=true;button.textContent='Importando…';}
 clearTimeout(resultImportLiveTimer);
 resultImportSetLiveStatus('prepare',total,'Preparando '+total+' resultado(s) para cadastro…');

 try{
  await new Promise(resolve=>setTimeout(resolve,180));
  resultImportSetLiveStatus('sending',total,'Enviando '+total+' resultado(s) ao servidor…');
  resultImportLiveTimer=setTimeout(()=>{
   resultImportSetLiveStatus('processing',total,'Servidor processando '+total+' resultado(s)…');
   resultImportLiveTimer=setTimeout(()=>{
    resultImportSetLiveStatus('confirming',total,'Confirmando a gravação dos resultados…');
   },1800);
  },900);

  const d=await api('/api/model-data/confirm',p);
  clearTimeout(resultImportLiveTimer);

  const s=d.summary||{};
  const processed=Number(
   s.processed ?? s.linked ??
   ((Number(s.new||0)+Number(s.updated||0)+Number(s.unchanged||0)) || total)
  );
  resultImportSetLiveStatus(
   'done',processed,
   'Concluído: '+processed+' resultado(s) processado(s) — '+Number(s.new||0)+' novo(s), '+Number(s.updated||0)+' atualizado(s)'+(Number(s.unchanged||0)?', '+Number(s.unchanged||0)+' sem mudança':'')+'.',
   'success'
  );

  resultImportLastSummary=s;
  if(typeof resultExportSimulations!=='undefined')resultExportSimulations=null;

  await new Promise(resolve=>setTimeout(resolve,750));
  resultImportDraft=null;
  render();
  toast('Importação concluída: '+Number(s.new||0)+' resultado(s) novo(s) e '+Number(s.updated||0)+' atualizado(s).');
 }catch(error){
  clearTimeout(resultImportLiveTimer);
  resultImportSetLiveStatus('error',total,error?.message||'Falha ao processar os resultados.','error');
  if(button){button.disabled=false;button.textContent='Confirmar importação';}
  throw error;
 }
};

// === v3.20.0: confirmação com cadastro automático e relatório ===
const resultImportConfirmBeforeAuto=acts['result-import-confirm'];
acts['result-import-confirm']=async el=>{
 const auto=document.querySelector('[name=result-import-auto-register]');
 const pending=Number(resultImportDraft?.preview?.summary?.skipped||0);
 let created=resultImportBulkResult;
 if(auto?.checked&&pending>0){
  if(!confirm(pending+' aluno(s) do arquivo ainda não estão matriculados. Cadastrar e matricular esses alunos antes de salvar os resultados?'))return;
  resultImportSetLiveStatus('prepare',pending,'Cadastrando '+pending+' aluno(s) sem cadastro…');
  created=await resultImportAutoRegister();
 }
 const before=resultImportLastSummary;
 await resultImportConfirmBeforeAuto(el);
 if(resultImportLastSummary&&resultImportLastSummary!==before){
  resultImportReport={summary:resultImportLastSummary,created:created?.created||[],conflicts:created?.conflicts||[],academicYear:created?.academicYear||''};
  resultImportBulkResult=null;
  render();window.scrollTo(0,0);
 }
};
