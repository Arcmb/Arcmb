"use strict";
// === CURSOS DE INTERESSE E NOTAS DE CORTE V3.34.0 ===
// Seletor de até três opções de curso (UFPA/UEPA) com modalidade e notas de corte, usado no primeiro acesso
// e no cartão "Meus cursos" da Visão geral. O Master mantém a tabela em Configurações.
(function(){
const cg={rows:null,loading:false,error:'',canEdit:false,waiting:[]};
const MAX=3;
const norm=v=>String(v||'').normalize('NFD').replace(/[̀-ͯ]/g,'').toLowerCase().replace(/\s+/g,' ').trim();
const keyOf=x=>[x.university,norm(x.course),norm(x.campus)].join('|');
function fmtScore(n){return Number(n).toLocaleString('pt-BR',{minimumFractionDigits:2,maximumFractionDigits:2});}
function callOrder(a,b){const na=parseInt(a,10),nb=parseInt(b,10);return (isNaN(na)?99:na)-(isNaN(nb)?99:nb)||String(a).localeCompare(String(b),'pt-BR');}
async function load(force){
 if(cg.loading||(cg.rows&&!force))return;
 cg.loading=true;cg.error='';
 try{const d=await api('/api/courses');cg.rows=d.rows||[];cg.canEdit=!!d.canEdit;}
 catch(e){cg.error=e.message||'Não foi possível carregar os cursos.';}
 finally{cg.loading=false;const w=cg.waiting.splice(0);w.forEach(fn=>{try{fn();}catch(_){}});}
}
// Falhou antes (ex.: sem conexão)? Tenta de novo na próxima vez que a tela precisar dos cursos.
function whenLoaded(fn){if(cg.rows){fn();return;}if(cg.error&&!cg.loading)cg.error='';cg.waiting.push(fn);load();}
// Uma opção por universidade + curso + campus, com as modalidades e as notas de cada chamada.
function options(){
 const map=new Map();
 (cg.rows||[]).forEach(r=>{const k=keyOf(r);if(!map.has(k))map.set(k,{key:k,university:r.university,course:r.course,campus:r.campus,modalities:new Map()});
  const o=map.get(k);if(!o.modalities.has(r.modality))o.modalities.set(r.modality,[]);o.modalities.get(r.modality).push({call:r.call,score:r.score});});
 return [...map.values()].sort((a,b)=>a.course.localeCompare(b.course,'pt-BR')||a.university.localeCompare(b.university)||a.campus.localeCompare(b.campus,'pt-BR'));
}
function find(choice){return options().find(o=>o.key===keyOf(choice));}
function defaultModality(o){const names=[...o.modalities.keys()];return names.find(n=>norm(n).startsWith('ampla'))||names[0]||'';}
function cutoffsHtml(o,modality){
 const list=(o&&o.modalities.get(modality)||[]).filter(x=>x.score!==null&&x.score!==undefined).sort((a,b)=>callOrder(a.call,b.call));
 if(!list.length)return '<p class="cg-cut none">Nota de corte indisponível</p>';
 return `<ul class="cg-cuts">${list.map(x=>`<li><span>${esc(x.call)}</span><strong>${fmtScore(x.score)}</strong></li>`).join('')}</ul>`;
}
function label(x){return `<strong>${esc(x.course)}</strong><small>${esc(x.university)} · ${esc(x.campus)}</small>`;}
function matches(o,q){if(!q)return true;const t=norm(o.course+' '+o.university+' '+o.campus);return norm(q).split(' ').every(w=>t.includes(w));}
function resultsHtml(state){
 const all=options(),q=state.query||'',hits=all.filter(o=>matches(o,q)),chosen=new Set(state.choices.map(keyOf));
 if(!all.length)return '<p class="micro">A lista de cursos ainda não foi cadastrada pela escola. Você pode seguir com "Ainda estou decidindo" e escolher depois.</p>';
 if(!hits.length)return '<p class="micro">Nenhum curso encontrado com esse nome.</p>';
 const full=state.choices.length>=MAX;
 return hits.slice(0,40).map(o=>{const on=chosen.has(o.key);return `<button type="button" class="cg-option ${on?'on':''}" data-act="cg-toggle" data-k="${esc(o.key)}" aria-pressed="${on}" ${!on&&full?'disabled':''}>${label(o)}<span class="cg-mark" aria-hidden="true">${on?'✓':'+'}</span></button>`;}).join('')+
  (hits.length>40?`<p class="micro">Mostrando 40 de ${hits.length}. Digite para filtrar.</p>`:'');
}
// HTML do seletor. state = {choices:[{university,course,campus,modality}], deciding:bool, query:''}.
function pickerHtml(state){
 if(cg.error)return `<p class="ob-error">${esc(cg.error)}</p>`;
 if(!cg.rows){load();return '<p class="micro">Carregando cursos…</p>';}
 const chosen=state.choices.map(c=>{const o=find(c);const mods=o?[...o.modalities.keys()]:[];
  return `<li class="cg-choice"><div class="cg-choice-head"><div>${label(c)}</div><button type="button" class="cg-remove" data-act="cg-remove" data-k="${esc(keyOf(c))}" aria-label="Tirar ${esc(c.course)} (${esc(c.university)}, ${esc(c.campus)})">Tirar</button></div>
  <label class="cg-mod">Por qual modalidade você pretende concorrer?${typeof window.qiHelpBtn==='function'?window.qiHelpBtn('modality'):''}<select data-cg="modality" data-k="${esc(keyOf(c))}">${mods.length?mods.map(m=>`<option ${m===c.modality?'selected':''}>${esc(m)}</option>`).join(''):'<option value="">Sem modalidades cadastradas</option>'}</select></label>
  <div class="cg-cut-box"><span class="cg-cut-title">Notas de corte ${typeof window.qiHelpBtn==='function'?window.qiHelpBtn('cutoff'):''}</span>${cutoffsHtml(o,c.modality)}</div></li>`;}).join('');
 return `<div class="cg-picker">
 <div class="cg-top"><label class="cg-search">Cursos de interesse <small>Escolha até ${MAX} opções, na UFPA e na UEPA.</small><input type="search" data-cg="query" value="${esc(state.query||'')}" placeholder="Buscar curso, universidade ou campus" autocomplete="off"></label>
 <button type="button" class="ob-chip ${state.deciding?'on':''}" data-act="cg-deciding" aria-pressed="${!!state.deciding}">Ainda estou decidindo</button>${typeof window.qiHelpBtn==='function'?window.qiHelpBtn('deciding'):''}</div>
 <div class="cg-results" id="cg-results" role="group" aria-label="Cursos">${resultsHtml(state)}</div>
 ${chosen?`<p class="cg-count">${state.choices.length} de ${MAX} opções</p><ol class="cg-chosen">${chosen}</ol>`:''}</div>`;
}
let host=null; // {state, rerender}
function bind(state,rerender){host=state?{state,rerender}:null;}
acts['cg-toggle']=el=>{
 if(!host)return;const st=host.state,k=el.dataset.k,i=st.choices.findIndex(c=>keyOf(c)===k);
 if(i>=0)st.choices.splice(i,1);
 else if(st.choices.length<MAX){const o=options().find(x=>x.key===k);if(o)st.choices.push({university:o.university,course:o.course,campus:o.campus,modality:defaultModality(o)});}
 st.deciding=false;host.rerender();
};
acts['cg-remove']=el=>{if(!host)return;host.state.choices=host.state.choices.filter(c=>keyOf(c)!==el.dataset.k);host.rerender();};
acts['cg-deciding']=()=>{if(!host)return;const st=host.state;st.deciding=!st.deciding;if(st.deciding)st.choices=[];host.rerender();};
document.addEventListener('input',e=>{
 const t=e.target;if(!host||!t||!t.dataset||t.dataset.cg!=='query')return;
 e.stopPropagation();host.state.query=t.value;const box=document.getElementById('cg-results');if(box)box.innerHTML=resultsHtml(host.state);
},true);
document.addEventListener('change',e=>{
 const t=e.target;if(!host||!t||!t.dataset||t.dataset.cg!=='modality')return;
 const c=host.state.choices.find(x=>keyOf(x)===t.dataset.k);if(c){c.modality=t.value;host.rerender();}
});
function fromSettings(settings){const g=settings&&settings.courseGoals;return {choices:g&&Array.isArray(g.choices)?JSON.parse(JSON.stringify(g.choices)):[],deciding:!!(g&&g.deciding),query:''};}
function payload(state){return {choices:state.choices.map(c=>({university:c.university,course:c.course,campus:c.campus,modality:c.modality||''})),deciding:!!state.deciding&&!state.choices.length};}

// ---------- utilitário: inserir um bloco logo depois do título da página ----------
function afterHead(html,block){
 const h1=html.indexOf('<h1'),start=h1>=0?html.lastIndexOf('<div class="page-head">',h1):-1;
 const a=start>=0?html.indexOf('<div class="actions">',h1):-1,end=a>=0?html.indexOf('</div></div>',a):-1;
 return end>=0?html.slice(0,end+12)+block+html.slice(end+12):block+html;
}
window.qiAfterHead=afterHead;

// ---------- cartão "Meus cursos" na Visão geral ----------
function isStudentScreen(){return typeof ME!=='undefined'&&ME&&(['aluno','user','especial'].includes(ME.role)||ME._studentView);}
function homeCard(){
 const goals=P&&P.settings&&P.settings.courseGoals;
 if(!cg.rows&&!cg.loading)whenLoaded(()=>{if(view==='home'&&cg.rows)render();});
 const list=goals&&goals.choices&&goals.choices.length?goals.choices.map(c=>{const o=find(c);return `<li>${label(c)}<span class="cg-mod-name">${esc(c.modality||'Modalidade não informada')}</span>${cg.rows?cutoffsHtml(o,c.modality):''}</li>`;}).join(''):'';
 return `<section class="card cg-card" data-layout-id="course-goals"><div class="cg-card-head"><div><h2>Meus cursos</h2><p class="muted">${list?'Suas opções de curso e as notas de corte cadastradas pela escola.':goals&&goals.deciding?'Você ainda está decidindo. Quando quiser, escolha até 3 opções.':'Escolha até 3 opções de curso na UFPA e na UEPA para acompanhar as notas de corte.'}</p></div>
 <button type="button" class="secondary" data-act="cg-edit">${list?'Editar cursos':'Escolher cursos'}</button></div>${list?`<ol class="cg-home-list">${list}</ol>`:''}</section>`;
}
let editState=null;
function paintEditor(){
 const box=document.getElementById('cg-overlay');if(!box)return;
 const body=box.querySelector('.cg-editor-body');body.innerHTML=pickerHtml(editState);
}
acts['cg-edit']=()=>{
 editState=fromSettings(P.settings);bind(editState,paintEditor);
 let box=document.getElementById('cg-overlay');if(box)box.remove();
 box=document.createElement('div');box.id='cg-overlay';box.setAttribute('role','dialog');box.setAttribute('aria-modal','true');box.setAttribute('aria-label','Meus cursos');
 box.innerHTML=`<div class="ob-panel"><h2 class="cg-title">Meus cursos</h2><p class="ob-sub">Escolha até 3 opções e a modalidade de cada uma. Dá para mudar quando quiser.</p><div class="cg-editor-body"></div>
 <p class="ag-error" id="cg-save-error" role="alert" hidden></p><div class="ob-actions"><button type="button" class="ob-back" data-act="cg-close">Cancelar</button><button type="button" class="ob-next" data-act="cg-save">Salvar cursos</button></div></div>`;
 document.body.appendChild(box);document.body.classList.add('ob-lock');
 whenLoaded(paintEditor);paintEditor();
 box.addEventListener('keydown',e=>{if(e.key==='Escape')acts['cg-close']();});
 box.querySelector('[data-cg="query"]')?.focus();
};
acts['cg-close']=()=>{const box=document.getElementById('cg-overlay');if(box)box.remove();document.body.classList.remove('ob-lock');host=null;};
acts['cg-save']=async el=>{
 const err=document.getElementById('cg-save-error');el.disabled=true;el.textContent='Salvando…';
 try{const r=await api('/api/action',{user:target,version:S.version,op:'course_goals',data:payload(editState)});S=r;P=r.profile;acts['cg-close']();toast('Cursos salvos.');render();}
 catch(e){err.textContent=e.message||'Não foi possível salvar.';err.hidden=false;el.disabled=false;el.textContent='Salvar cursos';}
};
if(typeof homeView==='function'){
 const baseHome=homeView;
 homeView=function(){const html=baseHome.apply(this,arguments);return isStudentScreen()&&P&&P.settings?afterHead(html,homeCard()):html;};
}

// ---------- Configurações: tabela do Master ----------
const admin={edit:null,filter:'',busy:false};
function adminRows(){
 const f=norm(admin.filter);
 return (cg.rows||[]).filter(r=>!f||norm([r.university,r.course,r.campus,r.modality,r.call].join(' ')).includes(f));
}
function adminTable(){
 const rows=adminRows();
 return rows.length?`<div class="table-wrap cg-admin-table"><table><thead><tr><th>Universidade</th><th>Curso</th><th>Campus</th><th>Cota ou modalidade</th><th>Nota de corte</th><th>Chamada</th><th><span class="sr-only">Ações</span></th></tr></thead><tbody>${rows.slice(0,300).map(r=>`<tr><td>${esc(r.university)}</td><td>${esc(r.course)}</td><td>${esc(r.campus)}</td><td>${esc(r.modality)}</td><td>${r.score===null?'—':fmtScore(r.score)}</td><td>${esc(r.call)}</td><td class="cg-row-actions"><button type="button" class="secondary" data-act="cg-admin-edit" data-id="${esc(r.id)}">Editar</button><button type="button" class="secondary danger-text" data-act="cg-admin-delete" data-id="${esc(r.id)}">Apagar</button></td></tr>`).join('')}</tbody></table></div>${rows.length>300?`<p class="micro">Mostrando 300 de ${rows.length}. Use o filtro.</p>`:''}`
  :`<p class="micro">${(cg.rows||[]).length?'Nenhuma linha com esse filtro.':'Nenhum curso cadastrado ainda.'}</p>`;
}
function adminSection(){
 if(!cg.rows&&!cg.error){whenLoaded(()=>{if(view==='settings')render();});return '<section class="card"><h2>Cursos e notas de corte</h2><p>Carregando…</p></section>';}
 const e=admin.edit||{university:'UFPA',course:'',campus:'',modality:'Ampla concorrência',score:'',call:'1ª chamada'};
 const opt=(v,list)=>list.map(x=>`<option ${x===v?'selected':''}>${x}</option>`).join('');
 return `<section class="card cg-admin" id="cg-admin"><h2>Cursos e notas de corte</h2><p>Só o Master edita. Cada linha é a nota de uma combinação de universidade, curso, campus, modalidade e chamada. Os alunos veem uma opção por curso e campus no primeiro acesso e em <strong>Meus cursos</strong>.</p>
 <form id="cg-admin-form" class="cg-admin-form"><input type="hidden" name="rowId" value="${esc(e.id||'')}">
 <label>Universidade<select name="university">${opt(e.university,['UFPA','UEPA'])}</select></label>
 <label>Curso<input name="course" required maxlength="120" value="${esc(e.course)}" list="cg-course-list"></label>
 <label>Campus<input name="campus" required maxlength="120" value="${esc(e.campus)}"></label>
 <label>Cota ou modalidade<input name="modality" required maxlength="160" value="${esc(e.modality)}"></label>
 <label>Nota de corte<input name="score" inputmode="decimal" maxlength="12" value="${e.score===null||e.score===undefined?'':esc(String(e.score).replace('.',','))}" placeholder="Ex.: 712,45"></label>
 <label>Chamada<input name="call" required maxlength="40" value="${esc(e.call)}"></label>
 <div class="actions">${admin.edit&&admin.edit.id?'<button type="button" class="secondary" data-act="cg-admin-cancel">Cancelar edição</button>':''}<button class="primary">${admin.edit&&admin.edit.id?'Salvar alteração':'Incluir linha'}</button></div></form>
 <datalist id="cg-course-list">${[...new Set((cg.rows||[]).map(r=>r.course))].map(n=>`<option>${esc(n)}</option>`).join('')}</datalist>
 <details class="cg-paste"><summary>Colar várias linhas de uma planilha</summary><p class="micro">Copie do Excel ou do Google Planilhas as colunas, nesta ordem: Universidade, Curso, Campus, Cota ou modalidade, Nota de corte, Chamada. Linhas que já existem têm a nota atualizada.</p>
 <textarea id="cg-paste-text" rows="6" aria-label="Linhas coladas"></textarea><div class="actions"><button type="button" class="primary" data-act="cg-admin-import">Importar linhas</button></div></details>
 <label class="cg-filter">Filtrar<input type="search" id="cg-admin-filter" value="${esc(admin.filter)}" placeholder="Curso, campus, modalidade…"></label>
 <p class="micro">${(cg.rows||[]).length} linha(s) cadastrada(s) · ${options().length} opção(ões) de curso para os alunos.</p>
 <div id="cg-admin-rows">${adminTable()}</div></section>`;
}
// ---------- Configurações: conteúdos-base por série (Master) ----------
// Usados no primeiro acesso de quem ainda não tem simulados: o aluno vê os conteúdos da série anterior à dele.
const gt={data:null,loading:false,error:'',grade:'1em'};
async function gtLoad(){
 if(gt.loading)return;gt.loading=true;gt.error='';
 try{gt.data=await api('/api/first-access/grade-topics');}catch(e){gt.error=e.message||'Não foi possível carregar os conteúdos.';}
 finally{gt.loading=false;if(view==='settings')render();}
}
function gtDiscipline(d,i){
 return `<div class="gt-disc" data-gt-disc="${i}"><div class="gt-disc-head"><label>Disciplina<input data-gt="name" maxlength="80" value="${esc(d.name)}"></label><button type="button" class="secondary danger-text" data-act="gt-remove" data-i="${i}">Tirar disciplina</button></div>
 <label>Conteúdos <small>um por linha</small><textarea data-gt="topics" rows="${Math.min(12,Math.max(4,d.topics.length+1))}">${esc(d.topics.join('\n'))}</textarea></label></div>`;
}
function gtSection(){
 if(gt.error)return `<section class="card"><h2>Conteúdos-base por série</h2><p class="form-error">${esc(gt.error)}</p></section>`;
 if(!gt.data){gtLoad();return '<section class="card"><h2>Conteúdos-base por série</h2><p>Carregando…</p></section>';}
 const g=gt.data.grades.find(x=>x.id===gt.grade)||gt.data.grades[0];
 const who={'9ef':'alunos do 1º ano','1em':'alunos do 2º ano','2em':'alunos do 3º ano','3em':'quem já concluiu o Ensino Médio'}[g.id]||'';
 return `<section class="card gt-admin" id="gt-admin"><h2>Conteúdos-base por série</h2><p>Só o Master edita. No primeiro acesso, o aluno sem resultados de simulados informa a série e marca, nos conteúdos da <strong>série anterior</strong>, os assuntos em que teve dificuldade. Eles viram revisões iniciais.</p>
 <div class="gt-tabs" role="tablist">${gt.data.grades.map(x=>`<button type="button" role="tab" aria-selected="${x.id===g.id}" class="${x.id===g.id?'primary':'secondary'}" data-act="gt-grade" data-g="${x.id}">${esc(x.label)}</button>`).join('')}</div>
 <p class="micro">Estes conteúdos aparecem para <strong>${esc(who)}</strong>. ${g.custom?'Lista cadastrada pelo Master.':'Lista padrão do sistema (ainda não editada).'}</p>
 <div id="gt-list">${g.disciplines.map(gtDiscipline).join('')}</div>
 <div class="actions">${button('Adicionar disciplina','gt-add','secondary')}${g.custom?button('Voltar à lista padrão','gt-reset','secondary'):''}${button('Salvar conteúdos','gt-save','primary')}</div></section>`;
}
function gtRead(){return [...document.querySelectorAll('#gt-list [data-gt-disc]')].map(box=>({name:box.querySelector('[data-gt="name"]').value,topics:box.querySelector('[data-gt="topics"]').value.split('\n').map(x=>x.trim()).filter(Boolean)}));}
function gtCurrent(){return gt.data.grades.find(x=>x.id===gt.grade);}
acts['gt-grade']=el=>{gt.grade=el.dataset.g;render();document.getElementById('gt-admin')?.scrollIntoView({block:'start'});};
acts['gt-add']=()=>{const g=gtCurrent();g.disciplines=gtRead();g.disciplines.push({name:'',topics:[]});render();const all=document.querySelectorAll('#gt-list [data-gt="name"]');all[all.length-1]?.focus();};
acts['gt-remove']=el=>{const g=gtCurrent();g.disciplines=gtRead();g.disciplines.splice(Number(el.dataset.i),1);render();};
acts['gt-save']=async()=>{const d=await api('/api/first-access/grade-topics/save',{grade:gt.grade,disciplines:gtRead()});gt.data=d;render();toast('Conteúdos salvos para '+gtCurrent().label+'.');};
acts['gt-reset']=async()=>{if(!confirm('Voltar à lista padrão do sistema para esta série?'))return;gt.data=await api('/api/first-access/grade-topics/reset',{grade:gt.grade});render();toast('Lista padrão restaurada.');};
document.addEventListener('input',e=>{if(e.target?.closest&&e.target.closest('#gt-admin'))e.stopPropagation();},true);

// A aba Configurações é criada por page_layout.js, carregado depois deste arquivo.
function wrapSettings(){
 if(typeof window.settingsView!=='function'||(window.settingsView._flags||{}).cg)return;
 const baseSettings=window.settingsView;
 window.settingsView=function(){const html=baseSettings.apply(this,arguments);return typeof ME!=='undefined'&&ME&&ME.role==='master'&&!ME._studentView?html+adminSection()+gtSection():html;};
 window.settingsView._flags={...(baseSettings._flags||{}),cg:true};
}
wrapSettings();
document.addEventListener('DOMContentLoaded',wrapSettings);window.addEventListener('load',wrapSettings);
acts['cg-admin-edit']=el=>{const r=(cg.rows||[]).find(x=>x.id===el.dataset.id);if(!r)return;admin.edit={...r};render();document.getElementById('cg-admin')?.scrollIntoView({block:'start'});};
acts['cg-admin-cancel']=()=>{admin.edit=null;render();};
acts['cg-admin-delete']=async el=>{
 const r=(cg.rows||[]).find(x=>x.id===el.dataset.id);if(!r||!confirm(`Apagar a linha ${r.university} · ${r.course} · ${r.campus} · ${r.modality} · ${r.call}?`))return;
 const d=await api('/api/courses/delete',{id:r.id});cg.rows=d.rows;render();toast('Linha apagada.');
};
acts['cg-admin-import']=async()=>{
 const text=document.getElementById('cg-paste-text')?.value||'';
 const d=await api('/api/courses/import',{text});cg.rows=d.rows;render();toast(`${d.created} linha(s) incluída(s) e ${d.updated} atualizada(s).`);
};
document.addEventListener('submit',async e=>{
 if(!e.target||e.target.getAttribute('id')!=='cg-admin-form')return;
 e.preventDefault();e.stopPropagation();if(admin.busy)return;admin.busy=true;
 try{const data=Object.fromEntries(new FormData(e.target));data.id=data.rowId||'';delete data.rowId;const d=await api('/api/courses/save',data);cg.rows=d.rows;admin.edit=null;render();toast(d.result==='created'?'Linha incluída.':'Linha atualizada.');}
 catch(err){toast(err.message||'Não foi possível salvar.',true);}
 finally{admin.busy=false;}
},true);
document.addEventListener('input',e=>{
 if(e.target?.id==='cg-admin-filter'){e.stopPropagation();admin.filter=e.target.value;const box=document.getElementById('cg-admin-rows');if(box)box.innerHTML=adminTable();return;}
 if(e.target?.closest&&e.target.closest('#cg-admin-form,.cg-paste'))e.stopPropagation();
},true);

window.qiCourses={load,whenLoaded,pickerHtml,bind,fromSettings,payload,options};
})();
