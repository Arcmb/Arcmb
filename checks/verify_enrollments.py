"""Inscrição em atividades: o aluno escolhe a data e ela entra na rotina daquele dia (v3.40.0).

Sempre num SQLite temporário, com logins de verdade pelo WSGI.
"""
from pathlib import Path
import tempfile

import planner as P
from verify_indicated_activities import login, require
from webapp import App, student_classes_schema

ROOT = Path(__file__).resolve().parents[1]


def main():
    with tempfile.TemporaryDirectory() as tmp:
        app = App({'LOCAL_TEST': '1', 'LOCAL_DB': str(Path(tmp) / 'enroll.sqlite3'), 'MASTER_USERNAME': 'arcmb', 'MASTER_PASSWORD': 'MasterTest991!',
                   'SECRET_KEY': 'x' * 48, 'ALLOWED_HOSTS': 'testserver'})
        app.db.initialize(app.owner, 'MasterTest991!', '')
        with app.db.connection(write=True) as c:
            one = app.db.create_user(c, 'aluno.um', 'Aluno Um', 'AlunoTest991!', 'aluno', False)
            app.db.create_user(c, 'aluno.dois', 'Aluno Dois', 'AlunoTest991!', 'aluno', False)
            app.db.create_user(c, 'coord.in', 'Coord Ana', 'CoordTest991!', 'coordenador', False)
            student_classes_schema(app, c)
            app.db.execute(c, "INSERT INTO hmay_student_classes(user_id,class_id,class_name,active,created_at,updated_at) VALUES (?,'t1','Qi Med 01',1,'x','x')", (one,))
        coord, a, b = login(app, 'coord.in', 'CoordTest991!'), login(app, 'aluno.um', 'AlunoTest991!'), login(app, 'aluno.dois', 'AlunoTest991!')
        saturday = P.add(P.week(P.add(P.today(), 7)), 6)
        sunday = P.add(saturday, 1)

        def post(client, path, data, status=200):
            r = client.request('/api/notices/' + path, data)
            require(r['status'] == status, f'{path} {data} -> {r["status"]} {r.get("data")}')
            return r['data']

        def profile():
            return a.request('/api/state')['data']['profile']

        def act(op, data):
            r = a.request('/api/action', {'user': one, 'version': a.request('/api/state')['data']['version'], 'op': op, 'data': data})
            return r['status'], r['data']

        def board(day):
            fixed = a.request('/api/calendar?week=' + P.week(day))['data']['fixed']
            return [(x['title'], P.hm(x['start']), P.hm(x['end'])) for x in fixed if x['date'] == day]

        # Rotina do aluno: academia no sábado às 14h e curso das 10h às 13h; livre para estudo no fim da tarde.
        status, _ = act('week_agenda', {'entries': [{'day': 5, 'start': '14:00', 'end': '15:00', 'kind': 'busy', 'activity': 'Academia'},
                                                    {'day': 5, 'start': '10:00', 'end': '13:00', 'kind': 'busy', 'activity': 'Curso'},
                                                    {'day': 5, 'start': '16:00', 'end': '20:00', 'kind': 'free', 'activity': ''}]})
        require(status == 200, 'Agenda saved.')
        act('subject', {'name': 'Química', 'kind': 'study', 'action': 'Estudar', 'weeklyMin': 240, 'difficulty': 4, 'importance': 4, 'examDate': '', 'active': True})
        act('generate', {'week': P.week(saturday)})
        require(any(x['date'] == saturday for x in profile()['sessions']), 'There is study planned on Saturday.')

        base = {'title': 'Simulado ENEM 1º dia', 'body': 'Escolha a data.', 'link': '', 'kind': 'inscricao', 'start': P.today(), 'end': P.add(P.today(), 20),
                'scope': 'class', 'targets': ['t1'],
                'options': [{'day': saturday, 'start': '12:00', 'end': '19:00', 'place': 'Sala 2'}, {'day': sunday, 'start': '12:00', 'end': '19:00', 'place': ''}]}
        mock = post(coord, 'save', base)['id']
        item = post(a, 'mine', {})['items'][0]
        require([o['day'] for o in item['options']] == [saturday, sunday], f'The student receives the dates: {item}')
        require(post(b, 'mine', {})['items'] == [], 'Only the chosen class receives the enrollment.')
        sat, sun = (o['id'] for o in item['options'])
        post(a, 'answer', {'id': mock, 'action': 'read'}, 400)
        post(a, 'answer', {'id': mock, 'action': 'enroll', 'option': 'x'}, 400)
        post(b, 'answer', {'id': mock, 'action': 'enroll', 'option': sat}, 400)

        # Já tem compromisso: mostra quais são e nada muda até o aluno decidir.
        clash = post(a, 'answer', {'id': mock, 'action': 'enroll', 'option': sat})
        require(not clash['ok'] and not clash['blocked'] and {x['title'] for x in clash['conflicts']} == {'Curso', 'Academia'}, f'Conflicts are listed: {clash}')
        require(not profile()['exceptions'] and post(a, 'mine', {})['items'], 'Nothing is saved while the student decides.')

        # Troca só naquele dia: a academia some, o curso perde só o pedaço que bate, e na outra semana tudo volta.
        done = post(a, 'answer', {'id': mock, 'action': 'enroll', 'option': sat, 'override': True})
        require(done['ok'] and done['moved'] > 0, f'Enrollment accepted, study blocks leave the time: {done}')
        require(board(saturday) == [('Curso', '10:00', '12:00'), ('Simulado ENEM 1º dia', '12:00', '19:00')], f'Board of the day: {board(saturday)}')
        require(('Academia', '14:00', '15:00') in board(P.add(saturday, 7)) and ('Curso', '10:00', '13:00') in board(P.add(saturday, 7)), 'Other weeks keep the commitments.')
        require(P.free(profile(), saturday) == [[19 * 60, 20 * 60]], 'The schedule only uses the time left after the activity.')
        act('generate', {'week': P.week(saturday)})
        require(not any(x['date'] == saturday and x['start'] < 19 * 60 and x['end'] > 12 * 60 for x in profile()['sessions']), 'No study during the activity.')
        require(post(a, 'mine', {})['items'] == [], 'After choosing, the notice does not open again.')

        # A atividade só sai da rotina pela inscrição.
        exception = profile()['exceptions'][0]
        require(act('delete', {'collection': 'exceptions', 'id': exception['id']})[0] == 400, 'It cannot be deleted as a common block.')
        require(act('exception', {'id': exception['id'], 'date': sunday, 'start': '08:00', 'end': '09:00', 'title': 'x'})[0] == 400, 'It cannot be edited as a common block.')

        # Outra inscrição no mesmo horário não sobrepõe: o aluno escolhe outra data.
        test = post(coord, 'save', {**base, 'title': 'Treino de tempo', 'options': [{'day': saturday, 'start': '15:00', 'end': '16:00', 'place': ''}]})['id']
        option = next(x for x in post(a, 'mine', {})['items'] if x['id'] == test)['options'][0]['id']
        blocked = post(a, 'answer', {'id': test, 'action': 'enroll', 'option': option, 'override': True})
        require(not blocked['ok'] and blocked['blocked'], 'Two enrollments cannot share the same time.')

        # Trocar a data pelo Quadro.
        detail = post(a, 'enrollment', {'id': mock})
        require(detail['canChange'] and detail['current'] == sat and len(detail['options']) == 2, f'Details with the other dates: {detail}')
        require(not post(coord, 'enrollment', {'id': mock, 'user': one})['canChange'], 'Management sees the details of the student.')
        require(post(a, 'answer', {'id': mock, 'action': 'enroll', 'option': sun})['ok'], 'The student changes the date.')
        require(('Academia', '14:00', '15:00') in board(saturday) and board(sunday) == [('Simulado ENEM 1º dia', '12:00', '19:00')] and len(profile()['exceptions']) == 1,
                'The old date returns to normal.')

        # Gestão: contagem, quem escolheu, data com inscritos protegida, mudança de nome, cancelamento e exclusão.
        row = next(x for x in post(coord, 'list', {})['rows'] if x['id'] == mock)
        require((row['read'], row['total'], [o['count'] for o in row['options']]) == (1, 1, [0, 1]), f'Counters: {row}')
        require(post(coord, 'receipts', {'id': mock})['rows'][0]['choice']['day'] == sunday, 'Management sees the date of each student.')
        keep = [{k: o[k] for k in ('id', 'day', 'start', 'end', 'place')} for o in row['options']]
        post(coord, 'save', {**base, 'id': mock, 'options': keep[:1]}, 400)
        post(coord, 'save', {**base, 'id': mock, 'options': [keep[0], {**keep[1], 'start': '13:00'}]}, 400)
        post(coord, 'save', {**base, 'id': mock, 'kind': 'comunicado'}, 400)
        post(coord, 'save', {**base, 'id': mock, 'title': 'Simulado ENEM – 1º dia', 'options': keep[1:]})
        require(board(sunday)[0][0] == 'Simulado ENEM – 1º dia', 'Renaming updates the routine of who is enrolled.')
        post(a, 'cancel-enrollment', {'id': mock, 'user': one}, 403)
        post(coord, 'cancel-enrollment', {'id': mock, 'user': one})
        require(board(sunday) == [] and any(x['id'] == mock for x in post(a, 'mine', {})['items']), 'Canceling frees the day and the notice opens again.')
        post(a, 'answer', {'id': mock, 'action': 'enroll', 'option': sun})
        post(coord, 'delete', {'id': mock})
        require(board(sunday) == [] and not profile()['exceptions'], 'Deleting the notice removes the activity from the routines.')

        # v3.44.0: "Não, não vou fazer" fecha o aviso para sempre, e a gestão vê quem não vai participar.
        skip = post(coord, 'save', {**base, 'title': 'Treino de tempo'})['id']
        post(b, 'answer', {'id': skip, 'action': 'decline'}, 400)  # fora do público
        post(a, 'answer', {'id': skip, 'action': 'decline'})
        require(all(x['id'] != skip for x in post(a, 'mine', {})['items']), 'Who will not take part does not see the enrollment again.')
        who = post(coord, 'receipts', {'id': skip})['rows'][0]
        require(who['hidden'] and not who['choice'] and not profile()['exceptions'], f'Management sees who declined: {who}')
        info = post(coord, 'save', {**base, 'kind': 'comunicado', 'options': []})['id']
        post(a, 'answer', {'id': info, 'action': 'decline'}, 400)
        post(coord, 'delete', {'id': skip})
        post(coord, 'delete', {'id': info})

        for change in ({'options': []}, {'options': [{'day': P.add(P.today(), -1), 'start': '12:00', 'end': '13:00'}]}, {'options': [{'day': saturday, 'start': '13:00', 'end': '12:00'}]},
                       {'options': [base['options'][0]] * 2}, {'end': ''}):
            post(coord, 'save', {**base, **change}, 400)

    js = (ROOT / 'static' / 'student_notices.js').read_text(encoding='utf-8')
    for marker in ('Inscrição em atividade', "'Simulado ENEM 1º dia','12:00','19:00'", "'Simulado ENEM 2º dia','12:00','18:30'", 'Treino de tempo', 'Teste de coerência', 'Teste de aprendizagem',
                   'Você já tem um compromisso', 'Manter meu compromisso', 'só nesse dia', 'enrollment-open',
                   'Você já fez sua inscrição', 'Sim, já fiz', 'Não, ainda não', 'Não, não vou fazer', 'Então aproveita e já se inscreve lá e volta aqui',
                   'Tudo bem, espero que você participe na próxima', 'Beleza! Agora me diz qual dia você escolheu?',
                   'Vamos marcar no seu calendário dessa semana para você não esquecer', 'Não vai participar'):
        require(marker in js, f'Enrollment marker missing: {marker}')
    print('MEUCRONOGRAMA_ENROLLMENTS_CHECK_OK: choice of date, conflicts, one-day replacement, change, cancellation and counters.', flush=True)


if __name__ == '__main__':
    main()
