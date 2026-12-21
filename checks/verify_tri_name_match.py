"""Notas TRI por área vinculadas pelo nome do aluno, sem exigir turma (v3.23.0).

Sempre num banco SQLite temporário.
"""
from pathlib import Path
import base64
import json
import tempfile

import model_data as MODEL
import templates_v23 as T
from webapp import App

ROOT = Path(__file__).resolve().parents[1]


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def workbook(headers, rows):
    blob, _ = T.export(headers, rows, first_name='Ranking')
    return base64.b64encode(blob).decode()


def main():
    with tempfile.TemporaryDirectory() as tmp:
        app = App({'LOCAL_TEST': '1', 'LOCAL_DB': str(Path(tmp) / 'tri.sqlite3'), 'MASTER_USERNAME': 'arcmb',
                   'MASTER_PASSWORD': 'MasterTest991!', 'SECRET_KEY': 'x' * 48, 'ALLOWED_HOSTS': 'testserver'})
        app.db.initialize(app.owner, 'MasterTest991!', '')
        with app.db.connection(write=True) as c:
            MODEL._v36_classes_ensure(app, c)
            key, date = 'simulado tri teste', '2027-03-10'
            people = [('angelo.alvarenga', 'Ângelo Alvarenga'), ('maria.silva', 'Maria da Silva Souza'),
                      ('joao.pedro', 'João Pedro Santos Lima'), ('ana.morais', 'Ana Morais'), ('ana.morais2', 'Ana Morais'),
                      ('rita.costa', 'Rita Costa')]
            ids = {}
            for login, name in people:
                uid = app.db.create_user(c, login, name, 'AlunoTest991!', 'aluno', False)
                ids[login] = uid
                app.db.execute(c, 'INSERT INTO hmay_performance(id,user_id,activity_key,activity,applied_on,metrics,metadata,version,updated_at) '
                                  'VALUES (?,?,?,?,?,?,?,1,?)', ('p-' + login, uid, key, 'Simulado TRI Teste', date, '{}', json.dumps({'TURMA': ''}), 'x'))

            # Planilha sem a coluna TURMA; nomes com acento, caixa e partículas diferentes; homônimos pelo LOGIN.
            headers = ['NOME', 'LOGIN (opcional)', 'TRI LINGUAGENS', 'TRI HUMANAS', 'TRI NATUREZA', 'TRI MATEMÁTICA']
            rows = [['ANGELO  ALVARENGA', '', 600, 610, 620, 630],
                    ['Maria Silva Souza', '', 500, 510, 520, 530],
                    ['JOAO LIMA', '', 550, 560, 570, 580],
                    ['Ana Morais', 'ana.morais2', 700, 710, 720, 730],
                    ['Fulano Inexistente', '', 400, 400, 400, 400]]
            data = {'file': workbook(headers, rows), 'filename': 'tri.xlsx', 'activityKey': key, 'date': date}
            parsed, match, preview = MODEL._tri_preview(app, c, data)
            got = {pair['target']['student_login']: pair['source']['scores']['lc'] for pair in match['matched']}
            require(got == {'angelo.alvarenga': 600, 'maria.silva': 500, 'joao.pedro': 550, 'ana.morais2': 700},
                    f'Names must match without class: {got}')
            require(match['unmatched'] == ['Fulano Inexistente'] and not match['conflicts'], f'Only the unknown name is left: {match}')
            require(sorted(match['withoutScore']) == ['Ana Morais', 'Rita Costa'], f'Students still without score: {match["withoutScore"]}')
            require(preview['matched'] == 4 and preview['unmatched'] == 1, f'Preview counts: {preview}')

            # Coluna TURMA vazia ou com nome não cadastrado também não bloqueia.
            headers2 = ['NOME', 'TURMA', 'TRI LINGUAGENS', 'TRI HUMANAS', 'TRI NATUREZA', 'TRI MATEMÁTICA']
            rows2 = [['Rita Costa', '', 610, 620, 630, 640], ['Ângelo Alvarenga', 'Turma Que Não Existe', 600, 610, 620, 630]]
            _parsed, match2, _preview = MODEL._tri_preview(app, c, {**data, 'file': workbook(headers2, rows2)})
            require(len(match2['matched']) == 2, f'Class column never blocks the TRI import: {match2}')

            # Homônimos sem LOGIN continuam pedindo diferenciação, com a orientação certa.
            rows3 = [['Ana Morais', '', 700, 710, 720, 730]]
            _parsed, match3, _preview = MODEL._tri_preview(app, c, {**data, 'file': workbook(headers, rows3)})
            require(match3['conflicts'] and 'LOGIN' in match3['conflicts'][0]['reason'], f'Homonyms ask for LOGIN: {match3}')

    print('MEUCRONOGRAMA_TRI_NAME_MATCH_CHECK_OK: TRI scores link by student name (and LOGIN for homonyms), with no class required.', flush=True)


if __name__ == '__main__':
    main()
