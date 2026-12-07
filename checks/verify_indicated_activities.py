"""Atividades indicadas pela gestão, tipos prontos na agenda e pausas no Quadro (v3.38.0).

Sempre num SQLite temporário, com logins de verdade pelo WSGI.
"""
from pathlib import Path
import tempfile

import planner as P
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


def main():
    with tempfile.TemporaryDirectory() as tmp:
        app = App({'LOCAL_TEST': '1', 'LOCAL_DB': str(Path(tmp) / 'act.sqlite3'), 'MASTER_USERNAME': 'arcmb', 'MASTER_PASSWORD': 'MasterTest991!',
                   'SECRET_KEY': 'x' * 48, 'ALLOWED_HOSTS': 'testserver'})
        app.db.initialize(app.owner, 'MasterTest991!', '')
        with app.db.connection(write=True) as c:
            one = app.db.create_user(c, 'aluno.um', 'Aluno Um', 'AlunoTest991!', 'aluno', False)
            two = app.db.create_user(c, 'aluno.dois', 'Aluno Dois', 'AlunoTest991!', 'aluno', False)
            app.db.create_user(c, 'coord.at', 'Coord Ana', 'CoordTest991!', 'coordenador', False)
            student_classes_schema(app, c)
            app.db.execute(c, "INSERT INTO hmay_student_classes(user_id,class_id,class_name,active,created_at,updated_at) VALUES (?,'t1','Qi Med 01',1,'x','x')", (one,))
        coord, a, b = login(app, 'coord.at', 'CoordTest991!'), login(app, 'aluno.um', 'AlunoTest991!'), login(app, 'aluno.dois', 'AlunoTest991!')
        master = login(app, 'arcmb', 'MasterTest991!')
        sunday = P.week(P.today())
        day = P.add(sunday, 3)

        def seen(client, week=sunday, **extra):
            r = client.request('/api/activities/week', {'week': week, **extra})
            require(r['status'] == 200, f'Week failed: {r}')
            return [(x['title'], x['date']) for x in r['data']['items']]

        base = {'title': 'Lista 3', 'details': 'Questões 1 a 10', 'discipline': 'Química', 'link': 'https://exemplo.com/lista', 'day': day,
                'start': '14:30', 'end': '15:20', 'until': '', 'scope': 'all', 'targets': []}
        r = coord.request('/api/activities/save', base)
        require(r['status'] == 200 and len(r['data']['rows']) == 1, f'Coordination indicates an activity: {r}')
        everyone = r['data']['rows'][0]
        item = a.request('/api/activities/week', {'week': sunday})['data']['items'][0]
        require((item['startMin'], item['endMin'], item['by'], item['link']) == (870, 920, 'Coord Ana', base['link']), f'Student sees the details: {item}')
        require(seen(b) == [('Lista 3', day)], 'An activity for everyone reaches every student.')
        saved = master.request('/api/activities/save', {**base, 'title': 'Só a turma', 'scope': 'class', 'targets': ['t1'], 'until': P.add(day, 14)})
        require(saved['status'] == 200, f'Master indicates for a class: {saved}')
        require(('Só a turma', day) in seen(a) and ('Só a turma', day) not in seen(b), 'Only the class receives it.')
        require(('Só a turma', P.add(day, 14)) in seen(a, P.add(sunday, 14)) and not any(t == 'Só a turma' for t, _ in seen(a, P.add(sunday, 21))),
                'Weekly repetition stops on the chosen date.')
        coord.request('/api/activities/save', {**base, 'title': 'Só o Dois', 'scope': 'student', 'targets': [two]})
        require(('Só o Dois', day) in seen(b) and ('Só o Dois', day) not in seen(a), 'Only the chosen student receives it.')
        require(('Só o Dois', day) in seen(coord, user=two), 'Coordination sees the board of the student.')
        require(a.request('/api/activities/week', {'week': sunday, 'user': two})['status'] == 403, 'A student cannot read the activities of another.')
        for path, data in (('save', base), ('list', {}), ('delete', {'id': everyone['id']})):
            require(a.request('/api/activities/' + path, data)['status'] == 403, f'Students cannot {path} activities.')
        for change in ({'title': ' '}, {'end': '14:00'}, {'link': 'javascript:alert(1)'}, {'until': day}, {'scope': 'class', 'targets': ['x']}, {'day': 'ontem'}):
            require(coord.request('/api/activities/save', {**base, **change})['status'] == 400, f'Invalid data must be refused: {change}')
        coord.request('/api/activities/save', {**base, 'id': everyone['id'], 'title': 'Lista 4'})
        require(('Lista 4', day) in seen(a) and ('Lista 3', day) not in seen(a), 'Editing changes the same activity.')
        coord.request('/api/activities/delete', {'id': everyone['id']})
        require(('Lista 4', day) not in seen(a), 'A deleted activity leaves the board.')
        before = a.request('/api/state')['data']['profile']
        require(not before['sessions'] and not before['fixed'], 'An indication does not change the schedule.')

    agenda = (ROOT / 'static' / 'onboarding_agenda.js').read_text(encoding='utf-8')
    for marker in ("'Academia'", "'Deslocamento'", "'Almoço'", "'Janta'", "'Outra atividade'", 'Repetir também em', 'Escreva qual é a atividade.'):
        require(marker in agenda, f'Agenda marker missing: {marker}')
    routine = (ROOT / 'static' / 'routine_page.js').read_text(encoding='utf-8')
    require('function pausesOn(d,fixed)' in routine and 'grid-event pause' in routine and '!x.indicated' in routine, 'Breaks between blocks on the board.')
    js = (ROOT / 'static' / 'indicated_activities.js').read_text(encoding='utf-8')
    for marker in ('act-badge', 'act-chip', "'mouseover'", "acts['activity-open']", 'Indicar atividade', 'rel="noopener noreferrer"'):
        require(marker in js, f'Activities marker missing: {marker}')
    require('style="' not in js, 'No inline style attributes (CSP).')
    print('MEUCRONOGRAMA_INDICATED_ACTIVITIES_CHECK_OK: audience, weekly repetition, permissions, ready-made activities and breaks.', flush=True)


if __name__ == '__main__':
    main()
