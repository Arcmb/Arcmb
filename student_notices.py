"""Avisos em pop-up da coordenação e do Master para os alunos (v3.39.0).

- comunicado: abre até o aluno confirmar a leitura; depois não volta.
- lembrete: abre a cada acesso durante o período. O aluno confirma a leitura e, se a gestão permitir,
  escolhe não ver de novo.
- ciencia: abre a cada acesso durante o período até o aluno clicar em "Estou ciente".
A gestão acompanha quem abriu e quem confirmou.
"""
import indicated_activities as ACT
import planner as P

KINDS = ('comunicado', 'lembrete', 'ciencia')
MAX_ROWS = 2000
_ready = set()


def schema(app, c):
    key = ACT._db_key(app)
    if key in _ready:
        return
    app.db.execute(c, 'CREATE TABLE IF NOT EXISTS hmay_notices (id TEXT PRIMARY KEY, title TEXT NOT NULL, body TEXT NOT NULL, link TEXT NOT NULL, '
                      'kind TEXT NOT NULL, start_day TEXT NOT NULL, end_day TEXT NOT NULL, allow_hide INTEGER NOT NULL, scope TEXT NOT NULL, '
                      'targets TEXT NOT NULL, active INTEGER NOT NULL, created_by TEXT NOT NULL, created_at TEXT NOT NULL, updated_at TEXT NOT NULL)')
    app.db.execute(c, 'CREATE TABLE IF NOT EXISTS hmay_notice_reads (notice_id TEXT NOT NULL, user_id TEXT NOT NULL, views INTEGER NOT NULL, '
                      'first_seen TEXT NOT NULL, last_seen TEXT NOT NULL, read_at TEXT NOT NULL, hidden INTEGER NOT NULL, PRIMARY KEY(notice_id, user_id))')
    _ready.add(key)


# ---------- aluno ----------
def _for_student(app, c, user):
    """Avisos que valem hoje para este aluno, com o que ele já respondeu."""
    if user.get('role') not in ('aluno', 'user'):
        return []
    schema(app, c)
    today, belongs = P.today(), ACT.audience_matcher(app, c, user['id'])
    reads = {r['notice_id']: r for r in app.db.execute(c, 'SELECT * FROM hmay_notice_reads WHERE user_id=?', (user['id'],)).fetchall()}
    rows = app.db.execute(c, "SELECT * FROM hmay_notices WHERE active=1 AND start_day<=? AND (end_day='' OR end_day>=?) ORDER BY start_day,created_at",
                          (today, today)).fetchall()
    return [(r, reads.get(r['id'])) for r in rows if belongs(r)]


def _pending(row, read):
    if not read:
        return True
    return not read['hidden'] if row['kind'] == 'lembrete' else not read['read_at']


def mine(app, c, user):
    names = ACT._names(app, c)
    return {'items': [{'id': r['id'], 'title': r['title'], 'body': r['body'], 'link': r['link'], 'kind': r['kind'], 'end': r['end_day'],
                       'allowHide': bool(r['allow_hide']), 'by': names.get(r['created_by'], 'Coordenação')}
                      for r, read in _for_student(app, c, user) if _pending(r, read)]}


def answer(app, c, user, data):
    """seen: a janela abriu. read: confirmou a leitura ou deu ciência. hide: confirmou e não quer ver de novo (só lembrete)."""
    notice_id, action = str(data.get('id') or ''), str(data.get('action') or '')
    if action not in ('seen', 'read', 'hide'):
        raise ValueError('Resposta inválida.')
    row = next((r for r, _ in _for_student(app, c, user) if r['id'] == notice_id), None)
    if row is None:
        raise ValueError('Este aviso não está mais disponível.')
    if action == 'hide' and (row['kind'] != 'lembrete' or not row['allow_hide']):
        raise ValueError('Este aviso continua aparecendo durante o período.')
    now = P.now().isoformat()
    app.db.execute(c, "INSERT INTO hmay_notice_reads(notice_id,user_id,views,first_seen,last_seen,read_at,hidden) VALUES (?,?,0,?,?,'',0) "
                      'ON CONFLICT(notice_id,user_id) DO NOTHING', (notice_id, user['id'], now, now))
    if action == 'seen':
        app.db.execute(c, 'UPDATE hmay_notice_reads SET views=views+1,last_seen=? WHERE notice_id=? AND user_id=?', (now, notice_id, user['id']))
    else:
        app.db.execute(c, "UPDATE hmay_notice_reads SET read_at=CASE WHEN read_at='' THEN ? ELSE read_at END WHERE notice_id=? AND user_id=?",
                       (now, notice_id, user['id']))
        if action == 'hide':
            app.db.execute(c, 'UPDATE hmay_notice_reads SET hidden=1 WHERE notice_id=? AND user_id=?', (notice_id, user['id']))
    return {'ok': True}


# ---------- gestão ----------
def clean(app, c, data):
    title, body = ACT._text(data.get('title'), 120), ACT._text(data.get('body'), 3000, True)
    if not title or not body:
        raise ValueError('Informe o título e a mensagem.')
    kind = str(data.get('kind') or '')
    if kind not in KINDS:
        raise ValueError('Escolha o tipo do aviso.')
    start, end = str(data.get('start') or P.today()), str(data.get('end') or '')
    P.date(start)
    if end:
        P.date(end)
        if end < start:
            raise ValueError('O fim do período precisa ser igual ou depois do início.')
        if end > P.add(start, 366):
            raise ValueError('O período pode ter até um ano.')
    elif kind != 'comunicado':
        raise ValueError('Informe até quando o aviso fica abrindo.')
    scope, targets = ACT.clean_audience(app, c, data)
    return {'title': title, 'body': body, 'link': ACT._link(data.get('link')), 'kind': kind, 'start_day': start, 'end_day': end,
            'allow_hide': 1 if kind == 'lembrete' and data.get('allowHide') is not False else 0, 'scope': scope, 'targets': targets}


def _recipients(row, options):
    targets = ACT._targets(row)
    if row['scope'] == 'all':
        return options['students']
    if row['scope'] == 'class':
        names = {x.get('name') for x in targets}
        return [s for s in options['students'] if names & set(s['classes'])]
    ids = {x.get('id') for x in targets}
    return [s for s in options['students'] if s['id'] in ids]


def _status(row):
    today = P.today()
    if not row['active'] or (row['end_day'] and row['end_day'] < today):
        return 'ended'
    return 'scheduled' if row['start_day'] > today else 'active'


def listing(app, c, user):
    ACT._require_manager(user)
    schema(app, c)
    options, names, reads = ACT._options(app, c), ACT._names(app, c), {}
    for r in app.db.execute(c, 'SELECT notice_id,user_id,read_at FROM hmay_notice_reads').fetchall():
        reads.setdefault(r['notice_id'], {})[r['user_id']] = bool(r['read_at'])
    out = []
    for r in app.db.execute(c, 'SELECT * FROM hmay_notices ORDER BY created_at DESC LIMIT 300').fetchall():
        ids, seen = [s['id'] for s in _recipients(r, options)], reads.get(r['id'], {})
        out.append({'id': r['id'], 'title': r['title'], 'body': r['body'], 'link': r['link'], 'kind': r['kind'], 'start': r['start_day'], 'end': r['end_day'],
                    'allowHide': bool(r['allow_hide']), 'scope': r['scope'], 'targets': ACT._targets(r), 'by': names.get(r['created_by'], 'Coordenação'),
                    'status': _status(r), 'total': len(ids), 'seen': sum(i in seen for i in ids), 'read': sum(seen.get(i, False) for i in ids)})
    return {'rows': out, **options, 'today': P.today()}


def save(app, c, user, data):
    ACT._require_manager(user)
    schema(app, c)
    row, stamp, row_id = clean(app, c, data), P.now().isoformat(), str(data.get('id') or '')
    fields = ('title', 'body', 'link', 'kind', 'start_day', 'end_day', 'allow_hide', 'scope', 'targets')
    if row_id:
        if not app.db.execute(c, 'SELECT id FROM hmay_notices WHERE id=?', (row_id,)).fetchone():
            raise ValueError('Aviso não encontrado.')
        app.db.execute(c, 'UPDATE hmay_notices SET ' + ','.join(f + '=?' for f in fields) + ',active=1,updated_at=? WHERE id=?',
                       tuple(row[f] for f in fields) + (stamp, row_id))
        if data.get('resend') is True:
            app.db.execute(c, 'DELETE FROM hmay_notice_reads WHERE notice_id=?', (row_id,))
    else:
        if app.db.execute(c, 'SELECT COUNT(*) AS n FROM hmay_notices').fetchone()['n'] >= MAX_ROWS:
            raise ValueError('Limite de avisos atingido. Apague os antigos.')
        row_id = P.uid()
        app.db.execute(c, 'INSERT INTO hmay_notices(id,' + ','.join(fields) + ',active,created_by,created_at,updated_at) VALUES ('
                       + ','.join('?' * (len(fields) + 5)) + ')', (row_id,) + tuple(row[f] for f in fields) + (1, user['id'], stamp, stamp))
    app.event(c, user, user['id'], 'notice_saved')
    return {'ok': True, 'id': row_id, **listing(app, c, user)}


def _existing(app, c, data):
    schema(app, c)
    row = app.db.execute(c, 'SELECT * FROM hmay_notices WHERE id=?', (str(data.get('id') or ''),)).fetchone()
    if not row:
        raise ValueError('Aviso não encontrado.')
    return row


def end(app, c, user, data):
    """Para de abrir para os alunos, mas mantém o registro de quem leu."""
    ACT._require_manager(user)
    row = _existing(app, c, data)
    app.db.execute(c, 'UPDATE hmay_notices SET active=0,updated_at=? WHERE id=?', (P.now().isoformat(), row['id']))
    app.event(c, user, user['id'], 'notice_ended')
    return {'ok': True, **listing(app, c, user)}


def delete(app, c, user, data):
    ACT._require_manager(user)
    row = _existing(app, c, data)
    app.db.execute(c, 'DELETE FROM hmay_notice_reads WHERE notice_id=?', (row['id'],))
    app.db.execute(c, 'DELETE FROM hmay_notices WHERE id=?', (row['id'],))
    app.event(c, user, user['id'], 'notice_deleted')
    return {'ok': True, **listing(app, c, user)}


def receipts(app, c, user, data):
    ACT._require_manager(user)
    row = _existing(app, c, data)
    reads = {r['user_id']: r for r in app.db.execute(c, 'SELECT * FROM hmay_notice_reads WHERE notice_id=?', (row['id'],)).fetchall()}
    out = []
    for s in _recipients(row, ACT._options(app, c)):
        r = reads.get(s['id'])
        out.append({'name': s['name'], 'classes': s['classes'], 'views': r['views'] if r else 0, 'firstSeen': r['first_seen'] if r else '',
                    'readAt': r['read_at'] if r else '', 'hidden': bool(r and r['hidden'])})
    out.sort(key=lambda x: (bool(x['readAt']), x['name'].lower()))
    return {'title': row['title'], 'kind': row['kind'], 'rows': out}


def route(app, c, user, path, method, data):
    if method != 'POST':
        raise ValueError('Use POST.')
    if path == '/api/notices/mine':
        return mine(app, c, user)
    actions = {'answer': answer, 'save': save, 'end': end, 'delete': delete, 'receipts': receipts}
    name = path.rsplit('/', 1)[-1]
    if path == '/api/notices/list':
        return listing(app, c, user)
    if path == '/api/notices/' + name and name in actions:
        return actions[name](app, c, user, data)
    raise ValueError('Ação de avisos desconhecida.')
