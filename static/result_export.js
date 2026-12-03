"use strict";
// Exportação coletiva robusta dos resultados convertidos.
let resultExportSimulations=null;
let resultExportLoading=false;
let resultExportSelected='';
let resultExportBusy=false;
let resultExportStatus='';
let resultExportStatusKind='';
let resultExportYear='';
let resultExportCurrentYear='';
function resultExportYearOf(x){return String(x?.schoolYear||String(x?.date||'').slice(0,4));}
function resultExportYears(){const years=new Set((resultExportSimulations||[]).map(resultExportYearOf).filter(y=>/^\d{4}$/.test(y)));if(resultExportCurrentYear)years.add(String(resultExportCurrentYear));return [...years].sort().reverse();}

async function loadResultExportSimulations(force=false){
 if(resultExportLoading)return;
 if(resultExportSimulations!==null&&!force)return;
 resultExportLoading=true;
 try{
  const data=await api('/api/model-data/simulations');
  resultExportSimulations=Array.isArray(data.simulations)?data.simulations:[];
  resultExportCurrentYear=data.currentYear?String(data.currentYear):'';
  if(!resultExportYear||!resultExportYears().includes(resultExportYear))resultExportYear=resultExportCurrentYear||resultExportYears()[0]||'';
  const inYear=resultExportSimulations.filter(x=>resultExportYearOf(x)===resultExportYear);
  if(!inYear.some(x=>x.id===resultExportSelected))resultExportSelected=inYear[0]?.id||'';
 }finally{
  resultExportLoading=false;
  if(view==='result-export')render();
 }
}

function resultExportView(){
 if(!manages())return head('Exportar resultados','Acesso reservado ao Master e à coordenação.');
 if(resultExportSimulations===null&&!resultExportLoading)queueMicrotask(()=>loadResultExportSimulations());
 if(resultExportLoading||resultExportSimulations===null)return head('Exportar resultados','Resultados convertidos por simulado.')+'<section class="card">Carregando simulados importados…</section>';
 if(!resultExportSimulations.length)return head('Exportar resultados','Resultados convertidos por simulado.')+
  '<section class="card"><h2>Nenhum simulado importado</h2><p>Depois de confirmar uma importação, o simulado aparecerá aqui.</p><div class="actions">'+button('Atualizar lista','result-export-refresh','secondary')+'</div></section>';
 const years=resultExportYears();
 if(!years.includes(resultExportYear))resultExportYear=years[0]||'';
 const yearOptions=years.map(y=>`<option value="${esc(y)}" ${y===resultExportYear?'selected':''}>${esc(y)}${y===resultExportCurrentYear?' (ano letivo atual)':''}</option>`).join('');
 const yearField=`<label>Ano<select name="result-export-year" ${resultExportBusy?'disabled':''}>${yearOptions}</select></label>`;
 const inYear=resultExportSimulations.filter(x=>resultExportYearOf(x)===resultExportYear);
 if(!inYear.length)return head('Exportar resultados','Escolha o ano e depois o simulado importado para baixar os resultados convertidos dos alunos.')+
  `<section class="card"><h2>Selecionar simulado</h2>${yearField}<p>Nenhum simulado importado em ${esc(resultExportYear)}. Escolha outro ano para ver os simulados anteriores.</p><div class="actions">${button('Atualizar lista','result-export-refresh','secondary')}</div></section>`;
 const selected=inYear.find(x=>x.id===resultExportSelected)||inYear[0];
 resultExportSelected=selected.id;
 const options=inYear.map(x=>`<option value="${esc(x.id)}" ${x.id===selected.id?'selected':''}>${esc(x.activity)} · ${esc(x.date)} · ${x.participants} aluno(s)</option>`).join('');
 const status=resultExportStatus?`<div id="result-export-status" class="notice ${resultExportStatusKind}">${esc(resultExportStatus)}</div>`:'';
 return head('Exportar resultados','Escolha o ano e depois o simulado importado para baixar os resultados convertidos dos alunos.')+
 `<section class="card"><h2>Selecionar simulado</h2>${yearField}<label>Simulado<select name="result-export-simulation" ${resultExportBusy?'disabled':''}>${options}</select></label><div class="stats"><div class="stat"><strong>${selected.participants}</strong><span>aluno(s)</span></div><div class="stat"><strong>${esc(selected.date)}</strong><span>data de aplicação</span></div><div class="stat"><strong>${esc((selected.colors||[]).join(', ')||'—')}</strong><span>cores encontradas</span></div></div><div class="actions">${button(resultExportBusy?'Gerando Excel…':'Exportar resultados convertidos','result-export-download','primary',resultExportBusy?'disabled':'')}${button('Atualizar lista','result-export-refresh','secondary',resultExportBusy?'disabled':'')}</div>${status}<p class="micro">O Excel terá Resumo dos alunos, Por área, Por disciplina, Por tópico, Por assunto e Por habilidade. Habilidades iguais permanecem separadas por área.</p></section>`+
 `<section class="card"><h2>Regra utilizada</h2><p>Resposta igual ao gabarito = 1 acerto. Resposta diferente ou vazia = 0. Questão anulada ou sem gabarito fica fora do cálculo.</p><p>Nas questões 01–05 de Linguagens, o sistema utiliza a versão de Inglês ou Espanhol indicada para cada aluno.</p></section>`;
}

function resultExportSaveBase64(data){
 const encoded=String(data.content||'');
 if(!encoded)throw new Error('O servidor não retornou o conteúdo do Excel.');
 const raw=atob(encoded),bytes=new Uint8Array(raw.length);
 for(let i=0;i<raw.length;i++)bytes[i]=raw.charCodeAt(i);
 const url=URL.createObjectURL(new Blob([bytes],{type:data.mime||'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'}));
 const a=document.createElement('a');a.href=url;a.download=data.filename||'Resultados_convertidos.xlsx';
 document.body.appendChild(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),60000);
}

acts['result-export-refresh']=async()=>{if(resultExportBusy)return;resultExportSimulations=null;resultExportStatus='';await loadResultExportSimulations(true);};
acts['result-export-download']=async()=>{
 if(resultExportBusy)return;
 const selected=resultExportSimulations?.find(x=>x.id===resultExportSelected);
 if(!selected)throw new Error('Selecione um simulado.');
 resultExportBusy=true;resultExportStatus='Gerando as seis abas do Excel para '+selected.participants+' aluno(s)…';resultExportStatusKind='';render();
 try{
  const data=await api('/api/model-data/export-results-json',{activityKey:selected.activityKey,date:selected.date});
  resultExportSaveBase64(data);
  resultExportStatus='Excel gerado e enviado para a pasta de downloads do navegador.';resultExportStatusKind='success';
  toast('Resultados convertidos exportados.');
 }catch(err){resultExportStatus='Falha ao gerar o Excel: '+(err.message||'erro não identificado');resultExportStatusKind='danger';throw err;}
 finally{resultExportBusy=false;if(view==='result-export')render();}
};

document.addEventListener('change',event=>{
 if(event.target?.name==='result-export-year'){
  resultExportYear=event.target.value;resultExportStatus='';
  resultExportSelected=(resultExportSimulations||[]).find(x=>resultExportYearOf(x)===resultExportYear)?.id||'';
  render();return;
 }
 if(event.target?.name!=='result-export-simulation')return;
 resultExportSelected=event.target.value;resultExportStatus='';render();
});
