"""Quadro em blocos contínuos, editar atividade, disponibilidade, lista de alunos e destinatários (v3.41.0).

Sempre num SQLite temporário, com logins de verdade pelo WSGI.
"""
from pathlib import Path
import base64
import io
import json
import tempfile
import zipfile

import planner as P
import performance_levels as LV
from verify_release import Client
from webapp import App, student_classes_schema

ROOT = Path(__file__).resolve().parents[1]


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def login(app, username, password):
    client = Client(app, 'testserver')
    client.request('/login')
    result = client.request('/login', {'username': username, 'password': password, 'csrf': client.cookies.get('hmay_login', '')}, form=True)
    require(result['status'] == 303, f'Login failed for {username}: {result["status"]}')
    client.csrf = client.request('/api/me')['data']['csrf']
    return client


def act(client, op, data, status=200):
    state = client.request('/api/state')['data']
    r = client.request('/api/action', {'version': state['version'], 'op': op, 'data': data})
    require(r['status'] == status, f'{op} -> {r["status"]} {r.get("data")}')
    return r['data']


def agenda(free, busy=()):
    entries = [{'day': d, 'start': s, 'end': e, 'kind': 'free', 'activity': ''} for d, s, e in free]
    entries += [{'day': d, 'start': s, 'end': e, 'kind': 'busy', 'activity': a} for d, s, e, a in busy]
    return {'entries': entries, 'schoolConfig': None, 'settings': {'onboardedAt': P.today()}}


def main():
    # --- faixas de disponibilidade (mesma regra da tela) ---
    for minutes, key in ((0, 'red'), (599, 'red'), (600, 'orange'), (1199, 'orange'), (1200, 'blue'), (1799, 'blue'), (1800, 'green'), (4000, 'green')):
        require(LV.free_band(minutes)[0] == key, f'Band for {minutes} min should be {key}.')
    require(LV.free_minutes([{'status': 'available', 'ranges': [{'start': '14:00', 'end': '16:30'}]}, {'status': 'unavailable', 'ranges': []}]) == 150,
            'Only the free blocks count.')

    with tempfile.TemporaryDirectory() as tmp:
        app = App({'LOCAL_TEST': '1', 'LOCAL_DB': str(Path(tmp) / 'v341.sqlite3'), 'MASTER_USERNAME': 'arcmb', 'MASTER_PASSWORD': 'MasterTest991!',
                   'SECRET_KEY': 'x' * 48, 'ALLOWED_HOSTS': 'testserver'})
        app.db.initialize(app.owner, 'MasterTest991!', '')
        with app.db.connection(write=True) as c:
            one = app.db.create_user(c, 'aluno.um', 'Aluno Um', 'AlunoTest991!', 'aluno', False)
            two = app.db.create_user(c, 'aluno.dois', 'Aluno Dois', 'AlunoTest991!', 'aluno', False)
            three = app.db.create_user(c, 'aluno.tres', 'Aluno Tres', 'AlunoTest991!', 'aluno', False)
            app.db.create_user(c, 'coord.v', 'Coord Vera', 'CoordTest991!', 'coordenador', False)
            student_classes_schema(app, c)
            for uid in (one, three):
                app.db.execute(c, "INSERT INTO hmay_student_classes(user_id,class_id,class_name,active,created_at,updated_at) VALUES (?,'t1','Qi Med 01',1,'x','x')", (uid,))
        coord, a, b, t = (login(app, 'coord.v', 'CoordTest991!'), login(app, 'aluno.um', 'AlunoTest991!'),
                          login(app, 'aluno.dois', 'AlunoTest991!'), login(app, 'aluno.tres', 'AlunoTest991!'))

        # --- descrição longa, em várias linhas, na agenda ---
        long_text = 'Retorno p/ Casa: use o Anki para revisar os flash cards.\n' + 'Revise os assuntos teóricos. ' * 20
        profile = act(a, 'week_agenda', agenda([(d, '14:00', '18:00') for d in range(7)], [(0, '19:00', '20:00', long_text)]))['profile']
        require(any(x['title'] == long_text.strip() for x in profile['fixed']), 'The whole multiline description is kept (no 80/250 cut).')
        act(b, 'week_agenda', agenda([(1, '14:00', '16:00')]))

        # --- editar atividade: texto e orientação, sem esbarrar no limite semanal ---
        act(a, 'first_week', {'levels': {'Matemática': 4}, 'topics': [], 'finish': True})
        act(a, 'generate', {'week': P.week(P.today())})
        profile = a.request('/api/state')['data']['profile']
        planned = [x for x in profile['sessions'] if x['status'] == 'planned']
        require(planned, 'The week has study blocks to edit.')
        s = planned[0]
        settings = {**profile['settings'], 'weeklyGoal': 10}
        act(a, 'routine', {'settings': settings, 'availability': profile['availability']})
        same = {'id': s['id'], 'date': s['date'], 'start': P.hm(s['start']), 'end': P.hm(s['end']), 'locked': False}
        done = act(a, 'session', {**same, 'title': 'Lista 3 de Funções', 'guidance': 'Questões 1 a 10.\nAnote as dúvidas.'})['profile']
        edited = next(x for x in done['sessions'] if x['id'] == s['id'])
        require(edited['title'] == 'Lista 3 de Funções' and edited['guidance'] == 'Questões 1 a 10.\nAnote as dúvidas.', f'Activity edited: {edited}')
        require(edited['locked'], 'An edited block is fixed so the recalculation keeps the text.')
        act(a, 'session', {**same, 'title': '  '}, 400)
        moved = {**same, 'start': P.hm(s['start'] + 5), 'end': P.hm(s['end'] + 5)}
        act(a, 'session', moved, 400)  # mudar o horário ainda confere os limites

        # --- lista de alunos: horas livres, faixa e exportação filtrada ---
        levels = coord.request('/api/levels', {})
        require(levels['status'] == 200, f'Levels report: {levels}')
        rows = {r['username']: r for r in levels['data']['rows']}
        require(rows['aluno.um']['free'] == 7 * 240 and rows['aluno.um']['band'] == 'blue', f"Free hours of Aluno Um: {rows['aluno.um']}")
        require(rows['aluno.dois']['free'] == 120 and rows['aluno.dois']['band'] == 'red', f"Free hours of Aluno Dois: {rows['aluno.dois']}")
        export = coord.request('/api/levels/export', {'cls': 'Qi Med 01', 'sort': 'free-asc'})
        require(export['status'] == 200 and export['data']['rows'] == 2, f'Export follows the filters: {export.get("data", {}).get("rows")}')
        with zipfile.ZipFile(io.BytesIO(base64.b64decode(export['data']['content']))) as z:
            sheet = z.read('xl/worksheets/sheet1.xml').decode('utf-8')
        require(sheet.index('Aluno Tres') < sheet.index('Aluno Um') and 'Aluno Dois' not in sheet, 'Smaller free time first; other classes left out.')
        require(a.request('/api/levels/export', {})['status'] == 403, 'Students cannot export the list.')

        # --- destinatários: turma inteira + aluno avulso no mesmo aviso ---
        base = {'title': 'Simulado', 'body': 'Sábado, às 8h.', 'link': '', 'kind': 'comunicado', 'start': P.today(), 'end': ''}
        r = coord.request('/api/notices/save', {**base, 'scope': 'mix', 'targets': ['c:t1', 's:' + two]})
        require(r['status'] == 200, f'Mixed audience saved: {r}')
        for client, who in ((a, 'one'), (b, 'two'), (t, 'three')):
            items = [x['title'] for x in client.request('/api/notices/mine', {})['data']['items']]
            require(items == ['Simulado'], f'The class and the chosen student receive it ({who}).')
        listed = next(x for x in coord.request('/api/notices/list', {})['data']['rows'] if x['title'] == 'Simulado')
        require(listed['scope'] == 'mix' and {x['kind'] for x in listed['targets']} == {'class', 'student'}, f'Mixed targets kept: {listed}')
        require(coord.request('/api/notices/save', {**base, 'title': 'X', 'scope': 'mix', 'targets': ['c:nada']})['status'] == 400, 'Unknown targets are refused.')

    # --- marcadores nas telas ---
    read = lambda name: (ROOT / 'static' / name).read_text(encoding='utf-8')
    app_js, agenda_js, notices_js, levels_js, acts_js = read('app.js'), read('onboarding_agenda.js'), read('student_notices.js'), read('performance_levels.js'), read('indicated_activities.js')
    require("['activities','Atividades indicadas']" not in app_js, 'The separate Atividades indicadas tab left the menu.')
    for marker in ('function boardGrid(all)', 'tl-slot', 'layoutBoard', "'board-note'", 'tl-note'):
        require(marker in app_js, f'Board marker missing: {marker}')
    for marker in ('Como montar a sua semana', 'introSeen', 'freeBand', 'Seu tempo livre para estudar está baixo.', '<textarea name="activity"'):
        require(marker in agenda_js, f'Agenda marker missing: {marker}')
    for marker in ('Destinatários', 'Todas as turmas', 'indeterminate', "scope:'mix'"):
        require(marker in notices_js, f'Recipients marker missing: {marker}')
    for marker in ("'lv-xlsx'", "'lv-pdf'", "'lv-open'", 'lv-scroll', 'id="lv-q"', 'id="lv-band"'):
        require(marker in levels_js, f'Student list marker missing: {marker}')
    require('Editar atividade' in read('study_schedule.js') and 'O que o aluno deve fazer' in read('study_schedule.js'), 'Ajustar horário has Editar atividade.')
    # v3.42.0: a série é perguntada em "Como é a sua semana?" e escolhe o passo da escola e os assuntos.
    onboarding = read('onboarding.js')
    for marker in ('Você ainda está no Ensino Médio?', "data-act=\"ob-school-grade\"", 'Cadastrar horário escolar</strong>. As aulas',
                   'não precisa cadastrar horário escolar', 'obMinutes()>0&&!!ob.grade', 'Quais conteúdos merecem revisão?'):
        require(marker in onboarding, f'Grade question marker missing: {marker}')
    require('cursinho, trabalho e academia' in agenda_js and 'introOptions' in agenda_js, 'Tutorial without the school step for who finished.')
    p = P.default_profile('Ana', 'x')
    P.validate(p)
    p = P.action(p, 'first_week', {'levels': {}, 'topics': [], 'grade': 'concluido', 'finish': True})
    require(p['settings'].get('schoolGrade') == 'concluido', 'The grade "Já concluí" is saved with the first week.')
    require('activity-board-edit' in acts_js and 'can-indicate' in acts_js, 'Management indicates from the student board.')
    for name, text in (('app.js', app_js), ('onboarding_agenda.js', agenda_js), ('student_notices.js', notices_js), ('performance_levels.js', levels_js), ('indicated_activities.js', acts_js)):
        require('style="' not in text, f'No inline style attributes in {name} (CSP).')
    print('MEUCRONOGRAMA_BOARD_V341_CHECK_OK: continuous blocks, edit activity, availability bands, student list export and recipients.', flush=True)


if __name__ == '__main__':
    main()
