"""Senha provisória diferente para cada aluno e troca das senhas padrão antigas (v3.45.0).

Sempre num SQLite temporário, com logins de verdade pelo WSGI.
"""
from pathlib import Path
import re
import tempfile
import time

import planner as P
import provisional_access as PROVISIONAL
from verify_release import Client
from webapp import App, LEGACY_BULK_EVENT, password_hash, password_ok, student_classes_schema

ROOT = Path(__file__).resolve().parents[1]
OLD = 'SenhaAntiga991'


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def attempt(app, username, password):
    client = Client(app, 'testserver')
    client.request('/login')
    r = client.request('/login', {'username': username, 'password': password, 'csrf': client.cookies.get('hmay_login', '')}, form=True)
    if r['status'] == 303:
        client.csrf = client.request('/api/me')['data']['csrf']
    return r['status'], client


def main():
    with tempfile.TemporaryDirectory() as tmp:
        app = App({'LOCAL_TEST': '1', 'LOCAL_DB': str(Path(tmp) / 'pw.sqlite3'), 'MASTER_USERNAME': 'arcmb', 'MASTER_PASSWORD': 'MasterTest991!',
                   'SECRET_KEY': 'x' * 48, 'ALLOWED_HOSTS': 'testserver'})
        app.db.initialize(app.owner, 'MasterTest991!', '')
        ids = {}
        with app.db.connection(write=True) as c:
            app.db.create_user(c, 'coord.pw', 'Coord Vera', 'CoordTest991!', 'coordenador', False)
            app.db.create_user(c, 'aluno.livre', 'Aluno Livre', 'AlunoTest991!', 'aluno', False)
            student_classes_schema(app, c)
            actor = {'id': 'x'}
            # antigo: cadastrado pela importação e ainda sem o primeiro acesso -> senha exposta.
            for login, must, event in (('exposto.um', 1, LEGACY_BULK_EVENT), ('exposto.dois', 1, LEGACY_BULK_EVENT), ('ja.trocou', 0, LEGACY_BULK_EVENT),
                                       ('senha.nova', 1, LEGACY_BULK_EVENT), ('vencida', 1, LEGACY_BULK_EVENT), ('avulso', 1, 'account_created')):
                ids[login] = app.db.create_user(c, login, login.replace('.', ' ').title(), OLD, 'aluno', bool(must))
                app.event(c, actor, ids[login], event)
                if must:
                    PROVISIONAL.start(app, c, ids[login], 'x')
            app.event(c, actor, ids['senha.nova'], 'student_password_generated')
            app.db.execute(c, 'UPDATE hmay_provisional SET expires_at=? WHERE user_id=?', (int(time.time()) - 10, ids['vencida']))
            app.db.execute(c, "INSERT INTO hmay_student_classes(user_id,class_id,class_name,active,created_at,updated_at) VALUES (?,'t1','Qi Med 01',1,'x','x')", (ids['exposto.um'],))
        coord, student = attempt(app, 'coord.pw', 'CoordTest991!')[1], attempt(app, 'aluno.livre', 'AlunoTest991!')[1]
        path = '/api/accounts/exposed-passwords'

        found = coord.request(path)['data']['students']
        require([x['username'] for x in found] == ['exposto.dois', 'exposto.um'], f'Only who still has the old password: {found}')
        require(found[1]['turma'] == 'Qi Med 01' and 'password' not in found[0], 'The list shows the class and no password.')
        require(student.request(path)['status'] == 403 and student.request(path, {'ids': [ids['exposto.um']]})['status'] == 403, 'Students cannot use it.')
        for bad in ({}, {'ids': []}, {'ids': ['a'] * 26}):
            require(coord.request(path, bad)['status'] == 400, f'Invalid request refused: {bad}')

        status, inside = attempt(app, 'exposto.um', OLD)
        require(status == 303, 'Before the change the old password still works.')
        r = coord.request(path, {'ids': [ids[x] for x in ('exposto.um', 'exposto.dois', 'ja.trocou', 'senha.nova', 'avulso')]})
        new = {x['username']: x for x in r['data']['students']}
        require(set(new) == {'exposto.um', 'exposto.dois'}, f'Other accounts are never changed: {sorted(new)}')
        require(new['exposto.um']['password'] != new['exposto.dois']['password'], 'A different password for each student.')
        require(inside.request('/api/me')['status'] == 401, 'Sessions opened with the old password are closed.')
        require(attempt(app, 'exposto.um', OLD)[0] == 401, 'The old password stops working.')
        status, fresh = attempt(app, 'exposto.um', new['exposto.um']['password'])
        require(status == 303 and fresh.request('/api/state')['status'] == 428, 'The new password works and must be changed at the first access.')
        changed = fresh.request('/api/password', {'current': new['exposto.um']['password'], 'password': 'MinhaSenha2027', 'confirm': 'MinhaSenha2027'})
        require(changed['status'] == 200 and fresh.request('/api/state')['status'] == 200, 'The student finishes the first access.')
        require(attempt(app, 'ja.trocou', OLD)[0] == 303, 'Who had already changed the password is not affected.')
        require(coord.request(path)['data']['students'] == [], 'Nothing left to change.')
        require('defaultPassword' not in coord.request('/api/school-year')['data'], 'The shared password is not published anymore.')

        # Cadastro por lista: uma senha por aluno, mesmo se uma senha comum for enviada.
        rows = [{'line': i, 'name': f'Aluna Lista {n}', 'matricula': f'20270{i}', 'turma': '', 'acao': ''} for i, n in enumerate(('Um', 'Dois'), 1)]
        made = coord.request('/api/accounts/simple-create', {'students': rows, 'password': 'ComumDaTurma1'})
        created = made['data']['created']
        require(len({x['password'] for x in created}) == 2 and 'ComumDaTurma1' not in str(made['data']), f'Own passwords in the simple list: {made}')
        require(attempt(app, created[0]['username'], created[0]['password'])[0] == 303 and created[0]['expiresAt'] > time.time(), 'Own password and validity.')
        require(attempt(app, created[0]['username'], created[1]['password'])[0] == 401, 'The password of a classmate does not work.')

    # Hash menor só para senha sorteada; a escolhida pela pessoa usa 600 mil repetições.
    require(password_hash('abc').startswith('pbkdf2_sha256$600000$') and password_ok('abc', password_hash('abc', 100000)), 'Hash cost.')
    public = [p for p in (ROOT / 'static').glob('*') if p.suffix in ('.js', '.html')] + list(ROOT.glob('*.py'))
    for p in public:
        text = p.read_text(encoding='utf-8')
        require(not re.search(r'qi' + r'vestibulares\d*[\'"<]', text) and 'default_password' not in text, f'No shared password in {p.name}.')
    js = {n: (ROOT / 'static' / n).read_text(encoding='utf-8') for n in ('result_import.js', 'bulk_accounts_panel.js', 'simple_accounts_panel.js', 'provisional_renewal.js')}
    for name, gone in (('result_import.js', 'resultImportBulkPassword'), ('bulk_accounts_panel.js', 'bulkAccountsPassword'), ('simple_accounts_panel.js', 'simpleAccountsPassword')):
        require(gone not in js[name] and 'x.password' in js[name] and 'não aparecem de novo' in js[name], f'{name} lists the password of each student.')
    require('/api/accounts/exposed-passwords' in js['provisional_renewal.js'] and "acts['exposed-generate']" in js['provisional_renewal.js'], 'Management replaces the old passwords.')
    print('MEUCRONOGRAMA_OWN_PASSWORDS_CHECK_OK: own random passwords, old shared password replaced only where needed.', flush=True)


if __name__ == '__main__':
    main()
