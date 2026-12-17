"""Continuar conectado enquanto usa o site e alerta de uso simultâneo de verdade (v3.46.0).

Sempre num SQLite temporário, com logins de verdade pelo WSGI. O tempo é simulado no banco.
"""
from datetime import timedelta
from pathlib import Path
import hashlib
import tempfile
import time

import access_log as ACCESS
import planner as P
from verify_release import Client
from webapp import App, SESSION_LONG, SESSION_SHORT

ROOT = Path(__file__).resolve().parents[1]
DAY = 86400


def require(condition, message):
    if not condition:
        raise AssertionError(message)


class Phone(Client):
    """Cliente que guarda os cabeçalhos Set-Cookie da última resposta."""
    def request(self, *args, **kwargs):
        self.seen = []
        app, self.app = self.app, self._capture
        self._real = app
        try:
            return super().request(*args, **kwargs)
        finally:
            self.app = app

    def _capture(self, env, start):
        def spy(status, headers):
            self.seen = [v for k, v in headers if k.lower() == 'set-cookie' and v.startswith('hmay_session=')]
            start(status, headers)
        return self._real(env, spy)


def enter(app, username, password, remember):
    client = Phone(app, 'testserver')
    client.request('/login')
    form = {'username': username, 'password': password, 'csrf': client.cookies.get('hmay_login', ''), **({'remember': '1'} if remember else {})}
    require(client.request('/login', form, form=True)['status'] == 303, 'Login works.')
    client.age = int(client.seen[0].split('Max-Age=')[1].split(';')[0])
    client.csrf = client.request('/api/me')['data']['csrf']
    client.digest = hashlib.sha256(client.cookies['hmay_session'].encode()).hexdigest()
    return client


def main():
    with tempfile.TemporaryDirectory() as tmp:
        app = App({'LOCAL_TEST': '1', 'LOCAL_DB': str(Path(tmp) / 'stay.sqlite3'), 'MASTER_USERNAME': 'arcmb', 'MASTER_PASSWORD': 'MasterTest991!',
                   'SECRET_KEY': 'x' * 48, 'ALLOWED_HOSTS': 'testserver'})
        app.db.initialize(app.owner, 'MasterTest991!', '')
        with app.db.connection(write=True) as c:
            app.db.create_user(c, 'coord.st', 'Coord Vera', 'CoordTest991!', 'coordenador', False)
            uid = app.db.create_user(c, 'aluno.st', 'Aluno Um', 'AlunoTest991!', 'aluno', False)

        def left(client, seconds=None):
            with app.db.connection(write=True) as c:
                if seconds is not None:
                    app.db.execute(c, 'UPDATE hmay_sessions SET expires=? WHERE token_hash=?', (int(time.time()) + seconds, client.digest))
                row = app.db.execute(c, 'SELECT expires FROM hmay_sessions WHERE token_hash=?', (client.digest,)).fetchone()
            return int(row['expires']) - int(time.time()) if row else None

        long, short = enter(app, 'aluno.st', 'AlunoTest991!', True), enter(app, 'aluno.st', 'AlunoTest991!', False)
        require((long.age, short.age) == (SESSION_LONG, SESSION_SHORT), f'Cookie ages: {long.age}, {short.age}')
        require(long.request('/api/state')['status'] == 200 and not long.seen, 'A fresh session is not rewritten at every request.')

        left(long, 5 * DAY)
        require(long.request('/api/state')['status'] == 200 and len(long.seen) == 1 and f'Max-Age={SESSION_LONG}' in long.seen[0] and 'HttpOnly' in long.seen[0],
                f'Using the site renews the cookie: {long.seen}')
        require(left(long) > SESSION_LONG - 60, 'And the session in the database.')
        left(long, 13 * DAY)  # sessão de 14 dias aberta antes desta versão
        long.request('/')
        require(left(long) > SESSION_LONG - 60, 'Sessions opened before this version are extended too.')
        left(short, SESSION_SHORT - 600)
        require(short.request('/api/state')['status'] == 200 and not short.seen and left(short) <= SESSION_SHORT, 'Without the option, 12 hours and no renewal.')
        # v3.46.1: abrir /login já conectado (favorito, atalho do celular) vai direto para o site.
        left(long, 5 * DAY)
        require(long.request('/login')['status'] == 303, 'Who is logged in does not see the login page again.')
        require(long.request('/login?trocar=1')['status'] == 200, 'The form is still reachable to change the account.')
        require(Phone(app, 'testserver').request('/login')['status'] == 200, 'A visitor sees the form.')
        with app.db.connection(write=True) as c:  # senha provisória vencida: sem redirecionar, para não prender a pessoa
            app.db.execute(c, 'UPDATE hmay_users SET must_change=1 WHERE id=?', (uid,))
            app.db.execute(c, "INSERT INTO hmay_provisional(user_id,expires_at,set_by,set_at) VALUES (?,1,'x','x')", (uid,))
        require(long.request('/login')['status'] == 200, 'An expired temporary password still reaches the login page.')
        with app.db.connection(write=True) as c:
            app.db.execute(c, 'UPDATE hmay_users SET must_change=0 WHERE id=?', (uid,))
            app.db.execute(c, 'DELETE FROM hmay_provisional WHERE user_id=?', (uid,))
        left(long, -5)
        require(long.request('/login')['status'] == 200, 'With the session expired, the form comes back.')
        require(long.request('/api/state')['status'] == 401, 'An expired session is refused, not renewed.')

        again = enter(app, 'aluno.st', 'AlunoTest991!', True)
        left(again, 5 * DAY)
        require(again.request('/api/logout', {})['status'] == 200 and left(again) is None and 'Max-Age=0' in again.seen[0], 'Leaving closes the session.')
        require(again.request('/api/state')['status'] == 401, 'And it does not come back.')

        # --- acesso simultâneo: só quando os dois aparelhos são usados no mesmo momento ---
        coord = enter(app, 'coord.st', 'CoordTest991!', False)
        with app.db.connection(write=True) as c:
            for table in ('hmay_access_overlaps', 'hmay_access_sessions', 'hmay_sessions'):
                app.db.execute(c, f'DELETE FROM {table} WHERE user_id=?', (uid,))

        def flagged():
            rows = coord.request('/api/access/report', {'days': 30})['data']['rows']
            return next(x for x in rows if x['username'] == 'aluno.st')['simultaneous']

        def signal(client, minutes_ago):
            at = (P.now() - timedelta(minutes=minutes_ago)).isoformat()
            with app.db.connection(write=True) as c:
                app.db.execute(c, 'UPDATE hmay_access_sessions SET last_seen=? WHERE token_hash=?', (at, client.digest))

        mobile = enter(app, 'aluno.st', 'AlunoTest991!', True)
        signal(mobile, 60)
        desktop = enter(app, 'aluno.st', 'AlunoTest991!', True)
        require(flagged() == 0, 'Phone and computer connected for weeks, used at different times: no alert.')
        ACCESS._last_touch.clear()
        mobile.request('/api/state')
        require(flagged() == 1, 'Both used at the same moment: alert.')
        ACCESS._last_touch.clear()
        desktop.request('/api/state')
        require(flagged() == 1, 'The same pair counts once a day.')
        detail = coord.request('/api/access/detail', {'user': uid})['data']['sessions']
        require(len(detail) == 2 and all(x['simultaneous'] for x in detail), f'The detail marks both sessions: {detail}')
        mobile.request('/api/logout', {})
        desktop.request('/api/logout', {})
        with app.db.connection(write=True) as c:
            app.db.execute(c, 'DELETE FROM hmay_access_overlaps')
        enter(app, 'aluno.st', 'AlunoTest991!', True)
        require(flagged() == 0, 'Leaving and entering again is not simultaneous use.')

    page = (ROOT / 'static' / 'login.html').read_text(encoding='utf-8')
    require('name="remember" value="1" checked> Manter conectado neste aparelho<' in page and 'desmarque' in page, 'The option starts on, with the shared computer warning.')
    require('rel="manifest"' in page, 'A shortcut created at the login page opens the site, not the login.')
    app_js = (ROOT / 'static' / 'app.js').read_text(encoding='utf-8')
    require('Tentar de novo' in app_js and '/login?trocar=1' in app_js, 'A connection failure does not look like a logout.')
    print('MEUCRONOGRAMA_STAY_LOGGED_CHECK_OK: sessions last while used, short sessions and logout respected, real simultaneous use only.', flush=True)


if __name__ == '__main__':
    main()
