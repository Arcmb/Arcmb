"""Vínculo automático dos alunos do ano vigente com os resultados do ano anterior (v3.24.0).

Sempre num banco SQLite temporário.
"""
from pathlib import Path
import tempfile

import academic_history as HISTORY
import school_year as SY
from webapp import App, academic_year_schema, student_classes_schema

ROOT = Path(__file__).resolve().parents[1]


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def main():
    with tempfile.TemporaryDirectory() as tmp:
        app = App({'LOCAL_TEST': '1', 'LOCAL_DB': str(Path(tmp) / 'links.sqlite3'), 'MASTER_USERNAME': 'arcmb',
                   'MASTER_PASSWORD': 'MasterTest991!', 'SECRET_KEY': 'x' * 48, 'ALLOWED_HOSTS': 'testserver'})
        app.db.initialize(app.owner, 'MasterTest991!', '')
        with app.db.connection(write=True) as c:
            academic_year_schema(app, c)
            student_classes_schema(app, c)
            master = dict(app.db.execute(c, "SELECT * FROM hmay_users WHERE username='arcmb'").fetchone())
            SY.set_setting(app, c, 'academic_year_current', 2027, master['id'])

            def student(login, name, year, results=0):
                uid = app.db.create_user(c, login, name, 'AlunoTest991!', 'aluno', False)
                app.db.execute(c, 'INSERT INTO hmay_academic_year(user_id,active_year,updated_at) VALUES (?,?,?)', (uid, year, 'x'))
                for n in range(results):
                    app.db.execute(c, 'INSERT INTO hmay_performance(id,user_id,activity_key,activity,applied_on,metrics,metadata,version,updated_at) '
                                      "VALUES (?,?,?,?,?,'{}','{}',1,'x')", (f'{login}-{n}', uid, f'sim {n}', f'Sim {n}', f'{year}-0{n + 3}-10'))
                return uid

            old_ana = student('ana.morais', 'Ana Morais Teste', 2026, results=2)
            new_ana = student('ana.morais.5032', 'ANA MORAIS TESTE', 2027)
            old_bia = student('bia.lima', 'Bia Lima', 2026, results=1)
            twin_a = student('caio.rocha', 'Caio Rocha', 2026, results=1)
            twin_b = student('caio.rocha.b', 'Caio Rocha', 2026, results=1)
            new_caio = student('caio.rocha.5100', 'Caio Rocha', 2027)
            student('dani.sem', 'Dani Sem Resultado', 2026)
            new_dani = student('dani.sem.5200', 'Dani Sem Resultado', 2027)
            same_name_now = student('eva.duas', 'Eva Duas', 2027)
            student('eva.duas.b', 'Eva Duas', 2027)

            # Vínculo em lote: um só cadastro de 2026 com resultados -> liga; dois -> fica para a gestão.
            report = HISTORY.auto_link_all(app, c, master)
            require([x['id'] for x in report['linked']] == [new_ana], f'Only the unique match is linked: {report}')
            require([x['id'] for x in report['ambiguous']] == [new_caio], f'Twins stay for manual choice: {report}')
            require(HISTORY.linked_accounts(app, c, new_ana, 2026)[0]['id'] == old_ana, 'Ana gets the 2026 account.')
            require(not HISTORY.linked_accounts(app, c, new_dani, 2026), 'Accounts without 2026 results are not linked.')
            require(not HISTORY.linked_accounts(app, c, same_name_now, 2026), 'A 2027 account never becomes a source.')
            again = HISTORY.auto_link_all(app, c, master)
            require(not again['linked'] and again['alreadyLinked'] == 1, f'Running again changes nothing: {again}')

            # Cadastro novo: liga na hora, sem escolha manual.
            new_bia = app.db.create_user(c, 'bia.lima.5300', 'BIA LIMA', 'AlunoTest991!', 'aluno', False)
            app.db.execute(c, 'INSERT INTO hmay_academic_year(user_id,active_year,updated_at) VALUES (?,?,?)', (new_bia, 2027, 'x'))
            got = HISTORY.link_on_creation(app, c, master, new_bia, 'BIA LIMA', {}, 2027)
            require(got and got['id'] == old_bia, f'New registration is linked automatically: {got}')
            require(HISTORY.linked_accounts(app, c, new_bia, 2026)[0]['id'] == old_bia, 'Link stored for the new student.')
            require(HISTORY.link_on_creation(app, c, master, new_caio, 'Caio Rocha', {}, 2027) is None, 'Twins are not guessed.')
            require({twin_a, twin_b}, 'twins exist')

    js = (ROOT / 'static' / 'school_year.js').read_text(encoding='utf-8')
    for marker in ['/api/school-year/link-previous', 'school-year-autolink', 'vinculado(s) agora']:
        require(marker in js, f'Missing UI marker: {marker}')
    require("HISTORY.auto_link(app, c, user, target_id, item['name'], year)" in (ROOT / 'webapp.py').read_text(encoding='utf-8'),
            'Simple registration links automatically.')
    print('MEUCRONOGRAMA_HISTORY_AUTOLINK_CHECK_OK: current-year students get the previous-year results of their unique namesake automatically.', flush=True)


if __name__ == '__main__':
    main()
