'use strict';
// v3.29.0: menu do aluno em dois grupos e sem a numeração 01–12.
// "Meu dia a dia": o que o aluno usa toda semana. "Meu perfil": cadastro e configurações.
// A gestão (Master e coordenação) continua com o menu de antes.
(function(){
 if(typeof renderNav!=='function')return;
 const DAILY=['home','calendar','review-table','reviews','performance','reports'];
 const PROFILE=['routine','subjects','contents','mapping','diagnosis','checks','data','password'];
 const baseNav=renderNav;
 renderNav=function(){
  baseNav.apply(this,arguments);
  if(typeof manages==='function'&&manages())return;
  const nav=document.getElementById('nav');if(!nav)return;
  nav.querySelectorAll('.nav-number').forEach(x=>x.remove());
  const byView=new Map([...nav.querySelectorAll('button[data-view]')].map(b=>[b.dataset.view,b]));
  const group=(label,id)=>{const p=document.createElement('p');p.className='nav-group';p.id=id;p.textContent=label;return p;};
  const daily=DAILY.map(v=>byView.get(v)).filter(Boolean);
  const profile=PROFILE.map(v=>byView.get(v)).filter(Boolean);
  if(!daily.length||!profile.length)return;
  const rest=[...nav.children].filter(el=>!daily.includes(el)&&!profile.includes(el));
  nav.replaceChildren(group('Meu dia a dia','nav-group-daily'),...daily,group('Meu perfil','nav-group-profile'),...profile,...rest);
 };
})();
