"""Atividades indicadas pela coordenação e pelo Master (v3.38.0).

Uma atividade tem data, horário, descrição e link opcional, e vale para todos os alunos, para turmas
ou para alunos escolhidos. Pode repetir toda semana até uma data. No Quadro semanal do aluno o horário
ganha um sinal que abre os detalhes. É uma indicação: não ocupa o horário nem muda o cronograma.
"""
import json
import re

import planner as P

MAX_ROWS = 3000
_HHMM = re.compile(r'^([01]\d|2[0-3]):[0-5]\d$')
_LINK = re.compile(r'^https?://[^\s<>"\']+$', re.I)
_ready = set()


def _db_key(app):
    return str(getattr(app.db, 'local_path', None) or getattr(app.db, 'url', '') or id(app.db))


def schema(app, c):
    key = _db_key(app)
    if key in _ready:
        return
    app.db.execute(c, 'CREATE TABLE IF NOT EXISTS hmay_indicated_activities (id TEXT PRIMARY KEY, title TEXT NOT NULL, details TEXT NOT NULL, '
                      'discipline TEXT NOT NULL, link TEXT NOT NULL, day TEXT NOT NULL, start_at TEXT NOT NULL, end_at TEXT NOT NULL, '
                      'repeat_until TEXT NOT NULL, scope TEXT NOT NULL, targets TEXT NOT NULL, created_by TEXT NOT NULL, '
                      'created_at TEXT NOT NULL, updated_at TEXT NOT NULL)')
    app.db.execute(c, 'CREATE INDEX IF NOT EXISTS hmay_indicated_activities_day ON hmay_indicated_activities(day)')
    _ready.add(key)


def _require_manager(user):
    if user.get('role') not in ('master', 'coordenador'):
        raise PermissionError('Área reservada à coordenação e ao Master.')


def _text(value, limit, multiline=False):
    raw = str(value if value is not None else '').replace('\r\n', '\n').strip()
    if not multiline:
        raw = re.sub(r'\s+', ' ', raw)
    if len(raw) > limit:
        raise ValueError(f'Texto muito longo (até {limit} caracteres).')
    return raw


def _targets(row):
    try:
        value = json.loads(row['targets'] or '[]')
    except (TypeError, ValueError):
        return []
    return [x for x in value if isinstance(x, dict)] if isinstance(value, list) else []


def _options(app, c):
    """Turmas e alunos do ano letivo vigente, para escolher quem recebe."""
    import school_year as SY
    import webapp as W
    links = W._student_class_links(app, c)
    students = [{'id': uid, 'name': name, 'classes': sorted(x['name'] for x in (links.get(uid) or {}).values())}
                for uid, (name, _login) in SY.students_in_year(app, c, SY.current_year(app, c)).items()]
    students.sort(key=lambda x: x['name'].lower())
    classes = {}
    for uid_links in links.values():
        for norm, item in uid_links.items():
            classes.setdefault(norm, {'id': item['id'], 'name': item['name']})
    return {'students': students, 'classes': sorted(classes.values(), key=lambda x: x['name'].lower())}


def _link(value):
    link = _text(value, 500)
    if link and not _LINK.match(link):
        raise ValueError('O link precisa começar com http:// ou https://.')
    return link


def clean_audience(app, c, data):
    """(scope, targets em JSON): todos, turmas, alunos escolhidos ou, desde a v3.41.0, uma mistura
    de turmas inteiras e alunos avulsos (scope "mix", alvos "c:<turma>" e "s:<aluno>")."""
    scope = str(data.get('scope') or '')
    if scope not in ('all', 'class', 'student', 'mix'):
        raise ValueError('Escolha para quem é.')
    targets = []
    if scope == 'mix':
        wanted = [str(x) for x in data.get('targets')] if isinstance(data.get('targets'), list) else []
        options = _options(app, c)
        known = {'c': {x['id']: x['name'] for x in options['classes']}, 's': {x['id']: x['name'] for x in options['students']}}
        for raw in dict.fromkeys(wanted):
            kind, _, ident = raw.partition(':')
            if kind in known and ident in known[kind]:
                targets.append({'id': ident, 'name': known[kind][ident], 'kind': 'class' if kind == 'c' else 'student'})
        if not targets:
            raise ValueError('Escolha pelo menos uma turma ou um aluno.')
    elif scope != 'all':
        wanted = [str(x) for x in data.get('targets')] if isinstance(data.get('targets'), list) else []
        options = _options(app, c)
        known = {x['id']: x['name'] for x in options['classes' if scope == 'class' else 'students']}
        targets = [{'id': x, 'name': known[x]} for x in dict.fromkeys(wanted) if x in known]
        if not targets:
            raise ValueError('Escolha pelo menos uma turma.' if scope == 'class' else 'Escolha pelo menos um aluno.')
    return scope, json.dumps(targets, ensure_ascii=False, separators=(',', ':'))


def audience_matcher(app, c, user_id):
    """Função que diz se uma linha (scope, targets) é para este aluno."""
    import webapp as W
    mine = W._student_class_links(app, c).get(user_id) or {}
    ids, names = {x['id'] for x in mine.values()}, {x['name'] for x in mine.values()}

    def belongs(row):
        if row['scope'] == 'all':
            return True
        targets = _targets(row)
        if row['scope'] == 'student':
            return any(x.get('id') == user_id for x in targets)
        if row['scope'] == 'mix':
            return any(x.get('id') == user_id if x.get('kind') == 'student' else (x.get('id') in ids or x.get('name') in names) for x in targets)
        return any(x.get('id') in ids or x.get('name') in names for x in targets)
    return belongs


def clean(app, c, data):
    title = _text(data.get('title'), 120)
    if not title:
        raise ValueError('Informe o nome da atividade.')
    day = str(data.get('day') or '')
    P.date(day)
    start, end = str(data.get('start') or ''), str(data.get('end') or '')
    if not _HHMM.match(start) or not _HHMM.match(end) or end <= start:
        raise ValueError('Informe o início e o fim; o fim precisa ser depois do início.')
    until = str(data.get('until') or '')
    if until:
        P.date(until)
        if until <= day:
            raise ValueError('A repetição precisa terminar depois da primeira data.')
        if until > P.add(day, 366):
            raise ValueError('A repetição pode ir até um ano depois da primeira data.')
    link = _link(data.get('link'))
    scope, targets = clean_audience(app, c, data)
    return {'title': title, 'details': _text(data.get('details'), 20000, True), 'discipline': _text(data.get('discipline'), 80), 'link': link,
            'day': day, 'start_at': start, 'end_at': end, 'repeat_until': until, 'scope': scope, 'targets': targets}


def _names(app, c):
    return {r['id']: r['name'] for r in app.db.execute(c, "SELECT id,name FROM hmay_users WHERE role IN ('master','coordenador')").fetchall()}


def _public(row, names):
    return {'id': row['id'], 'title': row['title'], 'details': row['details'], 'discipline': row['discipline'], 'link': row['link'],
            'day': row['day'], 'start': row['start_at'], 'end': row['end_at'], 'until': row['repeat_until'], 'by': names.get(row['created_by'], 'Coordenação')}


def listing(app, c, user):
    _require_manager(user)
    schema(app, c)
    names, since = _names(app, c), P.add(P.today(), -60)
    rows = app.db.execute(c, 'SELECT * FROM hmay_indicated_activities WHERE day>=? OR repeat_until>=? ORDER BY day DESC,start_at LIMIT 1000',
                          (since, since)).fetchall()
    return {'rows': [{**_public(r, names), 'scope': r['scope'], 'targets': _targets(r)} for r in rows], **_options(app, c), 'today': P.today()}


def save(app, c, user, data):
    _require_manager(user)
    schema(app, c)
    row, stamp, row_id = clean(app, c, data), P.now().isoformat(), str(data.get('id') or '')
    fields = ('title', 'details', 'discipline', 'link', 'day', 'start_at', 'end_at', 'repeat_until', 'scope', 'targets')
    if row_id:
        if not app.db.execute(c, 'SELECT id FROM hmay_indicated_activities WHERE id=?', (row_id,)).fetchone():
            raise ValueError('Atividade não encontrada.')
        app.db.execute(c, 'UPDATE hmay_indicated_activities SET ' + ','.join(f + '=?' for f in fields) + ',updated_at=? WHERE id=?',
                       tuple(row[f] for f in fields) + (stamp, row_id))
    else:
        if app.db.execute(c, 'SELECT COUNT(*) AS n FROM hmay_indicated_activities').fetchone()['n'] >= MAX_ROWS:
            raise ValueError('Limite de atividades atingido. Apague as antigas.')
        row_id = P.uid()
        app.db.execute(c, 'INSERT INTO hmay_indicated_activities(id,' + ','.join(fields) + ',created_by,created_at,updated_at) VALUES ('
                       + ','.join('?' * (len(fields) + 4)) + ')', (row_id,) + tuple(row[f] for f in fields) + (user['id'], stamp, stamp))
    app.event(c, user, user['id'], 'indicated_activity_saved')
    return {'ok': True, 'id': row_id, **listing(app, c, user)}


def delete(app, c, user, data):
    _require_manager(user)
    schema(app, c)
    row_id = str(data.get('id') or '')
    if not app.db.execute(c, 'SELECT id FROM hmay_indicated_activities WHERE id=?', (row_id,)).fetchone():
        raise ValueError('Atividade não encontrada.')
    app.db.execute(c, 'DELETE FROM hmay_indicated_activities WHERE id=?', (row_id,))
    app.event(c, user, user['id'], 'indicated_activity_deleted')
    return {'ok': True, **listing(app, c, user)}


def week(app, c, user, data):
    """Atividades da semana para um aluno: só as que são para ele."""
    target = str(data.get('user') or user['id'])
    app.require_target(user, target, c)
    schema(app, c)
    start = P.week(str(data.get('week') or P.today()))
    end = P.add(start, 6)
    who = app.db.execute(c, 'SELECT role FROM hmay_users WHERE id=?', (target,)).fetchone()
    if not who or who['role'] not in ('aluno', 'user'):
        return {'week': start, 'items': []}
    belongs, names, items = audience_matcher(app, c, target), _names(app, c), []
    for r in app.db.execute(c, "SELECT * FROM hmay_indicated_activities WHERE day<=? AND (day>=? OR repeat_until>=?)", (end, start, start)).fetchall():
        if not belongs(r):
            continue
        for i in range(7):
            d = P.add(start, i)
            repeats = r['repeat_until'] and r['day'] < d <= r['repeat_until'] and P.date(d).weekday() == P.date(r['day']).weekday()
            if d == r['day'] or repeats:
                items.append({**_public(r, names), 'date': d, 'startMin': P.minute(r['start_at']), 'endMin': P.minute(r['end_at'])})
    items.sort(key=lambda x: (x['date'], x['startMin']))
    return {'week': start, 'items': items}


def route(app, c, user, path, method, data):
    if method != 'POST':
        raise ValueError('Use POST.')
    if path == '/api/activities/week':
        return week(app, c, user, data)
    if path == '/api/activities/list':
        return listing(app, c, user)
    if path == '/api/activities/save':
        return save(app, c, user, data)
    if path == '/api/activities/delete':
        return delete(app, c, user, data)
    raise ValueError('Ação de atividades desconhecida.')
