"""Horários livres, conteúdos por série e confirmações antes de montar (v3.35.0).

- Quem marcou os horários na agenda tem a carga ajustada ao tempo livre: o turno preferido vem
  primeiro e os outros turnos livres são usados quando há atividades para distribuir.
- O Master edita os conteúdos-base por série; o aluno vê os da série anterior.
- Primeiro acesso: orientação antes da agenda, três confirmações e "Posso montar seu cronograma?".
- Contribuição coletiva ativada por padrão; Mapeamento objetivo fora do menu.
"""
from pathlib import Path
import tempfile

import adaptive as A
import first_access as FA
import planner as P
from webapp import App

ROOT = Path(__file__).resolve().parents[1]


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def placed(preferred, evening_end):
    p = P.default_profile('Ana', 'x')
    P.validate(p)
    entries = [e for d in range(5) for e in ({'day': d, 'start': '13:00', 'end': '18:00', 'kind': 'free'},
                                             {'day': d, 'start': '18:00', 'end': evening_end, 'kind': 'free'})]
    p = P.action(p, 'week_agenda', {'entries': entries, 'settings': {'preferred': preferred}})
    for name in ('Matemática', 'Química', 'Física', 'Biologia', 'Português'):
        p = P.action(p, 'subject', {'name': name, 'kind': 'study', 'action': 'Estudar e praticar', 'weeklyMin': 180,
                                    'difficulty': 4, 'importance': 4, 'examDate': '', 'active': True})
    start = P.add(P.week(P.today()), 7)
    r = P.generate(p, start)
    week = [x for x in r['sessions'] if start <= x['date'] <= P.add(start, 6)]
    return r, week


def main():
    r, week = placed('noite', '22:00')
    require(r['settings']['useMarkedFree'] is True, 'Saving the agenda marks the free time as the study time.')
    require(sum(x['end'] - x['start'] for x in week) == 900, 'All 900 min of goals fit in the marked free time (was capped at 600).')
    require(r['settings']['weeklyGoal'] == 600 and r['settings']['dailyMax'] == 150, 'Profile limits are not rewritten.')
    require(min(x['start'] for x in week) >= 18 * 60, 'With enough evening time, the preferred evening comes first.')
    _, short = placed('noite', '19:00')
    require(any(x['start'] < 18 * 60 for x in short) and any(x['start'] >= 18 * 60 for x in short),
            'When the evening is short, the afternoon free time is also used.')
    legacy = P.default_profile('Ana', 'x')
    P.validate(legacy)
    require(P.marked_free_limits(legacy, legacy['settings'], P.week(P.today()), P.today()) is legacy['settings'],
            'Profiles without the agenda keep the old limits.')

    with tempfile.TemporaryDirectory() as tmp:
        app = App({'LOCAL_TEST': '1', 'LOCAL_DB': str(Path(tmp) / 'conf.sqlite3'), 'MASTER_USERNAME': 'arcmb',
                   'MASTER_PASSWORD': 'MasterTest991!', 'SECRET_KEY': 'x' * 48, 'ALLOWED_HOSTS': 'testserver'})
        app.db.initialize(app.owner, 'MasterTest991!', '')
        with app.db.connection(write=True) as c:
            master = dict(app.db.execute(c, "SELECT * FROM hmay_users WHERE username='arcmb'").fetchone())
            sid = app.db.create_user(c, 'aluno.conf', 'Aluno', 'AlunoTest991!', 'aluno', False)
            student = dict(app.db.execute(c, 'SELECT * FROM hmay_users WHERE id=?', (sid,)).fetchone())
            g = FA.route(app, c, student, '/api/first-access/grade-topics', 'GET', {})
            require([x['id'] for x in g['grades']] == ['9ef', '1em', '2em', '3em'] and not g['canEdit'], 'Students read, only the Master edits.')
            try:
                FA.route(app, c, student, '/api/first-access/grade-topics/save', 'POST', {'grade': '2em', 'disciplines': []})
            except PermissionError:
                pass
            else:
                raise AssertionError('Students cannot edit the base contents.')
            FA.route(app, c, master, '/api/first-access/grade-topics/save', 'POST',
                     {'grade': '2em', 'disciplines': [{'name': 'Matemática', 'topics': ['Matrizes', 'Matrizes', ' Probabilidade ']}]})
            t = FA.route(app, c, student, '/api/first-access/topics', 'POST', {'grade': '3em'})
            math = next(d for d in t['disciplines'] if d['name'] == 'Matemática')['topics']
            second = [x['title'] for x in math if x['year'] == '2º ano']
            require(second == ['Matrizes', 'Probabilidade'] and any(x['year'] == '1º ano' for x in math),
                    f'A 3º ano student sees the Master 2º ano contents plus the 1º ano: {math}')
            FA.route(app, c, master, '/api/first-access/grade-topics/reset', 'POST', {'grade': '2em'})
            require(len(FA.route(app, c, student, '/api/first-access/topics', 'POST', {'grade': '3em'})['disciplines']) > 1, 'Reset brings the default list back.')
            profile = P.default_profile('Aluno', sid)
            P.validate(profile)
            require(A.collective(app, c, student, sid, profile)['enabled'], 'Collective contribution is on by default.')
            app.db.execute(c, 'INSERT INTO hmay_adaptive_consent(user_id,enabled,at) VALUES (?,?,?)', (sid, 0, 'x'))
            require(not A.collective(app, c, student, sid, profile)['enabled'], 'Turning it off is respected.')

    onboarding = (ROOT / 'static' / 'onboarding.js').read_text(encoding='utf-8')
    for marker in ('Você já informou sua rotina e seus compromissos fixos?',
                   'Você já informou seus cursos extras e outras atividades, como academia, caso tenha alguma?',
                   'Você já marcou os horários que estão livres para a montagem do seu cronograma?',
                   'Voltar e editar horários', 'Posso montar seu cronograma?', 'Montar meu cronograma',
                   'Vou usar somente os períodos que você marcou como', 'Segunda-feira, das 14h às 15h30 · Livre para estudo',
                   'Se esse mesmo período estiver em branco, ele fica fora do cronograma.', 'grid-event free-time', 'qiAgenda.intro(false,{school:obInSchool()})'):  # v3.42.0: o tutorial segue a série
        require(marker in onboarding, f'Onboarding marker missing: {marker}')
    agenda = (ROOT / 'static' / 'onboarding_agenda.js').read_text(encoding='utf-8')
    # v3.41.0: a orientação virou o tutorial "Como montar a sua semana" (dois passos e o botão Entendi).
    for marker in ('Como montar a sua semana', 'Cadastrar horário escolar</strong> para registrar',
                   'Clique em um espaço vazio do quadro', 'Livre para estudo'):
        require(marker in agenda, f'Agenda marker missing: {marker}')
    require('Livre para estudar' not in agenda, 'One label everywhere: Livre para estudo.')
    goals = (ROOT / 'static' / 'course_goals.js').read_text(encoding='utf-8')
    require('Conteúdos-base por série' in goals and '/api/first-access/grade-topics/save' in goals, 'Master editor for base contents.')
    guidance = (ROOT / 'static' / 'student_guidance.js').read_text(encoding='utf-8')
    require('sp-line' in guidance and 'sp-head' in guidance, 'Subjects listed one per line.')
    app_js = (ROOT / 'static' / 'app.js').read_text(encoding='utf-8')
    require("['mapping','Mapeamento objetivo']" not in app_js, 'Mapeamento objetivo is out of the menu.')
    require("'mapping'" not in (ROOT / 'static' / 'student_nav.js').read_text(encoding='utf-8'), 'Mapeamento objetivo is out of the student menu.')
    # Bloco feito antes do dia marcado: vai para o dia da execução e o registro é aceito.
    p = P.default_profile('Ana', 'x')
    P.validate(p)
    p = P.action(p, 'week_agenda', {'entries': [{'day': d, 'start': '08:00', 'end': '22:00', 'kind': 'free'} for d in range(7)]})
    p = P.action(p, 'subject', {'name': 'Matemática', 'kind': 'study', 'action': 'Estudar e praticar', 'weeklyMin': 180,
                                'difficulty': 4, 'importance': 4, 'examDate': '', 'active': True})
    p = P.generate(p, P.add(P.week(P.today()), 7))
    later = next(x for x in p['sessions'] if x['date'] > P.today())
    done = P.action(p, 'feedback', {'sessionId': later['id'], 'date': P.today(), 'status': 'done', 'actualMin': 30})
    moved = next(x for x in done['sessions'] if x['id'] == later['id'])
    require(moved['date'] == P.today() and moved['status'] == 'done' and done['feedback'][0]['movedFrom'] == later['date'],
            'A block done earlier is moved to the day it was done.')
    tour = (ROOT / 'static' / 'tour.js').read_text(encoding='utf-8')
    for marker in ('Conhecendo o Meu Cronograma', 'qi-help', 'tour-start', 'Sair do passeio', 'Quadro semanal', 'Rotina e horários'):
        require(marker in tour, f'Tour marker missing: {marker}')
    require("obH('agenda')" in onboarding and "obH('difficulty')" in onboarding and "data-act=\"ob-tour\"" in onboarding, 'Help buttons and tour offer in the first access.')
    require('ob-custom-add' in onboarding and 'Incluído pelo aluno' in onboarding, 'Students can add their own topics.')
    require("'tour.js':'application/javascript; charset=utf-8'" in (ROOT / 'webapp.py').read_text(encoding='utf-8'), 'Tour script served.')
    print('MEUCRONOGRAMA_SCHEDULE_CONFIRMATIONS_CHECK_OK: free time used by preference, base contents by grade, confirmations before building.', flush=True)


if __name__ == '__main__':
    main()
