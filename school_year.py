"""Ano letivo da escola, aprovação dupla do ano novo e regras de cadastro (v3.20.0).

Regras definidas pelo responsável em 03/12/2026:
- O ano letivo vigente é um só para toda a gestão. Os cadastros (individual, em lote e pela
  importação de resultados) matriculam o aluno nesse ano.
- Quem foi cadastrado em um ano continua nesse ano. Iniciar o ano novo não move alunos.
- A partir de 1º de novembro do ano vigente, a coordenação e o Master podem solicitar o ano
  seguinte. Uma segunda conta diferente (coordenação ou Master) precisa confirmar em até 1 dia
  útil (segunda a sexta); sem confirmação, a solicitação expira e precisa ser refeita.
- Consultar um ano anterior só muda o que a gestão vê.
- A validade da senha provisória é escolhida pela gestão (padrão de 10 dias, de 1 a 60).

As tabelas não usam chave estrangeira de propósito (como hmay_provisional): os verificadores
de inicialização apagam contas técnicas e não conhecem estas tabelas.
"""
import datetime as _dt
import re
import time
import unicodedata

import planner as P

MANAGER_ROLES = ('master', 'coordenador')
STUDENT_ROLES = ('user', 'aluno')
OFFER_MONTH = 11
PROVISIONAL_DEFAULT_DAYS = 10
PROVISIONAL_MIN_DAYS = 1
PROVISIONAL_MAX_DAYS = 60

_ready = set()


def _db_key(app):
    return str(getattr(app.db, 'local_path', None) or getattr(app.db, 'url', '') or id(app.db))


def schema(app, c):
    key = _db_key(app)
    if key in _ready:
        return
    app.db.execute(c, 'CREATE TABLE IF NOT EXISTS hmay_settings (key TEXT PRIMARY KEY, value TEXT NOT NULL, '
                      'updated_by TEXT NOT NULL, updated_at TEXT NOT NULL)')
    app.db.execute(c, 'CREATE TABLE IF NOT EXISTS hmay_year_requests (id TEXT PRIMARY KEY, year INTEGER NOT NULL, '
                      'requested_by TEXT NOT NULL, requested_at TEXT NOT NULL, expires_at BIGINT NOT NULL, '
                      'status TEXT NOT NULL, decided_by TEXT, decided_at TEXT)')
    app.db.execute(c, 'CREATE TABLE IF NOT EXISTS hmay_user_numbers (user_id TEXT PRIMARY KEY, number INTEGER NOT NULL UNIQUE)')
    # As mesmas definições de webapp.academic_year_schema: este módulo lê essas tabelas.
    app.db.execute(c, 'CREATE TABLE IF NOT EXISTS hmay_academic_year (user_id TEXT PRIMARY KEY REFERENCES hmay_users(id), '
                      'active_year INTEGER NOT NULL, updated_at TEXT NOT NULL)')
    app.db.execute(c, 'CREATE TABLE IF NOT EXISTS hmay_academic_cycles (id TEXT PRIMARY KEY, user_id TEXT NOT NULL REFERENCES hmay_users(id), '
                      'academic_year INTEGER NOT NULL, profile TEXT NOT NULL, opened_at TEXT NOT NULL, closed_at TEXT NOT NULL, '
                      'UNIQUE(user_id,academic_year))')
    # v3.21.0: ano letivo de cada simulado (nome normalizado + data). Sem linha aqui vale o ano da data.
    app.db.execute(c, 'CREATE TABLE IF NOT EXISTS hmay_simulation_years (activity_key TEXT NOT NULL, applied_on TEXT NOT NULL, '
                      'school_year INTEGER NOT NULL, updated_by TEXT NOT NULL, updated_at TEXT NOT NULL, '
                      'PRIMARY KEY(activity_key,applied_on))')
    _ready.add(key)


def _row(row, key):
    try:
        return row[key]
    except (KeyError, IndexError, TypeError):
        return None


# --- Configurações ---
def get_setting(app, c, key, default=None):
    schema(app, c)
    row = app.db.execute(c, 'SELECT value FROM hmay_settings WHERE key=?', (key,)).fetchone()
    return _row(row, 'value') if row else default


def set_setting(app, c, key, value, actor_id=''):
    schema(app, c)
    app.db.execute(c, 'INSERT INTO hmay_settings(key,value,updated_by,updated_at) VALUES (?,?,?,?) '
                      'ON CONFLICT(key) DO UPDATE SET value=excluded.value,updated_by=excluded.updated_by,updated_at=excluded.updated_at',
                   (key, str(value), str(actor_id or ''), P.now().isoformat()))


# --- Ano letivo vigente ---
def current_year(app, c):
    """Ano letivo vigente da escola. Na primeira leitura herda o ano do Master proprietário."""
    value = get_setting(app, c, 'academic_year_current')
    try:
        return int(value)
    except (TypeError, ValueError):
        pass
    year = None
    try:
        row = app.db.execute(c, 'SELECT y.active_year FROM hmay_academic_year y JOIN hmay_users u ON u.id=y.user_id '
                                'WHERE u.username=?', (app.owner,)).fetchone()
        year = int(_row(row, 'active_year')) if row else None
    except Exception:
        year = None
    if not year:
        year = int(P.now().year)
    set_setting(app, c, 'academic_year_current', year, 'sistema')
    return year


def _set_current_year(app, c, year, actor_id):
    set_setting(app, c, 'academic_year_current', int(year), actor_id)


# --- Matrícula por ano ---
def enrolled_years(app, c):
    """user_id -> anos em que o aluno esteve matriculado.

    Conta o ano ativo do aluno e os ciclos arquivados de anos anteriores a ele. Um ciclo de ano
    posterior ao ativo (sobra de um teste ou de uma ativação desfeita) não conta.
    """
    schema(app, c)
    rows = app.db.execute(c, "SELECT u.id,u.created_at,y.active_year FROM hmay_users u "
                             "LEFT JOIN hmay_academic_year y ON y.user_id=u.id WHERE u.role IN ('user','aluno')").fetchall()
    years = {}
    for row in rows:
        active = _row(row, 'active_year')
        if active is None:
            try:
                active = int(str(_row(row, 'created_at'))[:4])
            except (TypeError, ValueError):
                continue
        years[_row(row, 'id')] = {int(active)}
    try:
        cycles = app.db.execute(c, 'SELECT user_id,academic_year FROM hmay_academic_cycles').fetchall()
    except Exception:
        cycles = []
    for row in cycles:
        user_years = years.get(_row(row, 'user_id'))
        if user_years is None:
            continue
        year = int(_row(row, 'academic_year'))
        if year < max(user_years):
            user_years.add(year)
    return years


def students_in_year(app, c, year):
    """Alunos ativos matriculados no ano: id -> (nome, login). Cada aluno aparece uma vez."""
    year = int(year)
    by_year = enrolled_years(app, c)
    rows = app.db.execute(c, "SELECT id,name,username FROM hmay_users WHERE role IN ('user','aluno') AND active=1").fetchall()
    return {row['id']: (row['name'], row['username']) for row in rows if year in by_year.get(row['id'], ())}


# --- Ano letivo dos resultados (v3.21.0) ---
# Um simulado aplicado em 2026 pode contar para o ano letivo de 2027: vale o ano em que ele foi
# vinculado na importação, não o ano da data de aplicação.
def year_key_sql(alias='p'):
    """Expressão SQL 'AAAA-' com o ano letivo da linha de hmay_performance `alias`.

    Compatível com os filtros antigos `applied_on LIKE 'AAAA-%'` e `LIKE 'AAAA%'`: basta trocar
    a coluna pela expressão. Chame schema() antes de usar.
    """
    return ("(COALESCE((SELECT CAST(sy.school_year AS TEXT) FROM hmay_simulation_years sy "
            f"WHERE sy.activity_key={alias}.activity_key AND sy.applied_on={alias}.applied_on), "
            f"SUBSTR({alias}.applied_on,1,4)) || '-')")


def simulation_years(app, c):
    """(activity_key, applied_on) -> ano letivo, só dos simulados vinculados a um ano diferente da data."""
    schema(app, c)
    return {(_row(r, 'activity_key'), _row(r, 'applied_on')): int(_row(r, 'school_year'))
            for r in app.db.execute(c, 'SELECT activity_key,applied_on,school_year FROM hmay_simulation_years').fetchall()}


def date_year(applied_on):
    text = str(applied_on or '')[:4]
    return int(text) if len(text) == 4 and text.isdigit() else None


def year_of(years_map, activity_key, applied_on):
    """Ano letivo do simulado: o vinculado na importação ou, sem vínculo, o ano da data."""
    year = (years_map or {}).get((activity_key, str(applied_on or '')))
    return int(year) if year else date_year(applied_on)


def selectable_result_years(app, c):
    """Anos em que a importação pode vincular resultados: o vigente e os anteriores com dados."""
    return sorted(set(years_with_data(app, c)) | {current_year(app, c)}, reverse=True)


def import_year(app, c, value):
    """Ano letivo escolhido na importação; vazio = ano vigente."""
    current = current_year(app, c)
    if value in (None, ''):
        return current
    try:
        year = int(value)
    except (TypeError, ValueError):
        raise ValueError('Ano letivo inválido.')
    if year > current:
        raise ValueError(f'O ano letivo {year} ainda não foi iniciado. O ano vigente é {current}.')
    if year < 2020:
        raise ValueError('Ano letivo inválido.')
    return year


def set_simulation_year(app, c, activity_key, applied_on, year, actor_id=''):
    """Vincula o simulado ao ano letivo. Quando o ano é o da data, apaga o vínculo (vale a data)."""
    schema(app, c)
    year = int(year)
    if year == date_year(applied_on):
        app.db.execute(c, 'DELETE FROM hmay_simulation_years WHERE activity_key=? AND applied_on=?', (activity_key, applied_on))
        return
    app.db.execute(c, 'INSERT INTO hmay_simulation_years(activity_key,applied_on,school_year,updated_by,updated_at) VALUES (?,?,?,?,?) '
                      'ON CONFLICT(activity_key,applied_on) DO UPDATE SET school_year=excluded.school_year,'
                      'updated_by=excluded.updated_by,updated_at=excluded.updated_at',
                   (activity_key, applied_on, year, str(actor_id or ''), P.now().isoformat()))


def years_with_data(app, c):
    """Anos que a gestão pode consultar: anos com alunos matriculados ou resultados, até o vigente."""
    current = current_year(app, c)
    years = {current}
    for values in enrolled_years(app, c).values():
        years.update(values)
    try:
        for row in app.db.execute(c, 'SELECT DISTINCT substr(applied_on,1,4) AS y FROM hmay_performance').fetchall():
            try:
                years.add(int(row['y']))
            except (TypeError, ValueError):
                pass
    except Exception:
        pass
    years.update(simulation_years(app, c).values())
    return sorted(y for y in years if 2020 <= y <= current)


# --- Ano novo com aprovação dupla ---
def business_deadline(timestamp):
    """Mesmo horário do dia útil seguinte (segunda a sexta)."""
    moment = _dt.datetime.fromtimestamp(int(timestamp), P.TZ) + _dt.timedelta(days=1)
    while moment.weekday() >= 5:
        moment += _dt.timedelta(days=1)
    return int(moment.timestamp())


def offer_open(current, today=None):
    today = today or P.now().date()
    return today >= _dt.date(int(current), OFFER_MONTH, 1)


def _display(timestamp):
    return _dt.datetime.fromtimestamp(int(timestamp), P.TZ).strftime('%d/%m/%Y %H:%M')


def _name(app, c, user_id):
    row = app.db.execute(c, 'SELECT name,username FROM hmay_users WHERE id=?', (user_id,)).fetchone()
    return {'name': row['name'], 'username': row['username']} if row else {'name': 'Conta removida', 'username': ''}


def _expire_stale(app, c, now):
    app.db.execute(c, "UPDATE hmay_year_requests SET status='expired',decided_at=? WHERE status='pending' AND expires_at<=?",
                   (P.now().isoformat(), int(now)))


def _pending(app, c):
    return app.db.execute(c, "SELECT * FROM hmay_year_requests WHERE status='pending' ORDER BY requested_at DESC").fetchone()


def _require_manager(user):
    if user.get('role') not in MANAGER_ROLES:
        raise PermissionError('Somente a coordenação e o Master podem iniciar o ano letivo.')


def new_year_status(app, c, user, now=None):
    _require_manager(user)
    schema(app, c)
    now = int(now if now is not None else time.time())
    _expire_stale(app, c, now)
    current = current_year(app, c)
    today = _dt.datetime.fromtimestamp(now, P.TZ).date()
    pending = _pending(app, c)
    info = None
    if pending:
        mine = str(pending['requested_by']) == str(user.get('id'))
        info = {'id': pending['id'], 'year': int(pending['year']), 'requestedBy': _name(app, c, pending['requested_by']),
                'requestedAt': pending['requested_at'], 'expiresAt': int(pending['expires_at']),
                'expiresLabel': _display(pending['expires_at']), 'mine': mine}
    last = app.db.execute(c, "SELECT * FROM hmay_year_requests WHERE status<>'pending' ORDER BY requested_at DESC").fetchone()
    last_info = None
    if last:
        last_info = {'year': int(last['year']), 'status': last['status'], 'requestedBy': _name(app, c, last['requested_by']),
                     'decidedBy': _name(app, c, last['decided_by']) if last['decided_by'] else None,
                     'decidedAt': last['decided_at']}
    open_now = offer_open(current, today)
    return {
        'current': current, 'next': current + 1, 'offerOpen': open_now,
        'opensOn': f'01/11/{current}', 'pending': info, 'last': last_info,
        'canRequest': open_now and info is None,
        'canConfirm': bool(info and not info['mine']),
    }


def request_new_year(app, c, user, year, now=None):
    _require_manager(user)
    schema(app, c)
    now = int(now if now is not None else time.time())
    _expire_stale(app, c, now)
    current = current_year(app, c)
    try:
        year = int(year)
    except (TypeError, ValueError):
        raise ValueError('Ano letivo inválido.')
    if year != current + 1:
        raise ValueError(f'O próximo ano letivo é {current + 1}.')
    if not offer_open(current, _dt.datetime.fromtimestamp(now, P.TZ).date()):
        raise ValueError(f'O ano letivo {current + 1} pode ser solicitado a partir de 01/11/{current}.')
    if _pending(app, c):
        raise ValueError('Já existe uma solicitação aguardando confirmação. Confirme-a com outra conta ou cancele-a.')
    request_id = P.uid()
    expires = business_deadline(now)
    app.db.execute(c, 'INSERT INTO hmay_year_requests(id,year,requested_by,requested_at,expires_at,status) VALUES (?,?,?,?,?,?)',
                   (request_id, year, user['id'], _dt.datetime.fromtimestamp(now, P.TZ).isoformat(), expires, 'pending'))
    app.event(c, user, user['id'], f'academic_year_request_{year}')
    return new_year_status(app, c, user, now)


def confirm_new_year(app, c, user, request_id, now=None):
    _require_manager(user)
    schema(app, c)
    now = int(now if now is not None else time.time())
    _expire_stale(app, c, now)
    lock = '' if app.db.local_path else ' FOR UPDATE'
    row = app.db.execute(c, 'SELECT * FROM hmay_year_requests WHERE id=?' + lock, (str(request_id or ''),)).fetchone()
    if not row:
        raise ValueError('Solicitação não encontrada.')
    if row['status'] == 'expired':
        raise ValueError('A solicitação expirou sem confirmação. Faça uma nova solicitação.')
    if row['status'] != 'pending':
        raise ValueError('Esta solicitação já foi encerrada.')
    if str(row['requested_by']) == str(user['id']):
        raise ValueError('A confirmação precisa ser feita por outra conta da coordenação ou do Master.')
    current = current_year(app, c)
    year = int(row['year'])
    if year != current + 1:
        raise ValueError('O ano letivo mudou. Faça uma nova solicitação.')
    stamp = P.now().isoformat()
    app.db.execute(c, "UPDATE hmay_year_requests SET status='confirmed',decided_by=?,decided_at=? WHERE id=?",
                   (user['id'], stamp, row['id']))
    _set_current_year(app, c, year, user['id'])
    # A gestão que estava vendo o ano vigente passa a ver o ano novo. Alunos não mudam de ano.
    app.db.execute(c, "UPDATE hmay_academic_year SET active_year=?,updated_at=? WHERE active_year=? AND user_id IN "
                      "(SELECT id FROM hmay_users WHERE role IN ('master','coordenador'))", (year, stamp, current))
    app.event(c, user, user['id'], f'academic_year_confirm_{year}')
    return new_year_status(app, c, user, now)


def cancel_new_year(app, c, user, request_id):
    _require_manager(user)
    schema(app, c)
    row = app.db.execute(c, "SELECT * FROM hmay_year_requests WHERE id=? AND status='pending'", (str(request_id or ''),)).fetchone()
    if not row:
        raise ValueError('Nenhuma solicitação pendente para cancelar.')
    app.db.execute(c, "UPDATE hmay_year_requests SET status='canceled',decided_by=?,decided_at=? WHERE id=?",
                   (user['id'], P.now().isoformat(), row['id']))
    app.event(c, user, user['id'], f'academic_year_cancel_{row["year"]}')
    return new_year_status(app, c, user)


# --- Senha provisória ---
def provisional_days(app, c):
    try:
        days = int(get_setting(app, c, 'provisional_days', PROVISIONAL_DEFAULT_DAYS))
    except (TypeError, ValueError):
        days = PROVISIONAL_DEFAULT_DAYS
    return max(PROVISIONAL_MIN_DAYS, min(PROVISIONAL_MAX_DAYS, days))


def set_provisional_days(app, c, user, days):
    _require_manager(user)
    try:
        days = int(days)
    except (TypeError, ValueError):
        raise ValueError('Informe a validade em dias.')
    if not PROVISIONAL_MIN_DAYS <= days <= PROVISIONAL_MAX_DAYS:
        raise ValueError(f'A validade deve ficar entre {PROVISIONAL_MIN_DAYS} e {PROVISIONAL_MAX_DAYS} dias.')
    set_setting(app, c, 'provisional_days', days, user['id'])
    app.event(c, user, user['id'], f'provisional_days_{days}')
    return {'days': days}


def default_password(app, c):
    """Senha provisória padrão dos alunos criados pela importação de resultados."""
    return f'qivestibulares{current_year(app, c)}'


# --- Número sequencial do aluno (login primeironome.ultimonomeN) ---
def student_number(app, c, user_id):
    schema(app, c)
    row = app.db.execute(c, 'SELECT number FROM hmay_user_numbers WHERE user_id=?', (user_id,)).fetchone()
    if row:
        return int(row['number'])
    for _ in range(5):
        top = app.db.execute(c, 'SELECT MAX(number) AS n FROM hmay_user_numbers').fetchone()
        number = int(_row(top, 'n') or 0) + 1
        done = app.db.execute(c, 'INSERT INTO hmay_user_numbers(user_id,number) VALUES (?,?) ON CONFLICT DO NOTHING',
                              (user_id, number)).rowcount
        if done == 1:
            return number
    raise ValueError('Não foi possível reservar o número do aluno. Tente de novo.')


def _ascii(value):
    text = unicodedata.normalize('NFKD', str(value or ''))
    return ''.join(ch for ch in text if not unicodedata.combining(ch)).lower()


def numbered_login(name, number):
    """primeironome.ultimonomeN, sem acentos, com até 40 caracteres."""
    parts = re.findall(r'[a-z0-9]+', _ascii(name))
    if not parts:
        parts = ['aluno']
    first, last = parts[0], parts[-1] if len(parts) > 1 else ''
    tail = str(int(number))
    room = 40 - len(tail) - (1 if last else 0)
    if len(first) + len(last) > room:
        last = last[:max(room - len(first), room // 2)] if last else ''
        first = first[:room - len(last)]
    return (f'{first}.{last}' if last else first) + tail
