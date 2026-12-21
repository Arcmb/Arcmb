"""Resultados contam para o ano letivo escolhido na importação, não para o ano da data (v3.21.0).

Exemplo do pedido: um simulado aplicado em 2026 que conta para o ano letivo de 2027.
Sempre num banco SQLite temporário.
"""
from pathlib import Path
import base64
import tempfile

import exam_metadata as EXAM_META
import model_data as MODEL
import performance as F
import school_reports as REPORTS
import school_year as SY
import templates_v23 as T
from webapp import App, academic_year_schema, bulk_create_student_accounts, student_classes_schema

ROOT = Path(__file__).resolve().parents[1]


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def refused(fn, needle):
    try:
        fn()
    except ValueError as error:
        require(needle in str(error), f'Unexpected message: {error}')
        return
    raise AssertionError(f'Expected refusal containing: {needle}')


class Conflict(Exception):
    pass


def workbook(title, date, rows):
    maps = [[title, date, 'AZUL', q, 'MT', 'Matemática', 'Álgebra', 'Funções', 'H01', '', key]
            for q, key in ((1, 'A'), (2, 'B'))]
    blob, _ = T.export(['Nome do aluno', 'LOGIN', 'Turma', 'nome do simulado', 'data de aplicação', 'Cor da prova', 'L. Estrangeira', 1, 2],
                       rows, first_name=MODEL.STUDENTS_SHEET,
                       extra_sheets=[(MODEL.EXAM_SHEET, ['nome do simulado', 'data de aplicação', 'Cor da prova', 'QUESTÃO', 'ÁREA',
                                                         'DISCIPLINA', 'TÓPICO', 'ASSUNTO', 'HABILIDADE', 'LÍNGUA ESTRANGEIRA', 'GABARITO'], maps)])
    return base64.b64encode(blob).decode()


def main():
    with tempfile.TemporaryDirectory() as tmp:
        app = App({'LOCAL_TEST': '1', 'LOCAL_DB': str(Path(tmp) / 'results.sqlite3'), 'MASTER_USERNAME': 'arcmb',
                   'MASTER_PASSWORD': 'MasterTest991!', 'SECRET_KEY': 'x' * 48, 'ALLOWED_HOSTS': 'testserver'})
        app.db.initialize(app.owner, 'MasterTest991!', '')
        with app.db.connection(write=True) as c:
            academic_year_schema(app, c)
            student_classes_schema(app, c)
            master = dict(app.db.execute(c, "SELECT * FROM hmay_users WHERE username='arcmb'").fetchone())
            SY.set_setting(app, c, 'academic_year_current', 2027, master['id'])
            app.db.execute(c, 'INSERT INTO hmay_academic_year(user_id,active_year,updated_at) VALUES (?,?,?)', (master['id'], 2027, 'x'))

            def student(login, name, year):
                uid = app.db.create_user(c, login, name, 'AlunoTest991!', 'aluno', False)
                app.db.execute(c, 'INSERT INTO hmay_academic_year(user_id,active_year,updated_at) VALUES (?,?,?)', (uid, year, 'x'))
                return uid
            old = student('carla.lima', 'Carla Lima Teste', 2026)
            new = student('carla.lima.7001', 'Carla Lima Teste', 2027)

            # --- Ano escolhido na importação ---
            require(SY.import_year(app, c, '') == 2027 and SY.import_year(app, c, '2026') == 2026, 'Empty means the current year.')
            refused(lambda: SY.import_year(app, c, 2028), 'ainda não foi iniciado')
            require(SY.selectable_result_years(app, c)[0] == 2027, 'Current year is offered first.')

            # --- Homônimos: vale o ano letivo escolhido, não o ano da data ---
            accounts = [{'id': old, 'name': 'Carla Lima Teste', 'username': 'carla.lima', 'role': 'aluno'},
                        {'id': new, 'name': 'Carla Lima Teste', 'username': 'carla.lima.7001', 'role': 'aluno'}]
            by_year = SY.enrolled_years(app, c)
            chosen = MODEL._resolve_student_account(accounts, {'name': 'Carla Lima Teste', 'date': '2026-10-25', 'schoolYear': 2027}, by_year)
            require(chosen == new, '2026-dated result linked to 2027 goes to the 2027 account.')
            require(MODEL._resolve_student_account(accounts, {'name': 'Carla Lima Teste', 'date': '2026-10-25'}, by_year) == old,
                    'Without a chosen year the date year still decides.')

            # --- Importação completa: data de 2026, ano letivo 2027 ---
            title, date = 'Simulado Revisão Final', '2026-10-25'
            data = {'filename': 'modelo.xlsx', 'file': workbook(title, date, [['Carla Lima Teste', '', 'Qi Med 01', title, date, 'AZUL', '', 'A', 'C']]),
                    'date': date, 'mapping': {}, 'replace': False, 'replaceMap': False, 'schoolYear': '2027'}
            package = MODEL.prepare(app, c, master, data)
            require(package['summary']['schoolYear'] == 2027 and package['summary']['unresolved'] == 0, f'Preview shows the chosen year: {package["summary"]}')
            require(package['prepared'][0]['target'] == new, 'Import binds the 2027 account.')
            other = MODEL.prepare(app, c, master, {**data, 'schoolYear': '2026'})
            require(other['signed'] != package['signed'], 'Changing the year invalidates the preview token.')
            MODEL.confirm(app, c, master, package, Conflict)
            key = F.norm(title)
            require(SY.simulation_years(app, c) == {(key, date): 2027}, 'The simulation is linked to 2027.')
            require(SY.year_of(SY.simulation_years(app, c), key, date) == 2027 and SY.year_of({}, key, date) == 2026, 'Year lookup.')

            # SQL: o filtro antigo por 'AAAA-%' passa a ler o ano letivo do simulado.
            SY.schema(app, c)
            count = lambda year: app.db.execute(c, 'SELECT COUNT(*) AS n FROM hmay_performance p WHERE ' + SY.year_key_sql('p') + ' LIKE ?',
                                                (f'{year}-%',)).fetchone()['n']
            require(count(2027) == 1 and count(2026) == 0, 'SQL year filter uses the school year.')

            # Painel 2027, aluno, exportação e relatórios mostram o resultado em 2027.
            dash = MODEL._mgmt_dashboard_data(app, c, master, {'year': ['2027']})
            require(dash['kpis']['participations'] == 1 and dash['kpis']['maps'] == 1, f'Dashboard 2027 counts it: {dash["kpis"]}')
            dash = MODEL._mgmt_dashboard_data(app, c, master, {'year': ['2026']})
            require(dash['kpis']['participations'] == 0 and dash['kpis']['maps'] == 0, f'Dashboard 2026 does not: {dash["kpis"]}')
            target = dict(app.db.execute(c, 'SELECT * FROM hmay_users WHERE id=?', (new,)).fetchone())
            summary = MODEL.student_summary(app, c, master, target, year=2027)
            require([s['schoolYear'] for s in summary['simulations']] == [2027], f'Student summary 2027: {summary["simulations"]}')
            require(not MODEL.student_summary(app, c, master, target, year=2026)['simulations'], 'Not in the 2026 summary.')
            export = MODEL.result_export_simulations(app, c, master)
            require([(x['date'], x['schoolYear']) for x in export] == [(date, 2027)], f'Export list: {export}')
            maps = EXAM_META.catalogue(app, c, master)
            require([x['schoolYear'] for x in maps] == [2027], f'Exam map list: {maps}')
            require(len(REPORTS.Data(app, c, master, year=2027).rows) == 1 and not REPORTS.Data(app, c, master, year=2026).rows,
                    'School reports use the school year.')
            require(2027 in REPORTS.years(app, c), 'Report years include the linked year.')

            # Trocar a data do mapa leva o vínculo junto.
            exam = dict(app.db.execute(c, 'SELECT * FROM hmay_exams').fetchone())
            EXAM_META._update_results(app, c, exam, title, '2026-10-26', 'AZUL', 'x')
            require(SY.year_of(SY.simulation_years(app, c), key, '2026-10-26') == 2027, 'Renamed/redated simulation keeps its year.')

            # Reimportar no ano da data desfaz o vínculo.
            SY.set_simulation_year(app, c, key, '2026-10-26', 2026)
            require((key, '2026-10-26') not in SY.simulation_years(app, c), 'Same year as the date removes the link.')

            # --- Cadastro automático aceita data de outro ano e matricula no ano vigente ---
            rows = [{'name': 'Davi Rocha Teste', 'group': 'Qi Med 01', 'date': '2026-10-25', 'key': 'k1'}]
            result = bulk_create_student_accounts(app, c, master, rows)
            require(len(result['created']) == 1 and result['academicYear'] == 2027, f'Auto-register with a 2026 date: {result}')
            refused(lambda: bulk_create_student_accounts(app, c, master, [{'name': 'Eva Teste', 'date': '2026-10-25', 'key': 'k2'}], None, 2026),
                    'só no ano letivo vigente')

    js = (ROOT / 'static' / 'result_import.js').read_text(encoding='utf-8')
    for marker in ['result-import-school-year', 'Ano letivo destes resultados', 'schoolYear:base.schoolYear']:
        require(marker in js, f'Import screen marker missing: {marker}')
    for name in ('result_export.js', 'student_summary.js'):
        require('schoolYear' in (ROOT / 'static' / name).read_text(encoding='utf-8'), f'{name} must use schoolYear.')
    print('MEUCRONOGRAMA_RESULT_SCHOOL_YEAR_CHECK_OK: results count for the school year chosen at import, even with a date from another year.', flush=True)


if __name__ == '__main__':
    main()
