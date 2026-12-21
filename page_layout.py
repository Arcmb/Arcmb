"""Layout das páginas definido pela gestão (v3.31.0).

A coordenação e o Master reposicionam e redimensionam os blocos de uma página; o layout salvo
vale para todos que abrem aquela página. Cada página tem dois layouts independentes: o das telas
do aluno ("aluno") e o das telas da gestão ("gestao"). Fica em hmay_settings, chave
"layout:<página>:<público>".
"""
import json
import re

import school_year as SY

SIZES = ('full', 'two-thirds', 'half', 'third')
# Preferências visuais para todos (v3.32.0): nome -> valores aceitos.
UI_OPTIONS = {'report-size': ('small', 'medium', 'large')}
_KEY = re.compile(r'^[a-z0-9_-]{1,40}:(aluno|gestao)$')
_BLOCK = re.compile(r'^[a-z0-9_-]{1,80}$')


def _require_manager(user):
    if user.get('role') not in ('master', 'coordenador'):
        raise PermissionError('Somente a coordenação e o Master organizam as páginas.')


def layouts(app, c):
    """Todos os layouts salvos: {'home:aluno': {'order': [...], 'sizes': {...}}, ...}."""
    SY.schema(app, c)
    out = {}
    # O padrão do LIKE vai como parâmetro: um % escrito na consulta é recusado pelo Postgres (psycopg), embora passe no SQLite.
    for row in app.db.execute(c, 'SELECT key,value FROM hmay_settings WHERE key LIKE ?', ('layout:%',)).fetchall():
        try:
            value = json.loads(row['value'])
        except (TypeError, ValueError):
            continue
        if isinstance(value, dict):
            out[row['key'][len('layout:'):]] = value
    return out


def ui_settings(app, c):
    SY.schema(app, c)
    out = {}
    for row in app.db.execute(c, 'SELECT key,value FROM hmay_settings WHERE key LIKE ?', ('ui:%',)).fetchall():
        name = row['key'][len('ui:'):]
        if name in UI_OPTIONS and row['value'] in UI_OPTIONS[name]:
            out[name] = row['value']
    return out


def save_ui(app, c, user, data):
    _require_manager(user)
    name, value = str(data.get('name') or ''), str(data.get('value') or '')
    if name not in UI_OPTIONS or value not in UI_OPTIONS[name]:
        raise ValueError('Preferência inválida.')
    SY.set_setting(app, c, 'ui:' + name, value, user['id'])
    app.event(c, user, user['id'], 'ui_setting_' + name)
    return {'ok': True, 'ui': ui_settings(app, c)}


def save(app, c, user, data):
    _require_manager(user)
    key = str(data.get('key') or '')
    if not _KEY.match(key):
        raise ValueError('Página inválida.')
    order = data.get('order')
    sizes = data.get('sizes')
    if not isinstance(order, list) or len(order) > 60 or not all(isinstance(x, str) and _BLOCK.match(x) for x in order):
        raise ValueError('Ordem dos blocos inválida.')
    if len(set(order)) != len(order):
        raise ValueError('Há blocos repetidos na ordem.')
    if not isinstance(sizes, dict) or len(sizes) > 60:
        raise ValueError('Tamanhos dos blocos inválidos.')
    clean_sizes = {}
    for block, size in sizes.items():
        if not isinstance(block, str) or not _BLOCK.match(block) or size not in SIZES:
            raise ValueError('Tamanho de bloco inválido.')
        if size != 'full':
            clean_sizes[block] = size
    value = {'order': order, 'sizes': clean_sizes}
    SY.set_setting(app, c, 'layout:' + key, json.dumps(value, ensure_ascii=False, separators=(',', ':')), user['id'])
    app.event(c, user, user['id'], 'page_layout_saved')
    return {'ok': True, 'key': key, 'layout': value, 'layouts': layouts(app, c)}


def reset(app, c, user, data):
    _require_manager(user)
    key = str(data.get('key') or '')
    if not _KEY.match(key):
        raise ValueError('Página inválida.')
    SY.schema(app, c)
    app.db.execute(c, 'DELETE FROM hmay_settings WHERE key=?', ('layout:' + key,))
    app.event(c, user, user['id'], 'page_layout_reset')
    return {'ok': True, 'key': key, 'layouts': layouts(app, c)}


def route(app, c, user, path, method, data):
    if path == '/api/layout' and method == 'GET':
        return {'layouts': layouts(app, c), 'ui': ui_settings(app, c)}
    if method != 'POST':
        raise ValueError('Use POST.')
    if path == '/api/layout/save':
        return save(app, c, user, data)
    if path == '/api/layout/reset':
        return reset(app, c, user, data)
    if path == '/api/layout/ui':
        return save_ui(app, c, user, data)
    raise ValueError('Ação de layout desconhecida.')
