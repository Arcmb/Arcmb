"""Vínculos de leitura para o desempenho do ciclo anterior."""
import school_year as SY
# v3.21.0: o ano de cada resultado é o ano letivo do simulado, não o ano da data.
_YK_P=SY.year_key_sql('p')
def schema(app,c):
    app.db.execute(c,'''CREATE TABLE IF NOT EXISTS hmay_history_links (
        target_id TEXT NOT NULL REFERENCES hmay_users(id), year INTEGER NOT NULL,
        source_id TEXT NOT NULL REFERENCES hmay_users(id), result_id TEXT NOT NULL,
        PRIMARY KEY(target_id,year,source_id,result_id))''')

def _name_key(value):
    """Nome sem acentos, maiúsculas nem espaços extras (ANGELO = Ângelo)."""
    import re, unicodedata
    text=unicodedata.normalize('NFKD',str(value or ''))
    text=''.join(ch for ch in text if not unicodedata.combining(ch))
    return ' '.join(re.sub(r'[^A-Za-z0-9]+',' ',text).lower().split())

def candidates(app,c,name,year):
    """Cadastros do ano anterior com o mesmo nome. v3.20.0: compara sem acentos e maiúsculas."""
    SY.schema(app,c)
    key=_name_key(name)
    if not key:return []
    rows=app.db.execute(c,'''SELECT u.id,u.name,u.username,u.role
        FROM hmay_users u LEFT JOIN hmay_academic_year y ON y.user_id=u.id
        WHERE u.role IN ('user','aluno','deleted') AND
        (COALESCE(y.active_year,CAST(substr(u.created_at,1,4) AS INTEGER))=?
        OR EXISTS(SELECT 1 FROM hmay_academic_cycles cy WHERE cy.user_id=u.id AND cy.academic_year=?)
        OR EXISTS(SELECT 1 FROM hmay_performance p WHERE p.user_id=u.id AND '''+_YK_P+''' LIKE ?))
        ORDER BY u.username''',(year,year,f'{year}-%')).fetchall()
    found=[]
    for r in rows:
        if _name_key(r['name'])!=key:continue
        count=app.db.execute(c,'SELECT COUNT(*) AS n FROM hmay_performance p WHERE p.user_id=? AND '+_YK_P+' LIKE ?',(r['id'],f'{year}-%')).fetchone()['n']
        found.append({'id':r['id'],'name':r['name'],'reference':r['id'][:8] if r['role']=='deleted' else r['username'],'results':count})
    return found

def search(app,c,term,year,target):
    SY.schema(app,c)
    term=term.strip()
    if not term:return []
    pattern='%'+term.lower().replace('!','!!').replace('%','!%').replace('_','!_')+'%'
    rows=app.db.execute(c,'''SELECT p.id,p.activity,p.applied_on,u.name,u.id AS source_id,u.username,u.role
        FROM hmay_performance p JOIN hmay_users u ON u.id=p.user_id
        WHERE '''+_YK_P+''' LIKE ? AND u.id<>? AND u.role IN ('user','aluno','deleted') AND
        (lower(u.name) LIKE ? ESCAPE '!' OR lower(p.activity) LIKE ? ESCAPE '!' OR lower(u.username) LIKE ? ESCAPE '!')
        ORDER BY p.applied_on DESC,u.name,p.activity,p.id LIMIT 51''',(f'{year}-%',target,pattern,pattern,pattern)).fetchall()
    return [{'id':r['id'],'name':r['name'],'date':r['applied_on'],'activity':r['activity'],
             'reference':r['source_id'][:8] if r['role']=='deleted' else r['username']} for r in rows]

def search_accounts(app,c,term,year,target,source=None):
    """Uma linha por cadastro do ano anterior (com quantos resultados tem), não uma por simulado."""
    SY.schema(app,c)
    term=str(term or '').strip()
    if not term and not source:return []
    args=[f'{year}-%',target]
    where="u.id<>? AND u.role IN ('user','aluno','deleted')"
    if source:
        where+=' AND u.id=?';args.append(source)
    else:
        pattern='%'+term.lower().replace('!','!!').replace('%','!%').replace('_','!_')+'%'
        where+=" AND (lower(u.name) LIKE ? ESCAPE '!' OR lower(u.username) LIKE ? ESCAPE '!')";args+=[pattern,pattern]
    rows=app.db.execute(c,'''SELECT u.id,u.name,u.username,u.role,COUNT(p.id) AS results,
        MIN(p.applied_on) AS first_date,MAX(p.applied_on) AS last_date
        FROM hmay_users u JOIN hmay_performance p ON p.user_id=u.id AND '''+_YK_P+''' LIKE ?
        WHERE '''+where+''' GROUP BY u.id,u.name,u.username,u.role ORDER BY u.name,u.username LIMIT 51''',tuple(args)).fetchall()
    return [{'id':r['id'],'name':r['name'],'reference':r['id'][:8] if r['role']=='deleted' else r['username'],
             'results':int(r['results']),'firstDate':r['first_date'],'lastDate':r['last_date']} for r in rows]

def linked_accounts(app,c,target,year):
    schema(app,c)
    rows=app.db.execute(c,'''SELECT DISTINCT u.id,u.name,u.username,u.role FROM hmay_history_links h
        JOIN hmay_users u ON u.id=h.source_id WHERE h.target_id=? AND h.year=? ORDER BY u.name''',(target,year)).fetchall()
    return [{'id':r['id'],'name':r['name'],'reference':r['id'][:8] if r['role']=='deleted' else r['username']} for r in rows]

def link(app,c,user,target,year,source,result=''):
    if source==target:raise ValueError('Este resultado já pertence ao aluno.')
    schema(app,c)
    # v3.20.0: o vínculo do cadastro inteiro já leva todos os resultados; não repete simulado avulso.
    if result and app.db.execute(c,"SELECT 1 FROM hmay_history_links WHERE target_id=? AND year=? AND source_id=? AND result_id=''",(target,year,source)).fetchone():return
    changed=app.db.execute(c,'''INSERT INTO hmay_history_links(target_id,year,source_id,result_id)
        VALUES (?,?,?,?) ON CONFLICT DO NOTHING''',(target,year,source,result)).rowcount
    if changed:app.event(c,user,target,'history_link_'+str(year)+'_'+source+'_'+result)

def link_on_creation(app,c,user,target,name,data,active):
    source=data.get('historySource')
    if not source:return
    year=active-1
    if data.get('historyYear')!=year or source not in {r['id'] for r in candidates(app,c,name,year)}:
        raise ValueError('O cadastro ou o ano letivo mudou. Confira o vínculo novamente.')
    link(app,c,user,target,year,source)

def linked_results(app,c,target,year):
    SY.schema(app,c)
    rows=app.db.execute(c,'''SELECT p.activity,p.applied_on,u.name FROM hmay_performance p
        JOIN hmay_users u ON u.id=p.user_id WHERE '''+_YK_P+''' LIKE ? AND EXISTS
        (SELECT 1 FROM hmay_history_links h WHERE h.target_id=? AND h.year=?
         AND h.source_id=p.user_id AND (h.result_id='' OR h.result_id=p.id))
        ORDER BY p.applied_on,p.activity,p.id''',(str(year)+'-%',target,year)).fetchall()
    return [dict(row) for row in rows]
