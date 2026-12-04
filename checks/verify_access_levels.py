"""Acessos e níveis de desempenho para a gestão; telas antigas fora do aluno (v3.36.0).

- Login grava IP, aparelho e sessão; o uso atualiza o último sinal e conta o dia.
- Relatório: usando, pouco uso, sem acesso, nunca entrou, online e acesso simultâneo.
- Só coordenação e Master veem acessos e níveis; os limites dos níveis são editáveis.
Sempre num SQLite temporário, com logins de verdade pelo WSGI.
"""
from pathlib import Path
import tempfile

import access_log as ACCESS
import performance_levels as LEVELS
from verify_release import Client
from webapp import App

ROOT = Path(__file__).resolve().parents[1]


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def login(app, username, password, ip, agent):
    client = Client(app, 'testserver')
    original = client.app

    def with_ip(env, start):
        env['REMOTE_ADDR'] = ip
        env['HTTP_USER_AGENT'] = agent
        return original(env, start)
    client.app = with_ip
    client.request('/login')
    result = client.request('/login', {'username': username, 'password': password, 'csrf': client.cookies.get('hmay_login', '')}, form=True)
    require(result['status'] == 303, f'Login failed for {username}: {result["status"]}')
    me = client.request('/api/me')
    client.csrf = me['data']['csrf']
    return client


def main():
    with tempfile.TemporaryDirectory() as tmp:
        app = App({'LOCAL_TEST': '1', 'LOCAL_DB': str(Path(tmp) / 'access.sqlite3'), 'MASTER_USERNAME': 'arcmb',
                   'MASTER_PASSWORD': 'MasterTest991!', 'SECRET_KEY': 'x' * 48, 'ALLOWED_HOSTS': 'testserver'})
        app.db.initialize(app.owner, 'MasterTest991!', '')
        with app.db.connection(write=True) as c:
            for login_, name in (('aluno.um', 'Aluno Um'), ('aluno.dois', 'Aluno Dois')):
                app.db.create_user(c, login_, name, 'AlunoTest991!', 'aluno', False)
            app.db.create_user(c, 'coord.ac', 'Coord', 'CoordTest991!', 'coordenador', False)
        phone = 'Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 Chrome/130.0 Mobile Safari/537.36'
        pc = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/130.0 Safari/537.36'
        login(app, 'aluno.um', 'AlunoTest991!', '200.10.0.1', phone)
        login(app, 'aluno.um', 'AlunoTest991!', '177.20.0.2', pc)
        coord = login(app, 'coord.ac', 'CoordTest991!', '10.0.0.9', pc)
        student = login(app, 'aluno.dois', 'AlunoTest991!', '10.0.0.8', pc)
        r = coord.request('/api/access/report', {'days': 30})
        require(r['status'] == 200, f'Report failed: {r}')
        d = r['data']
        rows = {x['username']: x for x in d['rows']}
        one = rows['aluno.um']
        require(one['status'] in ('low', 'active') and one['online'] == 2 and one['simultaneous'] >= 1 and one['differentIps'],
                f'Two open sessions from different IPs are flagged: {one}')
        require(set(one['ips']) == {'200.10.0.1', '177.20.0.2'}, f'IPs are kept: {one["ips"]}')
        require(d['counts']['simultaneous'] == 1 and d['counts']['online'] == 2, f'Summary counts: {d["counts"]}')
        detail = coord.request('/api/access/detail', {'user': one['id']})['data']
        require({s['device'] for s in detail['sessions']} == {'Chrome · Android', 'Chrome · Windows'} and all(s['simultaneous'] for s in detail['sessions']),
                f'Sessions with device and the simultaneous flag: {detail["sessions"]}')
        require(student.request('/api/access/report', {'days': 30})['status'] == 403, 'Students cannot see access logs.')
        with app.db.connection(write=True) as c:
            app.db.create_user(c, 'aluno.tres', 'Aluno Tres', 'AlunoTest991!', 'aluno', False)
            master = dict(app.db.execute(c, "SELECT * FROM hmay_users WHERE username='arcmb'").fetchone())
            again = ACCESS.report(app, c, master, {'days': 7})
            require({x['username']: x['status'] for x in again['rows']}['aluno.tres'] == 'never', 'A student who never logged in is listed as such.')
            levels = LEVELS.report(app, c, master)
            require(levels['counts']['sem'] == len(levels['rows']) >= 3 and [x['key'] for x in levels['levels']] == ['fraco', 'medio', 'mediano', 'alto'],
                    f'Students without simulations are counted apart; four levels: {levels["counts"]} {levels["year"]}')
            require([LEVELS.level_of(m, levels['thresholds']) for m in (500, 600, 700, 800, None)] == ['fraco', 'medio', 'mediano', 'alto', ''],
                    'Levels follow the thresholds.')
            try:
                LEVELS.save_thresholds(app, c, master, {'medio': 700, 'mediano': 650, 'alto': 760})
            except ValueError:
                pass
            else:
                raise AssertionError('Thresholds must grow.')
            LEVELS.save_thresholds(app, c, master, {'medio': '500', 'mediano': '620,5', 'alto': 740})
            require(LEVELS.thresholds(app, c) == {'medio': 500.0, 'mediano': 620.5, 'alto': 740.0}, 'Thresholds saved.')
        require(student.request('/api/levels', {})['status'] == 403, 'Students cannot see performance levels.')

    app_js = (ROOT / 'static' / 'app.js').read_text(encoding='utf-8')
    require("['access','Acessos']" in app_js and "['checks','Histórico']" in app_js, 'Acessos tab and Histórico label.')
    routine = (ROOT / 'static' / 'routine_entries.js').read_text(encoding='utf-8')
    require('Preencher atividades da rotina</h2>' not in routine and 'Horários disponíveis para estudar</h2>' not in routine,
            'The old routine forms are gone.')
    require('JSON.parse(JSON.stringify(P.availability))' in routine, 'Saving the routine settings keeps the agenda availability.')
    tour = (ROOT / 'static' / 'tour.js').read_text(encoding='utf-8')
    require('tourPageView' in tour and 'Fazer o passeio' in tour, 'Conhecendo page with the tour and the tab cards.')
    guide = (ROOT / 'static' / 'use_guide.js').read_text(encoding='utf-8')
    require("ME._studentView)){root.querySelectorAll('.guide-use-nav-button:not(.tour-nav-button)')" in guide, 'Guia de Uso hidden for students.')
    motor = (ROOT / 'static' / 'motor_profiles.js').read_text(encoding='utf-8')
    require("nav.querySelector('[data-view=\"motor\"]')?.remove();" in motor, 'Motor de estudos is out of the menu.')
    levels_js = (ROOT / 'static' / 'performance_levels.js').read_text(encoding='utf-8')
    require('Abrir regras do motor' in levels_js and 'Níveis de desempenho' in levels_js, 'Motor and levels in Configurações.')
    print('MEUCRONOGRAMA_ACCESS_LEVELS_CHECK_OK: access logs, simultaneous sessions, usage status and performance levels work.', flush=True)


if __name__ == '__main__':
    main()
