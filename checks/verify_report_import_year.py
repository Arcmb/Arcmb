"""Cadastro de relatórios em lote com alunos que têm um cadastro por ano (v3.30.0).

Aluno com conta de 2026 e de 2027 com o mesmo nome não bloqueia mais a importação: vale a conta
do ano letivo vigente. Sempre num banco SQLite temporário.
"""
from pathlib import Path
import base64
import tempfile

import model_data as MODEL
import school_year as SY
import templates_v23 as T
from webapp import App, academic_year_schema

ROOT = Path(__file__).resolve().parents[1]


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def main():
    with tempfile.TemporaryDirectory() as tmp:
        app = App({'LOCAL_TEST': '1', 'LOCAL_DB': str(Path(tmp) / 'reports.sqlite3'), 'MASTER_USERNAME': 'arcmb',
                   'MASTER_PASSWORD': 'MasterTest991!', 'SECRET_KEY': 'x' * 48, 'ALLOWED_HOSTS': 'testserver'})
        app.db.initialize(app.owner, 'MasterTest991!', '')
        with app.db.connection(write=True) as c:
            academic_year_schema(app, c)
            master = dict(app.db.execute(c, "SELECT * FROM hmay_users WHERE username='arcmb'").fetchone())
            SY.set_setting(app, c, 'academic_year_current', 2027, master['id'])
            MODEL._reports_ensure(app, c)
            app.db.execute(c, "INSERT INTO hmay_report_types(id,name,sort_order,active,created_at,updated_at) VALUES ('rpt_simulado','Simulado',0,1,'x','x')")

            def student(login, name, year):
                uid = app.db.create_user(c, login, name, 'AlunoTest991!', 'aluno', False)
                app.db.execute(c, 'INSERT INTO hmay_academic_year(user_id,active_year,updated_at) VALUES (?,?,?)', (uid, year, 'x'))
                return uid
            old = student('ana.morais', 'ANA MORAIS TESTE', 2026)
            new = student('ana.morais.5032', 'ANA MORAIS TESTE', 2027)
            solo = student('bia.lima', 'BIA LIMA TESTE', 2027)
            student('caio.um', 'CAIO DUPLO TESTE', 2027)
            student('caio.dois', 'CAIO DUPLO TESTE', 2027)

            headers = ['NOME DO ALUNO', 'ATIVIDADE/SIMULADO', 'TIPO DE RELATÓRIO', 'NOME DO RELATÓRIO (opcional)', 'DATA (opcional)', 'LINK DE ACESSO']
            def workbook(rows):
                blob, _ = T.export(headers, rows, first_name='RELATORIOS')
                return {'file': base64.b64encode(blob).decode(), 'filename': 'r.xlsx'}
            rows = [['ANA MORAIS TESTE', 'Pré-Terceirão', 'Simulado', 'Simulado Pré-Terceirão', '25/11/2026', 'https://example.org/ana'],
                    ['BIA LIMA TESTE', 'Pré-Terceirão', 'Simulado', 'Simulado Pré-Terceirão', '25/11/2026', 'https://example.org/bia']]
            preview, _parsed, match = MODEL._reports_preview(app, c, workbook(rows))
            require(preview['matched'] == 2 and not preview['ambiguous'], f'2026/2027 namesake resolves to the current year: {preview}')
            require({x['user']['id'] for x in match['matched']} == {new, solo}, 'The 2027 account receives the report.')
            done = MODEL._reports_confirm(app, c, master, workbook(rows))
            require(done['summary']['newReports'] == 2, f'Reports saved: {done}')
            owners = {r['user_id'] for r in app.db.execute(c, 'SELECT user_id FROM hmay_student_reports').fetchall()}
            require(owners == {new, solo} and old not in owners, 'Nothing goes to the 2026 account.')

            # Dois alunos do mesmo ano com o mesmo nome continuam pedindo correção.
            preview, _parsed, _match = MODEL._reports_preview(app, c, workbook([['CAIO DUPLO TESTE', 'Pré-Terceirão', 'Simulado', '', '', 'https://example.org/caio']]))
            require(preview['ambiguous'] == ['CAIO DUPLO TESTE'], f'Same-year duplicates still blocked: {preview}')

    js = (ROOT / 'static' / 'student_summary.js').read_text(encoding='utf-8')
    for marker in ('reportBatchBusy', 'Conferindo…', 'Cadastrando…', 'O botão fica bloqueado até corrigir'):
        require(marker in js, f'Report import UI marker missing: {marker}')
    print('MEUCRONOGRAMA_REPORT_IMPORT_YEAR_CHECK_OK: namesakes from another year no longer block the report import.', flush=True)


if __name__ == '__main__':
    main()
