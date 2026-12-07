"""Avisos em pop-up: comunicado, lembrete e aviso com ciência (v3.39.0).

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
        app = App({'LOCAL_TEST': '1', 'LOCAL_DB': str(Path(tmp) / 'notices.sqlite3'), 'MASTER_USERNAME': 'arcmb', 'MASTER_PASSWORD': 'MasterTest991!',
                   'SECRET_KEY': 'x' * 48, 'ALLOWED_HOSTS': 'testserver'})
        app.db.initialize(app.owner, 'MasterTest991!', '')
        with app.db.connection(write=True) as c:
            one = app.db.create_user(c, 'aluno.um', 'Aluno Um', 'AlunoTest991!', 'aluno', False)
            two = app.db.create_user(c, 'aluno.dois', 'Aluno Dois', 'AlunoTest991!', 'aluno', False)
            app.db.create_user(c, 'coord.av', 'Coord Ana', 'CoordTest991!', 'coordenador', False)
            student_classes_schema(app, c)
            app.db.execute(c, "INSERT INTO hmay_student_classes(user_id,class_id,class_name,active,created_at,updated_at) VALUES (?,'t1','Qi Med 01',1,'x','x')", (one,))
        coord, a, b = login(app, 'coord.av', 'CoordTest991!'), login(app, 'aluno.um', 'AlunoTest991!'), login(app, 'aluno.dois', 'AlunoTest991!')
        today = P.today()
        base = {'title': 'Simulado', 'body': 'Sábado, às 8h.\nLeve documento.', 'link': '', 'kind': 'comunicado', 'start': today, 'end': '', 'scope': 'all', 'targets': []}

        def post(client, path, data, status=200):
            r = client.request('/api/notices/' + path, data)
            require(r['status'] == status, f'{path} {data} -> {r["status"]} {r.get("data")}')
            return r['data']

        def opens(client):
            return [x['title'] for x in post(client, 'mine', {})['items']]

        def send(**change):
            return post(coord, 'save', {**base, **change})['id']

        # Comunicado: volta enquanto não confirma; depois de confirmar, nunca mais.
        one_time = send()
        require(opens(a) == ['Simulado'] and opens(b) == ['Simulado'], 'A notice for everyone opens for every student.')
        post(a, 'answer', {'id': one_time, 'action': 'seen'})
        require(opens(a) == ['Simulado'], 'Opening without confirming does not count as reading.')
        post(a, 'answer', {'id': one_time, 'action': 'hide'}, 400)
        post(a, 'answer', {'id': one_time, 'action': 'read'})
        require(opens(a) == [] and opens(b) == ['Simulado'], 'After confirming, it does not come back, only for who confirmed.')

        # Lembrete: confirma a leitura e continua no período, ou escolhe não ver de novo.
        reminder = send(title='Lembrete', kind='lembrete', end=P.add(today, 5), allowHide=True)
        post(a, 'answer', {'id': reminder, 'action': 'read'})
        require(opens(a) == ['Lembrete'], 'A reminder keeps opening during the period after reading.')
        post(a, 'answer', {'id': reminder, 'action': 'hide'})
        require(opens(a) == [], 'The student can choose not to see the reminder again.')
        fixed = send(title='Fixo', kind='lembrete', end=today, allowHide=False)
        post(a, 'answer', {'id': fixed, 'action': 'hide'}, 400)
        require(opens(a) == ['Fixo'], 'Management can keep the reminder for the whole period.')
        post(coord, 'end', {'id': fixed})
        require(opens(a) == [], 'An ended notice stops opening.')

        # Ciência: abre até o aluno dar ciência.
        aware = send(title='Ciência', kind='ciencia', end=P.add(today, 2), scope='class', targets=['t1'])
        require(opens(a) == ['Ciência'] and 'Ciência' not in opens(b), 'Only the chosen class receives it.')
        post(b, 'answer', {'id': aware, 'action': 'read'}, 400)
        post(a, 'answer', {'id': aware, 'action': 'seen'})
        post(a, 'answer', {'id': aware, 'action': 'seen'})
        require(opens(a) == ['Ciência'], 'It keeps opening until the student acknowledges it.')
        post(a, 'answer', {'id': aware, 'action': 'read'})
        require(opens(a) == [], 'It stops after the acknowledgement.')

        # Período: antes e depois não abre.
        send(title='Futuro', kind='ciencia', start=P.add(today, 1), end=P.add(today, 3), scope='student', targets=[two])
        past = send(title='Passado', kind='ciencia', end=today, scope='student', targets=[two])
        with app.db.connection(write=True) as c:
            app.db.execute(c, 'UPDATE hmay_notices SET start_day=?,end_day=? WHERE id=?', (P.add(today, -3), P.add(today, -1), past))
        require(not {'Futuro', 'Passado'} & set(opens(b)), 'Outside the period the notice does not open.')

        rows = {x['title']: x for x in post(coord, 'list', {})['rows']}
        require((rows['Ciência']['total'], rows['Ciência']['seen'], rows['Ciência']['read']) == (1, 1, 1), f'Read counters: {rows["Ciência"]}')
        require((rows['Futuro']['status'], rows['Passado']['status'], rows['Simulado']['status']) == ('scheduled', 'ended', 'active'), 'Status of each notice.')
        receipt = {x['name']: x for x in post(coord, 'receipts', {'id': one_time})['rows']}
        require(receipt['Aluno Um']['readAt'] and not receipt['Aluno Dois']['readAt'], 'Management sees who confirmed and who did not.')
        post(coord, 'save', {**base, 'id': one_time, 'title': 'Simulado adiado'})
        require(opens(a) == [], 'Editing does not bother who already confirmed.')
        post(coord, 'save', {**base, 'id': one_time, 'title': 'Simulado adiado', 'resend': True})
        require(opens(a) == ['Simulado adiado'], 'Management can show it again to everyone.')

        for path, data in (('save', base), ('list', {}), ('receipts', {'id': one_time}), ('end', {'id': one_time}), ('delete', {'id': one_time})):
            post(a, path, data, 403)
        for change in ({'title': ''}, {'body': ' '}, {'kind': 'x'}, {'kind': 'lembrete', 'end': ''}, {'end': P.add(today, -1)}, {'link': 'javascript:alert(1)'},
                       {'scope': 'student', 'targets': []}):
            post(coord, 'save', {**base, **change}, 400)
        post(coord, 'delete', {'id': one_time})
        require('Simulado adiado' not in opens(b), 'A deleted notice does not open.')
        require(post(coord, 'mine', {})['items'] == [], 'Management does not receive the pop-ups.')

    js = (ROOT / 'static' / 'student_notices.js').read_text(encoding='utf-8')
    for marker in ('Confirmo que li', 'Li, não mostrar de novo', 'Li, pode lembrar de novo', 'Estou ciente', 'Ver depois', 'Quem leu', 'Pré-visualizar'):
        require(marker in js, f'Notice marker missing: {marker}')
    require('if(!preview&&!answered)d.showModal();' in js, 'Escape does not dismiss a notice without an answer.')
    require('style="' not in js, 'No inline style attributes (CSP).')
    require('!!window.qiNoticePending' in (ROOT / 'static' / 'onboarding.js').read_text(encoding='utf-8'), 'The quick guide waits for the notices.')
    print('MEUCRONOGRAMA_STUDENT_NOTICES_CHECK_OK: one-time notice, reminder, acknowledgement, period, audience and read receipts.', flush=True)


if __name__ == '__main__':
    main()
