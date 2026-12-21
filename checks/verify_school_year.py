"""Ano letivo da escola, aprovação dupla, contagem por ano, login e edição de alunos (v3.20.0).

Sempre num banco SQLite temporário.
"""
from pathlib import Path
import datetime as dt
import json
import tempfile

import academic_history as HISTORY
import model_data as MODEL
import planner as P
import school_year as SY
from webapp import (App, academic_year_schema, change_own_login, new_student_password, password_ok, set_student_classes,
                    student_classes_schema, update_student)

ROOT = Path(__file__).resolve().parents[1]


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def at(year, month, day, hour=15):
    return int(dt.datetime(year, month, day, hour, 0, tzinfo=P.TZ).timestamp())


def refused(fn, needle, exc=ValueError):
    try:
        fn()
    except exc as error:
        require(needle in str(error), f'Unexpected message: {error}')
        return
    raise AssertionError(f'Expected refusal containing: {needle}')


def main():
    require(SY.business_deadline(at(2027, 11, 5)) == at(2027, 11, 8), 'Friday request expires on Monday, same time.')
    require(SY.business_deadline(at(2027, 11, 3)) == at(2027, 11, 4), 'Wednesday request expires on Thursday.')
    require(SY.business_deadline(at(2027, 11, 6)) == at(2027, 11, 8), 'Saturday request expires on Monday.')
    require(not SY.offer_open(2027, dt.date(2027, 10, 31)) and SY.offer_open(2027, dt.date(2027, 11, 1)), 'Offer opens on 1 November.')
    require(SY.numbered_login('Ana Maria Silva', 123) == 'ana.silva123', 'Login example from the request.')
    require(SY.numbered_login('Ângelo', 7) == 'angelo7', 'Single name keeps the number.')

    with tempfile.TemporaryDirectory() as tmp:
        app = App({'LOCAL_TEST': '1', 'LOCAL_DB': str(Path(tmp) / 'school.sqlite3'), 'MASTER_USERNAME': 'arcmb',
                   'MASTER_PASSWORD': 'MasterTest991!', 'SECRET_KEY': 'x' * 48, 'ALLOWED_HOSTS': 'testserver'})
        app.db.initialize(app.owner, 'MasterTest991!', '')
        with app.db.connection(write=True) as c:
            academic_year_schema(app, c)
            student_classes_schema(app, c)
            row = lambda uid: dict(app.db.execute(c, 'SELECT * FROM hmay_users WHERE id=?', (uid,)).fetchone())
            master = row(app.db.execute(c, "SELECT id FROM hmay_users WHERE username='arcmb'").fetchone()['id'])
            coord_a = row(app.db.create_user(c, 'coord.a', 'Coordenação A', 'CoordTest991!', 'coordenador', False))
            coord_b = row(app.db.create_user(c, 'coord.b', 'Coordenação B', 'CoordTest991!', 'coordenador', False))
            SY.set_setting(app, c, 'academic_year_current', 2027, master['id'])

            def student(login, name, year):
                uid = app.db.create_user(c, login, name, 'AlunoTest991!', 'aluno', False)
                app.db.execute(c, 'INSERT INTO hmay_academic_year(user_id,active_year,updated_at) VALUES (?,?,?)', (uid, year, 'x'))
                return uid
            old = student('ana.morais', 'Ana Morais Teste', 2026)
            new = student('ana.morais.5032', 'ANA MORAIS TESTE', 2027)
            moved = student('bia.souza', 'Bia Souza', 2027)
            leftover = student('angelo.alvaranga', 'Ângelo Alvarenga', 2026)
            # Bia passou por 2026 e foi matriculada em 2027; Ângelo tem um ciclo 2027 que sobrou de um teste.
            app.db.execute(c, "INSERT INTO hmay_academic_cycles(id,user_id,academic_year,profile,opened_at,closed_at) VALUES ('c1',?,2026,'{}','x','x')", (moved,))
            app.db.execute(c, "INSERT INTO hmay_academic_cycles(id,user_id,academic_year,profile,opened_at,closed_at) VALUES ('c2',?,2027,'{}','x','x')", (leftover,))

            # --- Contagem por ano: cada aluno uma vez; ciclo futuro que sobrou não conta ---
            # A conta técnica criada pela inicialização do banco de teste não entra na comparação.
            technical = {r['id'] for r in app.db.execute(c, "SELECT id FROM hmay_users WHERE username='mayra'").fetchall()}
            in_2027 = set(SY.students_in_year(app, c, 2027)) - technical
            in_2026 = set(SY.students_in_year(app, c, 2026)) - technical
            extra_2026 = len(set(SY.students_in_year(app, c, 2026)) & technical)
            require(set(in_2027) == {new, moved}, f'2027 must count enrolled students only: {in_2027}')
            require(set(in_2026) == {old, moved, leftover}, f'2026 keeps its own students: {in_2026}')
            require(SY.years_with_data(app, c) == [2026, 2027], 'Filter lists the years with data up to the current one.')
            data = MODEL._mgmt_dashboard_data(app, c, master, {'year': ['2026']})
            require(data['filters']['selected']['year'] == '2026' and data['kpis']['activeStudents'] == 3 + extra_2026, f'Year filter shows 2026: {data["kpis"]}')
            require(data['filters']['years'] == ['2027', '2026'], f'Filter years: {data["filters"]["years"]}')
            data = MODEL._mgmt_dashboard_data(app, c, master, {})
            require(data['filters']['selected']['year'] == '2027' and data['kpis']['activeStudents'] == 2, 'Default is the management year.')
            data = MODEL._mgmt_dashboard_data(app, c, master, {'year': ['2031']})
            require(data['filters']['selected']['year'] == '2027', 'Unknown year falls back to the management year.')

            # --- Importação: com nomes iguais em anos diferentes, vale o cadastro do ano do resultado ---
            accounts = [{'id': old, 'name': 'Ana Morais Teste', 'username': 'ana.morais', 'role': 'aluno'},
                        {'id': new, 'name': 'ANA MORAIS TESTE', 'username': 'ana.morais.5032', 'role': 'aluno'}]
            by_year = SY.enrolled_years(app, c)
            require(MODEL._resolve_student_account(accounts, {'name': 'Ana Morais Teste', 'date': '2027-03-01'}, by_year) == new, '2027 result goes to the 2027 account.')
            require(MODEL._resolve_student_account(accounts, {'name': 'Ana Morais Teste', 'date': '2026-08-01'}, by_year) == old, '2026 result goes to the 2026 account.')

            # --- Vínculo com o ano anterior: ignora acentos e maiúsculas ---
            found = HISTORY.candidates(app, c, 'ANGELO ALVARENGA', 2026)
            require([x['id'] for x in found] == [leftover], f'Accent-insensitive candidate expected: {found}')
            HISTORY.link(app, c, master, new, 2026, old, '')
            HISTORY.link(app, c, master, new, 2026, old, 'resultado-avulso')
            links = app.db.execute(c, 'SELECT COUNT(*) AS n FROM hmay_history_links WHERE target_id=?', (new,)).fetchone()['n']
            require(links == 1, 'A whole-account link is not repeated by single results.')

            # --- Ano novo: oferta a partir de 1/11, duas contas, 1 dia útil ---
            refused(lambda: SY.request_new_year(app, c, coord_a, 2028, now=at(2027, 10, 20)), 'a partir de 01/11/2027')
            refused(lambda: SY.request_new_year(app, c, {'id': new, 'role': 'aluno'}, 2028, now=at(2027, 11, 5)), 'coordenação', PermissionError)
            status = SY.request_new_year(app, c, coord_a, 2028, now=at(2027, 11, 5))
            pending = status['pending']
            require(pending and pending['mine'] and pending['expiresAt'] == at(2027, 11, 8), f'Pending request with Monday deadline: {status}')
            refused(lambda: SY.request_new_year(app, c, coord_b, 2028, now=at(2027, 11, 5, 16)), 'aguardando confirmação')
            refused(lambda: SY.confirm_new_year(app, c, coord_a, pending['id'], now=at(2027, 11, 5, 16)), 'outra conta')
            require(SY.current_year(app, c) == 2027, 'One approval does not start the year.')
            # Prazo vencido: a solicitação expira e precisa ser refeita.
            refused(lambda: SY.confirm_new_year(app, c, coord_b, pending['id'], now=at(2027, 11, 8, 16)), 'expirou')
            status = SY.new_year_status(app, c, coord_b, now=at(2027, 11, 8, 16))
            require(status['pending'] is None and status['last']['status'] == 'expired' and status['canRequest'], f'Expired request: {status}')
            require(SY.current_year(app, c) == 2027, 'Expired request keeps the year.')
            # Nova solicitação, confirmada por outra conta dentro do prazo.
            status = SY.request_new_year(app, c, coord_b, 2028, now=at(2027, 11, 9, 10))
            set_year = lambda uid, y: app.db.execute(c, 'INSERT INTO hmay_academic_year(user_id,active_year,updated_at) VALUES (?,?,?) ON CONFLICT(user_id) DO UPDATE SET active_year=excluded.active_year', (uid, y, 'x'))
            set_year(master['id'], 2027)
            set_year(coord_a['id'], 2026)  # consultando 2026: continua consultando
            done = SY.confirm_new_year(app, c, master, status['pending']['id'], now=at(2027, 11, 10, 9))
            require(SY.current_year(app, c) == 2028 and done['current'] == 2028, 'Second approval starts the year.')
            year_of = lambda uid: app.db.execute(c, 'SELECT active_year FROM hmay_academic_year WHERE user_id=?', (uid,)).fetchone()['active_year']
            require(year_of(new) == 2027 and year_of(old) == 2026, 'Students stay in the year they were registered.')
            require(year_of(master['id']) == 2028 and year_of(coord_a['id']) == 2026, 'Management on the current year follows it; consultation stays.')
            events = {r['kind'] for r in app.db.execute(c, 'SELECT kind FROM hmay_events').fetchall()}
            require({'academic_year_request_2028', 'academic_year_confirm_2028'} <= events, 'Request and confirmation are audited.')

            # --- Validade da senha provisória ---
            refused(lambda: SY.set_provisional_days(app, c, coord_a, 0), 'entre 1 e 60')
            refused(lambda: SY.set_provisional_days(app, c, {'id': new, 'role': 'aluno'}, 5), 'coordenação', PermissionError)
            SY.set_provisional_days(app, c, coord_a, 12)
            require(SY.provisional_days(app, c) == 12, 'Validity is stored.')

            # --- Trocar o próprio login ---
            me = row(new)
            refused(lambda: change_own_login(app, c, me, {'username': 'ana.nova', 'current': 'errada'}), 'senha atual')
            refused(lambda: change_own_login(app, c, me, {'username': 'ana.morais', 'current': 'AlunoTest991!'}), 'já está em uso')
            change_own_login(app, c, me, {'username': 'Ana.Nova', 'current': 'AlunoTest991!'})
            require(row(new)['username'] == 'ana.nova' and row(new)['id'] == new, 'Login changes, the account stays.')
            refused(lambda: change_own_login(app, c, master, {'username': 'outro', 'current': 'MasterTest991!'}), 'fixo')

            # --- Coordenação edita nome, login e turmas e gera nova senha ---
            MODEL._v36_classes_ensure(app, c)
            for cid, name in (('t1', 'Qi Med 01'), ('t2', 'Qi Med 02')):
                app.db.execute(c, "INSERT INTO hmay_classes(id,name,norm,aliases,active,created_at,updated_at) VALUES (?,?,?,'[]',1,'x','x')", (cid, name, name.lower()))
            result = update_student(app, c, coord_a, {'id': moved, 'name': 'Bia  Souza Lima', 'username': 'bia.lima', 'classIds': ['t1', 't2']})
            require(result['username'] == 'bia.lima' and result['turmas'] == ['Qi Med 01', 'Qi Med 02'], f'Student updated: {result}')
            profile = json.loads(app.db.execute(c, 'SELECT profile FROM hmay_state WHERE user_id=?', (moved,)).fetchone()['profile'])
            require(profile['name'] == 'Bia Souza Lima', 'Profile name follows the account name.')
            set_student_classes(app, c, coord_a, moved, ['t2', 't2'])
            active = [r['class_id'] for r in app.db.execute(c, 'SELECT class_id FROM hmay_student_classes WHERE user_id=? AND active=1', (moved,)).fetchall()]
            require(active == ['t2'], f'One link per class, removed classes are closed: {active}')
            refused(lambda: update_student(app, c, coord_a, {'id': moved, 'name': 'Bia Souza Lima', 'username': 'ana.nova'}), 'já está em uso')
            refused(lambda: update_student(app, c, coord_a, {'id': coord_b['id'], 'name': 'X Y', 'username': 'xy.z'}), 'Você não tem acesso', Exception)
            app.db.execute(c, "INSERT INTO hmay_sessions(token_hash,user_id,csrf,expires) VALUES ('tok',?,'c',9999999999)", (moved,))
            generated = new_student_password(app, c, coord_a, {'id': moved})
            account = row(moved)
            require(password_ok(generated['password'], account['password']) and not password_ok('AlunoTest991!', account['password']),
                    'New password works and the previous one no longer does.')
            require(account['must_change'] == 1 and generated['days'] == 12, 'Password change is required and follows the validity.')
            require(not app.db.execute(c, 'SELECT 1 FROM hmay_sessions WHERE user_id=?', (moved,)).fetchone(), 'Sessions are closed.')

    js = (ROOT / 'static' / 'school_year.js').read_text(encoding='utf-8')
    for marker in ["/api/school-year/request", "/api/school-year/confirm", "/api/school-year/provisional-days", "/api/me/login",
                   "/api/accounts/student-update", "/api/accounts/student-password", 'data-class-pick', 'Solicitar início do ano letivo',
                   'addPasswordEyes', 'Mostrar senha']:
        require(marker in js, f'Missing UI marker: {marker}')
    export_js = (ROOT / 'static' / 'result_export.js').read_text(encoding='utf-8')
    for marker in ['result-export-year', 'resultExportCurrentYear', 'ano letivo atual']:
        require(marker in export_js, f'Export page year filter missing: {marker}')
    maps_js = (ROOT / 'static' / 'student_summary.js').read_text(encoding='utf-8')
    for marker in ['exam-list-year', 'renderExamMapList', 'examListCurrentYear']:
        require(marker in maps_js, f'Exam map list year filter missing: {marker}')
    html = (ROOT / 'static' / 'app.html').read_text(encoding='utf-8')
    require('/static/school_year.js?v=' in html, 'school_year.js must be loaded.')
    require("'school_year.js':'application/javascript; charset=utf-8'" in (ROOT / 'webapp.py').read_text(encoding='utf-8'), 'school_year.js must be served.')
    print('MEUCRONOGRAMA_SCHOOL_YEAR_CHECK_OK: two approvals with business-day deadline, year counts, filter, import matching, history links, validity, own login and student editing passed.', flush=True)


if __name__ == '__main__':
    main()
