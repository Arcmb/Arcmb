"""Registros de acesso e relatório de uso para a coordenação (v3.36.0).

- Cada login guarda a sessão: IP, aparelho, início e último sinal de uso.
- Enquanto a pessoa usa o site, o último sinal é atualizado (no máximo a cada 2 minutos por sessão)
  e o dia conta como dia de uso.
- Acesso simultâneo: duas sessões da mesma conta em uso ao mesmo tempo. Desde a v3.46.0 é registrado no momento em que
  acontece (hmay_access_overlaps): com "Manter conectado", celular e computador ficam com a sessão aberta por semanas,
  e comparar início e fim marcaria quase todo mundo.
- Só a coordenação e o Master veem. Registros com mais de 180 dias são apagados.
"""
import hashlib
import threading
import time
from datetime import timedelta

import planner as P

KEEP_DAYS = 180
TOUCH_SECONDS = 120
ONLINE_MINUTES = 10
SAME_TIME_MINUTES = 5
_ready = set()
_last_touch = {}
_lock = threading.Lock()


def _db_key(app):
    return str(getattr(app.db, 'local_path', None) or getattr(app.db, 'url', '') or id(app.db))


def schema(app, c):
    key = _db_key(app)
    if key in _ready:
        return
    app.db.execute(c, 'CREATE TABLE IF NOT EXISTS hmay_access_sessions (token_hash TEXT PRIMARY KEY, user_id TEXT NOT NULL, '
                      'ip TEXT NOT NULL, last_ip TEXT NOT NULL, agent TEXT NOT NULL, started_at TEXT NOT NULL, last_seen TEXT NOT NULL)')
    app.db.execute(c, 'CREATE INDEX IF NOT EXISTS hmay_access_sessions_user ON hmay_access_sessions(user_id, last_seen)')
    app.db.execute(c, 'CREATE TABLE IF NOT EXISTS hmay_access_days (user_id TEXT NOT NULL, day TEXT NOT NULL, hits INTEGER NOT NULL, '
                      'PRIMARY KEY(user_id, day))')
    app.db.execute(c, 'CREATE TABLE IF NOT EXISTS hmay_access_overlaps (first_hash TEXT NOT NULL, second_hash TEXT NOT NULL, day TEXT NOT NULL, '
                      'user_id TEXT NOT NULL, different_ip INTEGER NOT NULL, at TEXT NOT NULL, PRIMARY KEY(first_hash, second_hash, day))')
    _ready.add(key)


def client_ip(environ):
    """O mesmo critério do limite de tentativas de login: o último endereço do X-Forwarded-For."""
    forwarded = str(environ.get('HTTP_X_FORWARDED_FOR', '') or '')
    return (forwarded.split(',')[-1].strip() or str(environ.get('REMOTE_ADDR', '') or 'local'))[:64]


def device(agent):
    a = str(agent or '')
    system = ('Android' if 'Android' in a else 'iPhone' if 'iPhone' in a else 'iPad' if 'iPad' in a else
              'Windows' if 'Windows' in a else 'Mac' if 'Mac OS' in a or 'Macintosh' in a else 'Linux' if 'Linux' in a else 'Outro')
    browser = ('Edge' if 'Edg/' in a else 'Opera' if 'OPR/' in a else 'Chrome' if 'Chrome/' in a else
               'Firefox' if 'Firefox/' in a else 'Safari' if 'Safari/' in a else 'Navegador')
    return f'{browser} · {system}'


def _now():
    return P.now().replace(microsecond=0).isoformat()


def _upsert_day(app, c, user_id, day):
    app.db.execute(c, 'INSERT INTO hmay_access_days(user_id,day,hits) VALUES (?,?,1) '
                      'ON CONFLICT(user_id,day) DO UPDATE SET hits=hmay_access_days.hits+1', (user_id, day))


def _note_overlap(app, c, user_id, token_hash, ip):
    """Outra sessão aberta da mesma conta foi usada nos últimos minutos? Registra o par, uma vez por dia."""
    recent = (P.now() - timedelta(minutes=SAME_TIME_MINUTES)).isoformat()
    for r in app.db.execute(c, 'SELECT a.token_hash,a.last_ip FROM hmay_access_sessions a JOIN hmay_sessions s ON s.token_hash=a.token_hash '
                               'WHERE a.user_id=? AND a.token_hash<>? AND a.last_seen>=?', (user_id, token_hash, recent)).fetchall():
        first, second = sorted((token_hash, r['token_hash']))
        app.db.execute(c, 'INSERT INTO hmay_access_overlaps(first_hash,second_hash,day,user_id,different_ip,at) VALUES (?,?,?,?,?,?) '
                          'ON CONFLICT(first_hash,second_hash,day) DO NOTHING',
                       (first, second, P.today(), user_id, int(r['last_ip'] != ip), _now()))


def record_login(app, c, user, token_hash, environ):
    schema(app, c)
    now, ip, agent = _now(), client_ip(environ), str(environ.get('HTTP_USER_AGENT', '') or '')[:300]
    app.db.execute(c, 'INSERT INTO hmay_access_sessions(token_hash,user_id,ip,last_ip,agent,started_at,last_seen) VALUES (?,?,?,?,?,?,?) '
                      'ON CONFLICT(token_hash) DO NOTHING', (token_hash, user['id'], ip, ip, agent, now, now))
    _upsert_day(app, c, user['id'], P.today())
    _note_overlap(app, c, user['id'], token_hash, ip)
    with _lock:
        _last_touch[token_hash] = time.time()
    cutoff = (P.now() - timedelta(days=KEEP_DAYS)).isoformat()
    app.db.execute(c, 'DELETE FROM hmay_access_sessions WHERE last_seen<?', (cutoff,))
    app.db.execute(c, 'DELETE FROM hmay_access_days WHERE day<?', (cutoff[:10],))
    app.db.execute(c, 'DELETE FROM hmay_access_overlaps WHERE day<?', (cutoff[:10],))


def touch(app, cookies, environ):
    """Chamado em cada pedido autenticado, antes da conexão principal. Nunca impede o pedido."""
    try:
        token = cookies.get('hmay_session')
        if not token:
            return
        digest = hashlib.sha256(token.value.encode()).hexdigest()
        stamp = time.time()
        with _lock:
            if stamp - _last_touch.get(digest, 0) < TOUCH_SECONDS:
                return
            _last_touch[digest] = stamp
            if len(_last_touch) > 20000:
                _last_touch.clear()
        with app.db.connection(write=True) as c:
            schema(app, c)
            row = app.db.execute(c, 'SELECT user_id FROM hmay_sessions WHERE token_hash=? AND expires>?', (digest, int(stamp))).fetchone()
            if not row:
                return
            now, ip = _now(), client_ip(environ)
            agent = str(environ.get('HTTP_USER_AGENT', '') or '')[:300]
            app.db.execute(c, 'INSERT INTO hmay_access_sessions(token_hash,user_id,ip,last_ip,agent,started_at,last_seen) VALUES (?,?,?,?,?,?,?) '
                              'ON CONFLICT(token_hash) DO UPDATE SET last_seen=excluded.last_seen,last_ip=excluded.last_ip',
                           (digest, row['user_id'], ip, ip, agent, now, now))
            _upsert_day(app, c, row['user_id'], P.today())
            _note_overlap(app, c, row['user_id'], digest, ip)
    except Exception:
        return


# ---------- relatório ----------
def _require_manager(user):
    if user.get('role') not in ('master', 'coordenador'):
        raise PermissionError('Somente a coordenação e o Master veem os acessos.')


def _students(app, c, year):
    import school_year as SY
    import webapp as W
    people = SY.students_in_year(app, c, year)
    links = W._student_class_links(app, c)
    out = {}
    for uid, (name, login) in people.items():
        classes = sorted(x['name'] for x in (links.get(uid) or {}).values())
        out[uid] = {'id': uid, 'name': name, 'username': login, 'classes': classes}
    return out


def report(app, c, user, data):
    _require_manager(user)
    schema(app, c)
    import school_year as SY
    days = data.get('days')
    days = days if type(days) is int and days in (7, 15, 30, 60, 90) else 30
    year = SY.current_year(app, c)
    people = _students(app, c, year)
    since_day = (P.now() - timedelta(days=days - 1)).date().isoformat()
    since = since_day + 'T00:00:00'
    online_after = (P.now() - timedelta(minutes=ONLINE_MINUTES)).isoformat()
    ids = list(people)
    by_user = {uid: {'sessions': [], 'days': 0, 'hits': 0, 'overlaps': []} for uid in ids}
    if ids:
        for r in app.db.execute(c, 'SELECT user_id,COUNT(*) AS n,SUM(hits) AS h FROM hmay_access_days WHERE day>=? GROUP BY user_id', (since_day,)).fetchall():
            if r['user_id'] in by_user:
                by_user[r['user_id']].update(days=int(r['n']), hits=int(r['h'] or 0))
        for r in app.db.execute(c, 'SELECT token_hash,user_id,ip,last_ip,agent,started_at,last_seen FROM hmay_access_sessions WHERE last_seen>=?', (since,)).fetchall():
            if r['user_id'] in by_user:
                by_user[r['user_id']]['sessions'].append(dict(r))
        for r in app.db.execute(c, 'SELECT user_id,different_ip FROM hmay_access_overlaps WHERE day>=?', (since_day,)).fetchall():
            if r['user_id'] in by_user:
                by_user[r['user_id']]['overlaps'].append(bool(r['different_ip']))
    first_last = {}
    for r in app.db.execute(c, "SELECT actor_id,MIN(at) AS first,MAX(at) AS last,COUNT(*) AS n FROM hmay_events WHERE kind='login' GROUP BY actor_id").fetchall():
        first_last[r['actor_id']] = (r['first'], r['last'], int(r['n']))
    for r in app.db.execute(c, 'SELECT user_id,MAX(last_seen) AS last FROM hmay_access_sessions GROUP BY user_id').fetchall():
        f = first_last.get(r['user_id'], (None, None, 0))
        first_last[r['user_id']] = (f[0], max(x for x in (f[1], r['last']) if x), f[2])
    active_min = max(2, round(days / 4))
    rows, counts = [], {'active': 0, 'low': 0, 'idle': 0, 'never': 0, 'online': 0, 'simultaneous': 0}
    for uid, info in people.items():
        u = by_user[uid]
        first, last, logins = first_last.get(uid, (None, None, 0))
        overlaps = u['overlaps']
        online = [s for s in u['sessions'] if s['last_seen'] >= online_after]
        if not last:
            status = 'never'
        elif u['days'] >= active_min:
            status = 'active'
        elif u['days'] > 0:
            status = 'low'
        else:
            status = 'idle'
        counts[status] += 1
        counts['online'] += 1 if online else 0
        counts['simultaneous'] += 1 if overlaps else 0
        ips = sorted({s['last_ip'] for s in u['sessions']} | {s['ip'] for s in u['sessions']})
        rows.append({**info, 'status': status, 'daysActive': u['days'], 'sessions': len(u['sessions']), 'firstAccess': first or '',
                     'lastAccess': last or '', 'online': len(online), 'simultaneous': len(overlaps),
                     'differentIps': any(overlaps), 'ips': ips[:6]})
    order = {'never': 0, 'idle': 1, 'low': 2, 'active': 3}
    rows.sort(key=lambda r: (order[r['status']], r['name'].lower()))
    classes = sorted({c_ for r in rows for c_ in r['classes']})
    return {'year': year, 'days': days, 'activeMin': active_min, 'total': len(rows), 'counts': counts, 'rows': rows, 'classes': classes,
            'generatedAt': _now()}


def detail(app, c, user, data):
    _require_manager(user)
    schema(app, c)
    target = str(data.get('user') or '')
    who = app.db.execute(c, 'SELECT id,name,username,role FROM hmay_users WHERE id=?', (target,)).fetchone()
    if not who or (user['role'] == 'coordenador' and who['role'] not in ('aluno', 'user')):
        raise ValueError('Conta não encontrada.')
    sessions = [dict(r) for r in app.db.execute(c, 'SELECT token_hash,ip,last_ip,agent,started_at,last_seen FROM hmay_access_sessions '
                                                   'WHERE user_id=? ORDER BY started_at DESC LIMIT 60', (target,)).fetchall()]
    overlap_ids = set()
    for r in app.db.execute(c, 'SELECT first_hash,second_hash FROM hmay_access_overlaps WHERE user_id=?', (target,)).fetchall():
        overlap_ids.update((r['first_hash'], r['second_hash']))
    online_after = (P.now() - timedelta(minutes=ONLINE_MINUTES)).isoformat()
    out = [{'start': s['started_at'], 'last': s['last_seen'], 'ip': s['ip'], 'lastIp': s['last_ip'], 'device': device(s['agent']),
            'simultaneous': s['token_hash'] in overlap_ids, 'online': s['last_seen'] >= online_after} for s in sessions]
    days = [dict(r) for r in app.db.execute(c, 'SELECT day,hits FROM hmay_access_days WHERE user_id=? ORDER BY day DESC LIMIT 60', (target,)).fetchall()]
    return {'user': {'id': who['id'], 'name': who['name'], 'username': who['username']}, 'sessions': out, 'days': days}


def route(app, c, user, path, method, data):
    if path == '/api/access/report' and method == 'POST':
        return report(app, c, user, data)
    if path == '/api/access/detail' and method == 'POST':
        return detail(app, c, user, data)
    raise ValueError('Ação de acessos desconhecida.')
