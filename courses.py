"""Cursos da UFPA e da UEPA e notas de corte (v3.34.0).

Cada linha é a nota de corte de uma combinação de universidade, curso, campus, modalidade
(ampla concorrência ou cota) e chamada. Só o Master inclui, altera e apaga linhas; todos os
usuários logados leem a tabela, que alimenta o passo "Qual é o seu objetivo?" do primeiro acesso.
"""
import re

import planner as P

UNIVERSITIES = ('UFPA', 'UEPA')
MAX_ROWS = 5000
_ready = set()


def _db_key(app):
    return str(getattr(app.db, 'local_path', None) or getattr(app.db, 'url', '') or id(app.db))


def schema(app, c):
    key = _db_key(app)
    if key in _ready:
        return
    app.db.execute(c, 'CREATE TABLE IF NOT EXISTS hmay_course_cutoffs (id TEXT PRIMARY KEY, university TEXT NOT NULL, '
                      'course TEXT NOT NULL, campus TEXT NOT NULL, modality TEXT NOT NULL, call_label TEXT NOT NULL, '
                      'score REAL, updated_by TEXT NOT NULL, updated_at TEXT NOT NULL)')
    app.db.execute(c, 'CREATE UNIQUE INDEX IF NOT EXISTS hmay_course_cutoffs_key ON hmay_course_cutoffs '
                      '(university, course, campus, modality, call_label)')
    _ready.add(key)


def _require_master(user):
    if user.get('role') != 'master':
        raise PermissionError('Somente o Master cadastra cursos e notas de corte.')


def _text(value, label, limit=120, required=True):
    text = re.sub(r'\s+', ' ', str(value if value is not None else '')).strip()
    if required and not text:
        raise ValueError(f'Informe {label}.')
    if len(text) > limit:
        raise ValueError(f'{label[0].upper() + label[1:]} muito longo (até {limit} caracteres).')
    return text


def _score(value):
    if value is None or str(value).strip() == '':
        return None
    raw = str(value).strip().replace(' ', '')
    if ',' in raw and '.' in raw:
        raw = raw.replace('.', '').replace(',', '.')
    else:
        raw = raw.replace(',', '.')
    try:
        score = float(raw)
    except ValueError:
        raise ValueError(f'Nota de corte inválida: {value}.')
    if not 0 <= score <= 1000:
        raise ValueError('A nota de corte deve ficar entre 0 e 1000.')
    return round(score, 2)


def clean_row(data):
    university = _text(data.get('university'), 'a universidade', 10).upper()
    if university not in UNIVERSITIES:
        raise ValueError('Universidade deve ser UFPA ou UEPA.')
    return {
        'university': university,
        'course': _text(data.get('course'), 'o curso'),
        'campus': _text(data.get('campus'), 'o campus'),
        'modality': _text(data.get('modality'), 'a cota ou modalidade', 160),
        'call_label': _text(data.get('call') if 'call' in data else data.get('call_label'), 'a chamada', 40),
        'score': _score(data.get('score')),
    }


def rows(app, c):
    schema(app, c)
    out = []
    for r in app.db.execute(c, 'SELECT id,university,course,campus,modality,call_label,score FROM hmay_course_cutoffs '
                               'ORDER BY university,course,campus,modality,call_label').fetchall():
        out.append({'id': r['id'], 'university': r['university'], 'course': r['course'], 'campus': r['campus'],
                    'modality': r['modality'], 'call': r['call_label'],
                    'score': None if r['score'] is None else float(r['score'])})
    return out


def _upsert(app, c, user, row, row_id=''):
    if row_id:
        found = app.db.execute(c, 'SELECT id FROM hmay_course_cutoffs WHERE id=?', (row_id,)).fetchone()
        if not found:
            raise ValueError('Linha não encontrada.')
        clash = app.db.execute(c, 'SELECT id FROM hmay_course_cutoffs WHERE university=? AND course=? AND campus=? AND modality=? '
                                  'AND call_label=? AND id<>?',
                               (row['university'], row['course'], row['campus'], row['modality'], row['call_label'], row_id)).fetchone()
        if clash:
            raise ValueError('Já existe uma linha com essa universidade, curso, campus, modalidade e chamada.')
        app.db.execute(c, 'UPDATE hmay_course_cutoffs SET university=?,course=?,campus=?,modality=?,call_label=?,score=?,'
                          'updated_by=?,updated_at=? WHERE id=?',
                       (row['university'], row['course'], row['campus'], row['modality'], row['call_label'], row['score'],
                        user['id'], P.now().isoformat(), row_id))
        return 'updated'
    existing = app.db.execute(c, 'SELECT id FROM hmay_course_cutoffs WHERE university=? AND course=? AND campus=? AND modality=? '
                                 'AND call_label=?',
                              (row['university'], row['course'], row['campus'], row['modality'], row['call_label'])).fetchone()
    if existing:
        app.db.execute(c, 'UPDATE hmay_course_cutoffs SET score=?,updated_by=?,updated_at=? WHERE id=?',
                       (row['score'], user['id'], P.now().isoformat(), existing['id']))
        return 'updated'
    count = app.db.execute(c, 'SELECT COUNT(*) AS n FROM hmay_course_cutoffs').fetchone()['n']
    if count >= MAX_ROWS:
        raise ValueError(f'Limite de {MAX_ROWS} linhas atingido.')
    app.db.execute(c, 'INSERT INTO hmay_course_cutoffs(id,university,course,campus,modality,call_label,score,updated_by,updated_at) '
                      'VALUES (?,?,?,?,?,?,?,?,?)',
                   (P.uid(), row['university'], row['course'], row['campus'], row['modality'], row['call_label'], row['score'],
                    user['id'], P.now().isoformat()))
    return 'created'


_HEADER_WORDS = ('universidade', 'curso', 'campus')


def parse_paste(text):
    """Linhas coladas de uma planilha: Universidade, Curso, Campus, Cota ou modalidade, Nota de corte, Chamada.
    Separadas por tabulação (Excel/Google Planilhas) ou ponto e vírgula. Cabeçalho é ignorado."""
    out = []
    for number, line in enumerate(str(text or '').splitlines(), 1):
        if not line.strip():
            continue
        parts = line.split('\t') if '\t' in line else line.split(';')
        parts = [p.strip() for p in parts]
        if number == 1 and all(w in ' '.join(parts).lower() for w in _HEADER_WORDS):
            continue
        if len(parts) < 6:
            raise ValueError(f'Linha {number}: são 6 colunas (universidade, curso, campus, modalidade, nota, chamada).')
        try:
            out.append(clean_row({'university': parts[0], 'course': parts[1], 'campus': parts[2], 'modality': parts[3],
                                  'score': parts[4], 'call': parts[5]}))
        except ValueError as error:
            raise ValueError(f'Linha {number}: {error}')
    if not out:
        raise ValueError('Cole pelo menos uma linha.')
    if len(out) > MAX_ROWS:
        raise ValueError(f'Envie até {MAX_ROWS} linhas por vez.')
    return out


def route(app, c, user, path, method, data):
    schema(app, c)
    if path == '/api/courses' and method == 'GET':
        return {'rows': rows(app, c), 'canEdit': user.get('role') == 'master'}
    if method != 'POST':
        raise ValueError('Use POST.')
    _require_master(user)
    if path == '/api/courses/save':
        result = _upsert(app, c, user, clean_row(data), str(data.get('id') or ''))
        app.event(c, user, user['id'], 'course_cutoff_' + result)
        return {'ok': True, 'result': result, 'rows': rows(app, c)}
    if path == '/api/courses/delete':
        ids = data.get('ids') if isinstance(data.get('ids'), list) else [data.get('id')]
        ids = [str(x) for x in ids if x][:MAX_ROWS]
        if not ids:
            raise ValueError('Escolha a linha a apagar.')
        for row_id in ids:
            app.db.execute(c, 'DELETE FROM hmay_course_cutoffs WHERE id=?', (row_id,))
        app.event(c, user, user['id'], 'course_cutoff_deleted')
        return {'ok': True, 'rows': rows(app, c)}
    if path == '/api/courses/import':
        counts = {'created': 0, 'updated': 0}
        for row in parse_paste(data.get('text')):
            counts[_upsert(app, c, user, row)] += 1
        app.event(c, user, user['id'], 'course_cutoff_import')
        return {'ok': True, **counts, 'rows': rows(app, c)}
    raise ValueError('Ação de cursos desconhecida.')
