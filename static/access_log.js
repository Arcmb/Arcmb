"use strict";
// === ACESSOS E RELATÓRIO DE USO V3.36.0 ===
// Coordenação e Master: quem está usando, quem não entrou, último acesso, IP e acessos simultâneos.
(function(){
const ac={data:null,loading:false,error:'',days:30,cls:'',status:'',q:''};
const STATUS={active:['Usando','done'],low:['Pouco uso','warning'],idle:['Sem acesso no período','danger'],never:['Nunca entrou','danger']};
const fmt=iso=>{if(!iso)return '—';const d=new Date(iso);if(isNaN(d))return iso.slice(0,16).replace('T',' ');return d.toLocaleDateString('pt-BR')+' '+d.toLocaleTimeString('pt-BR',{hour:'2-digit',minute:'2-digit'});};
async function load(){
 if(ac.loading)return;ac.loading=true;ac.error='';
 try{ac.data=await api('/api/access/report',{days:ac.days});}catch(e){ac.error=e.message||'Não foi possível carregar os acessos.';}
 finally{ac.loading=false;if(view==='access')render();}
}
function filtered(){
 const d=ac.data;if(!d)return [];
 const q=ac.q.normalize('NFD').replace(/[̀-ͯ]/g,'').toLowerCase().trim();
 return d.rows.filter(r=>(!ac.cls||r.classes.includes(ac.cls))&&(!ac.status||(ac.status==='simultaneous'?r.simultaneous>0:ac.status==='online'?r.online>0:r.status===ac.status))
  &&(!q||(r.name+' '+r.username).normalize('NFD').replace(/[̀-ͯ]/g,'').toLowerCase().includes(q)));
}
function rowsHtml(){
 const rows=filtered();
 if(!rows.length)return '<p class="micro">Nenhum aluno com esses filtros.</p>';
 return `<div class="table-wrap ac-table"><table><thead><tr><th>Aluno</th><th>Turma</th><th>Situação</th><th>Dias com acesso</th><th>Último acesso</th><th>Primeiro acesso</th><th>Alertas</th><th><span class="sr-only">Detalhes</span></th></tr></thead><tbody>
 ${rows.map(r=>`<tr><td><strong>${esc(r.name)}</strong><small class="ac-login">${esc(r.username)}</small></td><td>${esc(r.classes.join(', ')||'Sem turma')}</td>
 <td>${tag(STATUS[r.status][0],STATUS[r.status][1])}${r.online?' '+tag('Online agora','done'):''}</td><td>${r.daysActive}</td><td>${fmt(r.lastAccess)}</td><td>${fmt(r.firstAccess)}</td>
 <td>${r.simultaneous?tag(r.differentIps?'Simultâneo · IPs diferentes':'Acesso simultâneo','warning'):'—'}</td>
 <td>${r.lastAccess?button('Ver acessos','access-detail','secondary',`data-id="${esc(r.id)}"`):''}</td></tr>`).join('')}</tbody></table></div>`;
}
window.accessView=function(){
 if(typeof ME==='undefined'||!ME||!['master','coordenador'].includes(ME.role)||ME._studentView)return head('Acessos','Área reservada à coordenação e ao Master.');
 if(!ac.data&&!ac.loading&&!ac.error)load();
 const d=ac.data,c=d&&d.counts;
 const card=(n,label,key,cls='')=>`<button type="button" class="ac-stat ${cls} ${ac.status===key?'on':''}" data-act="access-filter" data-v="${key}"><strong>${n}</strong><span>${label}</span></button>`;
 return head('Acessos','Quem está usando o Meu Cronograma, quem ainda não entrou e de onde foram os acessos.',button('Exportar CSV','access-csv','secondary')+button('Atualizar','access-reload','primary'))+
 (ac.error?`<div class="notice danger">${esc(ac.error)}</div>`:'')+
 (!d?'<section class="card"><p>Carregando acessos…</p></section>':`<section class="card ac-filters">
 <label>Período<select id="ac-days">${[7,15,30,60,90].map(n=>`<option value="${n}" ${n===ac.days?'selected':''}>Últimos ${n} dias</option>`).join('')}</select></label>
 <label>Turma<select id="ac-class"><option value="">Todas</option>${d.classes.map(x=>`<option ${x===ac.cls?'selected':''}>${esc(x)}</option>`).join('')}</select></label>
 <label>Buscar aluno<input id="ac-q" type="search" value="${esc(ac.q)}" placeholder="Nome ou login"></label>
 <p class="micro">Ano letivo ${d.year} · ${d.total} aluno(s). "Usando" = acesso em pelo menos ${d.activeMin} dias do período. Os registros de IP e de sessão começam a contar a partir desta versão; antes dela só existe a data de login.</p></section>
 <section class="ac-stats">${card(c.active,'Usando','active','ok')}${card(c.low,'Pouco uso','low','warn')}${card(c.idle,'Sem acesso no período','idle','bad')}${card(c.never,'Nunca entraram','never','bad')}${card(c.online,'Online agora','online','ok')}${card(c.simultaneous,'Com acesso simultâneo','simultaneous','warn')}${card(d.total,'Todos','','')}</section>
 <section class="card"><div id="ac-rows">${rowsHtml()}</div></section>`);
};
acts['access-reload']=()=>{ac.data=null;load();render();};
acts['access-filter']=el=>{ac.status=ac.status===el.dataset.v?'':el.dataset.v;render();};
acts['access-detail']=async el=>{
 const d=await api('/api/access/detail',{user:el.dataset.id});
 const rows=d.sessions.length?`<div class="table-wrap"><table><thead><tr><th>Início</th><th>Último sinal</th><th>IP</th><th>Aparelho</th><th>Alerta</th></tr></thead><tbody>${d.sessions.map(s=>`<tr><td>${fmt(s.start)}</td><td>${fmt(s.last)}${s.online?' '+tag('Online','done'):''}</td><td>${esc(s.ip)}${s.lastIp&&s.lastIp!==s.ip?`<small class="ac-login">depois: ${esc(s.lastIp)}</small>`:''}</td><td>${esc(s.device)}</td><td>${s.simultaneous?tag('Simultâneo','warning'):'—'}</td></tr>`).join('')}</tbody></table></div>`:'<p>Sem sessões registradas desde a ativação dos registros de acesso.</p>';
 let dlg=document.getElementById('ac-dialog');
 if(!dlg){dlg=document.createElement('dialog');dlg.id='ac-dialog';dlg.className='dialog-wide ac-dialog';document.body.appendChild(dlg);}
 dlg.innerHTML=`<div class="dialog-head"><h2>Acessos de ${esc(d.user.name)}</h2><form method="dialog"><button class="secondary">Fechar</button></form></div><p class="micro">Login ${esc(d.user.username)} · ${d.days.length} dia(s) com acesso nos registros. Acesso simultâneo = dois aparelhos usados no mesmo momento (até 5 minutos de diferença).</p>${rows}`;
 dlg.showModal();
};
acts['access-csv']=()=>{
 const rows=filtered();if(!rows.length)throw new Error('Nada para exportar com esses filtros.');
 const q=v=>'"'+String(v??'').replace(/"/g,'""')+'"';
 const lines=[['Aluno','Login','Turma','Situação','Dias com acesso','Último acesso','Primeiro acesso','Online agora','Acessos simultâneos','IPs no período'].map(q).join(';')]
  .concat(rows.map(r=>[r.name,r.username,r.classes.join(', '),STATUS[r.status][0],r.daysActive,fmt(r.lastAccess),fmt(r.firstAccess),r.online?'Sim':'Não',r.simultaneous,r.ips.join(' ')].map(q).join(';')));
 const blob=new Blob(['﻿'+lines.join('\r\n')],{type:'text/csv;charset=utf-8'}),a=document.createElement('a');
 a.href=URL.createObjectURL(blob);a.download=`acessos-${ac.days}-dias.csv`;document.body.appendChild(a);a.click();setTimeout(()=>{URL.revokeObjectURL(a.href);a.remove();},500);
};
document.addEventListener('change',e=>{
 if(e.target?.id==='ac-days'){ac.days=Number(e.target.value)||30;ac.data=null;load();render();}
 if(e.target?.id==='ac-class'){ac.cls=e.target.value;const box=document.getElementById('ac-rows');if(box)box.innerHTML=rowsHtml();}
});
document.addEventListener('input',e=>{if(e.target?.id==='ac-q'){e.stopPropagation();ac.q=e.target.value;const box=document.getElementById('ac-rows');if(box)box.innerHTML=rowsHtml();}},true);
})();
