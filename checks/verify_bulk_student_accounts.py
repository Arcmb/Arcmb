"""Cadastro automático na importação de resultados (regras da v3.20.0).

Login primeironome.ultimonomeN (N = número sequencial do aluno), senha provisória diferente para
cada aluno (v3.45.0), validade escolhida pela gestão, matrícula no ano vigente com a
turma do arquivo e vínculo automático com o único cadastro do ano anterior de mesmo nome.
"""
from pathlib import Path
import re
import tempfile
import time

import school_year as SCHOOL_YEAR
import model_data as MODEL_DATA
from webapp import App, academic_year_schema, bulk_create_student_accounts, password_ok


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def main():
    with tempfile.TemporaryDirectory() as tmp:
        db_path = str(Path(tmp) / 'bulk_students.sqlite3')
        app = App({
            'LOCAL_TEST': '1',
            'LOCAL_DB': db_path,
            'MASTER_USERNAME': 'arcmb',
            'MASTER_PASSWORD': 'MasterTest991!',
            'SECRET_KEY': 'x' * 48,
            'ALLOWED_HOSTS': 'testserver',
        })
        app.db.initialize(app.owner, 'MasterTest991!', '')
        with app.db.connection(write=True) as c:
            owner = dict(app.db.execute(c, 'SELECT * FROM hmay_users WHERE username=?', ('arcmb',)).fetchone())
            SCHOOL_YEAR.set_setting(app, c, 'academic_year_current', 2027, owner['id'])
            SCHOOL_YEAR.set_provisional_days(app, c, owner, 15)
            academic_year_schema(app, c)
            MODEL_DATA._v36_classes_ensure(app, c)
            app.db.execute(c, "INSERT INTO hmay_classes(id,name,norm,aliases,active,created_at,updated_at) VALUES ('t1','Qi Med 01','qi med 01','[]',1,'x','x')")
            # Aluna de 2026 com o mesmo nome de uma linha do arquivo: o cadastro novo leva a média de 2026.
            old_id = app.db.create_user(c, 'carla.dias', 'Carla Dias Teste', 'Antiga991!', 'aluno')
            app.db.execute(c, 'INSERT INTO hmay_academic_year(user_id,active_year,updated_at) VALUES (?,?,?)', (old_id, 2026, 'x'))

            students = [
                {'name': 'Ana Carolina Teste', 'login': '', 'group': 'Qi Med 01', 'date': '2027-03-10'},
                {'name': 'Bruno de Souza Teste', 'login': 'bruno.teste', 'group': 'Turma inexistente', 'date': '2027-03-10'},
                {'name': ' ANA  CAROLINA TESTE ', 'login': '', 'group': '', 'date': '2027-03-10'},
                {'name': 'Carla Dias Teste', 'login': '', 'group': '', 'date': '2027-03-10'},
            ]
            before = int(time.time())
            result = bulk_create_student_accounts(app, c, owner, students)
            require(result['summary']['created'] == 3, 'Three unique students should be created.')
            require(result['summary']['duplicateRows'] == 1, 'Repeated normalized name should be ignored.')
            require(result['summary']['conflicts'] == 0, 'The test batch should have no conflicts.')
            require('password' not in result, 'There is no password shared by the whole batch.')
            passwords = [x['password'] for x in result['created']]
            require(len(set(passwords)) == 3 and all(re.fullmatch(r'[a-hjkmnp-z][a-hjkmnp-z2-9]{9}', x) for x in passwords),
                    f'Each student receives an own random password: {passwords}')
            by_name = {item['name']: item for item in result['created']}
            for name, item in by_name.items():
                require(re.fullmatch(r'[a-z0-9]+\.[a-z0-9]+\d+', item['username']), f'Login pattern first.lastN expected: {item["username"]}')
            require(by_name['Ana Carolina Teste']['username'].startswith('ana.teste'), 'Login uses first and last name.')
            require(by_name['Bruno de Souza Teste']['username'].startswith('bruno.teste') and by_name['Bruno de Souza Teste']['username'] != 'bruno.teste',
                    'Spreadsheet login is replaced by the numbered pattern.')
            numbers = sorted(int(re.search(r'(\d+)$', x['username']).group(1)) for x in result['created'])
            require(len(set(numbers)) == 3, 'Each student receives a distinct sequential number.')
            require(by_name['Ana Carolina Teste']['turma'] == 'Qi Med 01', 'Registered class from the file is linked.')
            require(by_name['Bruno de Souza Teste']['turma'] == '', 'Unknown class is not invented.')
            require(by_name['Carla Dias Teste']['linkedPrevious'] == 'carla.dias', 'Single previous-year homonym is linked.')
            for item in result['created']:
                row = app.db.execute(c, 'SELECT * FROM hmay_users WHERE id=?', (item['id'],)).fetchone()
                require(row['role'] == 'aluno' and row['active'] == 1 and row['must_change'] == 1, 'Active student with forced password change.')
                require(password_ok(item['password'], row['password']), 'The own password works for the first access.')
                require(not any(password_ok(x, row['password']) for x in passwords if x != item['password']), 'The password of another student does not work.')
                require(item['password'] not in row['password'], 'Password is stored as a hash.')
                year = app.db.execute(c, 'SELECT active_year FROM hmay_academic_year WHERE user_id=?', (item['id'],)).fetchone()['active_year']
                require(int(year) == 2027, 'New students are enrolled in the current academic year.')
                expires = app.db.execute(c, 'SELECT expires_at FROM hmay_provisional WHERE user_id=?', (item['id'],)).fetchone()['expires_at']
                require(abs(int(expires) - before - 15 * 86400) < 120, 'Provisional password follows the validity chosen by management.')
            link = app.db.execute(c, "SELECT COUNT(*) AS n FROM hmay_history_links WHERE source_id=? AND year=2026", (old_id,)).fetchone()['n']
            require(link == 1, 'History link must be stored once.')

            second = bulk_create_student_accounts(app, c, owner, students)
            require(second['summary']['created'] == 0 and second['summary']['existing'] == 3, 'Reimporting the same names must not create duplicates.')
            # v3.21.0: a data pode ser de outro ano; o aluno novo é matriculado no ano vigente.
            other_date = bulk_create_student_accounts(app, c, owner, [{'name': 'Outra Pessoa', 'login': '', 'date': '2026-05-01'}])
            require(other_date['summary']['created'] == 1 and other_date['academicYear'] == 2027, 'A 2026 date registers in the current year.')
            try:
                bulk_create_student_accounts(app, c, owner, [{'name': 'Mais Uma Pessoa', 'login': '', 'date': '2026-05-01'}], None, 2026)
            except ValueError as exc:
                require('2027' in str(exc), 'Linking to another school year is refused with the current year in the message.')
            else:
                raise AssertionError('Automatic registration must be limited to the current academic year.')
            try:
                bulk_create_student_accounts(app, c, {'role': 'especial'}, students)
            except PermissionError:
                pass
            else:
                raise AssertionError('Special profiles must not create batch accounts.')

    js = (Path(__file__).resolve().parents[1] / 'static' / 'result_import.js').read_text(encoding='utf-8')
    for marker in [
        "acts['result-import-bulk-create']",
        "acts['result-import-bulk-download']",
        '/api/accounts/bulk-from-results',
        'Cadastrar automaticamente',
        'resultImportReportHtml',
    ]:
        require(marker in js, f'Missing bulk-account UI marker: {marker}')
    html = (Path(__file__).resolve().parents[1] / 'static' / 'app.html').read_text(encoding='utf-8')
    require('/static/result_import.js?v=' in html, 'Bulk importer cache key is missing.')
    print('MEUCRONOGRAMA_BULK_STUDENT_ACCOUNTS_CHECK_OK: numbered logins, own passwords, validity, enrollment, class, previous-year link, duplicates and UI passed.', flush=True)


if __name__ == '__main__':
    main()
