"""Aluno sem turma no arquivo é matriculado assim mesmo; a turma é indicada depois (v3.22.0).

Sempre num banco SQLite temporário.
"""
from pathlib import Path
import json
import tempfile

import import_fixes as IMPORT_FIXES
import model_data as MODEL
import school_year as SY
from webapp import (App, academic_year_schema, assign_missing_classes, bulk_create_student_accounts,
                    student_classes_by_user, student_classes_schema, students_without_class)

ROOT = Path(__file__).resolve().parents[1]


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def main():
    # A importação não exige turma: sem a coluna ou com a célula vazia, segue.
    with tempfile.TemporaryDirectory() as tmp:
        app = App({'LOCAL_TEST': '1', 'LOCAL_DB': str(Path(tmp) / 'classes.sqlite3'), 'MASTER_USERNAME': 'arcmb',
                   'MASTER_PASSWORD': 'MasterTest991!', 'SECRET_KEY': 'x' * 48, 'ALLOWED_HOSTS': 'testserver'})
        app.db.initialize(app.owner, 'MasterTest991!', '')
        with app.db.connection(write=True) as c:
            academic_year_schema(app, c)
            student_classes_schema(app, c)
            MODEL._v36_classes_ensure(app, c)
            master = dict(app.db.execute(c, "SELECT * FROM hmay_users WHERE username='arcmb'").fetchone())
            SY.set_setting(app, c, 'academic_year_current', 2027, master['id'])
            app.db.execute(c, "INSERT INTO hmay_classes(id,name,norm,aliases,active,created_at,updated_at) VALUES ('t1','Qi Med 01','qi med 01','[]',1,'x','x')")

            no_column = {'columns': {'students': {}, 'studentHeader': ['Nome do aluno']},
                         'students': [{'name': 'Lia Prado Teste', 'group': '', 'line': 2}]}
            MODEL._v317_class_issues(app, c, no_column)
            blank_cell = {'columns': {'students': {'class': 1}, 'studentHeader': ['Nome do aluno', 'TURMA']},
                          'students': [{'name': 'Lia Prado Teste', 'group': '', 'line': 2}]}
            MODEL._v317_class_issues(app, c, blank_cell)
            unknown = {'columns': {'students': {'class': 1}, 'studentHeader': ['Nome do aluno', 'TURMA']},
                       'students': [{'name': 'Lia Prado Teste', 'group': 'Turma Inventada', 'line': 2}]}
            try:
                MODEL._v317_class_issues(app, c, unknown)
            except IMPORT_FIXES.ImportIssues:
                pass
            else:
                raise AssertionError('An unregistered class name must still be reported.')

            # Cadastro automático sem turma: o aluno é matriculado e aparece em "Alunos sem turma".
            created = bulk_create_student_accounts(app, c, master, [
                {'name': 'Lia Prado Teste', 'group': '', 'date': '2026-10-25', 'key': 'a'},
                {'name': 'Rui Prado Teste', 'group': 'Qi Med 01', 'date': '2026-10-25', 'key': 'b'},
            ])
            require(len(created['created']) == 2, f'Both students are registered: {created}')
            lia = next(x['id'] for x in created['created'] if x['name'] == 'Lia Prado Teste')
            listing = students_without_class(app, c, master)
            require([x['id'] for x in listing['students']] == [lia], f'Only the student without class is listed: {listing}')
            require([x['name'] for x in listing['classes']] == ['Qi Med 01'] and listing['year'] == 2027, 'Classes to choose from.')

            # Resultados sem TURMA passam a mostrar a turma escolhida; os que já têm turma ficam.
            for rid, turma, date in (('r1', '', '2027-03-01'), ('r2', 'Outra', '2027-04-01'), ('r3', '', '2025-03-01')):
                app.db.execute(c, 'INSERT INTO hmay_performance(id,user_id,activity_key,activity,applied_on,metrics,metadata,version,updated_at) '
                                  'VALUES (?,?,?,?,?,?,?,1,?)', (rid, lia, 'sim ' + rid, 'Sim ' + rid, date, '{}', json.dumps({'TURMA': turma}), 'x'))
            try:
                assign_missing_classes(app, c, master, {'items': [{'id': lia, 'classId': ''}]})
            except ValueError as error:
                require('pelo menos um aluno' in str(error), str(error))
            else:
                raise AssertionError('Saving without any class chosen is refused.')
            saved = assign_missing_classes(app, c, master, {'items': [{'id': lia, 'classId': 't1'}]})
            require(saved['saved'] == [{'id': lia, 'name': 'Lia Prado Teste', 'turma': 'Qi Med 01'}] and saved['results'] == 1, f'Saved: {saved}')
            require(not saved['students'], 'The list is empty after saving.')
            require(student_classes_by_user(app, c).get(lia) == ['Qi Med 01'], 'Class link was stored.')
            meta = {r['id']: json.loads(r['metadata'])['TURMA'] for r in app.db.execute(c, 'SELECT id,metadata FROM hmay_performance').fetchall()}
            require(meta == {'r1': 'Qi Med 01', 'r2': 'Outra', 'r3': ''}, f'Only blank results of the current year are filled: {meta}')
            try:
                students_without_class(app, c, {'id': lia, 'role': 'aluno'})
            except PermissionError:
                pass
            else:
                raise AssertionError('Students cannot see the list.')

    js = (ROOT / 'static' / 'missing_classes.js').read_text(encoding='utf-8')
    for marker in ['/api/accounts/without-class', 'Alunos sem turma', 'Salvar turmas', 'missing-classes-apply-all']:
        require(marker in js, f'Missing UI marker: {marker}')
    html = (ROOT / 'static' / 'app.html').read_text(encoding='utf-8')
    require('/static/missing_classes.js?v=' in html, 'missing_classes.js must be loaded.')
    require("'missing_classes.js':'application/javascript; charset=utf-8'" in (ROOT / 'webapp.py').read_text(encoding='utf-8'), 'missing_classes.js must be served.')
    require('resultImportNoClassHtml' in (ROOT / 'static' / 'result_import.js').read_text(encoding='utf-8'), 'Import report points to the list.')
    print('MEUCRONOGRAMA_MISSING_CLASSES_CHECK_OK: students without class are registered, listed and assigned in one save.', flush=True)


if __name__ == '__main__':
    main()
