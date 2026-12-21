"use strict";
// === AGENDA SEMANAL V3.33.0 ===
// Passo "Sua rotina" do primeiro acesso e janela "Editar minha semana": o aluno cadastra o horário da escola,
// os compromissos e os horários livres para estudo. Dias: 0 = segunda ... 6 = domingo (mesma convenção do planejador).
// O servidor (op "week_agenda") transforma os blocos livres em disponibilidade e os ocupados em horários fixos.
(function(){
const DAYS=['Segunda','Terça','Quarta','Quinta','Sexta','Sábado','Domingo'];
const AREAS={'Linguagens':['Português','Literatura','Artes','Educação Física','Redação'],'Ciências Humanas':['História','Geografia','Filosofia','Sociologia'],'Ciências da Natureza':['Química','Física','Biologia'],'Matemática':['Matemática']};
const skey=n=>String(n??'').trim().normalize('NFD').replace(/[̀-ͯ]/g,'').toLowerCase();
const toMin=t=>{const [h,m]=String(t).split(':').map(Number);return h*60+m;};
const at=m=>String(Math.floor(m/60)).padStart(2,'0')+':'+String(m%60).padStart(2,'0');
const $=id=>document.getElementById(id);
function openIntervals(start,end,blocks){
 const out=[];let cursor=start;
 for(const b of blocks){const s=toMin(b.start),e=toMin(b.end);if(e<=cursor)continue;if(s>=end)break;if(s>cursor)out.push([cursor,s]);cursor=Math.max(cursor,e);}
 if(cursor<end)out.push([cursor,end]);return out;
}
function hoursText(min){const h=Math.floor(min/60),m=min%60;return h?h+'h'+(m?' '+m+'min':''):m+'min';}
function freeMinutes(entries){return (entries||[]).filter(e=>e.kind==='free'&&!e.school).reduce((s,e)=>s+toMin(e.end)-toMin(e.start),0);}
// v3.41.0: faixa de disponibilidade pelo total semanal livre para estudo (mesma regra de free_band em indicated_activities.py).
const LOW_MSG='Seu tempo livre para estudar está baixo. Revise seus horários ou converse com a coordenação para organizar sua rotina.';
function freeBand(min){
 const h=(Number(min)||0)/60;
 if(h<10)return {key:'red',label:'Muito pouco tempo',low:true};
 if(h<20)return {key:'orange',label:'Pouco tempo',low:true};
 if(h<30)return {key:'blue',label:'Disponibilidade moderada',low:false};
 return {key:'green',label:'Disponibilidade excelente',low:false};
}
function bandHtml(min){
 const b=freeBand(min),e=s=>String(s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
 return `<div class="qi-band qi-band-${b.key}" role="status"><span class="qi-band-badge">${e(b.label)}</span>${b.low?`<p>${e(LOW_MSG)}</p>`:''}</div>`;
}
// v3.37.0: cor da área (discipline_colors.js); cada professor da mesma disciplina usa um tom um pouco mais forte.
function colorLesson(node,subject,teacher){
 if(!skey(subject)||typeof window.qiAreaColor!=='function'){node.style.removeProperty('background-color');node.style.removeProperty('border-left-color');return;}
 const c=window.qiAreaColor(subject,teacher);node.style.backgroundColor=c.color;node.style.borderLeftColor=c.edge;
}

// v3.38.0: tipos prontos no "Adicionar horário". "Outra" deixa o aluno escrever a atividade dele.
const PRESETS=[['free','Livre para estudo','📖'],['Academia','Academia','🏋️'],['Deslocamento','Deslocamento','🚌'],['Almoço','Almoço','🍽️'],['Janta','Janta','🍲'],['Curso extra','Curso extra','🎓'],['Trabalho','Trabalho','💼'],['Esporte','Esporte','⚽'],['Descanso','Descanso','🛋️'],['other','Outra atividade','✏️']];
const presetOf=e=>!e||e.kind==='free'?'free':(PRESETS.find(p=>!['free','other'].includes(p[0])&&skey(p[0])===skey(e.activity))||['other'])[0];
const iconOf=e=>{const p=PRESETS.find(x=>x[0]===presetOf(e));return p&&p[0]!=='other'?p[2]+' ':'';};
let st={entries:[],schoolConfig:null},notify=()=>{},editing=null;

function markup(){
 return `<div class="ag">
 <div class="ag-toolbar"><button type="button" class="ag-school-open" id="ag-school-open">Cadastrar horário escolar</button>
 <div class="ag-legend"><span class="free">Livre para estudo</span><span>Compromisso</span><span class="lc">Linguagens</span><span class="ch">Humanas</span><span class="cn">Natureza</span><span class="mt">Matemática</span><span class="school">Aula sem disciplina</span></div></div>
 <p class="ag-help" id="ag-help">Toque no cruzamento do dia com o horário para marcar um compromisso ou um horário livre. Role para ver outros horários e dias.</p>
 <div class="ag-scroll" aria-label="Agenda semanal" aria-describedby="ag-help" tabindex="0"><div class="ag-week" id="ag-week"></div></div>
 <div class="ag-footer" id="ag-footer"><div><strong id="ag-total" aria-live="polite"></strong><small>Só entram os blocos marcados como <b>livres para estudo</b>.</small></div>
 <button type="button" class="ag-link" id="ag-review">Conferir horários</button><div class="ag-band" id="ag-band"></div></div></div>`;
}

function render(){
 const week=$('ag-week');if(!week)return;
 week.replaceChildren();
 st.entries.sort((a,b)=>a.day-b.day||a.start.localeCompare(b.start));
 const hours=Array.from({length:24},(_,h)=>String(h).padStart(2,'0')+':00');
 for(const label of ['Hora',...DAYS]){const h=document.createElement('h3');h.className='ag-heading';h.textContent=label;week.append(h);}
 const axis=document.createElement('div');axis.className='ag-axis';axis.setAttribute('aria-hidden','true');
 hours.forEach(t=>{const l=document.createElement('div');l.className='ag-time';l.textContent=t;axis.append(l);});
 week.append(axis);
 DAYS.forEach((day,index)=>{
  const col=document.createElement('section');col.className='ag-day';col.setAttribute('aria-label',day);
  const blocks=st.entries.filter(e=>e.day===index);
  hours.forEach((_,hour)=>{
   const row=document.createElement('div');row.className='ag-hour';row.dataset.hour=index+'-'+hour;
   const hs=hour*60,he=Math.min(hs+60,1439);
   for(const [s,e] of openIntervals(hs,he,blocks)){
    const slot=document.createElement('button');slot.type='button';slot.className='ag-slot';
    slot.style.top=(s-hs)/60*100+'%';slot.style.height=(e-s)/60*100+'%';
    slot.setAttribute('aria-label','Adicionar horário: '+day+', '+at(s)+'–'+at(e));
    const mark=document.createElement('span');mark.textContent='+';mark.setAttribute('aria-hidden','true');slot.append(mark);
    slot.addEventListener('click',()=>openEditor(index,null,at(s),at(e)));
    row.append(slot);
   }
   col.append(row);
  });
  blocks.forEach(entry=>{
   const b=document.createElement('button');b.type='button';
   b.className='ag-entry '+(entry.school?'school':entry.kind);
   b.classList.toggle('recess',Boolean(entry.school&&entry.break));
   const s=toMin(entry.start),dur=toMin(entry.end)-s;
   b.style.top=s/1440*100+'%';b.style.height=dur/1440*100+'%';
   b.classList.toggle('short',dur<28);b.classList.toggle('tall',dur>=55);
   b.dataset.entry=index+'-'+entry.start;
   const time=document.createElement('small');time.textContent=entry.start+'–'+entry.end;
   const type=entry.school?'Horário escolar':entry.kind==='free'?'Livre para estudo':'Compromisso';
   const title=document.createElement('span');title.textContent=(entry.school?'':iconOf(entry))+(entry.activity||type);
   let who='';
   if(entry.school&&!entry.break&&entry.activity){
    colorLesson(b,entry.activity,entry.teacher??1);
    if(entry.teacherName)who=[entry.teacherName,entry.front].filter(Boolean).join(' · ');
    else if(entry.teacherCount>1)who='Prof. '+(entry.teacher??1);
   }
   b.append(title);
   if(who&&dur>=40){const prof=document.createElement('small');prof.className='ag-prof';prof.textContent=who;b.append(prof);}
   b.append(time);
   const full=title.textContent+(who?' · '+who:'');
   b.setAttribute('aria-label','Editar '+time.textContent+', '+type+', '+full);
   b.title=time.textContent+' · '+full;
   b.addEventListener('click',()=>entry.school?openSchool(true):openEditor(index,entry));
   col.append(b);
  });
  week.append(col);
 });
 const amount=freeMinutes(st.entries);
 const total=$('ag-total');if(total)total.textContent=amount?hoursText(amount)+' livres por semana':'Nenhum horário livre marcado ainda';
 const band=$('ag-band'),footer=$('ag-footer');
 if(band)band.innerHTML=amount?bandHtml(amount):'';
 if(footer){footer.classList.remove('band-red','band-orange','band-blue','band-green');if(amount)footer.classList.add('band-'+freeBand(amount).key);}
 notify(amount);
}

// ---------- janelas (criadas uma vez, fora do painel, para ficarem por cima de tudo) ----------
function dialogs(){
 if($('ag-editor'))return;
 const holder=document.createElement('div');
 holder.innerHTML=`<dialog id="ag-editor" class="ag-dialog" aria-labelledby="ag-editor-title">
 <h2 id="ag-editor-title"></h2>
 <form id="ag-entry-form" class="ag-form">
  <fieldset class="ag-presets"><legend>O que é esse horário?</legend><div id="ag-preset-list">${PRESETS.map(([k,l,i])=>`<button type="button" data-preset="${k}" aria-pressed="false"><span aria-hidden="true">${i}</span> ${l}</button>`).join('')}</div></fieldset>
  <input type="hidden" name="kind" value="free">
  <label id="ag-activity-label"><span>Qual atividade?</span><textarea name="activity" rows="3" placeholder="Ex.: aula de inglês"></textarea></label>
  <label>Dia da semana<select name="day"></select></label>
  <div class="ag-times"><label>Início<input name="start" type="time" required></label><label>Fim<input name="end" type="time" required></label></div>
  <fieldset class="ag-repeat" id="ag-repeat"><legend>Repetir também em (opcional)</legend><div class="ag-day-picker" id="ag-repeat-days"></div></fieldset>
  <p class="ag-error" id="ag-error" role="alert" hidden></p>
  <div class="ag-actions"><button type="button" class="ag-remove" id="ag-remove">Excluir</button><button type="button" id="ag-cancel">Cancelar</button><button class="ag-primary">Salvar horário</button></div>
 </form></dialog>
 <dialog id="ag-summary" class="ag-dialog" aria-labelledby="ag-summary-title">
 <h2 id="ag-summary-title">Horários livres para estudo</h2><div id="ag-summary-content"></div>
 <form method="dialog" class="ag-form"><button>Voltar à agenda</button></form></dialog>
 <dialog id="ag-school" class="ag-dialog" aria-labelledby="ag-school-title">
 <h2 id="ag-school-title">Horário escolar</h2>
 <form id="ag-roster-form" class="ag-form">
  <fieldset><legend>Marque suas áreas de conhecimento</legend><div class="ag-day-picker" id="ag-area-picker"></div></fieldset>
  <label>Quantas disciplinas você tem?<input id="ag-subject-total" type="number" min="1" max="99" required></label>
  <div class="ag-roster"><table aria-label="Disciplinas e professores"><thead><tr><th scope="col">Disciplina</th><th scope="col">Quantidade de professores</th><th scope="col">Nome do professor (opcional)</th><th scope="col">Ação</th></tr></thead><tbody id="ag-roster-rows"></tbody></table></div>
  <p class="ag-error ag-school-error" role="alert" hidden></p>
  <div class="ag-actions"><button type="button" class="ag-school-cancel">Cancelar</button><button class="ag-primary">Continuar para os horários</button></div>
 </form>
 <form id="ag-school-hours" class="ag-form" hidden>
  <label>Qual é o horário das suas aulas durante a semana?<select name="mode"><option value="all">Mesmo horário de segunda a sexta</option><option value="specific">Dias específicos</option></select></label>
  <div id="ag-school-groups" class="ag-school-grid"></div>
  <p class="ag-error ag-school-error" role="alert" hidden></p>
  <div class="ag-actions"><button type="button" class="ag-school-cancel">Cancelar</button><button type="button" id="ag-back-roster">Voltar às disciplinas</button><button class="ag-primary">Montar grade de aulas</button></div>
 </form>
 <form id="ag-school-subjects" class="ag-form" hidden>
  <p>Agora indique a disciplina ou atividade de cada aula. Escolha uma sugestão ou escreva a sua.</p>
  <datalist id="ag-my-subjects"></datalist><div id="ag-school-lessons"></div>
  <p class="ag-error ag-school-error" role="alert" hidden></p>
  <div class="ag-actions"><button type="button" id="ag-school-back">Voltar aos horários</button><button type="button" class="ag-school-cancel">Cancelar</button><button class="ag-primary">Confirmar e voltar à agenda</button></div>
 </form></dialog>`;
 while(holder.firstChild){const node=holder.firstChild;document.body.appendChild(node);
  // Os formulários da agenda não marcam a página como "alterações pendentes": o que vale é o que se salva ao continuar.
  if(node.nodeType===1)node.addEventListener('input',e=>e.stopPropagation());}
 bindEditor();bindSchool();
}

function bindEditor(){
 const editor=$('ag-editor'),form=$('ag-entry-form'),f=form.elements,error=$('ag-error');
 DAYS.forEach((d,i)=>f.day.add(new Option(d,i)));
 const repeat=$('ag-repeat-days');
 DAYS.forEach((d,i)=>{const l=document.createElement('label'),c=document.createElement('input');c.type='checkbox';c.value=i;l.append(c,d);repeat.append(l);});
 f.day.addEventListener('change',syncRepeat);
 $('ag-preset-list').addEventListener('click',ev=>{const b=ev.target.closest('[data-preset]');if(b)choosePreset(b.dataset.preset,true);});
 form.addEventListener('submit',ev=>{
  ev.preventDefault();
  const entry={day:Number(f.day.value),start:f.start.value,end:f.end.value,kind:f.kind.value,activity:f.activity.value.trim()};
  const all=[entry,...(editing?[]:[...$('ag-repeat-days').querySelectorAll('input:checked')].map(c=>Number(c.value)).filter(d=>d!==entry.day).map(day=>({...entry,day})))];
  const clash=all.filter(n=>st.entries.some(b=>b!==editing&&b.day===n.day&&n.start<b.end&&n.end>b.start)).map(n=>DAYS[n.day].toLowerCase());
  let msg='';
  if(!entry.start||!entry.end||entry.end<=entry.start)msg='O horário de fim deve ser depois do início.';
  else if(entry.kind==='busy'&&!entry.activity){msg='Escreva qual é a atividade.';f.activity.focus();}
  else if(clash.length)msg='Já existe um bloco nesse intervalo ('+clash.join(', ')+'). Ajuste os horários para evitar sobreposição.';
  if(msg){error.textContent=msg;error.hidden=false;return;}
  st.entries=st.entries.filter(b=>b!==editing);st.entries.push(...all);
  editor.close();render();
  const node=$('ag-week')&&$('ag-week').querySelector('[data-entry="'+entry.day+'-'+entry.start+'"]');if(node)node.focus();
 });
 $('ag-remove').addEventListener('click',()=>{
  const slot=editing.day+'-'+Math.floor(toMin(editing.start)/60);
  st.entries=st.entries.filter(b=>b!==editing);editor.close();render();
  const node=$('ag-week')&&$('ag-week').querySelector('[data-hour="'+slot+'"] .ag-slot');if(node)node.focus();
 });
 $('ag-cancel').addEventListener('click',()=>editor.close());
}
function syncRepeat(){const day=Number($('ag-entry-form').elements.day.value);$('ag-repeat-days').querySelectorAll('input').forEach(c=>{c.disabled=Number(c.value)===day;if(c.disabled)c.checked=false;});}
function choosePreset(key,byUser){
 const f=$('ag-entry-form').elements,label=$('ag-activity-label');
 $('ag-preset-list').querySelectorAll('[data-preset]').forEach(b=>{const on=b.dataset.preset===key;b.classList.toggle('on',on);b.setAttribute('aria-pressed',String(on));});
 f.kind.value=key==='free'?'free':'busy';
 label.querySelector('span').textContent=key==='free'?'O que pretende estudar? (opcional)':'Qual atividade?';
 f.activity.placeholder=key==='free'?'Ex.: lista de Matemática':'Ex.: aula de inglês';
 if(byUser){f.activity.value=['free','other'].includes(key)?'':key;if(key==='other')f.activity.focus();}
}
function openEditor(day,entry,start='',end=''){
 dialogs();
 const form=$('ag-entry-form'),f=form.elements;
 editing=entry??null;form.reset();$('ag-error').hidden=true;$('ag-remove').hidden=!entry;
 $('ag-editor-title').textContent=entry?'Editar horário':'Adicionar horário';
 f.day.value=day;f.start.value=entry?.start??start;f.end.value=entry?.end??end;f.activity.value=entry?.activity??'';choosePreset(presetOf(entry),false);
 $('ag-repeat').hidden=!!entry;syncRepeat();
 $('ag-editor').showModal();$('ag-preset-list').querySelector('.on').focus();
}
function showSummary(){
 dialogs();
 const box=$('ag-summary-content'),free=st.entries.filter(e=>e.kind==='free'&&!e.school);box.replaceChildren();
 if(free.length){const ul=document.createElement('ul');ul.className='ag-summary-list';
  free.forEach(e=>{const li=document.createElement('li');li.textContent=DAYS[e.day]+' · '+e.start+'–'+e.end+(e.activity?' · '+e.activity:'');ul.append(li);});box.append(ul);}
 else box.textContent='Marque um bloco como livre para estudo para vê-lo aqui.';
 $('ag-summary').showModal();
}

// ---------- horário escolar em três etapas ----------
let groups=[],draftLessons=[],draftSubjects=new Map(),teacherCounts=new Map(),draftTeachers=new Map(),roster=[],catalog=new Map(),draftConfig=null;
const removedSubjects=new Map();
const lessonKey=l=>l.day+'/'+l.start+'/'+l.end;
const newGroup=()=>({days:[],start:'07:00',end:'13:00',breakStart:'10:00',breakEnd:'10:30',duration:40});
function schoolError(form,msg=''){const n=form.querySelector('.ag-school-error');n.textContent=msg;n.hidden=!msg;}
function showStage(subjects){
 $('ag-roster-form').hidden=true;$('ag-school-hours').hidden=subjects;$('ag-school-subjects').hidden=!subjects;
 $('ag-school-title').textContent=subjects?'Disciplinas e atividades':'Horário escolar';
 schoolError($('ag-school-hours'));schoolError($('ag-school-subjects'));
}
function rosterInput(label,value,onInput,options={}){
 const input=document.createElement('input');input.setAttribute('aria-label',label);
 Object.assign(input,{required:true,maxLength:80},options);input.value=value;
 if(options.type==='number')input.addEventListener('input',()=>{if(input.value&&input.validity.valid)onInput(input.valueAsNumber);});
 else input.addEventListener('input',()=>onInput(input.value));
 return input;
}
function syncAreas(){
 const total=$('ag-subject-total'),names=new Set(roster.slice(0,Number(total.value)).map(s=>skey(s.name)));
 for(const check of $('ag-area-picker').querySelectorAll('input')){
  const subs=AREAS[check.value],sel=subs.filter(n=>names.has(skey(n))).length;
  check.checked=sel===subs.length;check.indeterminate=sel>0&&!check.checked;
 }
}
function renderRoster(){
 const rows=$('ag-roster-rows'),total=$('ag-subject-total');rows.replaceChildren();
 const n=total.valueAsNumber||0;
 for(let index=0;index<n;index++){
  const subject=roster[index]??={name:'',count:'',teachers:[]};
  const row=rows.insertRow();
  const picker=document.createElement('select');picker.required=true;picker.setAttribute('aria-label','Disciplina '+(index+1));picker.add(new Option('',''));
  for(const [area,names] of Object.entries(AREAS)){const g=document.createElement('optgroup');g.label=area;names.forEach(x=>g.append(new Option(x)));picker.append(g);}
  picker.add(new Option('Outra disciplina ou atividade…','__custom'));
  const named=[...picker.options].find(o=>o.value&&skey(o.value)===skey(subject.name));
  picker.value=subject.name?(named?.value??'__custom'):'';
  const custom=rosterInput('Nome da disciplina ou atividade',subject.name,v=>subject.name=v,{placeholder:'Nome da disciplina ou atividade'});
  custom.hidden=custom.disabled=picker.value!=='__custom';
  custom.addEventListener('input',syncAreas);
  picker.addEventListener('change',()=>{custom.hidden=custom.disabled=picker.value!=='__custom';subject.name=custom.disabled?picker.value:'';custom.value='';syncAreas();if(!custom.disabled)custom.focus();});
  row.insertCell().append(picker,custom);
  const qty=row.insertCell(),people=row.insertCell();
  const renderPeople=()=>{people.replaceChildren();for(let k=0;k<subject.count;k++){const p=subject.teachers[k]??={name:'',front:''};people.append(rosterInput('Professor '+(k+1)+', disciplina '+(index+1),p.name,v=>p.name=v,{required:false,placeholder:'Professor '+(k+1)}));}};
  qty.append(rosterInput('Quantidade de professores da disciplina '+(index+1),subject.count,v=>{subject.count=v;renderPeople();},{type:'number',min:1,max:99}));
  renderPeople();
  const del=document.createElement('button');del.type='button';del.className='ag-remove';del.textContent='Excluir';del.setAttribute('aria-label','Excluir disciplina da linha '+(index+1));
  del.addEventListener('click',()=>{
   roster.splice(index,1);const remaining=Number(total.value)-1;total.value=remaining||'';
   const k=skey(subject.name);
   if(k&&!roster.slice(0,remaining).some(x=>skey(x.name)===k)){for(const [slot,name] of draftSubjects){if(skey(name)===k){draftSubjects.delete(slot);draftTeachers.delete(slot);}}}
   renderRoster();(rows.rows[Math.min(index,remaining-1)]?.querySelector('select')??total).focus();
  });
  row.insertCell().append(del);
 }
 syncAreas();
}
function showRoster(){$('ag-school-hours').hidden=$('ag-school-subjects').hidden=true;$('ag-roster-form').hidden=false;$('ag-school-title').textContent='Suas disciplinas e professores';renderRoster();}
function renderGroups(){
 const list=$('ag-school-groups'),mode=$('ag-school-hours').elements.mode;list.replaceChildren();
 const specific=mode.value==='specific',assigned=new Set(groups.flatMap(g=>g.days)),shown=specific?groups:groups.slice(0,1);
 shown.forEach((group,index)=>{
  const others=new Set(shown.filter(o=>o!==group).flatMap(o=>o.days));
  const box=document.createElement('fieldset'),legend=document.createElement('legend');
  legend.textContent=specific?(index===0?'Primeiro grupo de dias':'Outros dias com aula'):'Segunda a sexta';box.append(legend);
  if(specific){
   const picker=document.createElement('div');picker.className='ag-day-picker';
   DAYS.forEach((day,number)=>{
    if(others.has(number))return;
    const label=document.createElement('label'),check=document.createElement('input');check.type='checkbox';
    check.checked=group.days.includes(number);check.dataset.schoolDay=index+'-'+number;
    check.addEventListener('change',()=>{group.days=check.checked?[...group.days,number]:group.days.filter(d=>d!==number);renderGroups();list.querySelector('[data-school-day="'+index+'-'+number+'"]')?.focus();});
    label.append(check,day);picker.append(label);
   });
   box.append(picker);
  }
  const times=document.createElement('div');times.className='ag-times';times.hidden=specific&&!group.days.length;
  for(const [k,text] of [['start','Entrada'],['end','Saída'],['breakStart','Início do intervalo'],['breakEnd','Fim do intervalo']]){
   const label=document.createElement('label'),input=document.createElement('input');input.type='time';input.value=group[k];input.required=!times.hidden;
   input.addEventListener('input',()=>{group[k]=input.value;});label.append(text,input);times.append(label);
  }
  const dl=document.createElement('label');dl.className='ag-span';
  const di=document.createElement('input');Object.assign(di,{type:'number',min:'1',max:'720',step:'1',value:group.duration,required:true,disabled:times.hidden});
  di.addEventListener('input',()=>{group.duration=di.value===''?'':di.valueAsNumber;});
  dl.append('Duração de cada aula (minutos)',di);times.append(dl);box.append(times);list.append(box);
 });
 if(specific&&assigned.size>0&&assigned.size<DAYS.length&&groups.every(g=>g.days.length)){groups.push(newGroup());renderGroups();}
}
function makeLessons(config){
 const out=[];
 for(const g of config.groups){
  const rs=toMin(g.breakStart),re=toMin(g.breakEnd),s=toMin(g.start),e=toMin(g.end);
  for(const day of g.days){
   for(const [from,to] of openIntervals(s,e,[{start:g.breakStart,end:g.breakEnd}])){
    for(let c=from;c<to;c+=g.duration)out.push({day,start:at(c),end:at(Math.min(c+g.duration,to)),kind:'busy',school:true});
   }
   const from=Math.max(s,rs),to=Math.min(e,re);
   if(from<to)out.push({day,start:at(from),end:at(to),kind:'busy',school:true,break:true,activity:'Intervalo'});
  }
 }
 return out.sort((a,b)=>a.day-b.day||a.start.localeCompare(b.start));
}
function refreshTeacherCells(){
 $('ag-school-lessons').querySelectorAll('input[data-lesson]').forEach(input=>{
  const k=input.dataset.lesson,count=teacherCounts.get(skey(input.value))??1,teacher=Math.min(count,draftTeachers.get(k)??1);
  draftTeachers.set(k,teacher);colorLesson(input,input.value,teacher);
  const sel=input.nextElementSibling,subject=catalog.get(skey(input.value));
  sel.hidden=!subject;sel.replaceChildren();
  subject?.teachers.forEach((p,i)=>sel.add(new Option([p.name||'Professor '+(i+1),p.front].filter(Boolean).join(' · '),i+1)));
  sel.value=teacher;
 });
}
function openSchool(editExisting=false){
 dialogs();
 removedSubjects.clear();
 const previous=editExisting?st.schoolConfig:null,hoursForm=$('ag-school-hours');
 hoursForm.reset();hoursForm.elements.mode.value=previous?.mode??'all';
 groups=previous?JSON.parse(JSON.stringify(previous.groups)).map(g=>({breakStart:'10:00',breakEnd:'10:30',duration:40,...g})):[newGroup()];
 const saved=editExisting?st.entries.filter(e=>e.school&&!e.break):[];
 draftSubjects=new Map(saved.map(e=>[lessonKey(e),e.activity]));
 teacherCounts=new Map(saved.map(e=>[skey(e.activity),e.teacherCount??1]));
 draftTeachers=new Map(saved.map(e=>[lessonKey(e),e.teacher??1]));
 const legacy=[...new Map(saved.filter(e=>e.activity).map(e=>[skey(e.activity),e])).values()];
 const existing=previous?.roster??legacy.map(e=>({name:e.activity,teachers:Array.from({length:e.teacherCount??1},()=>({name:'',front:''}))}));
 roster=JSON.parse(JSON.stringify(existing)).map(s=>({...s,count:s.teachers.length}));
 $('ag-subject-total').value=roster.length||'';
 schoolError($('ag-roster-form'));showRoster();renderGroups();$('ag-school').showModal();
}
function bindSchool(){
 const school=$('ag-school'),rosterForm=$('ag-roster-form'),hoursForm=$('ag-school-hours'),subjectsForm=$('ag-school-subjects'),total=$('ag-subject-total'),picker=$('ag-area-picker');
 for(const [area,names] of Object.entries(AREAS)){
  const label=document.createElement('label'),check=document.createElement('input');check.type='checkbox';check.value=area;
  check.addEventListener('change',()=>{
   const keys=new Set(names.map(skey)),active=roster.slice(0,Number(total.value));
   if(check.checked){
    const present=new Set(active.map(s=>skey(s.name)));
    for(const name of names){const k=skey(name);if(present.has(k))continue;const blank=active.find(s=>!s.name),subject=removedSubjects.get(k)??{name,count:'',teachers:[]};
     if(blank)Object.assign(blank,blank.count?{name}:subject);else active.push(subject);}
    roster=active;
   }else{
    for(const s of active)if(keys.has(skey(s.name)))removedSubjects.set(skey(s.name),s);
    roster=active.filter(s=>!keys.has(skey(s.name)));
   }
   total.value=roster.length||'';renderRoster();
  });
  label.append(check,area);picker.append(label);
 }
 total.addEventListener('input',()=>{if(total.validity.valid)renderRoster();});
 $('ag-back-roster').addEventListener('click',showRoster);
 rosterForm.addEventListener('submit',ev=>{
  ev.preventDefault();
  const active=roster.slice(0,total.valueAsNumber).map(s=>({name:s.name.trim(),teachers:s.teachers.slice(0,s.count).map(p=>({name:p.name.trim(),front:(p.front||'').trim()}))}));
  const next=new Map(active.map(s=>[skey(s.name),s]));
  if(next.size!==active.length||next.has(''))return schoolError(rosterForm,'Preencha cada linha com uma disciplina diferente.');
  schoolError(rosterForm);
  catalog=next;teacherCounts=new Map(active.map(s=>[skey(s.name),s.teachers.length]));
  $('ag-my-subjects').replaceChildren(...active.map(s=>new Option(s.name)));
  showStage(false);hoursForm.elements.mode.focus();
 });
 hoursForm.addEventListener('submit',ev=>{
  ev.preventDefault();
  const mode=hoursForm.elements.mode.value;
  const gs=mode==='all'?[{...groups[0],days:[0,1,2,3,4]}]:groups.filter(g=>g.days.length);
  if(!gs.length)return schoolError(hoursForm,'Selecione pelo menos um dia com aula.');
  if(gs.some(g=>g.end<=g.start))return schoolError(hoursForm,'A saída deve ser depois da entrada em cada grupo de dias.');
  const bad=gs.find(g=>g.breakEnd<=g.breakStart||g.breakStart<g.start||g.breakEnd>g.end);
  if(bad)return schoolError(hoursForm,'Confira o intervalo de '+bad.days.map(d=>DAYS[d]).join(', ')+'. Ele deve começar e terminar dentro do turno, com o fim depois do início.');
  if(gs.some(g=>!Number.isInteger(g.duration)||g.duration<1||g.duration>720))return schoolError(hoursForm,'Informe a duração da aula em minutos para cada grupo de dias.');
  draftConfig={mode,groups:gs};
  const proposed=makeLessons(draftConfig);
  const conflict=st.entries.find(e=>!e.school&&proposed.some(l=>l.day===e.day&&l.start<e.end&&l.end>e.start));
  if(conflict)return schoolError(hoursForm,'O horário escolar coincide com um bloco salvo de '+DAYS[conflict.day].toLowerCase()+' ('+conflict.start+'–'+conflict.end+'). Ajuste um dos horários para continuar.');
  draftLessons=proposed;
  const list=$('ag-school-lessons');list.replaceChildren();
  const schedules=new Map();
  DAYS.forEach((_,i)=>{const ls=draftLessons.filter(l=>l.day===i);if(!ls.length)return;const sig=ls.map(l=>[l.start,l.end,!!l.break].join('/')).join('|');if(!schedules.has(sig))schedules.set(sig,[]);schedules.get(sig).push(ls);});
  for(const days of schedules.values()){
   const panel=document.createElement('div');panel.className='ag-lessons';
   const table=document.createElement('table'),head=table.createTHead().insertRow();
   for(const name of ['Horário',...days.map(d=>DAYS[d[0].day])]){const th=document.createElement('th');th.scope='col';th.textContent=name;head.append(th);}
   const body=table.createTBody();
   days[0].forEach((period,index)=>{
    const row=body.insertRow(),hour=document.createElement('th');hour.scope='row';hour.textContent=period.start+'–'+period.end;row.append(hour);
    if(period.break){const cell=row.insertCell();cell.className='recess';cell.colSpan=days.length;cell.textContent='Intervalo';return;}
    for(const day of days){
     const lesson=day[index],input=document.createElement('input'),k=lessonKey(lesson);
     input.setAttribute('list','ag-my-subjects');input.setAttribute('aria-label',DAYS[lesson.day]+', '+hour.textContent+', disciplina ou atividade');
     input.placeholder='Disciplina';input.maxLength=80;input.value=draftSubjects.get(k)??'';input.dataset.lesson=k;
     const teacher=document.createElement('select');teacher.setAttribute('aria-label','Professor de '+DAYS[lesson.day]+', '+hour.textContent);
     teacher.addEventListener('change',()=>{draftTeachers.set(k,Number(teacher.value));colorLesson(input,input.value,Number(teacher.value));});
     input.addEventListener('input',()=>{if(skey(input.value)!==skey(draftSubjects.get(k)))draftTeachers.delete(k);draftSubjects.set(k,input.value);refreshTeacherCells();});
     row.insertCell().append(input,teacher);
    }
   });
   panel.append(table);list.append(panel);
  }
  refreshTeacherCells();showStage(true);(list.querySelector('input')??$('ag-school-back')).focus();
 });
 subjectsForm.addEventListener('submit',ev=>{
  ev.preventDefault();
  for(const l of draftLessons){
   if(l.break)continue;
   const k=lessonKey(l);l.activity=(draftSubjects.get(k)||'').trim();
   l.teacherCount=teacherCounts.get(skey(l.activity))??1;l.teacher=Math.min(l.teacherCount,draftTeachers.get(k)??1);
   const p=catalog.get(skey(l.activity))?.teachers[l.teacher-1];l.teacherName=p?.name??'';l.front=p?.front??'';
  }
  draftConfig.roster=[...catalog.values()];
  st.schoolConfig=draftConfig;st.entries=[...st.entries.filter(e=>!e.school),...draftLessons];
  school.close();render();$('ag-school-open')?.focus();
 });
 hoursForm.elements.mode.addEventListener('change',renderGroups);
 $('ag-school-back').addEventListener('click',()=>{showStage(false);hoursForm.elements.mode.focus();});
 school.querySelectorAll('.ag-school-cancel').forEach(b=>b.addEventListener('click',()=>school.close()));
}

// v3.41.0: tutorial da agenda. Abre sozinho só na primeira vez (por aluno, neste aparelho);
// depois, o ícone "?" ao lado do título reabre (intro(true)).
const introKey=()=>'qi:agenda-tutorial:'+(typeof ME!=='undefined'&&ME&&ME.id||'');
function introSeen(){try{return localStorage.getItem(introKey())==='1';}catch(_){return false;}}
// v3.42.0: os passos mudam com a série: quem já concluiu o Ensino Médio não vê o passo da escola.
// Sem a série informada, vale o que está salvo no perfil (settings.schoolGrade); sem nada, mostra a escola.
let introOpts={};
function introSchool(opts){
 if(opts&&typeof opts.school==='boolean')return opts.school;
 const g=typeof P!=='undefined'&&P&&P.settings&&P.settings.schoolGrade;
 return g!=='concluido';
}
function intro(force,opts){
 if(opts)introOpts=opts;
 if(!force&&introSeen())return;
 let d=$('ag-intro');
 if(!d){
  const holder=document.createElement('div');
  holder.innerHTML=`<dialog id="ag-intro" class="ag-dialog ag-intro" aria-labelledby="ag-intro-title"><h2 id="ag-intro-title">Como montar a sua semana</h2>
  <ol class="ag-intro-steps" id="ag-intro-steps"></ol>
  <p class="ag-intro-note">Para ver estas instruções de novo, toque no ícone <strong>?</strong> ao lado do título.</p>
  <form method="dialog" class="ag-form"><div class="ag-actions"><button class="ag-primary" id="ag-intro-ok">Entendi</button></div></form></dialog>`;
  d=holder.firstChild;document.body.appendChild(d);
  d.addEventListener('close',()=>{try{localStorage.setItem(introKey(),'1');}catch(_){}$('ag-school-open')?.focus();});
 }
 const steps=introSchool(introOpts)
  ?['Use <strong>Cadastrar horário escolar</strong> para registrar os dias e horários das aulas da escola.',
    'Clique em um espaço vazio do quadro para cadastrar outro compromisso ou marcar um período como <strong>Livre para estudo</strong>.']
  :['Clique em um espaço vazio do quadro para cadastrar seus compromissos, como cursinho, trabalho e academia.',
    'Marque como <strong>Livre para estudo</strong> os períodos em que você realmente pode estudar.'];
 $('ag-intro-steps').innerHTML=steps.map((s,i)=>`<li><span class="ag-intro-num" aria-hidden="true">${i+1}</span><p>${s}</p></li>`).join('');
 if(!d.open)d.showModal();
 $('ag-intro-ok')?.focus();
}
// Liga a agenda ao HTML gerado por markup(). state = {entries, schoolConfig}; onChange(minutosLivres).
function attach(state,onChange){
 st=state;notify=onChange||(()=>{});dialogs();
 $('ag-school-open')?.addEventListener('click',()=>openSchool());
 $('ag-review')?.addEventListener('click',showSummary);
 render();
 const scroll=document.querySelector('.ag-scroll'),label=document.querySelector('.ag-time');
 if(scroll&&label){const first=st.entries.length?Math.min(...st.entries.map(e=>toMin(e.start))):420;scroll.scrollTop=label.offsetHeight*Math.max(0,Math.floor(first/60)-1);}
}
function fromSettings(settings){
 const saved=settings&&settings.weekAgenda;
 return {entries:Array.isArray(saved&&saved.entries)?JSON.parse(JSON.stringify(saved.entries)):[],schoolConfig:saved&&saved.schoolConfig?JSON.parse(JSON.stringify(saved.schoolConfig)):null};
}
// Disciplinas cadastradas no horário escolar (para o passo das dificuldades).
function schoolSubjects(state){
 const names=(state.schoolConfig&&state.schoolConfig.roster||[]).map(s=>s.name);
 state.entries.forEach(e=>{if(e.school&&!e.break&&e.activity)names.push(e.activity);});
 const seen=new Set();return names.filter(n=>{const k=skey(n);if(!k||k==='outra atividade'||seen.has(k))return false;seen.add(k);return true;});
}
function payload(state){
 return {entries:state.entries.map(e=>{const o={day:e.day,start:e.start,end:e.end,kind:e.kind,activity:e.activity||''};
  if(e.school){o.school=true;if(e.break)o.break=true;else{o.teacher=e.teacher||1;o.teacherCount=e.teacherCount||1;o.teacherName=e.teacherName||'';o.front=e.front||'';}}return o;}),
  schoolConfig:state.schoolConfig||null};
}
window.qiAgenda={markup,attach,freeMinutes,hoursText,fromSettings,schoolSubjects,payload,intro,freeBand,bandHtml,introOptions:o=>{introOpts=o||{};}};

// ---------- "Editar minha semana" em Rotina e horários ----------
// Sem agenda salva (alunos de antes da v3.33.0), começa pelas faixas livres já cadastradas.
function fromProfile(profile){
 const state=fromSettings(profile.settings);
 if(!state.entries.length)(profile.availability||[]).forEach(a=>{if(a.status==='available')(a.ranges||[]).forEach(r=>state.entries.push({day:a.day,start:r.start,end:r.end,kind:'free',activity:''}));});
 return state;
}
let standalone=null;
function closeStandalone(){const box=$('ag-overlay');if(box)box.remove();document.body.classList.remove('ob-lock');standalone=null;}
function openStandalone(){
 if(typeof P==='undefined'||!P)return;
 standalone={state:fromProfile(P),busy:false};
 let box=$('ag-overlay');if(box)box.remove();
 box=document.createElement('div');box.id='ag-overlay';box.setAttribute('role','dialog');box.setAttribute('aria-modal','true');box.setAttribute('aria-label','Minha semana');
 box.innerHTML=`<div class="ob-panel ob-wide"><p class="ob-step-label">Rotina e horários</p><h2 class="ag-title">Editar horários ${typeof window.qiHelpBtn==='function'?window.qiHelpBtn('agenda'):''}</h2>
 <p class="ob-sub">Atualize o horário da escola, os compromissos e os horários livres para estudo. Os outros compromissos fixos continuam valendo.</p>
 ${markup()}<p class="ag-error" id="ag-save-error" role="alert" hidden></p>
 <div class="ob-actions"><button type="button" class="ob-back" id="ag-close">Cancelar</button><button type="button" class="ob-next" id="ag-save">Salvar horários</button></div></div>`;
 document.body.appendChild(box);document.body.classList.add('ob-lock');
 box.querySelector('#ag-close').addEventListener('click',closeStandalone);
 box.querySelector('#ag-save').addEventListener('click',saveStandalone);
 box.addEventListener('keydown',e=>{if(e.key==='Escape'&&!document.querySelector('dialog.ag-dialog[open]'))closeStandalone();});
 attach(standalone.state,min=>{const b=$('ag-save');if(b){b.disabled=!min;b.title=min?'':'Marque pelo menos um horário livre para estudo';}});
 intro(false,{}); // fora do primeiro acesso: os passos seguem a série salva no perfil
}
async function saveStandalone(){
 if(!standalone||standalone.busy)return;
 const btn=$('ag-save'),err=$('ag-save-error');standalone.busy=true;btn.disabled=true;btn.textContent='Salvando…';err.hidden=true;
 try{
  let r=await api('/api/action',{user:target,version:S.version,op:'week_agenda',data:payload(standalone.state)});S=r;P=r.profile;
  // Reorganiza o que ainda está por vir nesta semana com os horários novos.
  if((P.subjects||[]).some(x=>x.active&&x.kind==='study')&&typeof weekOf==='function'){
   try{r=await api('/api/action',{user:target,version:S.version,op:'generate',data:{week:weekOf(S.serverDate)}});S=r;P=r.profile;}catch(_){}
  }
  closeStandalone();if(typeof dirty!=='undefined')dirty=false;
  try{if(typeof loadCalendar==='function')await loadCalendar();}catch(_){}
  if(typeof toast==='function')toast('Horários salvos. O Quadro semanal foi reorganizado com os novos horários.');
  window.render(); // a página inteira: neste arquivo, render() sozinho redesenha só a agenda
 }catch(e){err.textContent=(e&&e.message)||'Não foi possível salvar. Tente de novo.';err.hidden=false;btn.disabled=false;btn.textContent='Salvar horários';standalone.busy=false;}
}
window.qiAgenda.openStandalone=openStandalone;window.qiAgenda.fromProfile=fromProfile;
if(typeof acts!=='undefined')acts['agenda-open']=()=>openStandalone();
})();
