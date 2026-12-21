'use strict';
// v3.28.0: telas do aluno no celular.
// - Quadro semanal em lista: dias livres viram uma linha curta, o dia de hoje fica marcado e o
//   cartão "Cores das disciplinas" vai para o fim (a semana aparece primeiro).
// - Tabelas largas (Desempenho e outras) viram cartões no celular: cada linha mostra os
//   rótulos das colunas ao lado dos valores. Grades e matrizes continuam com rolagem lateral.
(function(){
 const PHONE='(max-width: 760px)';
 const SKIP='.rt-matrix,.week-grid,.qi-review-matrix,.review-calendar-table,.rt-history,.no-stack';

 // --- Quadro semanal em lista ---
 if(typeof calendarView==='function'){
  const baseCalendar=calendarView;
  calendarView=function(){
   let html=baseCalendar();
   if(typeof mode==='undefined'||mode!=='list'||typeof S==='undefined'||!S)return html;
   const today=typeof br==='function'?br(S.serverDate):'';
   html=html.replace(/<section class="card agenda-day"><h3>([^<]*)<small>([^<]*)<\/small><\/h3>(<div class="empty">[^<]*<\/div>)?/g,(all,day,dateText,emptyBlock)=>{
    const isToday=dateText===today;
    const cls='card agenda-day'+(emptyBlock?' is-empty':'')+(isToday?' is-today':'');
    const badge=isToday?'<span class="tag today-badge">Hoje</span> ':'';
    const label=emptyBlock?`${dateText} · livre`:dateText;
    return `<section class="${cls}"${isToday?' id="agenda-today"':''}><h3><span>${badge}${day.trim()}</span><small>${label}</small></h3>`;
   });
   return html;
  };
 }

 // --- Tabelas em cartões no celular ---
 function stackTables(root){
  for(const table of (root||document).querySelectorAll('#main table:not([data-stack])')){
   if(table.closest(SKIP)||table.matches(SKIP))continue;
   const heads=[...table.querySelectorAll('thead th')].map(th=>th.textContent.trim());
   if(heads.length<3||heads.length>8){table.dataset.stack='no';continue;}
   table.dataset.stack='yes';
   table.classList.add('stack-table');
   for(const row of table.querySelectorAll('tbody tr')){
    [...row.children].forEach((cell,i)=>{if(!cell.hasAttribute('data-label')&&heads[i])cell.setAttribute('data-label',heads[i]);});
   }
  }
 }
 // A legenda de cores entra por outro script depois da tela; no celular ela vai para o fim.
 function arrangeCalendar(){
  if(typeof view==='undefined'||view!=='calendar')return;
  const main=document.getElementById('main');if(!main)return;
  const legend=main.querySelector('.discipline-color-legend');
  const emptyWeek=main.querySelector('.calendar-empty');
  if(legend&&window.matchMedia(PHONE).matches&&main.lastElementChild!==legend)main.appendChild(legend);
  else if(legend&&emptyWeek&&legend.compareDocumentPosition(emptyWeek)&Node.DOCUMENT_POSITION_FOLLOWING)emptyWeek.after(legend);
 }
 let pending=false;
 function refresh(){
  if(pending)return;pending=true;
  requestAnimationFrame(()=>{pending=false;stackTables(document);arrangeCalendar();});
 }
 function start(){
  const main=document.getElementById('main');
  if(!main)return;
  new MutationObserver(refresh).observe(main,{childList:true,subtree:true});
  refresh();
 }
 if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',start,{once:true});else start();
})();
