"""Aba Configurações e organização das páginas (v3.31.0).

A coordenação e o Master salvam o layout de uma página (ordem e largura dos blocos) e ele vale
para todos; alunos leem, mas não alteram. Sempre num banco SQLite temporário.
"""
from pathlib import Path
import ast
import tempfile

import page_layout as LAYOUT
from webapp import App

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


def literal_percent(source):
    """Linhas com % escrito direto no SQL de um execute(): o Postgres (psycopg) recusa, o SQLite dos testes aceita."""
    lines = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == 'execute':
            for arg in node.args[:2]:
                texts = [x.value for x in ast.walk(arg) if isinstance(x, ast.Constant) and isinstance(x.value, str)]
                if any('%' in x and x.lstrip()[:6].upper() in ('SELECT', 'INSERT', 'UPDATE', 'DELETE') for x in texts):
                    lines.append(node.lineno)
    return lines


def main():
    # v3.44.1: salvar a organização das páginas dava 503 em produção por causa de LIKE 'layout:%'.
    require(literal_percent("app.db.execute(c, \"SELECT 1 FROM t WHERE k LIKE 'a:%'\")") == [1], 'The scan finds the old defect.')
    bad = {p.name: found for p in sorted(ROOT.glob('*.py')) if (found := literal_percent(p.read_text(encoding='utf-8')))}
    require(not bad, f'Literal % in SQL fails on Postgres; pass the pattern as a parameter: {bad}')
    with tempfile.TemporaryDirectory() as tmp:
        app = App({'LOCAL_TEST': '1', 'LOCAL_DB': str(Path(tmp) / 'layout.sqlite3'), 'MASTER_USERNAME': 'arcmb',
                   'MASTER_PASSWORD': 'MasterTest991!', 'SECRET_KEY': 'x' * 48, 'ALLOWED_HOSTS': 'testserver'})
        app.db.initialize(app.owner, 'MasterTest991!', '')
        with app.db.connection(write=True) as c:
            coord = dict(app.db.execute(c, 'SELECT * FROM hmay_users WHERE id=?',
                                        (app.db.create_user(c, 'coord.layout', 'Coord Layout', 'CoordTest991!', 'coordenador', False),)).fetchone())
            student = {'id': app.db.create_user(c, 'aluno.layout', 'Aluno Layout', 'AlunoTest991!', 'aluno', False), 'role': 'aluno'}
            require(LAYOUT.route(app, c, student, '/api/layout', 'GET', {}) == {'layouts': {}, 'ui': {}}, 'Nothing saved yet.')
            data = {'key': 'home:aluno', 'order': ['today-card', 'mp-card', 'student-home-dashboard'],
                    'sizes': {'mp-card': 'half', 'today-card': 'full', 'student-home-dashboard': 'two-thirds'}}
            saved = LAYOUT.route(app, c, coord, '/api/layout/save', 'POST', data)
            require(saved['layout'] == {'order': data['order'], 'sizes': {'mp-card': 'half', 'student-home-dashboard': 'two-thirds'}},
                    f'Full width is the default and is not stored: {saved}')
            require(LAYOUT.route(app, c, student, '/api/layout', 'GET', {})['layouts']['home:aluno']['sizes']['mp-card'] == 'half',
                    'Students read the saved layout.')
            refused(lambda: LAYOUT.route(app, c, student, '/api/layout/save', 'POST', data), 'coordenação', PermissionError)
            refused(lambda: LAYOUT.route(app, c, coord, '/api/layout/save', 'POST', {**data, 'key': 'home'}), 'Página inválida')
            refused(lambda: LAYOUT.route(app, c, coord, '/api/layout/save', 'POST', {**data, 'sizes': {'mp-card': 'gigante'}}), 'Tamanho')
            refused(lambda: LAYOUT.route(app, c, coord, '/api/layout/save', 'POST', {**data, 'order': ['a', 'a']}), 'repetidos')
            refused(lambda: LAYOUT.route(app, c, coord, '/api/layout/save', 'POST', {**data, 'order': ['<script>']}), 'Ordem')
            LAYOUT.route(app, c, coord, '/api/layout/save', 'POST', {'key': 'home:gestao', 'order': ['management-dashboard'], 'sizes': {}})
            require(set(LAYOUT.layouts(app, c)) == {'home:aluno', 'home:gestao'}, 'Student and management layouts are separate.')
            refused(lambda: LAYOUT.route(app, c, student, '/api/layout/reset', 'POST', {'key': 'home:aluno'}), 'coordenação', PermissionError)
            LAYOUT.route(app, c, coord, '/api/layout/reset', 'POST', {'key': 'home:aluno'})
            require(set(LAYOUT.layouts(app, c)) == {'home:gestao'}, 'Reset returns the page to the default layout.')
            # v3.32.0: tamanho dos relatórios (figurinha 3x4) para todos.
            refused(lambda: LAYOUT.route(app, c, student, '/api/layout/ui', 'POST', {'name': 'report-size', 'value': 'small'}), 'coordenação', PermissionError)
            refused(lambda: LAYOUT.route(app, c, coord, '/api/layout/ui', 'POST', {'name': 'report-size', 'value': 'gigante'}), 'Preferência')
            LAYOUT.route(app, c, coord, '/api/layout/ui', 'POST', {'name': 'report-size', 'value': 'small'})
            require(LAYOUT.route(app, c, student, '/api/layout', 'GET', {})['ui'] == {'report-size': 'small'}, 'Students read the report size.')

    js = (ROOT / 'static' / 'page_layout.js').read_text(encoding='utf-8')
    for marker in ['layout-open-student', 'layout-open-management', 'svRealUser', 'loadLayouts', 'report-size', '/api/layout/ui',
                   'Organizar telas do aluno', '/api/layout/save', '/api/layout/reset', 'Salvar para todos', 'Restaurar padrão', 'Organizar páginas', 'settingsView',
                   'data-layout-move', 'data-layout-size', 'dragstart', "'management-dashboard'", 'style.order']:
        require(marker in js, f'Layout editor marker missing: {marker}')
    app_js = (ROOT / 'static' / 'app.js').read_text(encoding='utf-8')
    require("['settings','Configurações']" in app_js and "'report-admin','settings','access','activities','notices'].includes(x[0])||manages()" in app_js, 'Configurações tab only for management.')
    require('settings:()=>' in app_js, 'Configurações page is routed.')
    web = (ROOT / 'webapp.py').read_text(encoding='utf-8')
    require("PAGE_LAYOUT.route(self,c,user,path,method,data)" in web and "'page_layout.js':'application/javascript; charset=utf-8'" in web, 'Route and script served.')
    require('/static/page_layout.js?v=' in (ROOT / 'static' / 'app.html').read_text(encoding='utf-8'), 'Script loaded.')
    css = (ROOT / 'static' / 'style.css').read_text(encoding='utf-8')
    require('.layout-grid{display:grid;grid-template-columns:repeat(12' in css and '.layout-grid>.layout-half{grid-column:span 6}' in css, 'Grid widths.')
    require('@media (max-width:760px){\n .layout-grid{display:flex;flex-direction:column}' in css, 'Phones keep blocks at full width.')
    require('aspect-ratio:3/4' in css and 'html[data-report-size="small"]' in css and '.report-paper-open{position:absolute;inset:0' in css,
            'Reports as 3x4 stickers with small/medium/large sizes.')
    require('await window.load()' in js and 'async function load(' not in js, 'Opening the student version calls the app loader.')
    today = (ROOT / 'static' / 'today_home.js').read_text(encoding='utf-8')
    require("out.indexOf('<div class=\"stats\">')>=0?'<div class=\"stats\">'" not in today, 'Today block always goes right after the page header.')
    print('MEUCRONOGRAMA_PAGE_LAYOUT_CHECK_OK: management saves page layouts for everyone; students read only; reset restores the default.', flush=True)


if __name__ == '__main__':
    main()
