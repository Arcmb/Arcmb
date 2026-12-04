"""Primeiro acesso com cursos, assuntos e técnicas de estudo (v3.34.0).

- Tabela de cursos e notas de corte: só o Master grava; todos leem.
- Cursos de interesse: até três opções, com modalidade.
- Assuntos: dos simulados (com erros destacados) ou da série anterior.
- Primeira semana: assunto já estudado com erro vira revisão; ainda não estudado vira estudo;
  conteúdo da série anterior marcado vira revisão.
- "Observações pessoais" fica fora do menu.
Sempre num SQLite temporário.
"""
from pathlib import Path
import json
import tempfile

import courses as COURSES
import exams as E
import first_access as FA
import performance as F
import planner as P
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


def main():
    with tempfile.TemporaryDirectory() as tmp:
        app = App({'LOCAL_TEST': '1', 'LOCAL_DB': str(Path(tmp) / 'first.sqlite3'), 'MASTER_USERNAME': 'arcmb',
                   'MASTER_PASSWORD': 'MasterTest991!', 'SECRET_KEY': 'x' * 48, 'ALLOWED_HOSTS': 'testserver'})
        app.db.initialize(app.owner, 'MasterTest991!', '')
        with app.db.connection(write=True) as c:
            master = dict(app.db.execute(c, "SELECT * FROM hmay_users WHERE username='arcmb'").fetchone())
            coord = dict(app.db.execute(c, 'SELECT * FROM hmay_users WHERE id=?',
                                        (app.db.create_user(c, 'coord.first', 'Coord', 'CoordTest991!', 'coordenador', False),)).fetchone())
            sid = app.db.create_user(c, 'aluno.first', 'Aluno First', 'AlunoTest991!', 'aluno', False)
            student = dict(app.db.execute(c, 'SELECT * FROM hmay_users WHERE id=?', (sid,)).fetchone())
            other = dict(app.db.execute(c, 'SELECT * FROM hmay_users WHERE id=?',
                                        (app.db.create_user(c, 'aluno.other', 'Outro', 'AlunoTest991!', 'aluno', False),)).fetchone())

            # --- tabela de cursos ---
            paste = ('Universidade\tCurso\tCampus\tCota ou modalidade\tNota de corte\tChamada\n'
                     'UFPA\tMedicina\tBelém\tAmpla concorrência\t782,40\t1ª chamada\n'
                     'UFPA\tMedicina\tBelém\tAmpla concorrência\t768,10\t2ª chamada\n'
                     'UFPA\tMedicina\tAltamira\tAmpla concorrência\t\t1ª chamada\n'
                     'UEPA;Enfermagem;Belém;Cota escola pública;650.4;1ª chamada')
            r = COURSES.route(app, c, master, '/api/courses/import', 'POST', {'text': paste})
            require((r['created'], r['updated'], len(r['rows'])) == (4, 0, 4), f'Import: {r}')
            r = COURSES.route(app, c, master, '/api/courses/import', 'POST', {'text': 'UFPA\tMedicina\tBelém\tAmpla concorrência\t783\t1ª chamada'})
            require((r['created'], r['updated']) == (0, 1), 'The same combination updates the score instead of duplicating.')
            row = next(x for x in r['rows'] if x['campus'] == 'Altamira')
            require(row['score'] is None, 'A row without score is kept (shown as unavailable).')
            for user in (coord, student):
                refused(lambda: COURSES.route(app, c, user, '/api/courses/save', 'POST',
                                              {'university': 'UFPA', 'course': 'X', 'campus': 'Y', 'modality': 'Z', 'call': '1'}), 'Master', PermissionError)
            refused(lambda: COURSES.route(app, c, master, '/api/courses/save', 'POST',
                                          {'university': 'USP', 'course': 'X', 'campus': 'Y', 'modality': 'Z', 'call': '1'}), 'UFPA ou UEPA')
            refused(lambda: COURSES.route(app, c, master, '/api/courses/save', 'POST',
                                          {'university': 'UFPA', 'course': 'X', 'campus': 'Y', 'modality': 'Z', 'call': '1', 'score': '1200'}), 'entre 0 e 1000')
            refused(lambda: COURSES.route(app, c, master, '/api/courses/import', 'POST', {'text': 'UFPA\tMedicina'}), '6 colunas')
            saved = COURSES.route(app, c, master, '/api/courses/save', 'POST', {'id': row['id'], 'university': 'UFPA', 'course': 'Medicina',
                                                                                 'campus': 'Altamira', 'modality': 'Ampla concorrência', 'call': '1ª chamada', 'score': '751,3'})
            require(next(x for x in saved['rows'] if x['id'] == row['id'])['score'] == 751.3, 'Master edits a row.')
            deleted = COURSES.route(app, c, master, '/api/courses/delete', 'POST', {'id': row['id']})
            require(len(deleted['rows']) == 3, 'Master deletes a row.')
            require(len(COURSES.route(app, c, student, '/api/courses', 'GET', {})['rows']) == 3, 'Students read the table.')

            # --- assuntos sem simulado: série anterior ---
            t = FA.route(app, c, student, '/api/first-access/topics', 'POST', {})
            require(t['source'] == 'grade' and not t['disciplines'] and len(t['grades']) == 4, 'Without exams the grade is asked first.')
            t = FA.route(app, c, student, '/api/first-access/topics', 'POST', {'grade': '2em'})
            require(t['previousLabel'] == '1º ano do Ensino Médio' and any(d['name'] == 'Matemática' for d in t['disciplines']),
                    '2º ano shows the 1º ano contents.')
            require(FA.route(app, c, student, '/api/first-access/topics', 'POST', {'grade': '1em'})['previous'] == ['9ef'], '1º ano shows the 9º ano.')
            third = FA.route(app, c, student, '/api/first-access/topics', 'POST', {'grade': '3em'})
            years = {x['year'] for d in third['disciplines'] for x in d['topics']}
            require(third['previous'] == ['1em', '2em'] and years == {'1º ano', '2º ano'} and third['previousLabel'] == '1º ano e 2º ano do Ensino Médio',
                    '3º ano sees the 1º and 2º ano contents, labeled by year.')
            done = FA.route(app, c, student, '/api/first-access/topics', 'POST', {'grade': 'concluido'})
            require({x['year'] for d in done['disciplines'] for x in d['topics']} == {'1º ano', '2º ano', '3º ano'}, 'Graduates see all three years.')
            refused(lambda: FA.route(app, c, other, '/api/first-access/topics', 'POST', {'user': sid}), 'permissão', PermissionError)

            # --- assuntos com simulado: erros destacados ---
            E.schema(app.db, c)
            F.schema(app.db, c)
            items = [{'number': 1, 'area': 'CH', 'discipline': 'História', 'topic': 'Brasil República', 'subject': 'Era Vargas', 'answer': 'A'},
                     {'number': 2, 'area': 'CH', 'discipline': 'História', 'topic': 'Brasil República', 'subject': 'Era Vargas', 'answer': 'B'},
                     {'number': 3, 'area': 'MT', 'discipline': 'Matemática', 'topic': 'Funções', 'subject': 'Função afim', 'answer': 'C'}]
            now = P.now().isoformat()
            app.db.execute(c, 'INSERT INTO hmay_exams(id,identity_key,owner_id,title,applied_on,color,area,items,version,updated_at) VALUES (?,?,?,?,?,?,?,?,?,?)',
                           ('ex1', 'ex1', master['id'], 'Simulado QI', '2026-10-25', 'AZUL', '', json.dumps(items, ensure_ascii=False), 1, now))
            metrics = {'questao:001': {'correct': 0}, 'questao:002': {'correct': 1}, 'questao:003': {'correct': 1}}
            app.db.execute(c, 'INSERT INTO hmay_performance(id,user_id,activity_key,activity,applied_on,metrics,metadata,version,updated_at) VALUES (?,?,?,?,?,?,?,?,?)',
                           ('pf1', sid, 'sim1', 'Simulado QI', '2026-10-25', json.dumps(metrics), json.dumps({'_exam_id': 'ex1'}), 1, now))
            t = FA.route(app, c, student, '/api/first-access/topics', 'POST', {})
            require(t['source'] == 'exams', 'With exams the topics come from the questions.')
            hist = next(d for d in t['disciplines'] if d['name'] == 'História')['topics'][0]
            math = next(d for d in t['disciplines'] if d['name'] == 'Matemática')['topics'][0]
            require((hist['title'], hist['asked'], hist['wrong']) == ('Era Vargas', 2, 1) and hist['contentId'].startswith('examerr_'),
                    f'Errors are counted per topic: {hist}')
            require(math['wrong'] == 0 and math['contentId'] == '', 'Topics without errors have no review link.')

        # --- primeira semana e cursos de interesse (perfil) ---
        p = P.default_profile('Ana', 'x')
        P.validate(p)
        p = P.action(p, 'course_goals', {'choices': [{'university': 'UFPA', 'course': 'Medicina', 'campus': 'Belém', 'modality': 'Ampla concorrência'}]})
        require(p['settings']['onboardingGoal'] == 'Medicina · UFPA · Belém' and not p['settings']['courseGoals']['deciding'], 'Course goals saved.')
        refused(lambda: P.action(p, 'course_goals', {'choices': [{'university': 'UFPA', 'course': f'C{i}', 'campus': 'B'} for i in range(4)]}), 'até três')
        refused(lambda: P.action(p, 'course_goals', {'choices': [{'university': 'UFPA', 'course': 'A', 'campus': 'B'}] * 2}), 'repetidas')
        decided = P.action(p, 'course_goals', {'choices': [], 'deciding': True})
        require(decided['settings']['courseGoals']['deciding'] and decided['settings']['onboardingGoal'] == 'Ainda estou decidindo', '"Ainda estou decidindo" is kept.')
        p = P.action(p, 'first_week', {
            'levels': {'Matemática': 5, 'Física': 4, 'Português': 2}, 'grade': '2em', 'finish': True,
            'habits': {'focus': '25', 'review': 'reread', 'hard': 'remember', 'other': 'x'},
            'topics': [{'discipline': 'Matemática', 'title': 'Função afim', 'state': 'difficult'},
                       {'discipline': 'Química', 'title': 'Mol', 'state': 'not_studied'},
                       {'discipline': 'História', 'title': 'Era Vargas', 'state': 'studied', 'wrong': 1, 'contentId': 'examerr_0123456789abcdef'},
                       {'discipline': 'Física', 'title': 'Vetores', 'state': 'studied', 'wrong': 0}]})
        levels = {s['name']: s['difficulty'] for s in p['subjects'] if s['kind'] == 'study'}
        require(levels['Matemática'] == 5 and levels['Física'] == 4 and levels['Português'] == 2, f'Levels 1 to 5 saved: {levels}')
        contents = {x['title']: x for x in p['contents']}
        require(contents['Função afim']['status'] == 'studied' and contents['Função afim']['nextDue'] == P.today(), 'Previous-grade topic becomes a review.')
        require(contents['Mol']['status'] == 'planned', 'Not studied topic becomes a study block.')
        require(contents['Era Vargas']['status'] == 'studied' and contents['Era Vargas']['sourceType'] == 'exam_error'
                and contents['Era Vargas']['id'] == 'examerr_0123456789abcdef', 'Studied topic with an error becomes the exam review.')
        require('Vetores' not in contents, 'Studied topic without error adds nothing.')
        require(p['settings']['studyHabits'] == {'focus': '25', 'review': 'reread', 'hard': 'remember', 'answeredAt': P.today()}, 'Only known habits are kept.')
        require(p['settings']['onboardedAt'] == P.today() and p['settings']['schoolGrade'] == '2em', 'First access is finished at the end.')
        refused(lambda: P.action(p, 'first_week', {'levels': {'Matemática': 6}}), '1 a 5')
        refused(lambda: P.action(p, 'first_week', {'topics': [{'discipline': 'X', 'title': 'Y', 'state': 'studied', 'contentId': '../x'}]}), 'inválido')
        generated = P.action(p, 'generate', {'week': P.week(P.today())})
        require(isinstance(generated['sessions'], list), 'The week can be generated after the first access.')

    js = (ROOT / 'static' / 'onboarding.js').read_text(encoding='utf-8')
    for marker in ('Qual é o seu objetivo?', 'Quando você rende mais?', 'Vamos montar sua semana', 'Muito fácil', 'Muito difícil',
                   'Entendo o conteúdo e resolvo exercícios com autonomia.', 'Em qual série você está atualmente?', 'Já estudei', 'Ainda não estudei',
                   "'first_week'", "'course_goals'", "'week_agenda'", 'Por quanto tempo você costuma manter o foco?',
                   'Como você revisa o que estudou?', 'Em que etapa você sente mais dificuldade?', 'loadCalendar'):
        require(marker in js, f'Onboarding marker missing: {marker}')
    require('OB_GOALS' not in js and 'goalOther' not in js, 'The generic goals and the free text field are gone.')
    cg = (ROOT / 'static' / 'course_goals.js').read_text(encoding='utf-8')
    for marker in ('Ainda estou decidindo', 'Por qual modalidade você pretende concorrer?', 'Nota de corte indisponível', 'const MAX=3',
                   'Meus cursos', '/api/courses/import', 'Cursos e notas de corte', "ME.role==='master'"):
        require(marker in cg, f'Courses marker missing: {marker}')
    rp = (ROOT / 'static' / 'routine_page.js').read_text(encoding='utf-8')
    for marker in ('Editar horários', 'Sugestões de rotina', 'Livre para estudo', 'free-time', 'Técnicas de estudo', 'rs-toggle',
                   'Para quem é indicada', 'Carga de estudo', 'qiStudyTips'):
        require(marker in rp, f'Routine page marker missing: {marker}')
    for path in ('onboarding_agenda.js', 'course_goals.js', 'routine_page.js', 'onboarding.js'):
        text = (ROOT / 'static' / path).read_text(encoding='utf-8')
        require('style="' not in text, f'No inline style attributes in {path} (CSP).')
    css = (ROOT / 'static' / 'qi_extras.css').read_text(encoding='utf-8')
    require('@media (prefers-reduced-motion:reduce){.rs-card,.rs-details,.rs-chev{transition:none!important}}' in css, 'Suggestion cards respect reduced motion.')
    app_js = (ROOT / 'static' / 'app.js').read_text(encoding='utf-8')
    require("['diagnosis','Observações pessoais']" not in app_js, 'Observações pessoais is out of the menu.')
    require("'diagnosis'" not in (ROOT / 'static' / 'student_nav.js').read_text(encoding='utf-8'), 'Observações pessoais is out of the student menu.')
    web = (ROOT / 'webapp.py').read_text(encoding='utf-8')
    for name in ('course_goals.js', 'routine_page.js'):
        require(f"'{name}':'application/javascript; charset=utf-8'" in web, f'{name} is served.')
    require('COURSES.route(self,c,user,path,method,data)' in web and 'FIRST_ACCESS.route(self,c,user,path,method,data)' in web, 'Routes wired.')
    print('MEUCRONOGRAMA_FIRST_ACCESS_CHECK_OK: courses table, course goals, topics and the first week work end to end.', flush=True)


if __name__ == '__main__':
    main()
