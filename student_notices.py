"""Avisos em pop-up da coordenação e do Master para os alunos (v3.39.0).

- comunicado: abre até o aluno confirmar a leitura; depois não volta.
- lembrete: abre a cada acesso durante o período. O aluno confirma a leitura e, se a gestão permitir,
  escolhe não ver de novo.
- ciencia: abre a cada acesso durante o período até o aluno clicar em "Estou ciente".
- inscricao (v3.40.0): a gestão manda uma atividade com datas e horários; o aluno escolhe um e ele entra
  na rotina daquele dia (exceptions com "enrollment"). Se já houver um compromisso, o aluno decide.
A gestão acompanha quem abriu e quem confirmou.
"""
import json

import indicated_activities as ACT
import planner as P

KINDS = ('comunicado', 'lembrete', 'ciencia', 'inscricao')
MAX_OPTIONS = 60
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
    app.db.execute(c, 'CREATE TABLE IF NOT EXISTS hmay_notice_options (id TEXT PRIMARY KEY, notice_id TEXT NOT NULL, day TEXT NOT NULL, '
                      'start_at TEXT NOT NULL, end_at TEXT NOT NULL, place TEXT NOT NULL)')
    # source: de onde veio a inscrição. Hoje só "app"; o aplicativo de inscrição poderá gravar aqui pela mesma função enroll().
    app.db.execute(c, 'CREATE TABLE IF NOT EXISTS hmay_notice_enrollments (notice_id TEXT NOT NULL, user_id TEXT NOT NULL, option_id TEXT NOT NULL, '
                      'source TEXT NOT NULL, created_at TEXT NOT NULL, updated_at TEXT NOT NULL, PRIMARY KEY(notice_id, user_id))')
    _ready.add(key)


# ---------- inscrição ----------
def _options_of(app, c, notice_id):
    return [{'id': r['id'], 'day': r['day'], 'start': r['start_at'], 'end': r['end_at'], 'place': r['place']}
            for r in app.db.execute(c, 'SELECT * FROM hmay_notice_options WHERE notice_id=? ORDER BY day,start_at,end_at', (notice_id,)).fetchall()]


def _future(option):
    return (option['day'], option['start']) > (P.today(), P.now().strftime('%H:%M'))


def _enrollment(app, c, notice_id, user_id):
    return app.db.execute(c, 'SELECT * FROM hmay_notice_enrollments WHERE notice_id=? AND user_id=?', (notice_id, user_id)).fetchone()


def _change_profile(app, c, user_id, change):
    """Altera a rotina do aluno e grava uma nova versão. change(perfil) devolve o resultado e muda o perfil no lugar; None não grava."""
    row = app.db.execute(c, 'SELECT profile FROM hmay_state WHERE user_id=?' + ('' if app.db.local_path else ' FOR UPDATE'), (user_id,)).fetchone()
    if not row:
        raise ValueError('Planejamento do aluno não encontrado.')
    profile = json.loads(row['profile'])
    result = change(profile)
    if result is not None:
        P.validate(profile)
        app.db.execute(c, 'UPDATE hmay_state SET profile=?,version=version+1,updated_at=? WHERE user_id=?',
                       (json.dumps(profile, ensure_ascii=False, separators=(',', ':')), P.now().isoformat(), user_id))
    return result


def _conflicts(profile, option):
    """Compromissos do aluno no mesmo horário: os da rotina, outra inscrição ou um estudo fixado por ele."""
    start, end = P.minute(option['start']), P.minute(option['end'])
    out = [{'title': x['title'], 'start': P.hm(x['start']), 'end': P.hm(min(x['end'], 1439)), 'enrolled': bool(x.get('enrollment'))}
           for x in P.fixed_on(profile, option['day']) if x['start'] < end and x['end'] > start]
    out += [{'title': x['title'], 'start': P.hm(x['start']), 'end': P.hm(x['end']), 'enrolled': False} for x in profile['sessions']
            if x['date'] == option['day'] and x['status'] == 'planned' and x.get('locked') and x['start'] < end and x['end'] > start]
    return out


def enroll(app, c, user_id, notice, option, override=False, source='app'):
    """Põe a atividade na rotina do aluno. Sem override, um compromisso no mesmo horário volta em "conflicts" e nada é gravado."""
    def change(p):
        p['exceptions'] = [x for x in p['exceptions'] if x.get('enrollment') != notice['id']]
        conflicts = _conflicts(p, option)
        blocked = any(x['enrolled'] for x in conflicts)
        if conflicts and (blocked or not override):
            found.update(conflicts=conflicts, blocked=blocked)
            return None
        start, end = P.minute(option['start']), P.minute(option['end'])
        p['exceptions'].append(dict(id=P.uid(), date=option['day'], start=option['start'], end=option['end'], title=notice['title'],
                                    enrollment=notice['id'], place=option['place']))
        before = len(p['sessions'])
        p['sessions'] = [x for x in p['sessions'] if not (x['date'] == option['day'] and x['status'] == 'planned' and x['start'] < end and x['end'] > start)]
        if p.get('planMeta'):
            p['planMeta']['dirty'] = True
        P.audit(p, 'enrollment', f"Inscrição: {notice['title']} em {option['day']}, {option['start']}–{option['end']}.")
        return {'moved': before - len(p['sessions'])}
    found = {}
    result = _change_profile(app, c, user_id, change)
    if result is None:
        return {'ok': False, **found}
    now = P.now().isoformat()
    app.db.execute(c, 'INSERT INTO hmay_notice_enrollments(notice_id,user_id,option_id,source,created_at,updated_at) VALUES (?,?,?,?,?,?) '
                      'ON CONFLICT(notice_id,user_id) DO UPDATE SET option_id=excluded.option_id,source=excluded.source,updated_at=excluded.updated_at',
                   (notice['id'], user_id, option['id'], source, now, now))
    return {'ok': True, 'option': option, **result}


def _leave_routine(app, c, user_id, notice_id, only_future=False):
    def change(p):
        keep = [x for x in p['exceptions'] if x.get('enrollment') != notice_id or (only_future and x['date'] < P.today())]
        if len(keep) == len(p['exceptions']):
            return None
        p['exceptions'] = keep
        if p.get('planMeta'):
            p['planMeta']['dirty'] = True
        P.audit(p, 'enrollment', 'Inscrição retirada da rotina.')
        return True
    _change_profile(app, c, user_id, change)


def enrollment_detail(app, c, user, data):
    """A atividade escolhida, aberta a partir do Quadro, com as outras datas enquanto a inscrição estiver aberta."""
    target, notice_id = str(data.get('user') or user['id']), str(data.get('id') or '')
    app.require_target(user, target, c)
    schema(app, c)
    row, chosen = app.db.execute(c, 'SELECT * FROM hmay_notices WHERE id=?', (notice_id,)).fetchone(), _enrollment(app, c, notice_id, target)
    if not row or not chosen:
        raise ValueError('Esta inscrição não está mais disponível.')
    options = _options_of(app, c, notice_id)
    current = next((o for o in options if o['id'] == chosen['option_id']), None)
    is_open = target == user['id'] and any(r['id'] == notice_id for r, _ in _for_student(app, c, user)) and bool(current) and _future(current)
    return {'id': notice_id, 'title': row['title'], 'body': row['body'], 'link': row['link'], 'kind': 'inscricao', 'end': row['end_day'],
            'by': ACT._names(app, c).get(row['created_by'], 'Coordenação'), 'current': chosen['option_id'],
            'options': [o for o in options if _future(o)] if is_open else [], 'canChange': is_open}


def _clean_options(app, c, data, notice_id):
    raw = data.get('options') if isinstance(data.get('options'), list) else []
    if not 1 <= len(raw) <= MAX_OPTIONS:
        raise ValueError(f'Informe de 1 a {MAX_OPTIONS} datas para a atividade.')
    old = {o['id']: o for o in _options_of(app, c, notice_id)} if notice_id else {}
    out, seen = [], set()
    for x in raw:
        if not isinstance(x, dict):
            raise ValueError('Data inválida.')
        o = {'id': x.get('id') if x.get('id') in old else P.uid(), 'day': str(x.get('day') or ''), 'start': str(x.get('start') or ''),
             'end': str(x.get('end') or ''), 'place': ACT._text(x.get('place'), 120)}
        P.date(o['day'])
        if not ACT._HHMM.match(o['start']) or not ACT._HHMM.match(o['end']) or o['end'] <= o['start']:
            raise ValueError('Em cada data, informe o início e o fim; o fim precisa ser depois do início.')
        if o['id'] not in old and not _future(o):
            raise ValueError('As datas novas precisam ser futuras.')
        key = (o['day'], o['start'], o['end'], o['place'])
        if key in seen:
            raise ValueError('Há datas repetidas.')
        seen.add(key)
        out.append(o)
    if notice_id:
        taken = {r['option_id'] for r in app.db.execute(c, 'SELECT option_id FROM hmay_notice_enrollments WHERE notice_id=?', (notice_id,)).fetchall()}
        kept = {o['id']: o for o in out}
        for option_id in taken:
            if kept.get(option_id) != old.get(option_id):
                raise ValueError('Já há alunos que marcaram uma das datas que você mudou ou tirou. Mantenha essa data e acrescente outra, ou tire o dia desses alunos em "Quem informou o dia".')
    return out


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
    names, items = ACT._names(app, c), []
    for r, read in _for_student(app, c, user):
        item = {'id': r['id'], 'title': r['title'], 'body': r['body'], 'link': r['link'], 'kind': r['kind'], 'end': r['end_day'],
                'allowHide': bool(r['allow_hide']), 'by': names.get(r['created_by'], 'Coordenação')}
        if r['kind'] == 'inscricao':
            item['options'] = [o for o in _options_of(app, c, r['id']) if _future(o)]
            # v3.44.0: quem respondeu "Não, não vou fazer" não vê mais esta inscrição.
            if read and read['hidden']:
                continue
            if item['options'] and not _enrollment(app, c, r['id'], user['id']):
                items.append(item)
        elif _pending(r, read):
            items.append(item)
    return {'items': items}


def answer(app, c, user, data):
    """seen: a janela abriu. read: confirmou a leitura ou deu ciência. hide: confirmou e não quer ver de novo (só lembrete).
    enroll: escolheu uma data da inscrição. decline (v3.44.0): na inscrição, "Não, não vou fazer"; o aviso não volta."""
    notice_id, action = str(data.get('id') or ''), str(data.get('action') or '')
    if action not in ('seen', 'read', 'hide', 'enroll', 'decline'):
        raise ValueError('Resposta inválida.')
    row = next((r for r, _ in _for_student(app, c, user) if r['id'] == notice_id), None)
    if row is None:
        raise ValueError('Este aviso não está mais disponível.')
    if action == 'hide' and (row['kind'] != 'lembrete' or not row['allow_hide']):
        raise ValueError('Este aviso continua aparecendo durante o período.')
    if (action in ('enroll', 'decline')) != (row['kind'] == 'inscricao') and action != 'seen':
        raise ValueError('Escolha uma das datas para marcar no calendário.' if row['kind'] == 'inscricao' else 'Resposta inválida.')
    result = {'ok': True}
    if action == 'enroll':
        option = next((o for o in _options_of(app, c, notice_id) if o['id'] == data.get('option') and _future(o)), None)
        if option is None:
            raise ValueError('Essa data não está mais disponível. Escolha outra.')
        result = enroll(app, c, user['id'], row, option, data.get('override') is True)
        if not result['ok']:
            return result
        app.event(c, user, user['id'], 'notice_enrolled')
    now = P.now().isoformat()
    app.db.execute(c, "INSERT INTO hmay_notice_reads(notice_id,user_id,views,first_seen,last_seen,read_at,hidden) VALUES (?,?,0,?,?,'',0) "
                      'ON CONFLICT(notice_id,user_id) DO NOTHING', (notice_id, user['id'], now, now))
    if action == 'seen':
        app.db.execute(c, 'UPDATE hmay_notice_reads SET views=views+1,last_seen=? WHERE notice_id=? AND user_id=?', (now, notice_id, user['id']))
    else:
        app.db.execute(c, "UPDATE hmay_notice_reads SET read_at=CASE WHEN read_at='' THEN ? ELSE read_at END WHERE notice_id=? AND user_id=?",
                       (now, notice_id, user['id']))
        if action in ('hide', 'decline'):
            app.db.execute(c, 'UPDATE hmay_notice_reads SET hidden=1 WHERE notice_id=? AND user_id=?', (notice_id, user['id']))
    return result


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
    if row['scope'] == 'mix':
        names = {x.get('name') for x in targets if x.get('kind') == 'class'}
        ids = {x.get('id') for x in targets if x.get('kind') == 'student'}
        return [s for s in options['students'] if s['id'] in ids or names & set(s['classes'])]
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
    enrolled = {}
    for r in app.db.execute(c, 'SELECT notice_id,user_id,option_id FROM hmay_notice_enrollments').fetchall():
        enrolled.setdefault(r['notice_id'], {})[r['user_id']] = r['option_id']
    out = []
    for r in app.db.execute(c, 'SELECT * FROM hmay_notices ORDER BY created_at DESC LIMIT 300').fetchall():
        ids, seen, chosen = [s['id'] for s in _recipients(r, options)], reads.get(r['id'], {}), enrolled.get(r['id'], {})
        dates = [{**o, 'count': sum(x == o['id'] for x in chosen.values())} for o in _options_of(app, c, r['id'])] if r['kind'] == 'inscricao' else []
        out.append({'id': r['id'], 'title': r['title'], 'body': r['body'], 'link': r['link'], 'kind': r['kind'], 'start': r['start_day'], 'end': r['end_day'],
                    'allowHide': bool(r['allow_hide']), 'scope': r['scope'], 'targets': ACT._targets(r), 'by': names.get(r['created_by'], 'Coordenação'),
                    'status': _status(r), 'total': len(ids), 'seen': sum(i in seen for i in ids),
                    'read': sum(i in chosen for i in ids) if r['kind'] == 'inscricao' else sum(seen.get(i, False) for i in ids), 'options': dates})
    return {'rows': out, **options, 'today': P.today()}


def save(app, c, user, data):
    ACT._require_manager(user)
    schema(app, c)
    row, stamp, row_id = clean(app, c, data), P.now().isoformat(), str(data.get('id') or '')
    dates = _clean_options(app, c, data, row_id) if row['kind'] == 'inscricao' else []
    fields = ('title', 'body', 'link', 'kind', 'start_day', 'end_day', 'allow_hide', 'scope', 'targets')
    if row_id:
        before = _existing(app, c, data)
        people = [r['user_id'] for r in app.db.execute(c, 'SELECT user_id FROM hmay_notice_enrollments WHERE notice_id=?', (row_id,)).fetchall()]
        if people and row['kind'] != 'inscricao':
            raise ValueError('Já há alunos que marcaram um dia nesta atividade; o tipo não pode mudar.')
        if people and before['title'] != row['title']:
            for user_id in people:
                _rename(app, c, user_id, row_id, row['title'])
        app.db.execute(c, 'UPDATE hmay_notices SET ' + ','.join(f + '=?' for f in fields) + ',active=1,updated_at=? WHERE id=?',
                       tuple(row[f] for f in fields) + (stamp, row_id))
        if data.get('resend') is True and row['kind'] != 'inscricao':
            app.db.execute(c, 'DELETE FROM hmay_notice_reads WHERE notice_id=?', (row_id,))
    else:
        if app.db.execute(c, 'SELECT COUNT(*) AS n FROM hmay_notices').fetchone()['n'] >= MAX_ROWS:
            raise ValueError('Limite de avisos atingido. Apague os antigos.')
        row_id = P.uid()
        app.db.execute(c, 'INSERT INTO hmay_notices(id,' + ','.join(fields) + ',active,created_by,created_at,updated_at) VALUES ('
                       + ','.join('?' * (len(fields) + 5)) + ')', (row_id,) + tuple(row[f] for f in fields) + (1, user['id'], stamp, stamp))
    app.db.execute(c, 'DELETE FROM hmay_notice_options WHERE notice_id=?', (row_id,))
    for o in dates:
        app.db.execute(c, 'INSERT INTO hmay_notice_options(id,notice_id,day,start_at,end_at,place) VALUES (?,?,?,?,?,?)',
                       (o['id'], row_id, o['day'], o['start'], o['end'], o['place']))
    app.event(c, user, user['id'], 'notice_saved')
    return {'ok': True, 'id': row_id, **listing(app, c, user)}


def _rename(app, c, user_id, notice_id, title):
    def change(p):
        for x in p['exceptions']:
            if x.get('enrollment') == notice_id:
                x['title'] = title
        return True
    _change_profile(app, c, user_id, change)


def cancel_enrollment(app, c, user, data):
    """A gestão cancela a inscrição de um aluno: sai da rotina dele e o aviso volta a abrir."""
    ACT._require_manager(user)
    row, target = _existing(app, c, data), str(data.get('user') or '')
    app.require_target(user, target, c)
    if not _enrollment(app, c, row['id'], target):
        raise ValueError('Este aluno não informou um dia.')
    _leave_routine(app, c, target, row['id'])
    app.db.execute(c, 'DELETE FROM hmay_notice_enrollments WHERE notice_id=? AND user_id=?', (row['id'], target))
    app.db.execute(c, "UPDATE hmay_notice_reads SET read_at='' WHERE notice_id=? AND user_id=?", (row['id'], target))
    app.event(c, user, target, 'notice_enrollment_canceled')
    return receipts(app, c, user, data)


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
    for r in app.db.execute(c, 'SELECT user_id FROM hmay_notice_enrollments WHERE notice_id=?', (row['id'],)).fetchall():
        _leave_routine(app, c, r['user_id'], row['id'], only_future=True)
    for table in ('hmay_notice_enrollments', 'hmay_notice_options'):
        app.db.execute(c, f'DELETE FROM {table} WHERE notice_id=?', (row['id'],))
    app.db.execute(c, 'DELETE FROM hmay_notice_reads WHERE notice_id=?', (row['id'],))
    app.db.execute(c, 'DELETE FROM hmay_notices WHERE id=?', (row['id'],))
    app.event(c, user, user['id'], 'notice_deleted')
    return {'ok': True, **listing(app, c, user)}


def receipts(app, c, user, data):
    ACT._require_manager(user)
    row = _existing(app, c, data)
    reads = {r['user_id']: r for r in app.db.execute(c, 'SELECT * FROM hmay_notice_reads WHERE notice_id=?', (row['id'],)).fetchall()}
    dates = {o['id']: o for o in _options_of(app, c, row['id'])}
    chosen = {r['user_id']: dates.get(r['option_id']) for r in app.db.execute(c, 'SELECT user_id,option_id FROM hmay_notice_enrollments WHERE notice_id=?', (row['id'],)).fetchall()}
    out = []
    for s in _recipients(row, ACT._options(app, c)):
        r = reads.get(s['id'])
        out.append({'id': s['id'], 'choice': chosen.get(s['id']), 'name': s['name'], 'classes': s['classes'], 'views': r['views'] if r else 0, 'firstSeen': r['first_seen'] if r else '',
                    'readAt': r['read_at'] if r else '', 'hidden': bool(r and r['hidden'])})
    out.sort(key=lambda x: (bool(x['readAt']), x['name'].lower()))
    return {'id': row['id'], 'title': row['title'], 'kind': row['kind'], 'rows': out}


def route(app, c, user, path, method, data):
    if method != 'POST':
        raise ValueError('Use POST.')
    if path == '/api/notices/mine':
        return mine(app, c, user)
    actions = {'answer': answer, 'save': save, 'end': end, 'delete': delete, 'receipts': receipts, 'enrollment': enrollment_detail,
               'cancel-enrollment': cancel_enrollment}
    name = path.rsplit('/', 1)[-1]
    if path == '/api/notices/list':
        return listing(app, c, user)
    if path == '/api/notices/' + name and name in actions:
        return actions[name](app, c, user, data)
    raise ValueError('Ação de avisos desconhecida.')
