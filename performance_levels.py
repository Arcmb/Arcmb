"""Níveis de desempenho dos alunos (v3.36.0).

Junto com o Motor de estudos, em Configurações. Usa a média ENEM sem bônus dos simulados
completos (a mesma do motor) nos últimos 12 meses e classifica cada aluno do ano letivo:
Fraco, Médio, Mediano ou Alto. Os limites são editáveis pela coordenação e pelo Master.
A classificação é só para a gestão: o aluno não vê o nível.
"""
import json

import motor_profiles as MOTOR
import planner as P

LEVELS = (('fraco', 'Fraco'), ('medio', 'Médio'), ('mediano', 'Mediano'), ('alto', 'Alto'))
DEFAULT = {'medio': 550, 'mediano': 650, 'alto': 760}
_KEY = 'motor:levels'


def _require_manager(user):
    if user.get('role') not in ('master', 'coordenador'):
        raise PermissionError('Somente a coordenação e o Master veem os níveis de desempenho.')


def thresholds(app, c):
    import school_year as SY
    raw = SY.get_setting(app, c, _KEY, '')
    try:
        value = json.loads(raw) if raw else {}
    except (TypeError, ValueError):
        value = {}
    out = dict(DEFAULT)
    for k in DEFAULT:
        if isinstance(value.get(k), (int, float)):
            out[k] = value[k]
    return out


def save_thresholds(app, c, user, data):
    _require_manager(user)
    import school_year as SY
    out = {}
    for k in DEFAULT:
        try:
            out[k] = round(float(str(data.get(k)).replace(',', '.')), 1)
        except (TypeError, ValueError):
            raise ValueError('Informe os três limites em números.')
        if not 0 < out[k] < 1000:
            raise ValueError('Os limites ficam entre 0 e 1000.')
    if not out['medio'] < out['mediano'] < out['alto']:
        raise ValueError('Os limites precisam crescer: Médio < Mediano < Alto.')
    SY.set_setting(app, c, _KEY, json.dumps(out), user['id'])
    app.event(c, user, user['id'], 'performance_levels_saved')
    return out


def level_of(media, t):
    if media is None:
        return ''
    if media >= t['alto']:
        return 'alto'
    if media >= t['mediano']:
        return 'mediano'
    if media >= t['medio']:
        return 'medio'
    return 'fraco'


# v3.41.0: disponibilidade semanal para estudo (soma dos blocos "Livre para estudo").
# Mesma regra de freeBand em static/onboarding_agenda.js.
BANDS = (('red', 'Muito pouco tempo', 600), ('orange', 'Pouco tempo', 1200), ('blue', 'Disponibilidade moderada', 1800),
         ('green', 'Disponibilidade excelente', None))


def free_band(minutes):
    for key, label, limit in BANDS:
        if limit is None or minutes < limit:
            return key, label
    return BANDS[-1][:2]


def free_minutes(availability):
    total = 0
    for day in availability if isinstance(availability, list) else []:
        if not isinstance(day, dict) or day.get('status') != 'available':
            continue
        for r in day.get('ranges') or []:
            try:
                total += max(0, P.minute(r['end']) - P.minute(r['start']))
            except (KeyError, TypeError, ValueError):
                continue
    return total


# v3.43.0: horas de estudo planejadas na semana atual (estudos e revisões do Quadro), com o nível.
STUDY = (('insuficiente', 'Insuficiente', 1200), ('moderado', 'Moderado', 1800), ('padrao', 'Dentro do padrão', None))


def study_level(minutes, planned=True):
    if not planned:
        return 'sem'
    for key, _, limit in STUDY:
        if limit is None or minutes < limit:
            return key
    return STUDY[-1][0]


def study_minutes(profile, week_start=None):
    """Minutos de estudo e revisão planejados (ou feitos) na semana; None quando não há plano nessa semana."""
    start = week_start or P.week(P.today())
    end = P.add(start, 6)
    sessions = [x for x in (profile or {}).get('sessions') or [] if isinstance(x, dict) and start <= str(x.get('date') or '') <= end
                and x.get('kind') in ('study', 'review')]
    if not sessions:
        return None
    return sum(max(0, int(x.get('end') or 0) - int(x.get('start') or 0)) for x in sessions if x.get('status') != 'missed')


def _profiles(app, c, ids):
    out = {}
    if not ids:
        return out
    for r in app.db.execute(c, 'SELECT user_id,profile FROM hmay_state').fetchall():
        if r['user_id'] in ids:
            try:
                out[r['user_id']] = json.loads(r['profile']) or {}
            except (TypeError, ValueError):
                out[r['user_id']] = {}
    return out


def _availability(app, c, ids):
    """Disponibilidade de cada aluno do ano (perfil ilegível conta como sem horário livre)."""
    out = {}
    if not ids:
        return out
    for r in app.db.execute(c, 'SELECT user_id,profile FROM hmay_state').fetchall():
        if r['user_id'] in ids:
            try:
                out[r['user_id']] = (json.loads(r['profile']) or {}).get('availability') or []
            except (TypeError, ValueError, AttributeError):
                out[r['user_id']] = []
    return out


def report(app, c, user):
    _require_manager(user)
    import results_store as RS
    import school_year as SY
    import webapp as W
    MOTOR.schema(app, c)
    cfg = MOTOR.load_config(app, c)
    t = thresholds(app, c)
    year = SY.current_year(app, c)
    people = SY.students_in_year(app, c, year)
    links = W._student_class_links(app, c)
    cutoff = P.add(P.today(), -int(cfg['thresholds']['windowDays']))
    perf = {}
    for rec in RS.STORE.records(app, c):
        if rec.date >= cutoff and rec.user in people:
            perf.setdefault(rec.user, []).append(rec)
    states = {}
    for r in app.db.execute(c, 'SELECT user_id,data FROM hmay_motor_profile').fetchall():
        st = MOTOR._json(r['data'], {})
        if st.get('current') in MOTOR.PROFILE_KEYS:
            states[r['user_id']] = cfg['profiles'][st['current']]['label']
    avail = _availability(app, c, set(people))
    profiles = _profiles(app, c, set(people))
    rows = []
    counts = {k: 0 for k, _ in LEVELS}
    counts['sem'] = 0
    by_class = {}
    for uid, (name, login) in people.items():
        recs = perf.get(uid, [])
        sig = MOTOR.signals_from_rows([(rec.date, rec.md, rec.metrics()) for rec in recs], {}, cfg) if recs else {'sims': 0, 'media': None, 'accuracy': None, 'lastSimulation': ''}
        level = level_of(sig.get('media'), t)
        counts[level or 'sem'] += 1
        classes = sorted(x['name'] for x in (links.get(uid) or {}).values()) or ['Sem turma']
        for cls in classes:
            b = by_class.setdefault(cls, {k: 0 for k, _ in LEVELS} | {'sem': 0, 'medias': []})
            b[level or 'sem'] += 1
            if sig.get('media') is not None:
                b['medias'].append(sig['media'])
        rows.append({'id': uid, 'name': name, 'username': login, 'classes': classes, 'level': level, 'media': sig.get('media'),
                     'accuracy': round(sig['accuracy'] * 100, 1) if sig.get('accuracy') is not None else None,
                     'sims': sig.get('sims', 0), 'last': sig.get('lastSimulation', ''), 'motor': states.get(uid, ''),
                     'free': free_minutes(avail.get(uid)), 'band': free_band(free_minutes(avail.get(uid)))[0],
                     **_study_row(profiles.get(uid))})
    order = {'fraco': 0, 'medio': 1, 'mediano': 2, 'alto': 3, '': 4}
    rows.sort(key=lambda r: (order[r['level']], r['media'] if r['media'] is not None else 0, r['name'].lower()))
    classes = []
    for name, b in sorted(by_class.items()):
        medias = b.pop('medias')
        classes.append({'name': name, **b, 'media': round(sum(medias) / len(medias), 1) if medias else None})
    with_data = [r['media'] for r in rows if r['media'] is not None]
    return {'year': year, 'thresholds': t, 'levels': [{'key': k, 'label': l} for k, l in LEVELS], 'counts': counts,
            'media': round(sum(with_data) / len(with_data), 1) if with_data else None, 'classes': classes, 'rows': rows,
            'windowDays': cfg['thresholds']['windowDays'], 'bands': [{'key': k, 'label': l} for k, l, _ in BANDS],
            'study': [{'key': k, 'label': l, 'limit': m} for k, l, m in STUDY]}


def route(app, c, user, path, method, data):
    if path == '/api/levels' and method == 'POST':
        return report(app, c, user)
    if path == '/api/levels/save' and method == 'POST':
        save_thresholds(app, c, user, data)
        return report(app, c, user)
    if path == '/api/levels/export' and method == 'POST':
        return export_xlsx(app, c, user, data)
    raise ValueError('Ação de níveis desconhecida.')


# ---------- v3.41.0: consulta e exportação da lista de alunos ----------
def _plain(text):
    import unicodedata
    return ''.join(ch for ch in unicodedata.normalize('NFD', str(text or '')) if unicodedata.category(ch) != 'Mn').lower()


def _study_row(profile):
    minutes = study_minutes(profile)
    return {'study': minutes or 0, 'studyLevel': study_level(minutes or 0, minutes is not None)}


def filter_rows(rows, data):
    """Mesmos filtros da tela (busca, turma, nível, disponibilidade e ordem), para exportar tudo o que foi filtrado."""
    data = data if isinstance(data, dict) else {}
    q = _plain(data.get('q')).strip()
    cls, level, band, sort, study = (str(data.get(k) or '') for k in ('cls', 'level', 'band', 'sort', 'study'))
    out = [r for r in rows
           if (not q or q in _plain(r['name'] + ' ' + r['username']))
           and (not cls or cls in r['classes'])
           and (not level or (level == 'sem' and not r['level']) or r['level'] == level)
           and (not band or r.get('band') == band)
           and (not study or r.get('studyLevel') == study)]
    if sort in ('free-asc', 'free-desc'):
        out.sort(key=lambda r: (r.get('free', 0), r['name'].lower()), reverse=sort == 'free-desc')
    elif sort in ('study-asc', 'study-desc'):
        out.sort(key=lambda r: (r.get('study', 0), r['name'].lower()), reverse=sort == 'study-desc')
    return out


def _hours(minutes):
    h, m = divmod(int(minutes or 0), 60)
    return f'{h}h{m:02d}' if m else f'{h}h'


def export_xlsx(app, c, user, data):
    from xml.sax.saxutils import escape
    import base64
    import io
    import zipfile
    d = report(app, c, user)
    rows = filter_rows(d['rows'], data)
    labels = dict(LEVELS)
    bands = {k: l for k, l, _ in BANDS}
    studies = {k: l for k, l, _ in STUDY}
    studies['sem'] = 'Sem plano nesta semana'
    head = ['Aluno', 'Login', 'Turma', 'Nível', 'Média ENEM', 'Acerto (%)', 'Simulados', 'Perfil do motor',
            'Tempo livre por semana', 'Minutos livres', 'Disponibilidade', 'Estudo na semana', 'Minutos de estudo', 'Horas de estudo']
    table = [head] + [[r['name'], r['username'], ', '.join(r['classes']), labels.get(r['level'], 'Sem simulado'),
                       r['media'], r['accuracy'], r['sims'], r['motor'] or '', _hours(r['free']), r['free'], bands.get(r['band'], ''),
                       _hours(r['study']), r['study'], studies.get(r['studyLevel'], '')]
                      for r in rows]

    def cell(ref, value, style):
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            return f'<c r="{ref}" s="{style}"><v>{value}</v></c>'
        if value is None or value == '':
            return f'<c r="{ref}" s="{style}"/>'
        return f'<c r="{ref}" s="{style}" t="inlineStr"><is><t xml:space="preserve">{escape(str(value))}</t></is></c>'
    cols = 'ABCDEFGHIJKLMN'
    body = ''.join(f'<row r="{i}">' + ''.join(cell(f'{cols[j]}{i}', v, 1 if i == 1 else 0) for j, v in enumerate(line)) + '</row>'
                   for i, line in enumerate(table, 1))
    widths = [34, 24, 22, 14, 12, 11, 10, 18, 14, 10, 24, 14, 12, 22]
    ns = 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'
    rel = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'
    pkg = 'http://schemas.openxmlformats.org/package/2006/relationships'
    sheet = (f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><worksheet xmlns="{ns}"><sheetViews><sheetView workbookViewId="0">'
             '<pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/></sheetView></sheetViews><cols>'
             + ''.join(f'<col min="{i}" max="{i}" width="{w}" customWidth="1"/>' for i, w in enumerate(widths, 1))
             + f'</cols><sheetData>{body}</sheetData><autoFilter ref="A1:N{len(table)}"/></worksheet>')
    parts = {
        '[Content_Types].xml': '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                               '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/>'
                               '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
                               '<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
                               '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/></Types>',
        '_rels/.rels': f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="{pkg}"><Relationship Id="rId1" Type="{rel}/officeDocument" Target="xl/workbook.xml"/></Relationships>',
        'xl/workbook.xml': f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><workbook xmlns="{ns}" xmlns:r="{rel}"><sheets><sheet name="Alunos" sheetId="1" r:id="rId1"/></sheets>'
                           '<definedNames><definedName name="_xlnm._FilterDatabase" localSheetId="0" hidden="1">Alunos!$A$1:$N$' + str(len(table)) + '</definedName></definedNames></workbook>',
        'xl/_rels/workbook.xml.rels': f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="{pkg}"><Relationship Id="rId1" Type="{rel}/worksheet" Target="worksheets/sheet1.xml"/>'
                                      f'<Relationship Id="rId2" Type="{rel}/styles" Target="styles.xml"/></Relationships>',
        'xl/styles.xml': f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><styleSheet xmlns="{ns}"><fonts count="2"><font><sz val="11"/><name val="Calibri"/></font>'
                         '<font><b/><color rgb="FFFFFFFF"/><sz val="11"/><name val="Calibri"/></font></fonts><fills count="3"><fill><patternFill patternType="none"/></fill>'
                         '<fill><patternFill patternType="gray125"/></fill><fill><patternFill patternType="solid"><fgColor rgb="FF8F2F42"/><bgColor indexed="64"/></patternFill></fill></fills>'
                         '<borders count="1"><border/></borders><cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
                         '<cellXfs count="2"><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/><xf numFmtId="0" fontId="1" fillId="2" borderId="0" xfId="0" applyFont="1" applyFill="1"/></cellXfs>'
                         '<cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles></styleSheet>',
        'xl/worksheets/sheet1.xml': sheet,
    }
    out = io.BytesIO()
    with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as z:
        for path, text in parts.items():
            z.writestr(path, text.encode('utf-8'))
    return {'filename': f'Alunos_{P.today()}.xlsx', 'rows': len(rows),
            'mime': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
            'content': base64.b64encode(out.getvalue()).decode('ascii')}
