"""Compromisso ajustado pela coordenação no Quadro e horas de estudo da semana (v3.43.0).

Sempre num SQLite temporário, com logins de verdade pelo WSGI.
"""
from pathlib import Path
import tempfile

import planner as P
import performance_levels as LV
from verify_board_v341 import login, require
from webapp import App

ROOT = Path(__file__).resolve().parents[1]


def main():
    # --- faixas de horas de estudo (mesma regra de static/board_tools.js) ---
    for minutes, key in ((0, 'insuficiente'), (1199, 'insuficiente'), (1200, 'moderado'), (1799, 'moderado'), (1800, 'padrao'), (3000, 'padrao')):
        require(LV.study_level(minutes) == key, f'Study level for {minutes} min should be {key}.')
    require(LV.study_level(0, planned=False) == 'sem', 'No plan in the week is shown apart.')
    js = (ROOT / 'static' / 'board_tools.js').read_text(encoding='utf-8')
    require("['insuficiente','Insuficiente','danger',1200],['moderado','Moderado','warning',1800]" in js, 'Same limits on screen and server.')
    html = (ROOT / 'static' / 'app.html').read_text(encoding='utf-8')
    require(html.index('student_notices.js') < html.index('board_tools.js'), 'board_tools.js wraps the board after the other modules.')
    require("'board_tools.js':'application/javascript; charset=utf-8'" in (ROOT / 'webapp.py').read_text(encoding='utf-8'), 'New script is served.')

    with tempfile.TemporaryDirectory() as tmp:
        app = App({'LOCAL_TEST': '1', 'LOCAL_DB': str(Path(tmp) / 'v343.sqlite3'), 'MASTER_USERNAME': 'arcmb', 'MASTER_PASSWORD': 'MasterTest991!',
                   'SECRET_KEY': 'x' * 48, 'ALLOWED_HOSTS': 'testserver'})
        app.db.initialize(app.owner, 'MasterTest991!', '')
        with app.db.connection(write=True) as c:
            one = app.db.create_user(c, 'aluno.um', 'Aluno Um', 'AlunoTest991!', 'aluno', False)
            app.db.create_user(c, 'coord.x', 'Coord Xavier', 'CoordTest991!', 'coordenador', False)
        coord, a = login(app, 'coord.x', 'CoordTest991!'), login(app, 'aluno.um', 'AlunoTest991!')

        def act(client, op, data, status=200):
            version = client.request('/api/state?user=' + one)['data']['version']
            r = client.request('/api/action', {'user': one, 'version': version, 'op': op, 'data': data})
            require(r['status'] == status, f'{op} -> {r["status"]} {r.get("data")}')
            return r['data']

        def board(day):
            fixed = coord.request(f'/api/calendar?user={one}&week={P.week(day)}')['data']['fixed']
            return sorted((x['title'], P.hm(x['start']), P.hm(x['end'])) for x in fixed if x['date'] == day)

        # Escola de segunda a sexta (07:30–13:50) e Trabalho na segunda, vindos de "Como é a sua semana?".
        school = [{'day': d, 'start': '07:30', 'end': '13:50', 'kind': 'busy', 'activity': 'Aula', 'school': True} for d in range(5)]
        entries = school + [{'day': d, 'start': '14:00', 'end': '18:00', 'kind': 'free', 'activity': ''} for d in range(7)]
        entries.append({'day': 0, 'start': '19:00', 'end': '21:00', 'kind': 'busy', 'activity': 'Trabalho'})
        agenda = {'entries': entries, 'schoolConfig': None, 'settings': {'onboardedAt': P.today()}}
        act(a, 'week_agenda', agenda)
        monday = P.add(P.week(P.add(P.today(), 7)), 1)
        next_monday, tuesday = P.add(monday, 7), P.add(monday, 1)
        escola = next(x for x in a.request('/api/state')['data']['profile']['fixed'] if x['title'] == 'Escola')
        require(sorted(escola['days']) == [0, 1, 2, 3, 4], f'School is one weekly commitment: {escola}')

        # --- só neste dia ---
        act(coord, 'fixed_adjust', {'id': escola['id'], 'date': monday, 'start': '07:30', 'end': '12:00'}, 400)  # precisa escolher
        act(coord, 'fixed_adjust', {'id': escola['id'], 'date': monday, 'start': '12:00', 'end': '07:30', 'scope': 'day'}, 400)
        act(coord, 'fixed_adjust', {'id': escola['id'], 'date': P.add(monday, 5), 'start': '07:30', 'end': '12:00', 'scope': 'day'}, 400)  # sábado sem escola
        act(coord, 'fixed_adjust', {'id': escola['id'], 'date': monday, 'start': '07:30', 'end': '12:00', 'scope': 'day'})
        require(('Escola', '07:30', '12:00') in board(monday) and ('Escola', '07:30', '13:50') not in board(monday), f'Only that day changes: {board(monday)}')
        require(('Escola', '07:30', '13:50') in board(next_monday), f'The next week keeps the usual time: {board(next_monday)}')
        require(('Escola', '07:30', '13:50') in board(tuesday), 'Other days keep the usual time.')
        profile = a.request('/api/state')['data']['profile']
        day_fix = next(x for x in profile['exceptions'] if x.get('replaces'))
        require(profile['planMeta'] is None or profile['planMeta'].get('dirty'), 'The plan is marked to recalculate.')
        # Mudar de novo o mesmo dia substitui o ajuste anterior; apagar o ajuste devolve o horário de sempre.
        act(coord, 'fixed_adjust', {'id': escola['id'], 'date': monday, 'start': '07:30', 'end': '11:00', 'scope': 'day'})
        require(len([x for x in a.request('/api/state')['data']['profile']['exceptions'] if x.get('replaces')]) == 1, 'One adjustment per day.')
        day_fix = next(x for x in a.request('/api/state')['data']['profile']['exceptions'] if x.get('replaces'))
        act(coord, 'fixed_adjust', {'id': day_fix['id'], 'date': monday, 'start': '07:30', 'end': '11:30'})  # editar o próprio ajuste
        require(('Escola', '07:30', '11:30') in board(monday), 'The one-day adjustment can be edited again.')
        act(coord, 'delete', {'collection': 'exceptions', 'id': day_fix['id']})
        require(('Escola', '07:30', '13:50') in board(monday), f'Back to the usual time: {board(monday)}')

        # --- sempre (só às segundas) ---
        act(coord, 'fixed_adjust', {'id': escola['id'], 'date': monday, 'start': '07:30', 'end': '12:30', 'scope': 'always'})
        for day in (monday, next_monday):
            require(('Escola', '07:30', '12:30') in board(day), f'Every Monday changes: {board(day)}')
        require(('Escola', '07:30', '13:50') in board(tuesday), 'Tuesday keeps 13:50.')
        # O aluno salva a agenda de novo: o ajuste da coordenação continua.
        act(a, 'week_agenda', agenda)
        require(('Escola', '07:30', '12:30') in board(next_monday) and ('Escola', '07:30', '13:50') in board(tuesday),
                f'The fixed change survives the agenda: {board(next_monday)} / {board(tuesday)}')
        # Se o aluno muda o horário da escola, vale o horário novo dele.
        changed = dict(agenda, entries=[dict(e, end='12:50') if e.get('school') else e for e in entries])
        act(a, 'week_agenda', changed)
        require(('Escola', '07:30', '12:50') in board(next_monday), f'The student new school time wins: {board(next_monday)}')
        require(not a.request('/api/state')['data']['profile']['settings']['fixedAdjust'], 'Stale adjustments are dropped.')

        # --- sempre, em todos os dias do compromisso ---
        escola = next(x for x in a.request('/api/state')['data']['profile']['fixed'] if x['title'] == 'Escola')
        act(coord, 'fixed_adjust', {'id': escola['id'], 'date': tuesday, 'start': '08:00', 'end': '12:50', 'scope': 'always', 'allDays': True})
        require(all(('Escola', '08:00', '12:50') in board(P.add(monday, k)) for k in range(5)), 'All school days change.')

        # --- inscrição não se edita por aqui ---
        trabalho = next(x for x in a.request('/api/state')['data']['profile']['fixed'] if x['title'] == 'Trabalho')
        act(coord, 'fixed_adjust', {'id': trabalho['id'], 'date': monday, 'start': '19:00', 'end': '20:00', 'scope': 'day'})
        require(('Trabalho', '19:00', '20:00') in board(monday), 'Other commitments too.')
        act(coord, 'fixed_adjust', {'id': 'nao-existe', 'date': monday, 'start': '19:00', 'end': '20:00', 'scope': 'day'}, 400)

        # --- horas de estudo por aluno ---
        rows = {r['username']: r for r in coord.request('/api/levels', {})['data']['rows']}
        require(rows['aluno.um']['studyLevel'] == 'sem' and rows['aluno.um']['study'] == 0, f'No plan yet: {rows["aluno.um"]}')
        act(a, 'first_week', {'levels': {'Matemática': 4}, 'topics': [], 'finish': True})
        act(a, 'generate', {'week': P.week(P.today())})
        profile = a.request('/api/state')['data']['profile']
        expected = LV.study_minutes(profile)
        rows = {r['username']: r for r in coord.request('/api/levels', {})['data']['rows']}
        require(expected is not None and rows['aluno.um']['study'] == expected and rows['aluno.um']['studyLevel'] == LV.study_level(expected),
                f'Study hours in the list: {rows["aluno.um"]} / {expected}')
        export = coord.request('/api/levels/export', {'study': rows['aluno.um']['studyLevel']})
        require(export['status'] == 200 and export['data']['rows'] == 1, 'The export follows the study filter.')
        export = coord.request('/api/levels/export', {'study': 'padrao' if rows['aluno.um']['studyLevel'] != 'padrao' else 'insuficiente'})
        require(export['data']['rows'] == 0, 'Other study levels are filtered out.')
    print('MEUCRONOGRAMA_BOARD_TOOLS_CHECK_OK: one-day and fixed changes, agenda re-save, all days, study hours and filters passed.')


if __name__ == '__main__':
    main()
