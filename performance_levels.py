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
                     'sims': sig.get('sims', 0), 'last': sig.get('lastSimulation', ''), 'motor': states.get(uid, '')})
    order = {'fraco': 0, 'medio': 1, 'mediano': 2, 'alto': 3, '': 4}
    rows.sort(key=lambda r: (order[r['level']], r['media'] if r['media'] is not None else 0, r['name'].lower()))
    classes = []
    for name, b in sorted(by_class.items()):
        medias = b.pop('medias')
        classes.append({'name': name, **b, 'media': round(sum(medias) / len(medias), 1) if medias else None})
    with_data = [r['media'] for r in rows if r['media'] is not None]
    return {'year': year, 'thresholds': t, 'levels': [{'key': k, 'label': l} for k, l in LEVELS], 'counts': counts,
            'media': round(sum(with_data) / len(with_data), 1) if with_data else None, 'classes': classes, 'rows': rows,
            'windowDays': cfg['thresholds']['windowDays']}


def route(app, c, user, path, method, data):
    if path == '/api/levels' and method == 'POST':
        return report(app, c, user)
    if path == '/api/levels/save' and method == 'POST':
        save_thresholds(app, c, user, data)
        return report(app, c, user)
    raise ValueError('Ação de níveis desconhecida.')
