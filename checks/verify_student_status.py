"""Coordenação e Master inativam, reativam e excluem cadastros de alunos (v3.25.0).

Sempre num banco SQLite temporário.
"""
from pathlib import Path
import tempfile

import school_year as SY
from webapp import (App, academic_year_schema, delete_student, inactive_students, set_student_active,
                    student_classes_schema)

ROOT = Path(__file__).resolve().parents[1]


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def refused(fn, needle, exc=ValueError):
    try:
        fn()
    except exc as error:
        require(needle in str(error), f'Unexpected message: {error}')
        return
    raise AssertionError(f'Expected refusal containing: {needle}')


def main():
    with tempfile.TemporaryDirectory() as tmp:
        app = App({'LOCAL_TEST': '1', 'LOCAL_DB': str(Path(tmp) / 'status.sqlite3'), 'MASTER_USERNAME': 'arcmb',
                   'MASTER_PASSWORD': 'MasterTest991!', 'SECRET_KEY': 'x' * 48, 'ALLOWED_HOSTS': 'testserver'})
        app.db.initialize(app.owner, 'MasterTest991!', '')
        with app.db.connection(write=True) as c:
            academic_year_schema(app, c)
            student_classes_schema(app, c)
            master = dict(app.db.execute(c, "SELECT * FROM hmay_users WHERE username='arcmb'").fetchone())
            coord = dict(app.db.execute(c, 'SELECT * FROM hmay_users WHERE id=?',
                                        (app.db.create_user(c, 'coord.st', 'Coord St', 'CoordTest991!', 'coordenador', False),)).fetchone())
            SY.set_setting(app, c, 'academic_year_current', 2027, master['id'])
            uid = app.db.create_user(c, 'lia.status', 'Lia Status', 'AlunoTest991!', 'aluno', False)
            app.db.execute(c, 'INSERT INTO hmay_academic_year(user_id,active_year,updated_at) VALUES (?,?,?)', (uid, 2027, 'x'))
            app.db.execute(c, "INSERT INTO hmay_sessions(token_hash,user_id,csrf,expires) VALUES ('s1',?,'x',9999999999)", (uid,))
            app.db.execute(c, 'INSERT INTO hmay_performance(id,user_id,activity_key,activity,applied_on,metrics,metadata,version,updated_at) '
                              "VALUES ('r1',?,'sim','Sim','2027-03-01','{}','{}',1,'x')", (uid,))
            student = {'id': uid, 'role': 'aluno'}

            refused(lambda: set_student_active(app, c, student, {'id': uid, 'active': False}), 'coordenação', PermissionError)
            refused(lambda: set_student_active(app, c, coord, {'id': master['id'], 'active': False}), 'conta de aluno')
            # Inativar: sem acesso, fora das contagens, cadastro e resultados guardados.
            set_student_active(app, c, coord, {'id': uid, 'active': False})
            require(not app.db.execute(c, 'SELECT active FROM hmay_users WHERE id=?', (uid,)).fetchone()['active'], 'Student is inactive.')
            require(not app.db.execute(c, 'SELECT 1 FROM hmay_sessions WHERE user_id=?', (uid,)).fetchone(), 'Sessions closed.')
            require(uid not in SY.students_in_year(app, c, 2027), 'Inactive students leave the year count.')
            require([x['id'] for x in inactive_students(app, c, coord)['students']] == [uid], 'Listed as inactive.')
            # Reativar.
            set_student_active(app, c, coord, {'id': uid, 'active': True})
            require(uid in SY.students_in_year(app, c, 2027) and not inactive_students(app, c, coord)['students'], 'Reactivated.')
            # Excluir: exige o login, libera o login e guarda os resultados.
            refused(lambda: delete_student(app, c, coord, {'id': uid, 'username': 'outro'}), 'Digite o login')
            delete_student(app, c, coord, {'id': uid, 'username': 'LIA.STATUS'})
            row = app.db.execute(c, 'SELECT role,active,username FROM hmay_users WHERE id=?', (uid,)).fetchone()
            require(row['role'] == 'deleted' and not row['active'] and row['username'] == 'deleted:' + uid, f'Deleted: {dict(row)}')
            require(app.db.execute(c, "SELECT 1 FROM hmay_performance WHERE id='r1'").fetchone(), 'Results are kept.')
            require(not app.db.execute(c, 'SELECT 1 FROM hmay_users WHERE username=?', ('lia.status',)).fetchone(), 'Login is free again.')
            refused(lambda: set_student_active(app, c, coord, {'id': uid, 'active': True}), 'conta de aluno')

    js = (ROOT / 'static' / 'student_status.js').read_text(encoding='utf-8')
    for marker in ['/api/accounts/student-active', '/api/accounts/student-delete', '/api/accounts/inactive', 'Inativar cadastro', 'Excluir cadastro', 'Reativar']:
        require(marker in js, f'Missing UI marker: {marker}')
    require('/static/student_status.js?v=' in (ROOT / 'static' / 'app.html').read_text(encoding='utf-8'), 'Script loaded.')
    require("'student_status.js':'application/javascript; charset=utf-8'" in (ROOT / 'webapp.py').read_text(encoding='utf-8'), 'Script served.')
    mc = (ROOT / 'static' / 'missing_classes.js').read_text(encoding='utf-8')
    require('missing-classes-open-window' in mc and 'missing-classes-window' in mc, 'Students without class open in a window.')
    print('MEUCRONOGRAMA_STUDENT_STATUS_CHECK_OK: coordination deactivates, reactivates and deletes student accounts.', flush=True)


if __name__ == '__main__':
    main()
