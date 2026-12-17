"""Aplicação WSGI. PostgreSQL na nuvem; SQLite somente no teste local explícito.
Senhas PBKDF2, sessões opacas, CSRF, autorização por conta, bloqueio de tentativas
repetidas e gravação transacional com controle de versão. Sem telemetria.
"""
from __future__ import annotations
import base64, contextlib, csv, hashlib, hmac, html, io, json, logging, os, re, secrets, sqlite3, threading, time
from http.cookies import SimpleCookie
from http import HTTPStatus
from pathlib import Path
from urllib.parse import parse_qs, urlparse
import planner as P
import performance as PERF
import adaptive as ADAPT
import exams as EXAMS
import unified as UNIFIED
import area_workbook as AREA_WORKBOOK
import academic_history as HISTORY
import model_data as MODEL_DATA
import disciplines_catalog as DISCIPLINES  # === DISCIPLINES CATALOG V3.12.0 ===
import enem_items as ENEM_ITEMS
import school_reports as SCHOOL_REPORTS  # === SCHOOL REPORTS V3.10.0 ===
import motor_profiles as MOTOR  # === MOTOR PROFILES V3.9.0 ===
import provisional_access as PROVISIONAL  # === PROVISIONAL EXPIRY V3.7.17 ===
import school_year as SCHOOL_YEAR  # === ANO LETIVO DA ESCOLA V3.20.0 ===
import page_layout as PAGE_LAYOUT  # === LAYOUT DAS PÁGINAS V3.31.0 ===
import courses as COURSES  # === CURSOS E NOTAS DE CORTE V3.34.0 ===
import first_access as FIRST_ACCESS  # === PRIMEIRO ACESSO V3.34.0 ===
import access_log as ACCESS  # === REGISTROS DE ACESSO V3.36.0 ===
import performance_levels as LEVELS  # === NÍVEIS DE DESEMPENHO V3.36.0 ===
import indicated_activities as ACTIVITIES  # === ATIVIDADES INDICADAS V3.38.0 ===
import student_notices as NOTICES  # === AVISOS EM POP-UP V3.39.0 ===
EXAMS.analyse=AREA_WORKBOOK.analyse

BASE=Path(__file__).resolve().parent
MAX_BODY=5_000_000
# v3.46.0: sem "Manter conectado", 12 horas. Com a opção, 60 dias contados do último uso (cobre as férias): quem usa
# o site não volta a digitar a senha. Sair, trocar a senha ou inativar a conta encerram a sessão na hora.
SESSION_SHORT=43200
SESSION_LONG=60*86400
LOG=logging.getLogger('meucronograma')

class HTTPError(Exception):
    def __init__(self,status,message): self.status,self.message=status,message

def encode(data):return json.dumps(data,ensure_ascii=False,separators=(',',':'),allow_nan=False)
def password_hash(password,rounds=600000):
    salt=secrets.token_hex(16)
    return f'pbkdf2_sha256${rounds}${salt}$'+hashlib.pbkdf2_hmac('sha256',password.encode(),salt.encode(),rounds).hex()
def password_ok(password,stored):
    try:
        kind,rounds,salt,wanted=stored.split('$')
        if kind!='pbkdf2_sha256' or not 100000<=int(rounds)<=2000000:return False
        got=hashlib.pbkdf2_hmac('sha256',password.encode(),salt.encode(),int(rounds)).hex()
        return hmac.compare_digest(got,wanted)
    except (ValueError,TypeError):return False

# v3.45.0: cada aluno recebe uma senha provisória sorteada. Começa por letra (o Excel não a lê como número ou data)
# e não usa letras parecidas (i, l, o, 0, 1). O hash usa menos repetições porque a senha já é aleatória e vale
# poucos dias; assim um lote de 25 alunos cabe no tempo do servidor. A senha escolhida pelo aluno usa 600 mil.
PROVISIONAL_LETTERS='abcdefghjkmnpqrstuvwxyz'
PROVISIONAL_ROUNDS=100000
def random_password():
    return secrets.choice(PROVISIONAL_LETTERS)+''.join(secrets.choice(PROVISIONAL_LETTERS+'23456789')for _ in range(9))

def valid_password(value):
    if not isinstance(value,str) or not 8<=len(value)<=128:raise ValueError('A senha precisa ter de 8 a 128 caracteres.')
    return value

def username(value):
    value=str(value).strip().lower()
    if not re.fullmatch(r'[a-z0-9_.-]{3,40}',value):raise ValueError('Login: 3 a 40 letras sem acento, números, ponto, hífen ou sublinhado.')
    return value

class Database:
    def __init__(self,url,local_path=None):self.url=url;self.local_path=local_path;self.ready=False;self.lock=threading.Lock()
    @property
    def configured(self):return bool(self.url or self.local_path)
    @contextlib.contextmanager
    def connection(self,write=False):
        if self.local_path:
            conn=sqlite3.connect(self.local_path,timeout=15);conn.row_factory=sqlite3.Row;conn.execute('PRAGMA foreign_keys=ON')
            if write:conn.execute('BEGIN IMMEDIATE')
        else:
            import psycopg
            from psycopg.rows import dict_row
            conn=psycopg.connect(self.url,connect_timeout=8,row_factory=dict_row)
        try:yield conn;conn.commit()
        except Exception:conn.rollback();raise
        finally:conn.close()
    def execute(self,conn,sql,args=()):return conn.execute(sql if self.local_path else sql.replace('?','%s'),args)
    def initialize(self,owner,owner_password,may_password=''):
        if self.ready:return
        with self.lock:
            if self.ready:return
            with self.connection(write=True)as c:
                for statement in [
                    'CREATE TABLE IF NOT EXISTS hmay_users (id TEXT PRIMARY KEY, username TEXT NOT NULL UNIQUE, name TEXT NOT NULL, password TEXT NOT NULL, role TEXT NOT NULL, active INTEGER NOT NULL, must_change INTEGER NOT NULL, created_at TEXT NOT NULL)',
                    'CREATE TABLE IF NOT EXISTS hmay_state (user_id TEXT PRIMARY KEY REFERENCES hmay_users(id), profile TEXT NOT NULL, version INTEGER NOT NULL, updated_at TEXT NOT NULL)',
                    'CREATE TABLE IF NOT EXISTS hmay_sessions (token_hash TEXT PRIMARY KEY, user_id TEXT NOT NULL REFERENCES hmay_users(id), csrf TEXT NOT NULL, expires BIGINT NOT NULL)',
                    'CREATE TABLE IF NOT EXISTS hmay_attempts (key TEXT PRIMARY KEY, hits INTEGER NOT NULL, until_at BIGINT NOT NULL)',
                    'CREATE TABLE IF NOT EXISTS hmay_events (id TEXT PRIMARY KEY, actor_id TEXT NOT NULL, target_id TEXT NOT NULL, kind TEXT NOT NULL, at TEXT NOT NULL)',
                    'CREATE INDEX IF NOT EXISTS hmay_sessions_user ON hmay_sessions(user_id)',
                    'CREATE INDEX IF NOT EXISTS hmay_events_time ON hmay_events(at)']:
                    self.execute(c,statement)
                PERF.schema(self,c)
                ADAPT.schema(self,c)
                EXAMS.schema(self,c)
                PROVISIONAL.schema(self,c)
                found=self.execute(c,'SELECT id FROM hmay_users WHERE username=?',(owner,)).fetchone()
                if not found:
                    if not owner_password:raise RuntimeError('MASTER_PASSWORD precisa ser configurada para o primeiro acesso.')
                    self.create_user(c,owner,'Fábio',valid_password(owner_password),'master',False)
                # A conta do proprietário nunca é rebaixada nem tem sua senha restaurada no deploy.
                self.execute(c,'UPDATE hmay_users SET role=?,active=1 WHERE username=?',('master',owner))
                if not self.execute(c,'SELECT id FROM hmay_users WHERE username=?',('mayra',)).fetchone():
                    self.create_user(c,'mayra','Mayra',valid_password(may_password)if may_password else None,'user',True)
            self.ready=True
    def create_user(self,c,login,name,password,role='user',must_change=True):
        i=P.uid();p=P.default_profile(name,i)
        self.execute(c,'INSERT INTO hmay_users(id,username,name,password,role,active,must_change,created_at) VALUES (?,?,?,?,?,?,?,?)',(i,login,name,password_hash(password)if password else '!',role,1,int(must_change),P.now().isoformat()))
        self.execute(c,'INSERT INTO hmay_state(user_id,profile,version,updated_at) VALUES (?,?,?,?)',(i,encode(p),1,P.now().isoformat()));return i


# === MEU CRONOGRAMA: CADASTRO EM LOTE A PARTIR DOS RESULTADOS ===
def _bulk_row_value(row, key, default=''):
    try:
        value = row[key]
    except (KeyError, IndexError, TypeError):
        value = default
    return default if value is None else value


def _bulk_normalize_name(value):
    import unicodedata
    text = unicodedata.normalize('NFKD', str(value or ''))
    text = ''.join(ch for ch in text if not unicodedata.combining(ch))
    text = re.sub(r'[^A-Za-z0-9]+', ' ', text).strip().lower()
    return ' '.join(text.split())


def _bulk_login_base(name):
    import unicodedata
    text = unicodedata.normalize('NFKD', str(name or ''))
    text = ''.join(ch for ch in text if not unicodedata.combining(ch)).lower()
    parts = re.findall(r'[a-z0-9]+', text)
    if len(parts) >= 2:
        base = parts[0] + '.' + parts[-1]
    elif parts:
        base = parts[0]
    else:
        base = 'aluno'
    base = re.sub(r'[^a-z0-9_.-]+', '', base).strip('._-')
    if len(base) < 3:
        base = ('aluno.' + base).strip('.')
    return (base or 'aluno')[:36]


def _bulk_unique_login(base, used_logins):
    base = (base or 'aluno')[:40].strip('._-') or 'aluno'
    candidate = base
    suffix = 2
    while candidate in used_logins:
        tail = '.' + str(suffix)
        candidate = base[:40-len(tail)].rstrip('._-') + tail
        suffix += 1
    return candidate


def bulk_create_student_accounts(app, c, user, students, provisional_password=None, school_year=None):
    """Cadastra os alunos da importação de resultados que ainda não estão no ano vigente (v3.20.0).

    Cada aluno novo recebe o login primeironome.ultimonomeN (N = número sequencial do aluno),
    uma senha provisória só dele (v3.45.0), a matrícula no ano vigente e a
    turma informada no arquivo. Se houver exatamente um cadastro do ano anterior com o mesmo
    nome, os resultados dele passam a compor a média do ano anterior do aluno novo.
    """
    if user.get('role') not in ('master', 'coordenador'):
        raise PermissionError('Cadastro em lote reservado ao Master e à coordenação.')
    if not isinstance(students, list) or not students:
        raise ValueError('O arquivo não possui alunos para cadastrar.')
    if len(students) > 5000:
        raise ValueError('O cadastro em lote aceita até 5.000 linhas por arquivo.')
    academic_year_schema(app, c)
    student_classes_schema(app, c)
    year = SCHOOL_YEAR.current_year(app, c)
    # v3.21.0: a data de aplicação pode ser de outro ano; o que vale é o ano letivo escolhido
    # na importação. Alunos novos só podem ser matriculados no ano vigente.
    chosen = SCHOOL_YEAR.import_year(app, c, school_year)
    if chosen != year:
        raise ValueError(f'O cadastro automático matricula alunos só no ano letivo vigente ({year}). '
                         f'Estes resultados foram vinculados a {chosen}: cadastre os alunos antes ou escolha {year}.')
    by_year = SCHOOL_YEAR.enrolled_years(app, c)
    lookup, _by_id = _student_class_registry(app, c)

    rows = app.db.execute(
        c,
        "SELECT id,username,name,role,active FROM hmay_users WHERE role<>'deleted' ORDER BY name,username"
    ).fetchall()
    used_logins = {str(_bulk_row_value(row, 'username')).strip().lower() for row in rows}
    by_name_students = {}
    by_name_other = {}
    for row in rows:
        normalized = _bulk_normalize_name(_bulk_row_value(row, 'name'))
        if not normalized:
            continue
        target = by_name_students if _bulk_row_value(row, 'role') in ('user', 'aluno') else by_name_other
        target.setdefault(normalized, []).append(row)

    created = []
    existing = []
    conflicts = []
    duplicate_rows = 0
    seen_file = set()
    account_count = int(app.db.execute(c, "SELECT COUNT(*) AS n FROM hmay_users WHERE role<>'deleted'").fetchone()['n'])

    for student in students:
        name = ' '.join(str(student.get('name') or '').split())
        normalized = _bulk_normalize_name(name)
        if not normalized or not 1 < len(name) <= 150:
            conflicts.append({'name': name or '(sem nome)', 'reason': 'Nome ausente ou inválido.'})
            continue
        if normalized in seen_file:
            duplicate_rows += 1
            continue
        seen_file.add(normalized)

        requested_login = str(student.get('login') or '').strip().lower()
        matching = [row for row in by_name_students.get(normalized, []) if bool(_bulk_row_value(row, 'active', 0))]
        this_year = [row for row in matching if year in by_year.get(_bulk_row_value(row, 'id'), ())]
        if requested_login and len(this_year) > 1:
            this_year = [row for row in this_year if str(_bulk_row_value(row, 'username')).lower() == requested_login]
        if len(this_year) == 1:
            row = this_year[0]
            existing.append({'name': name, 'username': _bulk_row_value(row, 'username'),
                             'id': _bulk_row_value(row, 'id'), 'status': 'already_exists'})
            continue
        if len(this_year) > 1:
            conflicts.append({'name': name, 'reason': f'Há mais de um aluno com esse nome em {year}. Informe o LOGIN no arquivo para desempatar.'})
            continue
        if by_name_other.get(normalized):
            conflicts.append({'name': name, 'reason': 'Já existe uma conta de outro perfil com esse mesmo nome.'})
            continue
        if account_count >= 10000:
            conflicts.append({'name': name, 'reason': 'Limite de 10.000 contas atingido.'})
            continue

        target_id = P.uid()
        password = random_password()
        login = SCHOOL_YEAR.numbered_login(name, SCHOOL_YEAR.student_number(app, c, target_id))
        if login in used_logins:
            conflicts.append({'name': name, 'reason': f'O login {login} já está em uso.'})
            continue
        stamp = P.now().isoformat()
        inserted = app.db.execute(
            c,
            'INSERT INTO hmay_users(id,username,name,password,role,active,must_change,created_at) '
            'VALUES (?,?,?,?,?,?,?,?) ON CONFLICT(username) DO NOTHING',
            (target_id, login, name, password_hash(password, PROVISIONAL_ROUNDS), 'aluno', 1, 1, stamp),
        )
        if inserted.rowcount != 1:
            conflicts.append({'name': name, 'reason': f'O login {login} passou a ser utilizado por outra conta.'})
            used_logins.add(login)
            continue
        app.db.execute(c, 'INSERT INTO hmay_state(user_id,profile,version,updated_at) VALUES (?,?,?,?)',
                       (target_id, encode(P.default_profile(name, target_id)), 1, stamp))
        set_student_creation_year(app, c, user['id'], target_id)
        # Até a v3.44 o registro era LEGACY_BULK_EVENT: é por ele que exposed_password_students acha a senha antiga.
        app.event(c, user, target_id, 'account_created_import')
        limit = PROVISIONAL.start(app, c, target_id, user.get('id'))
        turma = ''
        found_class = lookup.get(PERF.norm(student.get('group') or '')) if student.get('group') else None
        if found_class:
            _student_class_set(app, c, target_id, found_class['id'], found_class['name'], True)
            app.event(c, user, target_id, 'student_class_enrolled')
            turma = found_class['name']
        # Mesmo aluno no ano anterior (um único cadastro com o mesmo nome): leva a média de lá.
        previous = [row for row in matching if (year - 1) in by_year.get(_bulk_row_value(row, 'id'), ())]
        linked = None
        if len(previous) == 1:
            HISTORY.link(app, c, user, target_id, year - 1, _bulk_row_value(previous[0], 'id'), '')
            linked = _bulk_row_value(previous[0], 'username')
        created.append({
            'name': name, 'username': login, 'password': password, 'id': target_id, 'turma': turma,
            'groupInFile': str(student.get('group') or ''), 'linkedPrevious': linked,
            'expiresAt': limit, 'status': 'created',
        })
        used_logins.add(login)
        by_year[target_id] = {year}
        by_name_students.setdefault(normalized, []).append({'id': target_id, 'username': login, 'name': name,
                                                            'role': 'aluno', 'active': 1})
        account_count += 1

    return {
        'created': created,
        'existing': existing,
        'conflicts': conflicts,
        'duplicateRows': duplicate_rows,
        'academicYear': year,
        'provisionalDays': SCHOOL_YEAR.provisional_days(app, c),
        'summary': {
            'rows': len(students),
            'uniqueNames': len(seen_file),
            'created': len(created),
            'existing': len(existing),
            'conflicts': len(conflicts),
            'duplicateRows': duplicate_rows,
        },
    }


# === MEU CRONOGRAMA: CADASTRO SIMPLES DE ALUNOS (NOME + MATRÍCULA) ===
# Cria o acesso (login primeironome.ultimonome.matricula e senha provisória), vincula o aluno
# às turmas informadas e aplica cancelamentos. Não lê simulado, respostas nem relatórios.
SIMPLE_NAME_HEADERS = {'nome', 'nome do aluno', 'nome completo', 'aluno', 'estudante'}
SIMPLE_ID_HEADERS = {'matricula', 'n matricula', 'no matricula', 'numero da matricula', 'numero de matricula', 'ra', 'codigo', 'codigo do aluno'}
SIMPLE_MAX_ROWS = 2000
SIMPLE_CLASS_HEADERS = {'turma', 'turmas', 'classe', 'grupo', 'nome da turma'}
SIMPLE_ACTION_HEADERS = {'acao', 'acoes', 'operacao', 'movimento', 'movimentacao', 'tipo', 'tipo de movimentacao', 'situacao', 'situacao da matricula', 'status', 'solicitacao', 'matricula cancelamento', 'matricula ou cancelamento'}


def _simple_ascii(value):
    import unicodedata
    text = unicodedata.normalize('NFKD', str(value or ''))
    return ''.join(ch for ch in text if not unicodedata.combining(ch)).lower()


def _simple_matricula(value):
    if isinstance(value, bool):
        return ''
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    text = str(value or '').strip()
    if re.fullmatch(r'\d+\.0+', text):
        text = text.split('.')[0]
    return re.sub(r'[^a-z0-9]+', '', _simple_ascii(text))


def simple_student_login(name, matricula):
    """primeironome.ultimonome.matricula, sem acentos, com no máximo 40 caracteres."""
    parts = re.findall(r'[a-z0-9]+', _simple_ascii(name))
    if len(parts) < 2:
        raise ValueError('Informe nome e sobrenome.')
    mat = _simple_matricula(matricula)
    if not mat:
        raise ValueError('Matrícula ausente.')
    if not re.search(r'\d', mat):
        raise ValueError('Matrícula inválida: precisa ter números.')
    if len(mat) > 20:
        raise ValueError('Matrícula com mais de 20 caracteres.')
    first, last = parts[0], parts[-1]
    room = 40 - len(mat) - 2
    if len(first) + len(last) > room:
        last = last[:max(room - len(first), room // 2)]
        first = first[:room - len(last)]
    return username(f'{first}.{last}.{mat}')


def simple_student_rows(data):
    """Lê a lista de alunos de um .xlsx/.csv ou de texto colado.

    Colunas: Nome e Matrícula (obrigatórias), Turma e Ação (opcionais).
    Ação aceita Matrícula (padrão quando vazia) ou Cancelamento.
    """
    rows = []
    text = data.get('text')
    if isinstance(text, str) and text.strip():
        if len(text) > 400_000:
            raise ValueError('Lista muito longa. Divida em partes menores.')
        for line in text.splitlines():
            if not line.strip():
                rows.append([])
                continue
            cells = re.split(r'\t|;', line)
            if len(cells) == 1:
                cells = line.rsplit(',', 1) if ',' in line else line.strip().rsplit(' ', 1)
                if len(cells) == 2 and not re.search(r'\d', cells[1]) and ',' not in line:
                    cells = [line]
            rows.append([cell.strip() for cell in cells])
    elif data.get('file'):
        try:
            blob = base64.b64decode(data.get('file', ''), validate=True)
        except (ValueError, TypeError):
            raise ValueError('Arquivo inválido.')
        filename = str(data.get('filename', ''))[:200]
        rows, _, _, _ = PERF.load_matrix(filename, blob, '')
    else:
        raise ValueError('Envie a planilha ou cole a lista de alunos.')

    name_col, id_col, class_col, action_col, start = 0, 1, 2, 3, 0
    for index, row in enumerate(rows[:10]):
        headers = [_bulk_normalize_name(cell) for cell in row]
        names = [i for i, h in enumerate(headers) if h in SIMPLE_NAME_HEADERS]
        ids = [i for i, h in enumerate(headers) if h in SIMPLE_ID_HEADERS]
        if names and ids:
            classes = [i for i, h in enumerate(headers) if h in SIMPLE_CLASS_HEADERS]
            actions = [i for i, h in enumerate(headers) if h in SIMPLE_ACTION_HEADERS]
            name_col, id_col, start = names[0], ids[0], index + 1
            class_col = classes[0] if classes else None
            action_col = actions[0] if actions else None
            break
        if names or ids:
            raise ValueError('A planilha precisa das colunas Nome e Matrícula.')

    def cell(cells, col):
        if col is None or col >= len(cells) or cells[col] is None:
            return ''
        return ' '.join(str(cells[col]).split())

    students = []
    for index, row in enumerate(rows[start:], start=start + 1):
        cells = list(row)
        name = cell(cells, name_col)
        raw_id = cells[id_col] if id_col < len(cells) else ''
        if not name and not str(raw_id or '').strip():
            continue
        students.append({'line': index, 'name': name[:150], 'matricula': _simple_matricula(raw_id),
                         'turma': cell(cells, class_col)[:160], 'acao': cell(cells, action_col)[:40]})
    if not students:
        raise ValueError('Nenhum aluno encontrado. Use as colunas Nome e Matrícula.')
    if len(students) > SIMPLE_MAX_ROWS:
        raise ValueError(f'Envie até {SIMPLE_MAX_ROWS} alunos por vez.')
    return students


def _simple_action(value):
    """'enroll', 'cancel' ou None (valor não reconhecido). Vazio vale como matrícula."""
    text = re.sub(r'[^a-z]+', ' ', _simple_ascii(value)).strip()
    if not text or text in ('m', 'matricula', 'matricular', 'matriculado', 'matriculada'):
        return 'enroll'
    if text in ('c', 'cancela') or text.startswith(('cancel', 'desmatric', 'desvincul', 'remov', 'saida')):
        return 'cancel'
    if text.startswith(('matric', 'inclu', 'vincul', 'ativ', 'entrada', 'novo', 'nova')):
        return 'enroll'
    return None


# --- Vínculo aluno x turma (um aluno pode estar em várias turmas) ---
def student_classes_schema(app, c):
    app.db.execute(c, 'CREATE TABLE IF NOT EXISTS hmay_student_classes (user_id TEXT NOT NULL REFERENCES hmay_users(id), '
                      'class_id TEXT NOT NULL, class_name TEXT NOT NULL, active INTEGER NOT NULL DEFAULT 1, '
                      'created_at TEXT NOT NULL, updated_at TEXT NOT NULL, canceled_at TEXT, PRIMARY KEY(user_id,class_id))')


def _student_class_registry(app, c):
    """Turmas ativas do cadastro: nome/alias normalizado -> {id,name}; e id -> nome atual."""
    lookup, by_id = {}, {}
    for row in MODEL_DATA._v36_class_rows(app, c, False):
        by_id[row['id']] = row['name']
        if not row.get('active'):
            continue
        entry = {'id': row['id'], 'name': row['name']}
        lookup[PERF.norm(row['name'])] = entry
        for alias in row.get('aliases') or []:
            lookup.setdefault(PERF.norm(alias), entry)
    return lookup, by_id


def _student_class_links(app, c, lookup=None, by_id=None):
    """user_id -> {nome da turma normalizado: {id, name}} com os vínculos ativos.

    Turma renomeada continua pelo id; turma mesclada (id removido) é achada pelo nome antigo,
    que vira alias da turma de destino.
    """
    student_classes_schema(app, c)
    if lookup is None or by_id is None:
        lookup, by_id = _student_class_registry(app, c)
    links = {}
    for row in app.db.execute(c, 'SELECT user_id,class_id,class_name FROM hmay_student_classes WHERE active=1').fetchall():
        name = by_id.get(row['class_id'])
        if name is None:
            found = lookup.get(PERF.norm(row['class_name']))
            name = found['name'] if found else row['class_name']
        links.setdefault(row['user_id'], {})[PERF.norm(name)] = {'id': row['class_id'], 'name': name}
    return links


def student_classes_by_user(app, c):
    """user_id -> lista ordenada com os nomes das turmas ativas do aluno."""
    return {user_id: sorted((x['name'] for x in classes.values()), key=PERF.norm)
            for user_id, classes in _student_class_links(app, c).items()}


def _student_class_set(app, c, user_id, class_id, class_name, active):
    stamp = P.now().isoformat()
    found = app.db.execute(c, 'SELECT active FROM hmay_student_classes WHERE user_id=? AND class_id=?', (user_id, class_id)).fetchone()
    if found:
        app.db.execute(c, 'UPDATE hmay_student_classes SET active=?,class_name=?,updated_at=?,canceled_at=? WHERE user_id=? AND class_id=?',
                       (1 if active else 0, class_name, stamp, None if active else stamp, user_id, class_id))
    elif active:
        app.db.execute(c, 'INSERT INTO hmay_student_classes(user_id,class_id,class_name,active,created_at,updated_at) VALUES (?,?,?,?,?,?)',
                       (user_id, class_id, class_name, 1, stamp, stamp))


def _simple_cancel_by_norm(app, c, user_id, class_norm):
    """Cancela o vínculo cujo nome atual (ou antigo) corresponde à turma informada."""
    lookup, by_id = _student_class_registry(app, c)
    rows = app.db.execute(c, 'SELECT class_id,class_name FROM hmay_student_classes WHERE user_id=? AND active=1', (user_id,)).fetchall()
    for row in rows:
        name = by_id.get(row['class_id'])
        if name is None:
            found = lookup.get(PERF.norm(row['class_name']))
            name = found['name'] if found else row['class_name']
        if PERF.norm(name) == class_norm:
            _student_class_set(app, c, user_id, row['class_id'], row['class_name'], False)


def simple_student_preview(app, c, user, students):
    """Confere a lista sem gravar nada: login, turma e o que vai acontecer com cada linha.

    Situações: new (cria o acesso e vincula a turma), link (aluno já existe, entra em outra turma),
    cancel (cancela a matrícula na turma), existing (nada a fazer), duplicate, conflict.
    """
    if user.get('role') not in ('master', 'coordenador'):
        raise PermissionError('Cadastro de alunos reservado ao Master e à coordenação.')
    academic_year_schema(app, c)
    year = SCHOOL_YEAR.current_year(app, c)
    lookup, by_id = _student_class_registry(app, c)
    links = _student_class_links(app, c, lookup, by_id)
    accounts = app.db.execute(
        c,
        'SELECT u.id,u.username,u.name,u.role,u.active,u.created_at,y.active_year FROM hmay_users u '
        'LEFT JOIN hmay_academic_year y ON y.user_id=u.id'
    ).fetchall()
    by_login = {str(row['username']).lower(): row for row in accounts}
    same_year_names = {}
    for row in accounts:
        if row['role'] in ('user', 'aluno'):
            active_year = row['active_year'] or int(str(row['created_at'])[:4])
            if int(active_year) == year:
                same_year_names.setdefault(_bulk_normalize_name(row['name']), []).append(row)

    items = []
    pending = {}        # login -> linha que cria o aluno nesta lista
    pending_names = {}  # nome normalizado -> login criado nesta lista
    seen_rows = {}      # (aluno, turma, ação) -> linha
    seen_moves = {}     # (aluno, turma) -> (ação, linha)
    seen_ids = {}       # matrícula -> (login, linha)
    for student in students:
        item = {'line': student.get('line'), 'name': student.get('name', ''), 'matricula': student.get('matricula', ''),
                'turma': student.get('turma', ''), 'login': '', 'status': 'new', 'reason': ''}
        items.append(item)
        name = item['name']
        action = _simple_action(student.get('acao', ''))
        item['action'] = action or 'enroll'
        if not 1 < len(name) <= 150:
            item.update(status='conflict', reason='Nome ausente ou inválido.')
            continue
        if action is None:
            item.update(status='conflict', reason=f'Ação "{student.get("acao")}" não reconhecida. Use Matrícula ou Cancelamento.')
            continue
        target_class = None
        if item['turma']:
            target_class = lookup.get(PERF.norm(item['turma']))
            if not target_class:
                item.update(status='conflict', reason=f'Turma "{item["turma"]}" não está cadastrada. Cadastre-a em Visão geral → Cadastro de turmas ou corrija o nome.')
                continue
            item['turma'] = target_class['name']
            item['classId'] = target_class['id']
        class_norm = PERF.norm(target_class['name']) if target_class else ''
        normalized = _bulk_normalize_name(name)
        login, login_error = '', ''
        try:
            login = simple_student_login(name, item['matricula'])
        except ValueError as exc:
            login_error = str(exc)

        # 1. Encontra o aluno: pelo login (nome + matrícula) e, se não houver, pelo nome.
        account, key = None, ''
        found = by_login.get(login) if login else None
        if found:
            if found['role'] == 'deleted':
                item.update(status='conflict', reason=f'O login {login} pertence a um cadastro excluído.')
                continue
            if found['role'] not in ('user', 'aluno') or _bulk_normalize_name(found['name']) != normalized:
                item.update(status='conflict', reason=f'O login {login} já é usado por {found["name"]}.')
                continue
            account = found
        elif login in pending or (not login and normalized in pending_names):
            login = login or pending_names[normalized]
        else:
            twins = same_year_names.get(normalized, [])
            if len(twins) > 1:
                logins = ', '.join(str(row['username']) for row in twins[:3])
                item.update(status='conflict', reason=f'Há mais de um aluno com esse nome em {year} (logins {logins}). Confira qual é.')
                continue
            if twins:
                twin = twins[0]
                suffix = str(twin['username']).rsplit('.', 1)[-1]
                if item['matricula'] and re.search(r'\d', suffix) and suffix != item['matricula']:
                    item.update(status='conflict', reason=f'Já existe aluno com esse nome e outra matrícula em {year} (login {twin["username"]}). Confira se é a mesma pessoa.')
                    continue
                account = twin
        if account is not None:
            item['login'] = str(account['username'])
            item['id'] = account['id']
            key = account['id']
            if str(account['username']).lower() != login:
                item['foundBy'] = 'name'
        elif login:
            item['login'] = login
            key = 'new:' + login
        else:
            item.update(status='conflict', reason=login_error if action == 'enroll' else 'Aluno não encontrado.')
            continue

        if item['matricula']:
            owner = seen_ids.get(item['matricula'])
            if owner and owner[0] != key:
                item.update(status='conflict', reason=f'Matrícula repetida na lista (linha {owner[1]}).')
                continue
            seen_ids.setdefault(item['matricula'], (key, item['line']))
        row_key = (key, class_norm, action)
        if row_key in seen_rows:
            item.update(status='duplicate', reason=f'Repetido na lista (linha {seen_rows[row_key]}).')
            continue
        if class_norm:
            previous = seen_moves.get((key, class_norm))
            if previous and previous[0] != action:
                item.update(status='conflict', reason=f'A linha {previous[1]} pede o contrário para a mesma turma.')
                continue
            seen_moves[(key, class_norm)] = (action, item['line'])
        seen_rows[row_key] = item['line']

        # 2. Decide o que fazer.
        if account is None:
            if action == 'cancel':
                item.update(status='conflict', reason='Aluno não encontrado para cancelar.')
                continue
            if login in pending:
                if not class_norm:
                    item.update(status='duplicate', reason=f'Repetido na lista (linha {pending[login]}).')
                else:
                    item.update(status='link', reason=f'Será vinculado à turma {item["turma"]} (aluno novo da linha {pending[login]}).')
                continue
            pending[login] = item['line']
            pending_names.setdefault(normalized, login)
            item.update(status='new', reason=f'Será cadastrado na turma {item["turma"]}.' if class_norm else 'Será cadastrado sem turma.')
            continue
        current = links.get(account['id'], {})
        if action == 'enroll':
            if not account['active']:
                item.update(status='conflict', reason='A conta do aluno está desativada. Reative no Painel Master antes de matricular.')
            elif not class_norm:
                item.update(status='existing', reason='Já cadastrado.')
            elif class_norm in current:
                item.update(status='existing', reason=f'Já está na turma {item["turma"]}.')
            else:
                others = ', '.join(x['name'] for x in current.values())
                item.update(status='link', reason=f'Já cadastrado; será vinculado também à turma {item["turma"]}' + (f' (hoje: {others}).' if others else '.'))
        else:
            if class_norm:
                if class_norm in current:
                    item.update(status='cancel', reason=f'Matrícula na turma {item["turma"]} será cancelada.')
                else:
                    item.update(status='existing', reason=f'Não está matriculado na turma {item["turma"]}.')
            elif current:
                names = ', '.join(sorted((x['name'] for x in current.values()), key=PERF.norm))
                item.update(status='cancel', reason=f'Cancela todas as turmas do aluno: {names}.')
            else:
                item.update(status='existing', reason='O aluno não tem turma ativa.')
        if item.get('foundBy') == 'name' and item['status'] in ('link', 'cancel'):
            item['reason'] += f' Encontrado pelo nome (login {item["login"]}).'
    summary = {key: sum(1 for item in items if item['status'] == key) for key in ('new', 'link', 'cancel', 'existing', 'duplicate', 'conflict')}
    summary['rows'] = len(items)
    return {'items': items, 'summary': summary, 'academicYear': year,
            'classes': sorted({x['name'] for x in lookup.values()}, key=PERF.norm)}


def simple_create_student_accounts(app, c, user, students):
    """Aplica a lista. Cada aluno novo recebe uma senha própria (v3.45.0): a senha comum da turma não é mais aceita,
    porque o login é previsível e um aluno conseguiria entrar na conta de outro."""
    if not isinstance(students, list) or not students:
        raise ValueError('Nenhum aluno para cadastrar.')
    if len(students) > 50:
        raise ValueError('Envie no máximo 50 alunos por vez.')
    clean = [{'line': s.get('line'), 'name': ' '.join(str(s.get('name') or '').split())[:150],
              'matricula': _simple_matricula(s.get('matricula')),
              'turma': ' '.join(str(s.get('turma') or '').split())[:160],
              'acao': str(s.get('acao') or s.get('action') or '')[:40]} for s in students if isinstance(s, dict)]
    preview = simple_student_preview(app, c, user, clean)
    year = preview['academicYear']
    count = int(app.db.execute(c, "SELECT COUNT(*) AS n FROM hmay_users WHERE role<>'deleted'").fetchone()['n'])
    created, linked, canceled, existing, conflicts = [], [], [], [], []
    created_ids = {}
    for item in preview['items']:
        status = item['status']
        if status == 'existing':
            existing.append({'name': item['name'], 'username': item['login'], 'id': item.get('id'), 'turma': item.get('turma', ''), 'reason': item['reason']})
            continue
        if status == 'conflict':
            conflicts.append({'name': item['name'] or '(sem nome)', 'reason': item['reason'], 'line': item.get('line')})
            continue
        if status == 'new':
            if count >= 10000:
                conflicts.append({'name': item['name'], 'reason': 'Limite de 10.000 contas atingido.'})
                continue
            target_id = P.uid()
            password = random_password()
            stamp = P.now().isoformat()
            inserted = app.db.execute(
                c,
                'INSERT INTO hmay_users(id,username,name,password,role,active,must_change,created_at) '
                'VALUES (?,?,?,?,?,?,?,?) ON CONFLICT(username) DO NOTHING',
                (target_id, item['login'], item['name'], password_hash(password, PROVISIONAL_ROUNDS), 'aluno', 1, 1, stamp),
            )
            if inserted.rowcount != 1:
                conflicts.append({'name': item['name'], 'reason': f'O login {item["login"]} passou a ser usado por outra conta.'})
                continue
            app.db.execute(c, 'INSERT INTO hmay_state(user_id,profile,version,updated_at) VALUES (?,?,?,?)',
                           (target_id, encode(P.default_profile(item['name'], target_id)), 1, stamp))
            set_student_creation_year(app, c, user['id'], target_id)
            app.event(c, user, target_id, 'account_created_simple')
            limit = PROVISIONAL.start(app, c, target_id, user.get('id'))
            if item.get('classId'):
                _student_class_set(app, c, target_id, item['classId'], item['turma'], True)
                app.event(c, user, target_id, 'student_class_enrolled')
            created_ids[item['login']] = target_id
            # v3.24.0: um único cadastro do ano anterior com o mesmo nome é ligado na hora.
            auto = HISTORY.auto_link(app, c, user, target_id, item['name'], year)
            created.append({'name': item['name'], 'username': item['login'], 'password': password, 'expiresAt': limit,
                            'matricula': item['matricula'], 'id': target_id,
                            'turma': item.get('turma', ''), 'linkedPrevious': auto['username'] if auto else None,
                            'historyCandidates': [] if auto else HISTORY.candidates(app, c, item['name'], year - 1)})
            count += 1
        elif status == 'link':
            target_id = item.get('id') or created_ids.get(item['login'])
            if not target_id:
                conflicts.append({'name': item['name'], 'reason': 'O cadastro do aluno não foi concluído; envie a linha de novo.'})
                continue
            _student_class_set(app, c, target_id, item['classId'], item['turma'], True)
            app.event(c, user, target_id, 'student_class_enrolled')
            linked.append({'name': item['name'], 'username': item['login'], 'matricula': item['matricula'], 'id': target_id, 'turma': item['turma']})
        elif status == 'cancel':
            target_id = item['id']
            if item.get('classId'):
                _simple_cancel_by_norm(app, c, target_id, PERF.norm(item['turma']))
            else:
                app.db.execute(c, 'UPDATE hmay_student_classes SET active=0,updated_at=?,canceled_at=? WHERE user_id=? AND active=1',
                               (P.now().isoformat(), P.now().isoformat(), target_id))
            app.event(c, user, target_id, 'student_class_canceled')
            canceled.append({'name': item['name'], 'username': item['login'], 'matricula': item['matricula'], 'id': target_id,
                             'turma': item.get('turma') or 'todas as turmas'})
    return {'created': created, 'linked': linked, 'canceled': canceled, 'existing': existing, 'conflicts': conflicts,
            'historyYear': year - 1,
            'summary': {'created': len(created), 'linked': len(linked), 'canceled': len(canceled),
                        'existing': len(existing), 'conflicts': len(conflicts)}}


# === MEU CRONOGRAMA: CICLOS DE ANO LETIVO V1 ===
def academic_year_schema(app,c):
    app.db.execute(c,'CREATE TABLE IF NOT EXISTS hmay_academic_year (user_id TEXT PRIMARY KEY REFERENCES hmay_users(id), active_year INTEGER NOT NULL, updated_at TEXT NOT NULL)')
    app.db.execute(c,'CREATE TABLE IF NOT EXISTS hmay_academic_cycles (id TEXT PRIMARY KEY, user_id TEXT NOT NULL REFERENCES hmay_users(id), academic_year INTEGER NOT NULL, profile TEXT NOT NULL, opened_at TEXT NOT NULL, closed_at TEXT NOT NULL, UNIQUE(user_id,academic_year))')
    app.db.execute(c,'CREATE INDEX IF NOT EXISTS hmay_academic_cycles_user_year ON hmay_academic_cycles(user_id,academic_year)')

def _academic_year_target(app,c,user,target_id,HTTPError):
    if user.get('role') not in ('master','coordenador'):
        raise HTTPError(403,'A gestão de ano letivo é exclusiva do Master e da coordenação.')
    app.require_target(user,target_id,c)
    row=app.db.execute(c,'SELECT id,username,name,role,active FROM hmay_users WHERE id=?',(target_id,)).fetchone()
    if not row:raise HTTPError(404,'Conta não encontrada.')
    target=dict(row)
    own_account=str(target.get('id'))==str(user.get('id'))
    if target.get('role') not in ('user','aluno') and not (own_account and user.get('role') in ('master','coordenador')):
        raise HTTPError(400,'Selecione uma conta de aluno ou use a sua própria conta administrativa.')
    return target

def _academic_year_active(app,c,target_id):
    academic_year_schema(app,c)
    row=app.db.execute(c,'SELECT active_year FROM hmay_academic_year WHERE user_id=?',(target_id,)).fetchone()
    if row:
        return int(row['active_year'])
    account=app.db.execute(c,'SELECT role,created_at FROM hmay_users WHERE id=?',(target_id,)).fetchone()
    if account and account['role'] in ('user','aluno'):
        return int(account['created_at'][:4])
    return SCHOOL_YEAR.current_year(app,c)

def set_student_creation_year(app,c,actor_id,student_id):
    academic_year_schema(app,c)
    year=SCHOOL_YEAR.current_year(app,c)
    app.db.execute(c,'INSERT INTO hmay_academic_year(user_id,active_year,updated_at) VALUES (?,?,?)',
                   (student_id,year,P.now().isoformat()))

def master_accounts(app,c,user):
    year=_academic_year_active(app,c,user['id'])
    rows=app.db.execute(c,'''SELECT u.id,u.username,u.name,u.role,u.active,u.must_change,u.password,
        u.created_at,y.active_year,cy.academic_year AS archived_year
        FROM hmay_users u LEFT JOIN hmay_academic_year y ON y.user_id=u.id
        LEFT JOIN hmay_academic_cycles cy ON cy.user_id=u.id AND cy.academic_year=?
        WHERE u.role<>'deleted' ORDER BY u.name,u.username''',(year,)).fetchall()
    turmas=student_classes_by_user(app,c)
    accounts=[]
    for row in rows:
        student=row['role'] in ('user','aluno')
        active_year=row['active_year'] or (int(row['created_at'][:4]) if student else None)
        accounts.append({**app.user_public(row),'passwordSet':row['password']!='!',
                         'canDelete':row['id']!=user['id'] and row['username']!=app.owner,
                         'activeAcademicYear':active_year,
                         'registeredForYear':not student or active_year==year or row['archived_year']==year,
                         'turmas':turmas.get(row['id'],[])})
    return {'accounts':accounts,'academicYear':year}

def academic_year_status(app,c,user,target_id,HTTPError):
    target=_academic_year_target(app,c,user,target_id,HTTPError)
    active=_academic_year_active(app,c,target_id)
    rows=app.db.execute(c,'SELECT academic_year,opened_at,closed_at FROM hmay_academic_cycles WHERE user_id=? AND academic_year<>? ORDER BY academic_year DESC',(target_id,active)).fetchall()
    archived=[dict(r) for r in rows]
    years=sorted({active,*[int(r['academic_year']) for r in archived]})
    own=str(target['id'])==str(user.get('id'))
    result={'student':{'id':target['id'],'name':target['name'],'username':target['username'],'active':bool(target['active'])},'activeYear':active,'archived':archived,'availableYears':years,'nextYear':max(years)+1 if years else active+1,'ownAccount':own}
    current=SCHOOL_YEAR.current_year(app,c)
    result['currentYear']=current
    # Um aluno só passa para um ano que a escola já iniciou.
    result['nextYear']=result['nextYear'] if result['nextYear']<=current else None
    if own:result['selectableYears']=SCHOOL_YEAR.years_with_data(app,c)
    return result

def academic_year_open(app,c,user,target_id,new_year,HTTPError,registration=False):
    target=_academic_year_target(app,c,user,target_id,HTTPError)
    lock='' if app.db.local_path else ' FOR UPDATE'
    state=app.db.execute(c,'SELECT profile,version FROM hmay_state WHERE user_id=?'+lock,(target_id,)).fetchone()
    if not state:raise HTTPError(404,'Perfil acadêmico não encontrado.')
    current=_academic_year_active(app,c,target_id)
    try:new_year=int(new_year)
    except (TypeError,ValueError):raise ValueError('Ano letivo inválido.')
    if registration and new_year==current:
        return academic_year_status(app,c,user,target_id,HTTPError)
    if registration and new_year<current:
        raise ValueError('A matrícula deve ser feita em um ano posterior ao ciclo ativo.')
    if not registration and new_year!=current+1:raise ValueError('O próximo ano letivo deve ser '+str(current+1)+'.')
    if not 2020<=new_year<=2100:raise ValueError('Ano letivo fora do intervalo permitido.')
    if new_year>SCHOOL_YEAR.current_year(app,c):
        raise ValueError('O ano letivo '+str(new_year)+' ainda não foi iniciado pela gestão (aprovação de duas contas).')
    stamp=P.now().isoformat()
    target_cycle=app.db.execute(c,'SELECT id FROM hmay_academic_cycles WHERE user_id=? AND academic_year=?',(target_id,new_year)).fetchone()
    if target_cycle:raise HTTPError(409,'O ano '+str(new_year)+' já existe. Selecione esse ano no controle para alternar de ciclo.')
    existing=app.db.execute(c,'SELECT id FROM hmay_academic_cycles WHERE user_id=? AND academic_year=?',(target_id,current)).fetchone()
    if existing:
        app.db.execute(c,'UPDATE hmay_academic_cycles SET profile=?,closed_at=? WHERE user_id=? AND academic_year=?',(state['profile'],stamp,target_id,current))
    else:
        app.db.execute(c,'INSERT INTO hmay_academic_cycles(id,user_id,academic_year,profile,opened_at,closed_at) VALUES (?,?,?,?,?,?)',(P.uid(),target_id,current,state['profile'],str(current)+'-01-01T00:00:00',stamp))
    fresh=P.default_profile(target['name'],target_id)
    app.db.execute(c,'UPDATE hmay_state SET profile=?,version=version+1,updated_at=? WHERE user_id=?',(encode(fresh),stamp,target_id))
    app.db.execute(c,'INSERT INTO hmay_academic_year(user_id,active_year,updated_at) VALUES (?,?,?) ON CONFLICT(user_id) DO UPDATE SET active_year=excluded.active_year,updated_at=excluded.updated_at',(target_id,new_year,stamp))
    app.event(c,user,target_id,'academic_year_open_'+str(new_year))
    return academic_year_status(app,c,user,target_id,HTTPError)

def academic_year_switch(app,c,user,target_id,selected_year,HTTPError):
    target=_academic_year_target(app,c,user,target_id,HTTPError)
    current=_academic_year_active(app,c,target_id)
    try:selected_year=int(selected_year)
    except (TypeError,ValueError):raise ValueError('Ano letivo inválido.')
    if selected_year==current:return academic_year_status(app,c,user,target_id,HTTPError)
    if not 2020<=selected_year<=2100:raise ValueError('Ano letivo fora do intervalo permitido.')
    selected=app.db.execute(c,'SELECT id,profile FROM hmay_academic_cycles WHERE user_id=? AND academic_year=?',(target_id,selected_year)).fetchone()
    if not selected:raise HTTPError(404,'O ano '+str(selected_year)+' ainda não existe para este aluno.')
    state=app.db.execute(c,'SELECT profile,version FROM hmay_state WHERE user_id=?',(target_id,)).fetchone()
    if not state:raise HTTPError(404,'Perfil acadêmico não encontrado.')
    stamp=P.now().isoformat()
    current_cycle=app.db.execute(c,'SELECT id FROM hmay_academic_cycles WHERE user_id=? AND academic_year=?',(target_id,current)).fetchone()
    if current_cycle:
        app.db.execute(c,'UPDATE hmay_academic_cycles SET profile=?,closed_at=? WHERE user_id=? AND academic_year=?',(state['profile'],stamp,target_id,current))
    else:
        app.db.execute(c,'INSERT INTO hmay_academic_cycles(id,user_id,academic_year,profile,opened_at,closed_at) VALUES (?,?,?,?,?,?)',(P.uid(),target_id,current,state['profile'],str(current)+'-01-01T00:00:00',stamp))
    app.db.execute(c,'UPDATE hmay_state SET profile=?,version=version+1,updated_at=? WHERE user_id=?',(selected['profile'],stamp,target_id))
    app.db.execute(c,'INSERT INTO hmay_academic_year(user_id,active_year,updated_at) VALUES (?,?,?) ON CONFLICT(user_id) DO UPDATE SET active_year=excluded.active_year,updated_at=excluded.updated_at',(target_id,selected_year,stamp))
    app.event(c,user,target_id,'academic_year_switch_'+str(current)+'_to_'+str(selected_year))
    return academic_year_status(app,c,user,target_id,HTTPError)

def _academic_years_known(app,c,active):
    """Anos que a gestão pode escolher para si: anos com resultados, ciclos ou alunos, e o próximo."""
    years={int(active)}
    for sql in ("SELECT DISTINCT substr(applied_on,1,4) AS y FROM hmay_performance",
                "SELECT DISTINCT academic_year AS y FROM hmay_academic_cycles",
                "SELECT DISTINCT active_year AS y FROM hmay_academic_year"):
        try:rows=app.db.execute(c,sql).fetchall()
        except Exception:continue
        for row in rows:
            try:year=int(row['y'])
            except (TypeError,ValueError):continue
            if 2020<=year<=2100:years.add(year)
    years.add(max(years)+1)
    return sorted(years)

def academic_year_set_self(app,c,user,year):
    """Troca só o ano de exibição da própria conta da gestão (não mexe em alunos nem na rotina)."""
    if user.get('role') not in ('master','coordenador'):
        raise PermissionError('Somente o Master e a coordenação podem trocar o ano letivo.')
    try:year=int(year)
    except (TypeError,ValueError):raise ValueError('Ano letivo inválido.')
    academic_year_schema(app,c)
    if year not in SCHOOL_YEAR.years_with_data(app,c):raise ValueError('Ano letivo fora da lista disponível.')
    stamp=P.now().isoformat()
    app.db.execute(c,'INSERT INTO hmay_academic_year(user_id,active_year,updated_at) VALUES (?,?,?) ON CONFLICT(user_id) DO UPDATE SET active_year=excluded.active_year,updated_at=excluded.updated_at',(user['id'],year,stamp))
    app.event(c,user,user['id'],'academic_year_self_'+str(year))
    return {'activeYear':year}

def academic_year_comparison(app,c,user,target_id,HTTPError):
    target=_academic_year_target(app,c,user,target_id,HTTPError)
    active=app.display_year(c,user,target_id);previous=active-1
    import model_data as AY_MODEL
    HISTORY.schema(app,c)
    current_sims=AY_MODEL.student_summary(app,c,user,target,year=active).get('simulations',[])
    previous_sims,_linked=AY_MODEL.previous_year_simulations(app,c,user,target,previous)
    buckets={previous:{'year':previous,'simulations':0,'correct':0,'marked':0,'valid':0,'areas':{}},active:{'year':active,'simulations':0,'correct':0,'marked':0,'valid':0,'areas':{}}}
    for sim in list(previous_sims)+list(current_sims):
        try:year=int(sim.get('schoolYear') or str(sim.get('date',''))[:4])  # v3.21.0: ano letivo do simulado
        except (TypeError,ValueError):continue
        if year not in buckets:continue
        b=buckets[year];b['simulations']+=1;b['correct']+=int(sim.get('correct') or 0);b['marked']+=int(sim.get('marked') or 0);b['valid']+=int(sim.get('valid') or 0)
        for area in sim.get('areas') or []:
            name=str(area.get('name') or 'Não informado')
            a=b['areas'].setdefault(name,{'name':name,'correct':0,'marked':0,'total':0})
            a['correct']+=int(area.get('correct') or 0);a['marked']+=int(area.get('marked') or 0);a['total']+=int(area.get('total') or 0)
    def finish(b):
        b['accuracy']=None if not b['marked'] else round(100*b['correct']/b['marked'],2)
        b['averageCorrect']=None if not b['simulations'] else round(b['correct']/b['simulations'],2)
        rows=[]
        for a in b.pop('areas').values():
            a['accuracy']=None if not a['marked'] else round(100*a['correct']/a['marked'],2);rows.append(a)
        b['areas']=sorted(rows,key=lambda x:x['name'])
        return b
    prev=finish(buckets[previous]);cur=finish(buckets[active])
    delta=None if prev['accuracy'] is None or cur['accuracy'] is None else round(cur['accuracy']-prev['accuracy'],2)
    names=sorted({x['name'] for x in prev['areas']}|{x['name'] for x in cur['areas']})
    pa={x['name']:x for x in prev['areas']};ca={x['name']:x for x in cur['areas']}
    area_compare=[]
    for name in names:
        p=pa.get(name,{});n=ca.get(name,{})
        pv=p.get('accuracy');nv=n.get('accuracy')
        area_compare.append({'name':name,'previous':pv,'current':nv,'delta':None if pv is None or nv is None else round(nv-pv,2)})
    return {'student':{'id':target['id'],'name':target['name']},'linkedResults':HISTORY.linked_results(app,c,target_id,previous),'previous':prev,'current':cur,'delta':delta,'areas':area_compare,'notice':'A comparação usa os resultados registrados em cada ano. Conteúdos e revisões do ano anterior não entram no cronograma atual.'}

# === MEU CRONOGRAMA: ANO LETIVO DA ESCOLA, LOGIN E EDIÇÃO DE ALUNOS V3.20.0 ===
def school_year_route(app,c,user,path,method,data):
    """Ano letivo vigente, solicitação/confirmação do ano novo e validade da senha provisória."""
    if user.get('role') not in ('master','coordenador'):raise PermissionError('Área reservada à coordenação e ao Master.')
    if path=='/api/school-year' and method=='GET':
        result=SCHOOL_YEAR.new_year_status(app,c,user)
        result.update(viewYear=_academic_year_active(app,c,user['id']),years=SCHOOL_YEAR.years_with_data(app,c),
                      provisionalDays=SCHOOL_YEAR.provisional_days(app,c))
        return result
    if method!='POST':raise ValueError('Use POST.')
    if path=='/api/school-year/request':return SCHOOL_YEAR.request_new_year(app,c,user,data.get('year'))
    if path=='/api/school-year/confirm':return SCHOOL_YEAR.confirm_new_year(app,c,user,data.get('id'))
    if path=='/api/school-year/cancel':return SCHOOL_YEAR.cancel_new_year(app,c,user,data.get('id'))
    if path=='/api/school-year/provisional-days':return SCHOOL_YEAR.set_provisional_days(app,c,user,data.get('days'))
    if path=='/api/school-year/link-previous':return HISTORY.auto_link_all(app,c,user)
    raise ValueError('Ação de ano letivo desconhecida.')

def login_available(app,c,login,except_id=None):
    """Confere o formato e se o login está livre (inclui contas desativadas e excluídas)."""
    login=username(login)
    row=app.db.execute(c,'SELECT id FROM hmay_users WHERE lower(username)=?',(login,)).fetchone()
    if row and str(row['id'])!=str(except_id or ''):raise ValueError('O login '+login+' já está em uso. Escolha outro.')
    return login

def change_own_login(app,c,user,data):
    """Cada usuário troca o próprio login; conta, senha e dados continuam os mesmos."""
    if user['username']==app.owner:raise ValueError('O login do Master proprietário é fixo.')
    if not password_ok(str(data.get('current','')),user['password']):raise ValueError('A senha atual não confere.')
    login=login_available(app,c,data.get('username',''),user['id'])
    if login==user['username']:raise ValueError('Esse já é o seu login.')
    app.db.execute(c,'UPDATE hmay_users SET username=? WHERE id=?',(login,user['id']))
    app.event(c,user,user['id'],'login_changed')
    return {'ok':True,'username':login}

def _managed_student(app,c,user,target_id):
    if user.get('role') not in ('master','coordenador'):raise PermissionError('Edição de alunos reservada à coordenação e ao Master.')
    app.require_target(user,target_id,c)
    lock='' if app.db.local_path else ' FOR UPDATE'
    row=app.db.execute(c,"SELECT * FROM hmay_users WHERE id=? AND role IN ('user','aluno')"+lock,(target_id,)).fetchone()
    if not row:raise ValueError('Selecione uma conta de aluno.')
    return row

def set_student_classes(app,c,user,target_id,class_ids):
    """Deixa o aluno exatamente nas turmas escolhidas (um vínculo por turma; o cadastro não se repete)."""
    if not isinstance(class_ids,list) or len(class_ids)>30:raise ValueError('Lista de turmas inválida.')
    student_classes_schema(app,c)
    _lookup,by_id=_student_class_registry(app,c)
    wanted={}
    for class_id in class_ids:
        class_id=str(class_id or '')
        if class_id not in by_id:raise ValueError('Turma não encontrada. Atualize a página.')
        wanted[class_id]=by_id[class_id]
    current={row['class_id'] for row in app.db.execute(c,'SELECT class_id FROM hmay_student_classes WHERE user_id=? AND active=1',(target_id,)).fetchall()}
    for class_id,name in wanted.items():
        if class_id not in current:
            _student_class_set(app,c,target_id,class_id,name,True);app.event(c,user,target_id,'student_class_enrolled')
    for class_id in current-set(wanted):
        app.db.execute(c,'UPDATE hmay_student_classes SET active=0,updated_at=?,canceled_at=? WHERE user_id=? AND class_id=?',
                       (P.now().isoformat(),P.now().isoformat(),target_id,class_id))
        app.event(c,user,target_id,'student_class_canceled')
    return sorted(wanted.values(),key=PERF.norm)

def update_student(app,c,user,data):
    """Coordenação e Master editam nome, login e turmas do aluno sem criar outro cadastro."""
    row=_managed_student(app,c,user,str(data.get('id') or ''))
    name=' '.join(str(data.get('name') or '').split())
    if not 1<len(name)<=150:raise ValueError('Nome precisa ter de 2 a 150 caracteres.')
    login=login_available(app,c,data.get('username',''),row['id'])
    if name!=row['name']:
        app.db.execute(c,'UPDATE hmay_users SET name=? WHERE id=?',(name,row['id']))
        state=app.db.execute(c,'SELECT profile FROM hmay_state WHERE user_id=?'+('' if app.db.local_path else ' FOR UPDATE'),(row['id'],)).fetchone()
        if state:
            profile=json.loads(state['profile']);profile['name']=name
            app.db.execute(c,'UPDATE hmay_state SET profile=?,version=version+1,updated_at=? WHERE user_id=?',(encode(profile),P.now().isoformat(),row['id']))
    if login!=row['username']:
        app.db.execute(c,'UPDATE hmay_users SET username=? WHERE id=?',(login,row['id']))
    turmas=set_student_classes(app,c,user,row['id'],data['classIds']) if 'classIds' in data else None
    app.event(c,user,row['id'],'student_updated')
    return {'ok':True,'id':row['id'],'name':name,'username':login,'turmas':turmas}

# === MEU CRONOGRAMA: ALUNOS SEM TURMA V3.22.0 ===
def students_without_class(app,c,user):
    """Alunos ativos do ano letivo vigente sem turma vinculada, e as turmas que podem receber."""
    if user.get('role') not in ('master','coordenador'):raise PermissionError('Área reservada à coordenação e ao Master.')
    student_classes_schema(app,c)
    year=SCHOOL_YEAR.current_year(app,c)
    linked=set(_student_class_links(app,c))
    students=[{'id':uid,'name':name,'username':login}
              for uid,(name,login) in SCHOOL_YEAR.students_in_year(app,c,year).items() if uid not in linked]
    students.sort(key=lambda x:(PERF.norm(x['name']),x['username']))
    classes=[{'id':row['id'],'name':row['name']} for row in MODEL_DATA._v36_class_rows(app,c,False) if row.get('active')]
    classes.sort(key=lambda x:PERF.norm(x['name']))
    return {'year':year,'students':students,'classes':classes}

def _fill_blank_result_class(app,c,user_id,class_name,year):
    """Resultados do ano sem TURMA passam a mostrar a turma recém-vinculada (análise por turma)."""
    SCHOOL_YEAR.schema(app,c)
    rows=app.db.execute(c,'SELECT id,metadata FROM hmay_performance p WHERE p.user_id=? AND '+SCHOOL_YEAR.year_key_sql('p')+' LIKE ?',
                        (user_id,f'{year}-%')).fetchall()
    stamp=P.now().isoformat();changed=0
    for row in rows:
        try:meta=json.loads(row['metadata'] or '{}')
        except ValueError:continue
        if not isinstance(meta,dict) or str(meta.get('TURMA') or '').strip():continue
        meta['TURMA']=class_name
        app.db.execute(c,'UPDATE hmay_performance SET metadata=?,version=version+1,updated_at=? WHERE id=?',
                       (json.dumps(meta,ensure_ascii=False,separators=(',',':')),stamp,row['id']))
        changed+=1
    return changed

def assign_missing_classes(app,c,user,data):
    """Grava de uma vez a turma escolhida para cada aluno da lista "Alunos sem turma"."""
    items=data.get('items')
    if not isinstance(items,list) or not items:raise ValueError('Escolha a turma de pelo menos um aluno.')
    if len(items)>500:raise ValueError('Salve até 500 alunos por vez.')
    student_classes_schema(app,c)
    _lookup,by_id=_student_class_registry(app,c)
    year=SCHOOL_YEAR.current_year(app,c)
    saved=[];results=0
    for item in items:
        if not isinstance(item,dict):raise ValueError('Lista de alunos inválida.')
        class_id=str(item.get('classId') or '')
        if not class_id:continue
        if class_id not in by_id:raise ValueError('Turma não encontrada. Atualize a página.')
        student=_managed_student(app,c,user,str(item.get('id') or ''))
        current=[r['class_id'] for r in app.db.execute(c,'SELECT class_id FROM hmay_student_classes WHERE user_id=? AND active=1',(student['id'],)).fetchall()]
        set_student_classes(app,c,user,student['id'],sorted(set(current)|{class_id}))
        results+=_fill_blank_result_class(app,c,student['id'],by_id[class_id],year)
        saved.append({'id':student['id'],'name':student['name'],'turma':by_id[class_id]})
    if not saved:raise ValueError('Escolha a turma de pelo menos um aluno.')
    return {'ok':True,'saved':saved,'results':results,**students_without_class(app,c,user)}

# === MEU CRONOGRAMA: INATIVAR, REATIVAR E EXCLUIR ALUNO V3.25.0 ===
# Coordenação e Master. Inativar bloqueia o acesso e tira o aluno das listas e contagens, mas
# mantém cadastro, rotina e resultados (dá para reativar). Excluir é definitivo para o acesso:
# o login é liberado e a conta some das listas; os resultados ficam guardados no histórico.
def _student_for_status(app,c,user,target_id):
    if user.get('role') not in ('master','coordenador'):raise PermissionError('Ação reservada à coordenação e ao Master.')
    lock='' if app.db.local_path else ' FOR UPDATE'
    row=app.db.execute(c,"SELECT id,username,name,role,active FROM hmay_users WHERE id=? AND role IN ('user','aluno')"+lock,(str(target_id or ''),)).fetchone()
    if not row:raise ValueError('Selecione uma conta de aluno.')
    return row

def set_student_active(app,c,user,data):
    row=_student_for_status(app,c,user,data.get('id'))
    active=data.get('active')
    if type(active) is not bool:raise ValueError('Informe se o aluno fica ativo ou inativo.')
    if bool(row['active'])==active:return {'ok':True,'id':row['id'],'active':active,'name':row['name']}
    app.db.execute(c,'UPDATE hmay_users SET active=? WHERE id=?',(1 if active else 0,row['id']))
    if not active:app.db.execute(c,'DELETE FROM hmay_sessions WHERE user_id=?',(row['id'],))
    app.event(c,user,row['id'],'student_reactivated' if active else 'student_deactivated')
    return {'ok':True,'id':row['id'],'active':active,'name':row['name']}

def delete_student(app,c,user,data):
    row=_student_for_status(app,c,user,data.get('id'))
    if str(data.get('username') or '').strip().lower()!=str(row['username']).lower():
        raise ValueError('Digite o login '+row['username']+' para confirmar a exclusão.')
    app.db.execute(c,"UPDATE hmay_users SET role='deleted',active=0,password='!',must_change=0,username=? WHERE id=?",('deleted:'+row['id'],row['id']))
    app.db.execute(c,'DELETE FROM hmay_sessions WHERE user_id=?',(row['id'],))
    student_classes_schema(app,c)
    app.db.execute(c,'UPDATE hmay_student_classes SET active=0,updated_at=?,canceled_at=? WHERE user_id=? AND active=1',
                   (P.now().isoformat(),P.now().isoformat(),row['id']))
    app.event(c,user,row['id'],'student_deleted')
    return {'ok':True,'id':row['id'],'name':row['name']}

def inactive_students(app,c,user):
    if user.get('role') not in ('master','coordenador'):raise PermissionError('Área reservada à coordenação e ao Master.')
    rows=app.db.execute(c,"SELECT id,username,name FROM hmay_users WHERE role IN ('user','aluno') AND active=0 ORDER BY name,username").fetchall()
    return {'students':[{'id':r['id'],'username':r['username'],'name':r['name']} for r in rows]}

def _issue_password(app,c,user,target_id):
    password=random_password()
    app.db.execute(c,'UPDATE hmay_users SET password=?,must_change=1 WHERE id=?',(password_hash(password,PROVISIONAL_ROUNDS),target_id))
    app.db.execute(c,'DELETE FROM hmay_sessions WHERE user_id=?',(target_id,))
    limit=PROVISIONAL.start(app,c,target_id,user['id'])
    app.event(c,user,target_id,'student_password_generated')
    return password,limit

# === SENHA PADRÃO ANTIGA V3.45.0 ===
# Até a v3.44 a importação dava a mesma senha a todos, e ela ficava visível nos arquivos públicos do site. Quem ainda
# não entrou (must_change) continua com ela até a gestão gerar outra. Quem já trocou a senha não é afetado.
LEGACY_BULK_EVENT='account_created_bulk_results'
def exposed_password_students(app,c,user):
    if user.get('role') not in ('master','coordenador'):raise PermissionError('Senhas provisórias reservadas à coordenação e ao Master.')
    rows=app.db.execute(c,"""SELECT u.id,u.name,u.username,p.expires_at FROM hmay_users u LEFT JOIN hmay_provisional p ON p.user_id=u.id
        WHERE u.active=1 AND u.must_change=1 AND u.role IN ('user','aluno')
        AND u.id IN (SELECT target_id FROM hmay_events WHERE kind=?)
        AND u.id NOT IN (SELECT target_id FROM hmay_events WHERE kind IN ('student_password_generated','password_reset','provisional_password_renewed'))
        ORDER BY u.name,u.username""",(LEGACY_BULK_EVENT,)).fetchall()
    # Senha vencida já é recusada no login: não está exposta.
    rows=[r for r in rows if r['expires_at'] is None or int(r['expires_at'])>time.time()]
    turmas=student_classes_by_user(app,c)
    return [{'id':r['id'],'name':r['name'],'username':r['username'],'turma':', '.join(turmas.get(r['id'],[]))} for r in rows]

def replace_exposed_passwords(app,c,user,data):
    ids=data.get('ids')
    if not isinstance(ids,list) or not 1<=len(ids)<=25:raise ValueError('Envie de 1 a 25 alunos por vez.')
    pending={x['id']:x for x in exposed_password_students(app,c,user)}
    out=[]
    for target_id in dict.fromkeys(str(x) for x in ids):
        if target_id in pending:
            password,limit=_issue_password(app,c,user,target_id)
            out.append({**pending[target_id],'password':password,'expiresAt':limit})
    return {'ok':True,'students':out}

def new_student_password(app,c,user,data):
    """Gera outra senha provisória; a anterior deixa de valer e as sessões do aluno são encerradas."""
    row=_managed_student(app,c,user,str(data.get('id') or ''))
    password,limit=_issue_password(app,c,user,row['id'])
    return {'ok':True,'name':row['name'],'username':row['username'],'password':password,
            'expiresAt':PROVISIONAL._display(limit),'days':SCHOOL_YEAR.provisional_days(app,c)}


class App:
    def overview_year(self,c,user):
        return str(_academic_year_active(self,c,user['id']))

    def display_year(self,c,user,target_id):
        """Ano cujos resultados aparecem: o ano ativo de quem olha (gestão) ou o do próprio aluno."""
        if user.get('role') in ('master','coordenador') and str(target_id)!=str(user.get('id')):
            return _academic_year_active(self,c,user['id'])
        return _academic_year_active(self,c,target_id)

    def __init__(self,env=None):
        self.env=dict(os.environ if env is None else env);self.local=self.env.get('LOCAL_TEST')=='1'
        self.owner=username(self.env.get('MASTER_USERNAME','arcmb'))
        self.secret=self.env.get('SECRET_KEY','')
        if not self.secret and self.local:self.secret=secrets.token_urlsafe(48)
        self.db=Database(self.env.get('DATABASE_URL',''),self.env.get('LOCAL_DB',str(BASE/'local_test.sqlite3'))if self.local else None)
        self.hosts={x.strip().lower()for x in self.env.get('ALLOWED_HOSTS','meucronograma.onrender.com').split(',')if x.strip()}
        if self.env.get('RENDER_EXTERNAL_HOSTNAME'):self.hosts.add(self.env['RENDER_EXTERNAL_HOSTNAME'].lower())
        if self.local:self.hosts.update({'localhost','127.0.0.1','testserver'})
    def cookie(self,name,value,age):
        return ('Set-Cookie',f'{name}={value}; Path=/; Max-Age={age}; HttpOnly; SameSite=Lax'+(''if self.local else '; Secure'))
    def reply(self,start,status,body,content_type='application/json; charset=utf-8',headers=None):
        if isinstance(body,(dict,list)):body=encode(body)
        if isinstance(body,str):body=body.encode()
        base=[('Content-Type',content_type),('Content-Length',str(len(body))),('Cache-Control','no-store'),('X-Content-Type-Options','nosniff'),('X-Frame-Options','DENY'),('Referrer-Policy','same-origin'),('Permissions-Policy','camera=(), microphone=(), geolocation=()'),('Content-Security-Policy',"default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'")]
        if not self.local:base.append(('Strict-Transport-Security','max-age=31536000'))
        start(f'{status} {HTTPStatus(status).phrase}',base+(headers or []));return [body]
    def body(self,environ):
        try:length=int(environ.get('CONTENT_LENGTH')or 0)
        except ValueError:raise HTTPError(400,'Tamanho inválido.')
        if not 0<=length<=MAX_BODY:raise HTTPError(413,'Arquivo muito grande. Limite de 5 MB.')
        raw=environ['wsgi.input'].read(length)
        try:
            if 'application/json'in environ.get('CONTENT_TYPE',''):
                result=json.loads(raw.decode(),parse_constant=lambda _: (_ for _ in ()).throw(ValueError()))
                if not isinstance(result,dict):raise ValueError()
                return result
            return {k:v[0]for k,v in parse_qs(raw.decode(),keep_blank_values=True).items()}
        except (ValueError,UnicodeError):raise HTTPError(400,'Dados inválidos.')
    def signed_login_token(self):
        value=str(int(time.time()))+'.'+secrets.token_urlsafe(24)
        return value+'.'+hmac.new(self.secret.encode(),value.encode(),'sha256').hexdigest()
    def valid_login_token(self,token):
        try:
            timestamp,nonce,signature=token.split('.');value=timestamp+'.'+nonce
            return 0<=time.time()-int(timestamp)<=3600 and hmac.compare_digest(signature,hmac.new(self.secret.encode(),value.encode(),'sha256').hexdigest())
        except (ValueError,AttributeError):return False
    def login_page(self,error='',csrf=''):
        return (BASE/'static/login.html').read_text().replace('@@ERROR@@',html.escape(error)).replace('@@CSRF@@',html.escape(csrf)).replace('@@NAME@@','Meu Cronograma')
    def current_user(self,c,cookies):
        token=cookies.get('hmay_session')
        if not token:return None
        digest=hashlib.sha256(token.value.encode()).hexdigest()
        row=self.db.execute(c,'SELECT u.*,s.csrf,s.token_hash,s.expires FROM hmay_sessions s JOIN hmay_users u ON u.id=s.user_id WHERE s.token_hash=? AND s.expires>? AND u.active=1',(digest,int(time.time()))).fetchone()
        return dict(row)if row else None
    def renew_session(self,c,user,cookies):
        """Renova a sessão longa no máximo uma vez por dia. Só a longa tem mais de 12 horas pela frente."""
        stamp=int(time.time());left=int(user['expires'])-stamp
        if left<=SESSION_SHORT or left>SESSION_LONG-86400:return None
        self.db.execute(c,'UPDATE hmay_sessions SET expires=? WHERE token_hash=?',(stamp+SESSION_LONG,user['token_hash']))
        return self.cookie('hmay_session',cookies['hmay_session'].value,SESSION_LONG)
    def user_public(self,u):return {k:u[k]for k in ('id','username','name','role','active','must_change')}
    def require_target(self,user,target,c=None):
        if user['role']=='master' or target==user['id']:return
        if user['role']=='coordenador' and c is not None:
            row=self.db.execute(c,'SELECT role,active FROM hmay_users WHERE id=?',(target,)).fetchone()
            if row and row['role'] in ('user','aluno') and row['active']:return
        raise HTTPError(403,'Você não tem acesso a esta conta.')
    def event(self,c,user,target,kind):self.db.execute(c,'INSERT INTO hmay_events(id,actor_id,target_id,kind,at) VALUES (?,?,?,?,?)',(P.uid(),user['id'],target,kind,P.now().isoformat()))
    def state(self,c,user,target):
        self.require_target(user,target,c)
        row=self.db.execute(c,'SELECT s.*,u.name,u.active FROM hmay_state s JOIN hmay_users u ON u.id=s.user_id WHERE s.user_id=?',(target,)).fetchone()
        if not row:raise HTTPError(404,'Conta não encontrada.')
        p=json.loads(row['profile']);p['name']=row['name']
        return dict(profile=p,version=row['version'],updatedAt=row['updated_at'],serverDate=P.today(),user=self.user_public(user),csrf=user['csrf'],advice=P.ADVICE)
    def __call__(self,e,start):
        # Só publica o status HTTP após o commit. Falhas no commit não podem
        # ser apresentadas como uma confirmação de salvamento ao navegador.
        pending={}
        def prepare(status,headers):pending.update(status=status,headers=headers)
        try:body=self.handle(e,prepare)
        except HTTPError as ex:body=self.reply(prepare,ex.status,dict(error=ex.message))
        except PermissionError as ex:body=self.reply(prepare,403,dict(error=str(ex)))
        except (ValueError,KeyError,TypeError,StopIteration,OverflowError)as ex:
            message=str(ex)if isinstance(ex,ValueError)else 'Dados incompletos ou registro não encontrado.'
            payload=dict(error=message)
            if getattr(ex,'issues',None) is not None:payload.update(issues=ex.issues,total=getattr(ex,'total',len(ex.issues)))
            body=self.reply(prepare,400,payload)
        except Exception:
            LOG.error('Falha interna (%s). Solicitação e credenciais omitidas.',__import__('sys').exc_info()[0].__name__)
            body=self.reply(prepare,503,dict(error='Serviço temporariamente indisponível. Nenhuma confirmação de salvamento foi emitida. Tente novamente.'))
        start(pending['status'],pending['headers']);return body
    def handle(self,e,start):
        host=e.get('HTTP_HOST','').split(':')[0].lower()
        if host not in self.hosts:raise HTTPError(400,'Endereço não autorizado.')
        path=e.get('PATH_INFO','/');method=e.get('REQUEST_METHOD','GET').upper()
        if method not in ('GET','POST'):raise HTTPError(405,'Método não permitido.')
        if path.startswith('/static/'):
            allowed={'app.js':'application/javascript; charset=utf-8','import_fixes.js':'application/javascript; charset=utf-8','style.css':'text/css; charset=utf-8','login.js':'application/javascript; charset=utf-8','performance.js':'application/javascript; charset=utf-8','adaptive.js':'application/javascript; charset=utf-8','selective.js':'application/javascript; charset=utf-8','import_wizard.js':'application/javascript; charset=utf-8','area_tabs.js':'application/javascript; charset=utf-8','coordinator_accounts.js':'application/javascript; charset=utf-8','routine_entries.js':'application/javascript; charset=utf-8','two_tab.js':'application/javascript; charset=utf-8','result_export.js':'application/javascript; charset=utf-8','result_import.js':'application/javascript; charset=utf-8','bulk_accounts_panel.js':'application/javascript; charset=utf-8','school_year.js':'application/javascript; charset=utf-8','missing_classes.js':'application/javascript; charset=utf-8','student_status.js':'application/javascript; charset=utf-8','today_home.js':'application/javascript; charset=utf-8','mobile_layout.js':'application/javascript; charset=utf-8','student_nav.js':'application/javascript; charset=utf-8','page_layout.js':'application/javascript; charset=utf-8','simple_accounts_panel.js':'application/javascript; charset=utf-8','return_to_owner.js':'application/javascript; charset=utf-8','student_summary.js':'application/javascript; charset=utf-8','tri_scores.js':'application/javascript; charset=utf-8','study_schedule.js':'application/javascript; charset=utf-8','schedule_admin_refinement.js':'application/javascript; charset=utf-8','student_guidance.js':'application/javascript; charset=utf-8','review_table_page.js':'application/javascript; charset=utf-8','review_history.js':'application/javascript; charset=utf-8','review_calendar_table.js':'application/javascript; charset=utf-8','discipline_colors.js':'application/javascript; charset=utf-8','responsive_ui_refinement.js':'application/javascript; charset=utf-8','use_guide.js':'application/javascript; charset=utf-8','provisional_renewal.js':'application/javascript; charset=utf-8','student_view_v2.js':'application/javascript; charset=utf-8','motor_profiles.js':'application/javascript; charset=utf-8','school_reports.js':'application/javascript; charset=utf-8','disciplines_catalog.js':'application/javascript; charset=utf-8','enem_items.js':'application/javascript; charset=utf-8','onboarding.js':'application/javascript; charset=utf-8','onboarding_agenda.js':'application/javascript; charset=utf-8','course_goals.js':'application/javascript; charset=utf-8','routine_page.js':'application/javascript; charset=utf-8','tour.js':'application/javascript; charset=utf-8','access_log.js':'application/javascript; charset=utf-8','indicated_activities.js':'application/javascript; charset=utf-8','student_notices.js':'application/javascript; charset=utf-8','board_tools.js':'application/javascript; charset=utf-8','performance_levels.js':'application/javascript; charset=utf-8','csp_style_shim.js':'application/javascript; charset=utf-8','qi_extras.css':'text/css; charset=utf-8','academic_year.js':'application/javascript; charset=utf-8','qi-logo.svg':'image/svg+xml; charset=utf-8','model_data.js':'application/javascript; charset=utf-8','icon.svg':'image/svg+xml','manifest.webmanifest':'application/manifest+json'}
            name=path[len('/static/'):]
            if method!='GET' or name not in allowed:raise HTTPError(404,'Arquivo não encontrado.')
            return self.reply(start,200,(BASE/'static'/name).read_bytes(),allowed[name])
        configured=bool(self.db.configured and len(self.secret)>=32)
        if path=='/healthz':return self.reply(start,200 if configured else 503,dict(service='meucronograma',configured=configured))
        if not configured:
            if path.startswith('/api/'):raise HTTPError(503,'Configuração pendente: banco de dados e chave de segurança.')
            return self.reply(start,503,(BASE/'static/setup.html').read_text(),'text/html; charset=utf-8')
        self.db.initialize(self.owner,self.env.get('MASTER_PASSWORD',''),self.env.get('MAYRA_INITIAL_PASSWORD',''))
        if path=='/readyz' and method=='GET':
            with self.db.connection() as connection:
                self.db.execute(connection, 'SELECT 1').fetchone()
            return self.reply(start,200,dict(service='meucronograma',ready=True,version='2.8'))
        cookies=SimpleCookie()
        try:cookies.load(e.get('HTTP_COOKIE',''))
        except Exception:raise HTTPError(400,'Cookie inválido.')
        if method=='POST':
            origin=e.get('HTTP_ORIGIN')
            if origin:
                parsed=urlparse(origin)
                if parsed.netloc!=e.get('HTTP_HOST') or (not self.local and parsed.scheme!='https'):raise HTTPError(403,'Origem não autorizada.')
            if e.get('HTTP_SEC_FETCH_SITE')=='cross-site':raise HTTPError(403,'Origem não autorizada.')
        if path=='/login' and method=='GET':
            # v3.46.1: favorito, atalho do celular ou endereço salvo em /login não pede a senha de quem já está conectado.
            # /login?trocar=1 mostra a tela mesmo assim, para entrar com outra conta quando a atual não abre.
            if cookies.get('hmay_session') and 'trocar' not in parse_qs(e.get('QUERY_STRING','')):
                with self.db.connection()as c:
                    logged=self.current_user(c,cookies)
                    if logged and not PROVISIONAL.expired(self,c,logged):return self.reply(start,303,'','text/html; charset=utf-8',[('Location','/')])
            token=self.signed_login_token();return self.reply(start,200,self.login_page(csrf=token),'text/html; charset=utf-8',[self.cookie('hmay_login',token,3600)])
        if path=='/login' and method=='POST':
            data=self.body(e);cookie=cookies.get('hmay_login');token=data.get('csrf','')
            if not cookie or not hmac.compare_digest(token,cookie.value)or not self.valid_login_token(token):raise HTTPError(403,'Sessão do formulário expirou. Reabra a tela de login.')
            login=str(data.get('username','')).strip().lower()[:100];password=str(data.get('password',''))
            if len(password)>128:raise HTTPError(400,'Credenciais inválidas.')
            # Limite por login e um limite global por origem. Nunca grava a senha enviada.
            ip=e.get('HTTP_X_FORWARDED_FOR','').split(',')[-1].strip()or e.get('REMOTE_ADDR','local')
            keys=[('user:'+hashlib.sha256(login.encode()).hexdigest(),8),('ip:'+hashlib.sha256(ip.encode()).hexdigest(),40)]
            stamp=int(time.time());error='';new_session=None
            with self.db.connection(write=True)as c:
                for key,limit in keys:
                    self.db.execute(c,'INSERT INTO hmay_attempts(key,hits,until_at) VALUES (?,?,?) ON CONFLICT(key) DO NOTHING',(key,0,stamp+900))
                    row=self.db.execute(c,'SELECT hits,until_at FROM hmay_attempts WHERE key=?'+(''if self.db.local_path else ' FOR UPDATE'),(key,)).fetchone()
                    if row['until_at']<=stamp:self.db.execute(c,'UPDATE hmay_attempts SET hits=0,until_at=? WHERE key=?',(stamp+900,key))
                    elif row['hits']>=limit:error='Muitas tentativas. Aguarde 15 minutos antes de tentar novamente.'
                if not error:
                    user=self.db.execute(c,'SELECT * FROM hmay_users WHERE username=?',(login,)).fetchone()
                    stored=user['password']if user and user['password']!='!' else 'pbkdf2_sha256$600000$dummy$'+'0'*64
                    correct=password_ok(password,stored)
                    if user and correct and user['active'] and PROVISIONAL.expired(self,c,user):
                        error=PROVISIONAL.EXPIRED_MESSAGE
                    elif not user or not correct or not user['active']:
                        error='Login ou senha inválidos.'
                        for key,_ in keys:self.db.execute(c,'UPDATE hmay_attempts SET hits=hits+1 WHERE key=?',(key,))
                    else:
                        self.db.execute(c,'DELETE FROM hmay_attempts WHERE key=?',(keys[0][0],))
                        token=secrets.token_urlsafe(40);csrf=secrets.token_urlsafe(32);age=SESSION_LONG if data.get('remember')else SESSION_SHORT
                        self.db.execute(c,'DELETE FROM hmay_sessions WHERE expires<?',(stamp,))
                        self.db.execute(c,'INSERT INTO hmay_sessions(token_hash,user_id,csrf,expires) VALUES (?,?,?,?)',(hashlib.sha256(token.encode()).hexdigest(),user['id'],csrf,stamp+age));new_session=(token,age)
                        self.event(c,user,user['id'],'login')
                        ACCESS.record_login(self,c,user,hashlib.sha256(token.encode()).hexdigest(),e)
            if error:
                fresh=self.signed_login_token();return self.reply(start,429 if error.startswith('Muitas')else 401,self.login_page(error,fresh),'text/html; charset=utf-8',[self.cookie('hmay_login',fresh,3600)])
            return self.reply(start,303,'','text/html; charset=utf-8',[('Location','/'),self.cookie('hmay_session',new_session[0],new_session[1]),self.cookie('hmay_login','',0)])
        ACCESS.touch(self,cookies,e)
        with self.db.connection(write=method=='POST')as c:
            user=self.current_user(c,cookies)
            if not user:
                if path.startswith('/api/'):raise HTTPError(401,'Sua sessão expirou. Entre novamente antes de salvar.')
                return self.reply(start,303,'','text/html; charset=utf-8',[('Location','/login')])
            renewed=None if path=='/api/logout' else self.renew_session(c,user,cookies)
            if renewed:
                plain=start
                def start(status,headers):plain(status,headers+[renewed])
            if path=='/' and method=='GET':return self.reply(start,200,(BASE/'static/app.html').read_text(),'text/html; charset=utf-8')
            data=self.body(e)if method=='POST'else{}
            if method=='POST' and not hmac.compare_digest(str(e.get('HTTP_X_CSRF_TOKEN','')),user['csrf']):raise HTTPError(403,'Token de segurança inválido. Atualize a página.')
            if path=='/api/logout' and method=='POST':
                self.db.execute(c,'DELETE FROM hmay_sessions WHERE token_hash=?',(user['token_hash'],));return self.reply(start,200,dict(ok=True),headers=[self.cookie('hmay_session','',0)])
            if path!='/api/logout' and PROVISIONAL.expired(self,c,user):raise HTTPError(403,PROVISIONAL.EXPIRED_MESSAGE)
            if user['must_change'] and path not in ('/api/me','/api/password','/api/logout'):raise HTTPError(428,'Troque sua senha provisória antes de continuar.')
            if path=='/api/me' and method=='GET':return self.reply(start,200,dict(user=self.user_public(user),csrf=user['csrf'],serverDate=P.today(),databaseExpiration=self.env.get('DATABASE_EXPIRES_AT','')if user['role']=='master'else''))
            if path=='/api/password' and method=='POST':
                if not password_ok(str(data.get('current','')),user['password']):raise HTTPError(400,'A senha atual não confere.')
                new=valid_password(data.get('password'))
                if new!=data.get('confirm'):raise ValueError('A confirmação da senha não confere.')
                self.db.execute(c,'UPDATE hmay_users SET password=?,must_change=0 WHERE id=?',(password_hash(new),user['id']));PROVISIONAL.clear(self,c,user['id'])
                self.db.execute(c,'DELETE FROM hmay_sessions WHERE user_id=? AND token_hash<>?',(user['id'],user['token_hash']));self.event(c,user,user['id'],'change_password')
                return self.reply(start,200,dict(ok=True))
            query=parse_qs(e.get('QUERY_STRING',''));target=query.get('user',[user['id']])[0]
            if path=='/api/me/login':
                if method!='POST':raise HTTPError(405,'Use POST.')
                return self.reply(start,200,change_own_login(self,c,user,data))
            if path in ('/api/accounts/student-active','/api/accounts/student-delete','/api/accounts/inactive'):
                if user['role'] not in ('master','coordenador'):raise HTTPError(403,'Ação reservada à coordenação e ao Master.')
                if path=='/api/accounts/inactive':
                    if method!='GET':raise HTTPError(405,'Use GET.')
                    return self.reply(start,200,inactive_students(self,c,user))
                if method!='POST':raise HTTPError(405,'Use POST.')
                if path=='/api/accounts/student-active':return self.reply(start,200,set_student_active(self,c,user,data))
                return self.reply(start,200,delete_student(self,c,user,data))
            if path=='/api/accounts/exposed-passwords':
                if user['role'] not in ('master','coordenador'):raise HTTPError(403,'Área reservada à coordenação e ao Master.')
                if method=='GET':return self.reply(start,200,dict(students=exposed_password_students(self,c,user)))
                return self.reply(start,200,replace_exposed_passwords(self,c,user,data))
            if path=='/api/accounts/without-class':
                if user['role'] not in ('master','coordenador'):raise HTTPError(403,'Área reservada à coordenação e ao Master.')
                if method=='GET':return self.reply(start,200,students_without_class(self,c,user))
                if method=='POST':return self.reply(start,200,assign_missing_classes(self,c,user,data))
                raise HTTPError(405,'Use GET ou POST.')
            if path in ('/api/accounts/student-update','/api/accounts/student-password','/api/accounts/student-classes'):
                if user['role'] not in ('master','coordenador'):raise HTTPError(403,'Edição de alunos reservada à coordenação e ao Master.')
                if method!='POST':raise HTTPError(405,'Use POST.')
                if path=='/api/accounts/student-update':return self.reply(start,200,update_student(self,c,user,data))
                if path=='/api/accounts/student-password':return self.reply(start,200,new_student_password(self,c,user,data))
                student=_managed_student(self,c,user,str(data.get('id') or ''))
                return self.reply(start,200,dict(ok=True,turmas=set_student_classes(self,c,user,student['id'],data.get('classIds'))))
            if path.startswith('/api/provisional'):
                return PROVISIONAL.handle(self,c,user,path,method,data,query,start,HTTPError)
            if path.startswith('/api/enem-items/'):
                return ENEM_ITEMS.handle(self,c,user,path,method,data,query,start,HTTPError)
            if path.startswith('/api/disciplines/'):
                return DISCIPLINES.handle(self,c,user,path,method,data,query,start,HTTPError)
            if path.startswith('/api/school-reports/'):
                return SCHOOL_REPORTS.handle(self,c,user,path,method,data,query,start,HTTPError)
            if path.startswith('/api/motor/'):
                return MOTOR.handle(self,c,user,path,method,data,query,start,HTTPError)
            if path.startswith('/api/adaptive'):
                return ADAPT.handle(self,c,user,path,method,data,query,start,HTTPError)
            if path.startswith('/api/model-data'):
                return MODEL_DATA.handle(self,c,user,path,method,data,query,start,HTTPError)
            if path.startswith('/api/workbook'):
                return AREA_WORKBOOK.handle(self,c,user,path,method,data,query,start,HTTPError)
            if path.startswith('/api/exams'):
                return EXAMS.handle(self,c,user,path,method,data,query,start,HTTPError)
            if path.startswith('/api/performance'):
                return PERF.handle(self,c,user,path,method,data,query,start,HTTPError)
            if path=='/api/state' and method=='GET':return self.reply(start,200,self.state(c,user,target))
            if path=='/api/calendar' and method=='GET':
                self.require_target(user,target,c);state=self.state(c,user,target);w=P.week(query.get('week',[P.today()])[0]);p=state['profile']
                blocks=[b for i in range(7)for b in P.fixed_on(p,P.add(w,i))];return self.reply(start,200,dict(fixed=blocks))
            if path=='/api/action' and method=='POST':
                target=str(data.get('user')or user['id']);self.require_target(user,target,c)
                row=self.db.execute(c,'SELECT * FROM hmay_state WHERE user_id=?'+(''if self.db.local_path else ' FOR UPDATE'),(target,)).fetchone()
                if not row:raise HTTPError(404,'Conta não encontrada.')
                if type(data.get('version'))is not int or data['version']!=row['version']:raise HTTPError(409,'Outra sessão salvou alterações. Atualize a página antes de tentar novamente; esta alteração não foi gravada.')
                p=ADAPT.apply_action(self,c,user,target,json.loads(row['profile']),str(data.get('op','')),data.get('data',{}))
                if len(encode(p).encode())>MAX_BODY:raise ValueError('Perfil excede 5 MB. Exporte o histórico e contate o Master.')
                self.db.execute(c,'UPDATE hmay_state SET profile=?,version=version+1,updated_at=? WHERE user_id=?',(encode(p),P.now().isoformat(),target));self.event(c,user,target,'profile:'+data.get('op',''))
                return self.reply(start,200,self.state(c,user,target))
            if path=='/api/accounts/bulk-from-results':
                if user['role'] not in ('master','coordenador'):
                    raise HTTPError(403,'Cadastro em lote reservado ao Master e à coordenação.')
                if method!='POST':raise HTTPError(405,'Use o botão de cadastro em lote.')
                import model_data as BULK_MODEL_DATA
                parsed = BULK_MODEL_DATA._parse({
                    'file': data.get('file'),
                    'filename': data.get('filename',''),
                    'date': data.get('date',''),
                }, False)
                all_students = parsed.get('students', [])
                try:
                    offset = max(0, int(data.get('offset', 0) or 0))
                    raw_limit = data.get('limit')
                    limit = 25 if raw_limit in (None, '') else max(1, min(50, int(raw_limit)))
                except (TypeError, ValueError):
                    raise ValueError('Intervalo do lote inválido.')
                selected_students = all_students[offset:offset + limit]
                try:
                    result = bulk_create_student_accounts(
                        self, c, user, selected_students, data.get('password'), data.get('schoolYear')
                    )
                except PermissionError as exc:
                    raise HTTPError(403, str(exc))
                processed = len(selected_students)
                next_offset = min(len(all_students), offset + processed)
                result['historyYear']=SCHOOL_YEAR.current_year(self,c)-1
                result['batch'] = {
                    'offset': offset, 'processed': processed,
                    'nextOffset': next_offset, 'total': len(all_students),
                    'done': next_offset >= len(all_students),
                }
                return self.reply(start,200,result)
            if path in ('/api/accounts/simple-preview','/api/accounts/simple-create'):
                if user['role'] not in ('master','coordenador'):
                    raise HTTPError(403,'Cadastro de alunos reservado ao Master e à coordenação.')
                if method!='POST':raise HTTPError(405,'Use o botão de cadastro de alunos.')
                if path=='/api/accounts/simple-preview':
                    return self.reply(start,200,simple_student_preview(self,c,user,simple_student_rows(data)))
                return self.reply(start,200,simple_create_student_accounts(self,c,user,data.get('students')))
            if path=='/api/academic-year':
                if method!='GET':raise HTTPError(405,'Use consulta GET.')
                target_id=query.get('user',[user['id']])[0]
                return self.reply(start,200,academic_year_status(self,c,user,target_id,HTTPError))
            if path=='/api/academic-year/open':
                if method!='POST':raise HTTPError(405,'Use POST para abrir o novo ano.')
                target_id=str(data.get('user') or '')
                result=academic_year_open(self,c,user,target_id,data.get('year'),HTTPError)
                return self.reply(start,200,result)
            if path=='/api/academic-year/switch':
                if method!='POST':raise HTTPError(405,'Use POST para alternar o ano.')
                target_id=str(data.get('user') or '')
                result=academic_year_switch(self,c,user,target_id,data.get('year'),HTTPError)
                return self.reply(start,200,result)
            if path=='/api/academic-year/self':
                if user['role'] not in ('master','coordenador'):raise HTTPError(403,'Somente o Master e a coordenação podem trocar o ano letivo.')
                if method!='POST':raise HTTPError(405,'Use POST para consultar o ano.')
                return self.reply(start,200,academic_year_set_self(self,c,user,data.get('year')))
            if path=='/api/layout' or path.startswith('/api/layout/'):
                return self.reply(start,200,PAGE_LAYOUT.route(self,c,user,path,method,data))
            if path=='/api/courses' or path.startswith('/api/courses/'):
                return self.reply(start,200,COURSES.route(self,c,user,path,method,data))
            if path=='/api/levels' or path.startswith('/api/levels/'):
                return self.reply(start,200,LEVELS.route(self,c,user,path,method,data))
            if path.startswith('/api/notices/'):
                return self.reply(start,200,NOTICES.route(self,c,user,path,method,data))
            if path.startswith('/api/activities/'):
                return self.reply(start,200,ACTIVITIES.route(self,c,user,path,method,data))
            if path.startswith('/api/access/'):
                return self.reply(start,200,ACCESS.route(self,c,user,path,method,data))
            if path.startswith('/api/first-access/'):
                return self.reply(start,200,FIRST_ACCESS.route(self,c,user,path,method,data))
            if path.startswith('/api/school-year'):
                return self.reply(start,200,school_year_route(self,c,user,path,method,data))
            if path=='/api/academic-year/comparison':
                if method!='GET':raise HTTPError(405,'Use consulta GET.')
                target_id=query.get('user',[user['id']])[0]
                return self.reply(start,200,academic_year_comparison(self,c,user,target_id,HTTPError))
            if path in ('/api/history/candidates','/api/history/search','/api/history/link','/api/history/link-profile'):
                if user['role'] not in ('master','coordenador'):raise HTTPError(403,'Acesso reservado à gestão.')
                year=SCHOOL_YEAR.current_year(self,c)-1
                if path=='/api/history/candidates' and method=='GET':
                    return self.reply(start,200,dict(year=year,accounts=HISTORY.candidates(self,c,query.get('name',[''])[0].strip(),year)))
                target_id=data.get('target') if method=='POST' else query.get('target',[''])[0]
                student=_academic_year_target(self,c,user,target_id,HTTPError)
                if student['role'] not in ('user','aluno') or _academic_year_active(self,c,target_id)!=year+1:
                    raise ValueError('Selecione um aluno com o ciclo ativo em '+str(year+1)+'.')
                if path=='/api/history/search' and method=='GET':
                    return self.reply(start,200,dict(year=year,accounts=HISTORY.search_accounts(self,c,query.get('q',[''])[0],year,target_id),
                                                     linked=HISTORY.linked_accounts(self,c,target_id,year)))
                if path=='/api/history/link-profile' and method=='POST':
                    HISTORY.link_on_creation(self,c,user,target_id,student['name'],data,year+1)
                    return self.reply(start,200,dict(ok=True))
                if path!='/api/history/link' or method!='POST':raise HTTPError(405,'Método inválido.')
                if data.get('year')!=year:raise ValueError('O ano letivo mudou. Abra o vínculo de novo.')
                source=str(data.get('source') or '')
                if not source and data.get('result'):
                    row=self.db.execute(c,'SELECT user_id FROM hmay_performance WHERE id=?',(data.get('result'),)).fetchone()
                    source=row['user_id'] if row else ''
                if source not in {x['id'] for x in HISTORY.search_accounts(self,c,'',year,target_id,source=source)}:
                    raise ValueError('Cadastro de '+str(year)+' indisponível para vínculo.')
                # O vínculo leva todos os resultados daquela conta no ano anterior.
                HISTORY.link(self,c,user,target_id,year,source,'')
                return self.reply(start,200,dict(ok=True,linked=HISTORY.linked_accounts(self,c,target_id,year)))
            if path=='/api/coordinator/accounts':
                # Dedicated create-only action. The existing Master administration
                # endpoint and target-account permissions remain unchanged.
                if user['role']!='coordenador':
                    raise HTTPError(403,'Cadastro reservado ao coordenador. O Master utiliza o Painel Master.')
                if method!='POST':raise HTTPError(405,'Use o formulário Cadastrar aluno.')
                if set(data)-{'username','name','password','role','historySource','historyYear','classIds'} or data.get('role','aluno')!='aluno':
                    raise HTTPError(403,'O coordenador pode criar somente contas de Aluno. Não pode alterar acessos existentes.')
                if not isinstance(data.get('username'),str) or not isinstance(data.get('name'),str):
                    raise ValueError('Informe o nome e o login do aluno.')
                login=username(data['username']);name=data['name'].strip()
                if not 1<=len(name)<=150:raise ValueError('Nome precisa ter de 1 a 150 caracteres.')
                password=valid_password(data.get('password'))
                if self.db.execute(c,'SELECT id FROM hmay_users WHERE username=?',(login,)).fetchone():
                    raise HTTPError(409,'Esse login já está em uso. Escolha outro login ou solicite revisão ao Master.')
                if self.db.execute(c,"SELECT COUNT(*) AS n FROM hmay_users WHERE role<>'deleted'").fetchone()['n']>=10000:
                    raise ValueError('Limite de 10.000 contas nesta versão.')
                target_id=P.uid();stamp=P.now().isoformat()
                # Conflict handling protects existing accounts even if two staff
                # members submit the same login concurrently.
                created=self.db.execute(c,'INSERT INTO hmay_users(id,username,name,password,role,active,must_change,created_at) VALUES (?,?,?,?,?,?,?,?) ON CONFLICT(username) DO NOTHING',(target_id,login,name,password_hash(password),'aluno',1,1,stamp))
                if created.rowcount!=1:
                    raise HTTPError(409,'Esse login já está em uso. Escolha outro login ou solicite revisão ao Master.')
                profile=P.default_profile(name,target_id)
                self.db.execute(c,'INSERT INTO hmay_state(user_id,profile,version,updated_at) VALUES (?,?,?,?)',(target_id,encode(profile),1,stamp))
                set_student_creation_year(self,c,user['id'],target_id)
                HISTORY.link_on_creation(self,c,user,target_id,name,data,SCHOOL_YEAR.current_year(self,c))
                self.event(c,user,target_id,'account_created_by_coordinator');PROVISIONAL.start(self,c,target_id,user['id'])
                turmas=set_student_classes(self,c,user,target_id,data.get('classIds') or [])
                return self.reply(start,200,dict(ok=True,id=target_id,username=login,role='aluno',must_change=True,turmas=turmas))
            if path=='/api/accounts/delete':
                if user['role']!='master':raise HTTPError(403,'Área exclusiva do Master.')
                if method!='POST':raise HTTPError(405,'Use POST.')
                target_id=data.get('id')
                lock='' if self.db.local_path else ' FOR UPDATE'
                account=self.db.execute(c,'SELECT username,role FROM hmay_users WHERE id=?'+lock,(target_id,)).fetchone()
                if not account:raise HTTPError(404,'Conta não encontrada.')
                if account['role']=='deleted':return self.reply(start,200,dict(ok=True))
                if target_id==user['id'] or account['username']==self.owner:
                    raise HTTPError(403,'Esta conta Master está protegida.')
                if account['username']!=data.get('username'):
                    raise HTTPError(409,'Confira o login antes de excluir.')
                self.db.execute(c,"UPDATE hmay_users SET role='deleted',active=0,password='!',must_change=0,username=? WHERE id=?",('deleted:'+target_id,target_id))
                self.db.execute(c,'DELETE FROM hmay_sessions WHERE user_id=?',(target_id,))
                self.event(c,user,target_id,'account_deleted')
                return self.reply(start,200,dict(ok=True))
            if path=='/api/accounts/reset-password':
                if user['role']!='master':raise HTTPError(403,'Área exclusiva do Master.')
                if method!='POST':raise HTTPError(405,'Use POST.')
                account=self.db.execute(c,"SELECT id,username FROM hmay_users WHERE id=? AND role<>'deleted'"+('' if self.db.local_path else ' FOR UPDATE'),(data.get('id'),)).fetchone()
                if not account:raise HTTPError(404,'Conta não encontrada.')
                if account['id']==user['id'] or account['username']==self.owner:
                    raise HTTPError(403,'Use Minha senha na própria conta.')
                password=password_hash(valid_password(data.get('password','')))
                self.db.execute(c,'UPDATE hmay_users SET password=?,must_change=1 WHERE id=?',(password,account['id']))
                self.db.execute(c,'DELETE FROM hmay_sessions WHERE user_id=?',(account['id'],))
                PROVISIONAL.start_if_student(self,c,account['id'],user['id'])
                self.event(c,user,account['id'],'password_reset')
                return self.reply(start,200,dict(ok=True))
            if path=='/api/accounts/enroll':
                if user['role']!='master':raise HTTPError(403,'Área exclusiva do Master.')
                if method!='POST':raise HTTPError(405,'Use POST para matricular o aluno.')
                target_id=str(data.get('id') or '')
                if target_id==user['id']:raise HTTPError(400,'Selecione uma conta de aluno.')
                year=SCHOOL_YEAR.current_year(self,c)
                if data.get('year')!=year:raise HTTPError(409,'A matrícula é feita no ano letivo vigente ('+str(year)+'). Volte ao ano vigente e atualize o painel.')
                return self.reply(start,200,academic_year_open(self,c,user,target_id,year,HTTPError,registration=True))
            if path=='/api/accounts':
                if user['role']=='coordenador' and method=='GET':
                    year=_academic_year_active(self,c,user['id'])
                    rows=self.db.execute(c,'''SELECT u.id,u.username,u.name,u.role,u.active,u.must_change
                        FROM hmay_users u LEFT JOIN hmay_academic_year y ON y.user_id=u.id
                        WHERE u.active=1 AND (u.id=? OR (u.role IN ('user','aluno') AND
                        (COALESCE(y.active_year,CAST(substr(u.created_at,1,4) AS INTEGER))=?
                        OR EXISTS (SELECT 1 FROM hmay_academic_cycles cy WHERE cy.user_id=u.id AND cy.academic_year=?))))
                        ORDER BY u.name,u.username''',(user['id'],year,year)).fetchall()
                    turmas=student_classes_by_user(self,c)
                    return self.reply(start,200,dict(accounts=[{**self.user_public(row),'turmas':turmas.get(row['id'],[])} for row in rows],academicYear=year))
                if user['role']!='master':raise HTTPError(403,'Área exclusiva do Master.')
                if method=='GET':
                    return self.reply(start,200,master_accounts(self,c,user))
                login=username(data.get('username',''));name=' '.join(str(data.get('name','')).split())
                if not 1<=len(name)<=150:raise ValueError('Nome precisa ter de 1 a 150 caracteres.')
                target_id=data.get('id');password=data.get('password','')
                role=data.get('role')
                if role is not None and role not in ('master','coordenador','especial','aluno','user'):raise ValueError('Perfil de acesso inválido.')
                if target_id:
                    old=self.db.execute(c,"SELECT * FROM hmay_users WHERE id=? AND role<>'deleted'"+('' if self.db.local_path else ' FOR UPDATE'),(target_id,)).fetchone()
                    if not old:raise HTTPError(404,'Conta não encontrada.')
                    if login!=old['username']:
                        if old['username']==self.owner:raise ValueError('O login do Master proprietário é fixo.')
                        login_available(self,c,login,target_id)
                        self.db.execute(c,'UPDATE hmay_users SET username=? WHERE id=?',(login,target_id))
                    active=bool(data.get('active',True))
                    role=role or old['role']
                    if old['username']==self.owner and role!='master':raise ValueError('arcmb permanece Master.')
                    if old['username']==self.owner and not active:raise ValueError('O Master proprietário não pode ser desativado.')
                    if old['username']==self.owner and password:raise ValueError('Use “Minha senha” para alterar a senha do Master proprietário.')
                    self.db.execute(c,'UPDATE hmay_users SET name=?,active=?,role=? WHERE id=?',(name,int(active),role,target_id))
                    if password:
                        self.db.execute(c,'UPDATE hmay_users SET password=?,must_change=1 WHERE id=?',(password_hash(valid_password(password)),target_id));PROVISIONAL.start_if_student(self,c,target_id,user['id'])
                    if password or not active or role!=old['role']:self.db.execute(c,'DELETE FROM hmay_sessions WHERE user_id=?',(target_id,))
                    # Mudar o nome também incrementa versão e evita gravação concorrente silenciosa.
                    row=self.db.execute(c,'SELECT profile FROM hmay_state WHERE user_id=?'+(''if self.db.local_path else ' FOR UPDATE'),(target_id,)).fetchone();p=json.loads(row['profile']);p['name']=name
                    self.db.execute(c,'UPDATE hmay_state SET profile=?,version=version+1,updated_at=? WHERE user_id=?',(encode(p),P.now().isoformat(),target_id))
                    self.event(c,user,target_id,'account_updated')
                else:
                    if self.db.execute(c,'SELECT id FROM hmay_users WHERE username=?',(login,)).fetchone():raise ValueError('Esse login já está cadastrado.')
                    if self.db.execute(c,"SELECT COUNT(*) AS n FROM hmay_users WHERE role<>'deleted'").fetchone()['n']>=10000:raise ValueError('Limite de 10.000 contas nesta versão.')
                    target_id=self.db.create_user(c,login,name,valid_password(password),role or 'user')
                    if role in (None,'user','aluno'):
                        set_student_creation_year(self,c,user['id'],target_id)
                        HISTORY.link_on_creation(self,c,user,target_id,name,data,SCHOOL_YEAR.current_year(self,c))
                        if data.get('classIds'):set_student_classes(self,c,user,target_id,data.get('classIds'))
                    self.event(c,user,target_id,'account_created')
                    PROVISIONAL.start_if_student(self,c,target_id,user['id'])
                return self.reply(start,200,dict(ok=True,id=target_id))
            if path=='/api/audit' and method=='GET':
                if user['role']!='master':raise HTTPError(403,'Área exclusiva do Master.')
                rows=self.db.execute(c,'SELECT e.kind,e.at,a.username AS actor,t.username AS target FROM hmay_events e LEFT JOIN hmay_users a ON a.id=e.actor_id LEFT JOIN hmay_users t ON t.id=e.target_id ORDER BY e.at DESC LIMIT 100').fetchall()
                return self.reply(start,200,dict(events=[dict(x)for x in rows]))
            if path=='/api/backup' and method=='GET':
                self.require_target(user,target,c)
                if query.get('all',[''])[0]=='1':
                    if user['role']!='master':raise HTTPError(403,'Área exclusiva do Master.')
                    profiles=[json.loads(x['profile'])for x in self.db.execute(c,'SELECT profile FROM hmay_state').fetchall()]
                else:profiles=[self.state(c,user,target)['profile']]
                backup=dict(app='ritmo-local',version=1,exportedAt=P.now().isoformat(),scope='all'if len(profiles)>1 else'profile',profiles=profiles)
                return self.reply(start,200,backup,headers=[('Content-Disposition',f'attachment; filename="Meu_Cronograma_{P.today()}.json"')])
            raise HTTPError(404,'Página não encontrada.')

application=App()
if __name__=='__main__':
    from wsgiref.simple_server import make_server
    port=int(os.environ.get('PORT','8765'))
    print(f'Meu Cronograma: http://127.0.0.1:{port} — teste local, não use este servidor em produção.')
    make_server('127.0.0.1',port,application).serve_forever()
