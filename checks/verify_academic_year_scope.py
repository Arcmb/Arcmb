"""Ano letivo: resumo só do ano em exibição, média do ano anterior, vínculo por cadastro e consulta sem mover alunos (v3.20.0)."""
from pathlib import Path
import json
import tempfile

import academic_history as HISTORY
import model_data as MODEL
import planner as P
import school_year as SCHOOL_YEAR
from webapp import (App, academic_year_open, academic_year_schema, academic_year_set_self, academic_year_status,
                    HTTPError)

ROOT = Path(__file__).resolve().parents[1]
ITEMS = [{'number': n, 'area': ['LC', 'CH', 'CN', 'MT'][(n - 1) % 4], 'discipline': 'Geral', 'topic': 'T', 'subject': 'S', 'skill': 'H01', 'answer': 'A', 'language': ''}
         for n in range(1, 9)]


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def result(app, c, uid, date, tri, correct):
    metrics = {f'questao:{n:03d}': {'correct': int(n <= correct), 'total': 1} for n in range(1, 9)}
    meta = {'_exam_id': 'ex1', 'TURMA': '3A', '_tri_general': tri, '_tri_lc': tri, '_tri_ch': tri,
            '_tri_cn': tri, '_tri_mt': tri, '_tri_redaction': 800}
    app.db.execute(c, 'INSERT INTO hmay_performance(id,user_id,activity_key,activity,applied_on,metrics,metadata,version,updated_at) '
                      'VALUES (?,?,?,?,?,?,?,?,?)',
                   (P.uid(), uid, 'sim' + date, 'Simulado ' + date, date, json.dumps(metrics), json.dumps(meta), 1, P.now().isoformat()))


def set_year(app, c, uid, year):
    app.db.execute(c, 'INSERT INTO hmay_academic_year(user_id,active_year,updated_at) VALUES (?,?,?) '
                      'ON CONFLICT(user_id) DO UPDATE SET active_year=excluded.active_year', (uid, year, P.now().isoformat()))


def main():
    with tempfile.TemporaryDirectory() as tmp:
        app = App({'LOCAL_TEST': '1', 'LOCAL_DB': str(Path(tmp) / 'year.sqlite3'), 'MASTER_USERNAME': 'arcmb',
                   'MASTER_PASSWORD': 'MasterTest991!', 'SECRET_KEY': 'x' * 48, 'ALLOWED_HOSTS': 'testserver'})
        app.db.initialize(app.owner, 'MasterTest991!', '')
        with app.db.connection(write=True) as c:
            master = dict(app.db.execute(c, "SELECT * FROM hmay_users WHERE username='arcmb'").fetchone())
            app.db.execute(c, 'INSERT INTO hmay_exams(id,identity_key,owner_id,title,applied_on,color,area,items,version,updated_at) '
                              'VALUES (?,?,?,?,?,?,?,?,?,?)',
                           ('ex1', 'k1', master['id'], 'Simulado', '2026-05-01', 'AZUL', 'GERAL', json.dumps(ITEMS), 1, P.now().isoformat()))
            academic_year_schema(app, c)
            angelo = app.db.create_user(c, 'angelo.alvarenga', 'Angelo Alvarenga', 'AlunoTest991!', 'aluno', False)
            old_italo = app.db.create_user(c, 'italo.machado', 'Italo Machado', 'AlunoTest991!', 'aluno', False)
            new_italo = app.db.create_user(c, 'italo.machado.5471', 'Italo Machado', 'AlunoTest991!', 'aluno', False)
            set_year(app, c, master['id'], 2027)
            SCHOOL_YEAR.set_setting(app, c, 'academic_year_current', 2027, master['id'])
            set_year(app, c, angelo, 2027)
            set_year(app, c, old_italo, 2026)
            set_year(app, c, new_italo, 2027)
            result(app, c, angelo, '2026-03-15', 600.0, 4)
            result(app, c, angelo, '2026-08-30', 700.0, 6)
            result(app, c, angelo, '2027-03-14', 750.0, 8)
            result(app, c, old_italo, '2026-04-19', 640.0, 5)
            result(app, c, old_italo, '2026-08-30', 660.0, 5)

            def summary(viewer, uid):
                target = dict(app.db.execute(c, 'SELECT id,username,name,role FROM hmay_users WHERE id=?', (uid,)).fetchone())
                return MODEL.student_summary(app, c, viewer, target)

            # Gestão em 2027: só os simulados de 2027; 2026 vira média.
            data = summary(master, angelo)
            require(data['academicYear'] == 2027, 'Summary must follow the viewer active year.')
            require([s['date'] for s in data['simulations']] == ['2027-03-14'], f"Only 2027 results expected: {[s['date'] for s in data['simulations']]}")
            prev = data['previousYear']
            require(prev['year'] == 2026 and prev['simulations'] == 2, 'Previous year must be summarised.')
            require(prev['tri']['general'] == 650.0, f"Previous TRI average expected 650, got {prev['tri']['general']}")
            require(prev['accuracy'] == 62.5, f"Previous TCT expected 62.5, got {prev['accuracy']}")

            # Gestão troca só para si: passa a ver 2026; o aluno não muda.
            academic_year_set_self(app, c, master, 2026)
            data = summary(master, angelo)
            require(len(data['simulations']) == 2 and data['academicYear'] == 2026, 'Own year switch must show 2026 results.')
            student = dict(app.db.execute(c, 'SELECT * FROM hmay_users WHERE id=?', (angelo,)).fetchone())
            require(summary(student, angelo)['academicYear'] == 2027, 'Student keeps its own active year.')
            try:
                academic_year_set_self(app, c, student, 2026)
            except PermissionError:
                pass
            else:
                raise AssertionError('A student must not switch the academic year.')
            academic_year_set_self(app, c, master, 2027)
            status = academic_year_status(app, c, master, master['id'], HTTPError)
            require(status['ownAccount'] and 2026 in status['selectableYears'] and 2028 not in status['selectableYears'],
                    'Own year panel offers past years only; the next year needs two approvals.')

            # Vínculo: uma opção por cadastro do ano anterior, levando todos os resultados.
            found = HISTORY.search_accounts(app, c, 'italo', 2026, new_italo)
            require(len(found) == 1 and found[0]['id'] == old_italo and found[0]['results'] == 2,
                    f'One option per previous account expected: {found}')
            require(summary(master, new_italo)['previousYear']['simulations'] == 0, 'No previous data before linking.')
            HISTORY.link(app, c, master, new_italo, 2026, old_italo, '')
            prev = summary(master, new_italo)['previousYear']
            require(prev['simulations'] == 2 and prev['tri']['general'] == 650.0, f'Linked account must feed the previous-year average: {prev}')
            require(prev['linkedAccounts'][0]['username'] == 'italo.machado', 'Linked account must be listed.')
            require(HISTORY.linked_accounts(app, c, new_italo, 2026)[0]['id'] == old_italo, 'linked_accounts must list the source.')

            # Ninguém é levado a um ano que a escola ainda não iniciou (2028 exige duas aprovações).
            bruna = app.db.create_user(c, 'bruna.reis', 'Bruna Reis', 'AlunoTest991!', 'aluno', False)
            set_year(app, c, bruna, 2026)
            try:
                academic_year_open(app, c, master, bruna, 2028, HTTPError, registration=True)
            except ValueError as exc:
                require('ainda não foi iniciado' in str(exc), f'Unexpected message: {exc}')
            else:
                raise AssertionError('A student must not be enrolled in a year the school has not started.')
            year_of = lambda uid: app.db.execute(c, 'SELECT active_year FROM hmay_academic_year WHERE user_id=?', (uid,)).fetchone()['active_year']
            require(year_of(bruna) == 2026, 'A 2026 student stays in 2026.')
            academic_year_open(app, c, master, bruna, 2027, HTTPError, registration=True)
            require(year_of(bruna) == 2027, 'Explicit enrollment in the current year still works.')

    js = (ROOT / 'static' / 'academic_year.js').read_text(encoding='utf-8')
    for marker in ["acts['academic-year-self']", 'previousYearCard', 'Ver este ano']:
        require(marker in js, f'Missing academic-year UI marker: {marker}')
    require('/api/academic-year/all' not in js and "acts['academic-year-all']" not in js, 'Activate-all must be gone (v3.20.0).')
    app_js = (ROOT / 'static' / 'app.js').read_text(encoding='utf-8')
    require("api('/api/history/link',{target:student.id,source:d.source,year})" in app_js, 'History link must send the source account.')
    print('MEUCRONOGRAMA_ACADEMIC_YEAR_SCOPE_CHECK_OK: year-scoped summary, previous-year average, account link and consultation without moving students passed.', flush=True)


if __name__ == '__main__':
    main()
