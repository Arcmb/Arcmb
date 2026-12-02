"""Cadastro simples de alunos: nome + matrícula -> login primeironome.ultimonome.matricula."""
from pathlib import Path
import base64
import io
import tempfile
import zipfile

from webapp import (App, simple_create_student_accounts, simple_student_login,
                    simple_student_preview, simple_student_rows)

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
    require(csv_rows == [{'line': 2, 'name': 'Eva Prado', 'matricula': '105'}], 'CSV with columns in any order must be read.')
    xlsx_rows = simple_student_rows({'file': xlsx([['Nome', 'Matrícula'], ['Fábio Belém', 106], ['Gil Sá', '107']]), 'filename': 'alunos.xlsx'})
    require([(s['name'], s['matricula']) for s in xlsx_rows] == [('Fábio Belém', '106'), ('Gil Sá', '107')], 'XLSX must be read.')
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

    js = (ROOT / 'static' / 'simple_accounts_panel.js').read_text(encoding='utf-8')
    for marker in ['Cadastrar alunos (login e senha)', '/api/accounts/simple-preview', '/api/accounts/simple-create',
                   "acts['simple-accounts-download']", 'primeironome.ultimonome.matricula']:
        require(marker in js, f'Missing simple-account UI marker: {marker}')
    html = (ROOT / 'static' / 'app.html').read_text(encoding='utf-8')
    require('/static/simple_accounts_panel.js?v=' in html, 'Simple account panel script is missing from app.html.')
    webapp = (ROOT / 'webapp.py').read_text(encoding='utf-8')
    require("'simple_accounts_panel.js':'application/javascript; charset=utf-8'" in webapp, 'Simple account panel MIME entry is missing.')
    print('MEUCRONOGRAMA_SIMPLE_STUDENT_ACCOUNTS_CHECK_OK: login pattern, file/text reading, preview, creation, duplicates and permissions passed.', flush=True)


if __name__ == '__main__':
    main()
