"""Cadastro simples de alunos: nome + matrícula -> login primeironome.ultimonome.matricula."""
from pathlib import Path
import base64
import io
import tempfile
import zipfile

import model_data as MODEL_DATA
import performance as PERF
from webapp import (App, master_accounts, simple_create_student_accounts, simple_student_login,
                    simple_student_preview, simple_student_rows, student_classes_by_user)

ROOT = Path(__file__).resolve().parents[1]


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def xlsx(rows):
    """Planilha mínima com strings inline e números."""
    def cell(ref, value):
        if isinstance(value, (int, float)):
            return f'<c r="{ref}"><v>{value}</v></c>'
        return f'<c r="{ref}" t="inlineStr"><is><t>{value}</t></is></c>'
    body = ''.join(
        f'<row r="{r}">' + ''.join(cell(chr(65 + i) + str(r), v) for i, v in enumerate(row)) + '</row>'
        for r, row in enumerate(rows, start=1))
    sheet = ('<?xml version="1.0" encoding="UTF-8"?><worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
             f'<sheetData>{body}</sheetData></worksheet>')
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w') as z:
        z.writestr('[Content_Types].xml', '<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/><Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/></Types>')
        z.writestr('_rels/.rels', '<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>')
        z.writestr('xl/workbook.xml', '<?xml version="1.0" encoding="UTF-8"?><workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets><sheet name="Alunos" sheetId="1" r:id="rId1"/></sheets></workbook>')
        z.writestr('xl/_rels/workbook.xml.rels', '<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/></Relationships>')
        z.writestr('xl/worksheets/sheet1.xml', sheet)
    return base64.b64encode(buf.getvalue()).decode()


def main():
    # Formato do login.
    require(simple_student_login('Ana Carolina de Souza', '2024015') == 'ana.souza.2024015', 'Login must be first.last.matricula.')
    require(simple_student_login('  JOSÉ  da  CONCEIÇÃO ', 2024016.0) == 'jose.conceicao.2024016', 'Accents, case and numeric cells must be normalised.')
    long_login = simple_student_login('Maximiliano Bartolomeu Wolfeschlegelsteinhausen', '20241234567890')
    require(len(long_login) <= 40 and long_login.endswith('.20241234567890'), 'Long names must be shortened, keeping the full matricula.')
    for bad_name, bad_id in [('Ana', '1'), ('Ana Souza', ''), ('Ana Souza', 'abc')]:
        try:
            simple_student_login(bad_name, bad_id)
        except ValueError:
            pass
        else:
            raise AssertionError(f'Invalid input should fail: {bad_name!r} {bad_id!r}')

    # Leitura: texto colado, CSV e XLSX.
    pasted = simple_student_rows({'text': 'Nome;Matrícula\nAna Souza;101\n\nBruno Lima;102'})
    require([s['matricula'] for s in pasted] == ['101', '102'], 'Pasted list with header must be read.')
    loose = simple_student_rows({'text': 'Carla Dias 103\nDavi Reis, 104'})
    require([(s['name'], s['matricula']) for s in loose] == [('Carla Dias', '103'), ('Davi Reis', '104')], 'Space or comma separated lines must be read.')
    csv_rows = simple_student_rows({'file': base64.b64encode('Matrícula;Nome do aluno\n105;Eva Prado\n'.encode('utf-8')).decode(), 'filename': 'alunos.csv'})
    require(csv_rows == [{'line': 2, 'name': 'Eva Prado', 'matricula': '105', 'turma': '', 'acao': ''}],'CSV with columns in any order must be read.')
    xlsx_rows = simple_student_rows({'file': xlsx([['Nome', 'Matrícula'], ['Fábio Belém', 106], ['Gil Sá', '107']]), 'filename': 'alunos.xlsx'})
    require([(s['name'], s['matricula']) for s in xlsx_rows] == [('Fábio Belém', '106'), ('Gil Sá', '107')], 'XLSX must be read.')
    full = simple_student_rows({'text': 'Nome;Matrícula;Turma;Ação\nAna Souza;101;Qi Med 01;Matrícula\nAna Souza;101;Qi Med 02;\nBruno Lima;102;Qi Med 01;Cancelamento'})
    require([(s['turma'], s['acao']) for s in full] == [('Qi Med 01', 'Matrícula'), ('Qi Med 02', ''), ('Qi Med 01', 'Cancelamento')],
            'Turma and Ação columns must be read.')
    swapped = simple_student_rows({'file': base64.b64encode('Ação;Turma;Matrícula;Nome\ncancelar;Qi Med 01;105;Eva Prado\n'.encode('utf-8')).decode(), 'filename': 'mov.csv'})
    require(swapped[0]['turma'] == 'Qi Med 01' and swapped[0]['acao'] == 'cancelar', 'Turma/Ação columns may come in any order.')
    try:
        simple_student_rows({'text': 'Nome;Turma\nAna;3A'})
    except ValueError:
        pass
    else:
        raise AssertionError('A header without Matrícula must be rejected.')

    with tempfile.TemporaryDirectory() as tmp:
        app = App({
            'LOCAL_TEST': '1', 'LOCAL_DB': str(Path(tmp) / 'simple.sqlite3'),
            'MASTER_USERNAME': 'arcmb', 'MASTER_PASSWORD': 'MasterTest991!',
            'SECRET_KEY': 'x' * 48, 'ALLOWED_HOSTS': 'testserver',
        })
        app.db.initialize(app.owner, 'MasterTest991!', '')
        students = [
            {'line': 2, 'name': 'Ana Carolina Souza', 'matricula': '2024015'},
            {'line': 3, 'name': 'Bruno Lima', 'matricula': '2024016'},
            {'line': 4, 'name': 'Ana Carolina Souza', 'matricula': '2024015'},
            {'line': 5, 'name': 'Carla Lima', 'matricula': '2024016'},
            {'line': 6, 'name': 'Sem Matricula', 'matricula': ''},
        ]
        with app.db.connection(write=True) as c:
            owner = dict(app.db.execute(c, 'SELECT * FROM hmay_users WHERE username=?', ('arcmb',)).fetchone())
            preview = simple_student_preview(app, c, owner, students)
            status = [item['status'] for item in preview['items']]
            require(status == ['new', 'new', 'duplicate', 'conflict', 'conflict'], f'Unexpected preview: {status}')
            require(app.db.execute(c, "SELECT COUNT(*) AS n FROM hmay_users WHERE role='aluno'").fetchone()['n'] == 0, 'Preview must not create accounts.')

            result = simple_create_student_accounts(app, c, owner, students, 'Temporaria991!')
            require(result['summary']['created'] == 2, 'Two students should be created.')
            require({x['username'] for x in result['created']} == {'ana.souza.2024015', 'bruno.lima.2024016'}, 'Logins must follow the pattern.')
            rows = app.db.execute(c, "SELECT username,role,active,must_change,password FROM hmay_users WHERE role='aluno'").fetchall()
            require(all(r['active'] == 1 and r['must_change'] == 1 for r in rows), 'Accounts must be active and require a password change.')
            require(all(r['password'] != 'Temporaria991!' for r in rows), 'Passwords must be hashed.')
            require(app.db.execute(c, "SELECT COUNT(*) AS n FROM hmay_provisional").fetchone()['n'] >= 2, 'Provisional expiry must start.')

            again = simple_create_student_accounts(app, c, owner, students[:2], 'OutraSenha991!')
            require(again['summary']['created'] == 0 and again['summary']['existing'] == 2, 'Re-sending the list must not duplicate accounts.')
            twin = simple_student_preview(app, c, owner, [{'line': 2, 'name': 'Bruno Lima', 'matricula': '999'}])
            require(twin['items'][0]['status'] == 'conflict', 'A same-year homonym with another matricula must be reviewed, not created.')
            try:
                simple_create_student_accounts(app, c, {'id': 'x', 'role': 'especial'}, students[:1], 'Temporaria991!')
            except PermissionError:
                pass
            else:
                raise AssertionError('Only Master and coordination may register students.')

            # Turmas: cadastro oficial + alias; um aluno pode ter várias turmas.
            MODEL_DATA._v36_classes_ensure(app, c)
            stamp = '2026-01-01T00:00:00'
            for class_id, name, aliases in [('c1', 'Qi Med 01', '["MED 01"]'), ('c2', 'Qi Med 02', '[]')]:
                app.db.execute(c, 'INSERT INTO hmay_classes(id,name,norm,aliases,active,created_at,updated_at) VALUES (?,?,?,?,?,?,?)',
                               (class_id, name, PERF.norm(name), aliases, 1, stamp, stamp))
            moves = [
                {'line': 2, 'name': 'Davi Reis', 'matricula': '3001', 'turma': 'Qi Med 01', 'acao': 'Matrícula'},
                {'line': 3, 'name': 'Davi Reis', 'matricula': '3001', 'turma': 'Qi Med 02', 'acao': ''},
                {'line': 4, 'name': 'Ana Carolina Souza', 'matricula': '2024015', 'turma': 'med 01', 'acao': 'matricula'},
                {'line': 5, 'name': 'Bruno Lima', 'matricula': '2024016', 'turma': 'Qi Med 03', 'acao': ''},
                {'line': 6, 'name': 'Eva Prado', 'matricula': '3002', 'turma': 'Qi Med 01', 'acao': 'talvez'},
                {'line': 7, 'name': 'Bruno Lima', 'matricula': '2024016', 'turma': '', 'acao': 'Cancelamento'},
                {'line': 8, 'name': 'Davi Reis', 'matricula': '3001', 'turma': 'Qi Med 02', 'acao': 'Matrícula'},
            ]
            plan = simple_student_preview(app, c, owner, moves)
            status = [item['status'] for item in plan['items']]
            require(status == ['new', 'link', 'link', 'conflict', 'conflict', 'existing', 'duplicate'], f'Unexpected class preview: {status}')
            require(plan['items'][2]['turma'] == 'Qi Med 01', 'Aliases must resolve to the official class name.')
            require('não está cadastrada' in plan['items'][3]['reason'], 'Unknown classes must be flagged.')
            require(plan['items'][6]['status'] == 'duplicate', 'A repeated row for the same class must be ignored.')
            done = simple_create_student_accounts(app, c, owner, moves, 'Temporaria991!')
            require(done['summary']['created'] == 1 and done['summary']['linked'] == 2, f'Unexpected class result: {done["summary"]}')
            davi = done['created'][0]['id']
            ana = next(x['id'] for x in result['created'] if x['username'] == 'ana.souza.2024015')
            classes = student_classes_by_user(app, c)
            require(classes.get(davi) == ['Qi Med 01', 'Qi Med 02'], f'New student must be in both classes: {classes.get(davi)}')
            require(classes.get(ana) == ['Qi Med 01'], 'Existing student must be linked to the new class.')

            same = simple_student_preview(app, c, owner, [
                {'line': 2, 'name': 'Ana Carolina Souza', 'matricula': '2024015', 'turma': 'Qi Med 01', 'acao': ''},
                {'line': 3, 'name': 'Ana Carolina Souza', 'matricula': '2024015', 'turma': 'Qi Med 02', 'acao': ''},
                {'line': 4, 'name': 'Ana Carolina Souza', 'matricula': '2024015', 'turma': 'Qi Med 02', 'acao': 'Cancelamento'},
            ])
            require([x['status'] for x in same['items']] == ['existing', 'link', 'conflict'],
                    'Same class is ignored, another class is linked, and opposite moves in one list are flagged.')

            # Cancelamento por turma e sem turma; links/cancel não exigem senha.
            cancel = simple_create_student_accounts(app, c, owner, [
                {'line': 2, 'name': 'Davi Reis', 'matricula': '3001', 'turma': 'Qi Med 02', 'acao': 'Cancelamento'},
                {'line': 3, 'name': 'Ana Carolina Souza', 'matricula': '2024015', 'turma': '', 'acao': 'cancelar'},
                {'line': 4, 'name': 'Zeca Nunes', 'matricula': '4001', 'turma': 'Qi Med 01', 'acao': 'Cancelamento'},
            ], None)
            require(cancel['summary']['canceled'] == 2 and cancel['summary']['conflicts'] == 1, f'Unexpected cancel result: {cancel["summary"]}')
            classes = student_classes_by_user(app, c)
            require(classes.get(davi) == ['Qi Med 01'] and not classes.get(ana), 'Cancellations must remove only the requested classes.')
            require(app.db.execute(c, 'SELECT active FROM hmay_users WHERE id=?', (ana,)).fetchone()['active'] == 1,
                    'Cancelling classes must keep the login active.')
            again_link = simple_student_preview(app, c, owner, [{'line': 2, 'name': 'Ana Carolina Souza', 'matricula': '2024015', 'turma': 'Qi Med 02', 'acao': ''}])
            require(again_link['items'][0]['status'] == 'link', 'A cancelled student can be enrolled again.')

            # Turma renomeada continua vinculada; listagem de contas devolve as turmas.
            app.db.execute(c, "UPDATE hmay_classes SET name='Qi Med Um', norm=? WHERE id='c1'", (PERF.norm('Qi Med Um'),))
            listed = {a['id']: a for a in master_accounts(app, c, owner)['accounts']}
            require(listed[davi]['turmas'] == ['Qi Med Um'], f'Account list must show current class names: {listed[davi]["turmas"]}')
            require(listed[ana]['turmas'] == [], 'Account list must omit cancelled classes.')

    js = (ROOT / 'static' / 'simple_accounts_panel.js').read_text(encoding='utf-8')
    for marker in ['Cadastrar alunos (login e senha)', '/api/accounts/simple-preview', '/api/accounts/simple-create',
                   "acts['simple-accounts-download']", 'primeironome.ultimonome.matricula',
                   "['Nome','Matrícula','Turma','Ação']", 'Cancelamento', "link:'Vincular à turma'", 'Movimento']:
        require(marker in js, f'Missing simple-account UI marker: {marker}')
    html = (ROOT / 'static' / 'app.html').read_text(encoding='utf-8')
    require('/static/simple_accounts_panel.js?v=' in html, 'Simple account panel script is missing from app.html.')
    webapp = (ROOT / 'webapp.py').read_text(encoding='utf-8')
    require("'simple_accounts_panel.js':'application/javascript; charset=utf-8'" in webapp, 'Simple account panel MIME entry is missing.')
    app_js = (ROOT / 'static' / 'app.js').read_text(encoding='utf-8')
    require("Turmas: '+esc(a.turmas.join(', '))" in app_js, 'Student list must show the student classes.')
    print('MEUCRONOGRAMA_SIMPLE_STUDENT_ACCOUNTS_CHECK_OK: login pattern, file/text reading, preview, creation, duplicates, classes, cancellations and permissions passed.', flush=True)


if __name__ == '__main__':
    main()
