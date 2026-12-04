'use strict';
// v3.31.0: aba Configurações (coordenação e Master) e organização das páginas.
// Com "Organizar páginas" ligado, cada bloco da página ganha controles para arrastar, subir,
// descer e mudar a largura. "Salvar para todos" grava no servidor e o layout vale para todos que
// abrem a página. As telas do aluno e as da gestão têm layouts separados. No celular a ordem vale,
// mas os blocos ocupam a largura toda. A ordem muda só visualmente (CSS order); o conteúdo de cada
// bloco continua o mesmo.
(function(){
 const EDIT_KEY='meucronograma:layout-edit';
 const SIZES=[['full','Inteira'],['two-thirds','2/3'],['half','1/2'],['third','1/3']];
 const KNOWN=['today-card','mp-card','student-home-dashboard','school-year-card','management-filter-card','missing-classes-panel',
  'calendar-empty','discipline-color-legend','student-summary-card','previous-year-card','academic-year-card','academic-year-compare',
  'simple-accounts-panel','bulk-accounts-panel','rt-matrix-card','stats','columns','hero'];
 const SKIP=['page-head','layout-bar','agenda-day','qg-overlay','use-guide-context','layout-tools'];
 // Painéis que juntam vários cartões: os cartões de dentro também podem ser organizados.
 const CONTAINERS=['management-dashboard'];
 const PAGE_NAMES={home:'Visão geral',calendar:'Quadro semanal','review-table':'Revisões',reviews:'Revisões',performance:'Desempenho',
  reports:'Meus relatórios',routine:'Rotina e horários',subjects:'Disciplinas e metas',contents:'Conteúdos estudados',mapping:'Mapeamento objetivo',
  diagnosis:'Observações pessoais',checks:'Verificações',password:'Minha senha',accounts:'Alunos',exams:'Mapa de questões',
  'result-import':'Importar resultados','result-export':'Exportar resultados','result-model':'Modelo de resultados','report-admin':'Cadastro de relatórios',
  data:'Dados e backup',settings:'Configurações'};
 let saved=null,loading=false,draft=null,draftKey='',busy=false,ui={};
 // v3.32.0: tamanho dos cartões de relatório para todos (padrão: médio, capa 3x4).
 function applyUi(){document.documentElement.dataset.reportSize=ui['report-size']||'medium';}

 // Na "visão do aluno" o ME vira o aluno; quem está usando continua sendo da gestão (svRealUser).
 function realUser(){try{if(typeof ME!=='undefined'&&ME&&ME._studentView&&typeof svRealUser==='function')return svRealUser();}catch(_){}return typeof ME!=='undefined'?ME:null;}
 const isManager=()=>{const u=realUser();return !!(u&&['master','coordenador'].includes(u.role));};
 const editing=()=>{try{return isManager()&&localStorage.getItem(EDIT_KEY)==='1';}catch(_){return false;}};
 const slug=t=>String(t||'').normalize('NFKD').replace(/[̀-ͯ]/g,'').toLowerCase().replace(/\(.*?\)/g,'').replace(/[0-9]+/g,'').replace(/[^a-z]+/g,'-').replace(/^-+|-+$/g,'').slice(0,50);
 // Telas do aluno: o próprio aluno, ou a gestão vendo a conta de um aluno.
 function audience(){
  if(!isManager())return 'aluno';
  try{if(typeof target!=='undefined'&&target&&ME&&target!==ME.id)return 'aluno';}catch(_){}
  return ME._studentView?'aluno':'gestao';
 }
 function pageKey(){return typeof view==='undefined'||view==='settings'?'':`${String(view).replace(/[^a-z0-9_-]/gi,'').slice(0,40)}:${audience()}`;}
 function hosts(){
  const main=document.getElementById('main');if(!main)return[];
  return [main,...main.querySelectorAll(':scope > '+CONTAINERS.map(c=>'.'+c).join(', :scope > '))];
 }
 function childBlocks(host){return [...host.children].filter(el=>el.nodeType===1&&!['SCRIPT','STYLE','BUTTON'].includes(el.tagName)&&!SKIP.some(c=>el.classList.contains(c)));}
 function blocks(){
  const seen={};
  return hosts().flatMap(childBlocks).map(el=>{
   let key=KNOWN.find(c=>el.classList.contains(c));
   if(!key){const h=el.querySelector('h2,h3,summary,strong');const cls=[...el.classList].find(c=>!['card','item','layout-full','layout-half','layout-third','layout-two-thirds'].includes(c)&&!c.startsWith('layout-'))||el.classList[0]||el.tagName.toLowerCase();key=cls+(h?'-'+slug(h.textContent):'');}
   key=key.replace(/[^a-z0-9_-]/g,'').slice(0,70)||'bloco';
   seen[key]=(seen[key]||0)+1;if(seen[key]>1)key+='-'+seen[key];
   el.dataset.layoutKey=key;return el;
  });
 }
 function layoutFor(key){return key===draftKey&&draft?draft:(saved&&saved[key])||null;}
 function apply(){
  const main=document.getElementById('main');if(!main)return;
  const key=pageKey(),items=blocks(),layout=key?layoutFor(key):null,edit=editing()&&!!key;
  hosts().forEach(h=>{h.classList.toggle('layout-grid',!!layout||edit);h.classList.toggle('layout-editing',edit);});
  const order=layout?.order||[],sizes=layout?.sizes||{};
  items.forEach((el,i)=>{
   const pos=order.indexOf(el.dataset.layoutKey);
   el.style.order=String(pos>=0?pos:order.length+i);
   SIZES.forEach(([s])=>el.classList.remove('layout-'+s));
   el.classList.add('layout-'+(sizes[el.dataset.layoutKey]||'full'));
   const tools=el.querySelector(':scope > .layout-tools');
   if(edit&&!tools)el.prepend(toolsFor(el));
   if(!edit&&tools)tools.remove();
   el.draggable=edit;
  });
  const head=main.querySelector(':scope > .page-head');if(head)head.style.order='-1';
  bar(edit,key);
 }
 function toolsFor(el){
  const box=document.createElement('div');box.className='layout-tools';box.setAttribute('role','group');box.setAttribute('aria-label','Organizar este bloco');
  const current=()=>[...SIZES].find(([s])=>el.classList.contains('layout-'+s))?.[0]||'full';
  box.innerHTML='<span class="layout-grip" aria-hidden="true">⠿</span><button type="button" data-layout-move="-1" aria-label="Mover para cima">↑</button><button type="button" data-layout-move="1" aria-label="Mover para baixo">↓</button><label>Largura <select data-layout-size>'+SIZES.map(([s,l])=>`<option value="${s}"${current()===s?' selected':''}>${l}</option>`).join('')+'</select></label>';
  return box;
 }
 function currentDraft(){
  const key=pageKey();
  if(draftKey!==key||!draft){
   const base=(saved&&saved[key])||{order:[],sizes:{}};
   const keys=blocks().map(el=>el.dataset.layoutKey);
   const order=[...base.order.filter(k=>keys.includes(k)),...keys.filter(k=>!base.order.includes(k))];
   draft={order,sizes:{...(base.sizes||{})}};draftKey=key;
  }
  return draft;
 }
 // A ordem (CSS order) só vale entre irmãos: cada painel tem a sua sequência.
 function hostOrder(host){blocks();return childBlocks(host).sort((a,b)=>Number(a.style.order||0)-Number(b.style.order||0)).map(el=>el.dataset.layoutKey);}
 function visualOrder(){blocks();return hosts().flatMap(hostOrder);}
 function reorder(host,list){const d=currentDraft();const lists=hosts().map(h=>h===host?list:hostOrder(h));d.order=lists.flat();apply();markDirty();}
 function moveBlock(block,delta){
  const host=block.parentElement,list=hostOrder(host),key=block.dataset.layoutKey;
  const i=list.indexOf(key),j=i+delta;if(i<0||j<0||j>=list.length)return;
  [list[i],list[j]]=[list[j],list[i]];reorder(host,list);
 }
 function markDirty(){const b=document.getElementById('layout-bar');if(b)b.classList.add('is-dirty');}
 function bar(edit,key){
  let el=document.getElementById('layout-bar');
  if(!edit){if(el)el.remove();return;}
  const name=(PAGE_NAMES[String(view)]||String(view))+(audience()==='aluno'?' · telas do aluno':' · telas da gestão');
  const hasSaved=!!(saved&&saved[key]);
  const html=`<p><strong>Organizando:</strong> ${esc(name)}. Arraste os blocos ou use ↑ ↓ e Largura.</p><div class="actions"><button type="button" class="primary" data-act="layout-save"${busy?' disabled':''}>Salvar para todos</button><button type="button" class="secondary" data-act="layout-reset"${hasSaved&&!busy?'':' disabled'}>Restaurar padrão</button><button type="button" class="secondary" data-act="layout-exit">Sair da organização</button></div>`;
  if(!el){el=document.createElement('section');el.id='layout-bar';el.className='layout-bar';el.setAttribute('role','region');el.setAttribute('aria-label','Organização da página');document.body.appendChild(el);}
  if(el.dataset.html!==html){el.innerHTML=html;el.dataset.html=html;}
 }
 async function loadLayouts(force){
  if(loading||(saved&&!force))return;
  loading=true;
  try{const r=await api('/api/layout');saved=r.layouts||{};ui=r.ui||{};applyUi();}catch(_){saved=saved||{};}
  finally{loading=false;schedule();}
 }

 // Eventos de edição (só com a organização ligada).
 document.addEventListener('click',e=>{
  const move=e.target.closest('[data-layout-move]');
  if(move){const block=move.closest('[data-layout-key]');if(block)moveBlock(block,Number(move.dataset.layoutMove));}
 });
 document.addEventListener('change',e=>{
  const sel=e.target.closest('[data-layout-size]');if(!sel)return;
  const block=sel.closest('[data-layout-key]');if(!block)return;
  const d=currentDraft();d.order=visualOrder();
  if(sel.value==='full')delete d.sizes[block.dataset.layoutKey];else d.sizes[block.dataset.layoutKey]=sel.value;
  apply();markDirty();
 });
 let dragging=null;
 document.addEventListener('dragstart',e=>{
  const block=e.target.closest?.('.layout-editing > [data-layout-key]');if(!block)return;
  e.stopPropagation();dragging=block;block.classList.add('layout-dragging');
  try{e.dataTransfer.effectAllowed='move';e.dataTransfer.setData('text/plain',block.dataset.layoutKey);}catch(_){}
 });
 document.addEventListener('dragover',e=>{
  if(!dragging)return;
  const block=[...e.composedPath()].find(x=>x?.parentElement===dragging.parentElement&&x.dataset?.layoutKey);if(!block)return;
  e.preventDefault();document.querySelectorAll('.layout-drop').forEach(x=>x.classList.remove('layout-drop'));block.classList.add('layout-drop');
 });
 document.addEventListener('drop',e=>{
  if(!dragging)return;
  const block=[...e.composedPath()].find(x=>x?.parentElement===dragging.parentElement&&x.dataset?.layoutKey);if(!block)return;
  e.preventDefault();
  const host=dragging.parentElement,list=hostOrder(host);
  const from=list.indexOf(dragging.dataset.layoutKey),to=list.indexOf(block.dataset.layoutKey);
  if(from>=0&&to>=0&&from!==to){list.splice(to,0,list.splice(from,1)[0]);reorder(host,list);}
 });
 document.addEventListener('dragend',()=>{dragging=null;document.querySelectorAll('.layout-dragging,.layout-drop').forEach(x=>x.classList.remove('layout-dragging','layout-drop'));});

 acts['layout-save']=async()=>{
  const key=pageKey();if(!key)return;
  const d=currentDraft();d.order=visualOrder();
  busy=true;bar(true,key);
  try{const r=await api('/api/layout/save',{key,order:d.order,sizes:d.sizes});saved=r.layouts||saved;draft=null;draftKey='';toast('Layout salvo. Vale para todos que abrem esta página.');}
  finally{busy=false;schedule();}
 };
 acts['layout-reset']=async()=>{
  const key=pageKey();if(!key)return;
  if(!confirm('Voltar esta página ao layout padrão para todos?'))return;
  busy=true;
  try{const r=await api('/api/layout/reset',{key});saved=r.layouts||{};draft=null;draftKey='';toast('Página de volta ao layout padrão.');}
  finally{busy=false;schedule();}
 };
 acts['layout-exit']=()=>{try{localStorage.removeItem(EDIT_KEY);}catch(_){}draft=null;draftKey='';schedule();if(view==='settings')render();};

 // --- Aba Configurações ---
 window.settingsView=function(){
  if(!isManager())return head('Configurações','Área reservada à coordenação e ao Master.');
  if(!saved)loadLayouts();
  const on=editing();
  const list=Object.keys(saved||{}).sort().map(k=>{const [page,who]=k.split(':');return `<li><span><strong>${esc(PAGE_NAMES[page]||page)}</strong> · ${who==='aluno'?'telas do aluno':'telas da gestão'}</span>${button('Restaurar padrão','layout-reset-key','secondary',`data-key="${esc(k)}"`)}</li>`;}).join('');
  return head('Configurações','Ajustes do site para a coordenação e o Master.')+
   `<section class="card settings-layout"><h2>Organizar páginas</h2><p>Com esta opção ligada, cada página mostra controles para <strong>arrastar os blocos</strong>, mudar a ordem (↑ ↓) e a <strong>largura</strong> (inteira, 2/3, 1/2 ou 1/3). Depois de arrumar, clique em <strong>Salvar para todos</strong>: o layout passa a valer para todos que abrem aquela página.</p>`+
   `<ul class="settings-notes"><li>As telas do aluno e as da gestão têm layouts separados. Use os botões abaixo para abrir cada versão já com a organização ligada.</li><li>No celular a ordem vale, mas os blocos ocupam a largura toda.</li><li>O conteúdo dos blocos não muda; só a posição e a largura.</li></ul>`+
   `<label class="settings-switch"><input type="checkbox" id="layout-edit-toggle" ${on?'checked':''}> Organizar páginas (só neste navegador)</label>`+
   `<div class="actions settings-open">${button('Organizar telas do aluno','layout-open-student','primary')}${button('Organizar telas da gestão','layout-open-management','secondary')}</div>`+
   `<p class="micro">"Organizar telas do aluno" abre a versão que o aluno vê, usando a conta de um aluno como exemplo. Nada muda nos dados dele; só a posição e a largura dos blocos, para todos os alunos.</p>`+
   `<h3>Páginas com layout salvo</h3>${list?`<ul class="settings-saved">${list}</ul>`:'<p class="micro">Nenhuma página com layout próprio ainda. Todas usam o layout padrão.</p>'}</section>`+
   `<section class="card settings-reports"><h2>Tamanho dos relatórios</h2><p>Tamanho dos cartões em <strong>Meus relatórios</strong> para todos os alunos. O médio usa capa no formato 3x4.</p><fieldset class="settings-report-size"><legend class="sr-only">Tamanho dos relatórios</legend>${[['small','Pequeno'],['medium','Médio (3x4)'],['large','Grande']].map(([v,l])=>`<label><input type="radio" name="report-size" value="${v}" ${(ui['report-size']||'medium')===v?'checked':''}> ${l}</label>`).join('')}</fieldset></section>`;
 };
 function turnOn(){try{localStorage.setItem(EDIT_KEY,'1');}catch(_){}draft=null;draftKey='';}
 acts['layout-open-management']=async()=>{turnOn();view='home';render();window.scrollTo(0,0);toast('Organizando as telas da gestão. Salve cada página com "Salvar para todos".');};
 acts['layout-open-student']=async()=>{
  if(typeof refreshAccounts==='function'){try{await refreshAccounts();}catch(_){}}
  const list=(typeof accounts!=='undefined'&&Array.isArray(accounts)?accounts:[]).filter(a=>['aluno','user'].includes(a.role)&&a.active!==0&&a.active!==false);
  const sample=list.find(a=>a.registeredForYear!==false)||list[0];
  if(!sample)throw new Error('Cadastre um aluno para poder organizar as telas do aluno.');
  turnOn();target=sample.id;view='home';await window.load();window.scrollTo(0,0);
  toast('Organizando as telas do aluno (exemplo: '+sample.name+'). Use o menu para ir às outras páginas do aluno.');
 };
 acts['layout-reset-key']=async el=>{
  const key=el.dataset.key;if(!key||!confirm('Voltar esta página ao layout padrão para todos?'))return;
  const r=await api('/api/layout/reset',{key});saved=r.layouts||{};render();toast('Página de volta ao layout padrão.');
 };
 document.addEventListener('change',async e=>{
  if(e.target?.name!=='report-size')return;
  const r=await api('/api/layout/ui',{name:'report-size',value:e.target.value});ui=r.ui||{};applyUi();
  toast('Tamanho dos relatórios salvo para todos.');
 });
 document.addEventListener('change',e=>{
  if(e.target?.id!=='layout-edit-toggle')return;
  try{if(e.target.checked)localStorage.setItem(EDIT_KEY,'1');else localStorage.removeItem(EDIT_KEY);}catch(_){}
  toast(e.target.checked?'Organização ligada. Abra uma página para arrumar os blocos.':'Organização desligada.');
  render();
 });

 // Reaplica sempre que a página muda.
 let pending=false;
 function schedule(){if(pending)return;pending=true;requestAnimationFrame(()=>{pending=false;if(typeof ME!=='undefined'&&ME&&!saved)loadLayouts();apply();});}
 function start(){
  const main=document.getElementById('main');if(!main)return;
  new MutationObserver(list=>{if(list.some(m=>m.target===main))schedule();}).observe(main,{childList:true});
  schedule();
 }
 if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',start,{once:true});else start();
})();
