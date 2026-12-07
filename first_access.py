"""Primeiro acesso: cursos de interesse, assuntos para estudar e a primeira semana (v3.34.0).

- course_goals: até três opções de curso (UFPA/UEPA), com a modalidade de cada uma, ou "Ainda estou decidindo".
- topics: assuntos das questões dos simulados do aluno (com os erros), ou, sem simulados, os conteúdos
  da série anterior à atual.
- first_week: nível de dificuldade (1 a 5) por disciplina, assuntos marcados e respostas do questionário
  de hábitos. Assunto já estudado com erro vira revisão; assunto ainda não estudado vira bloco de estudo;
  conteúdo da série anterior marcado como difícil vira revisão inicial.
"""
import hashlib
import re

import planner as P

# Série atual -> séries cujos conteúdos o aluno revê (v3.35.0: o 3º ano vê o 1º e o 2º; quem concluiu vê os três).
GRADES = {
    '1em': ('1º ano do Ensino Médio', ('9ef',)),
    '2em': ('2º ano do Ensino Médio', ('1em',)),
    '3em': ('3º ano do Ensino Médio', ('1em', '2em')),
    'concluido': ('Já concluí o Ensino Médio', ('1em', '2em', '3em')),
}
GRADE_SHORT = {'9ef': '9º ano', '1em': '1º ano', '2em': '2º ano', '3em': '3º ano'}
GRADE_NAMES = {'9ef': '9º ano do Ensino Fundamental', '1em': '1º ano do Ensino Médio', '2em': '2º ano do Ensino Médio',
               '3em': '3º ano do Ensino Médio'}

# Conteúdos usuais de cada série, agrupados por disciplina (referência: BNCC e programas dos vestibulares do Pará).
GRADE_TOPICS = {
    '9ef': {
        'Matemática': ['Números reais e radicais', 'Potenciação e notação científica', 'Produtos notáveis e fatoração',
                       'Equações do 2º grau', 'Noções de função', 'Teorema de Pitágoras', 'Semelhança de triângulos',
                       'Razões trigonométricas no triângulo retângulo', 'Porcentagem e juros', 'Estatística e probabilidade básicas'],
        'Ciências': ['Matéria e suas transformações', 'Modelos atômicos', 'Tabela periódica (noções)', 'Ligações químicas (noções)',
                     'Ondas, luz e som', 'Hereditariedade e genética básica', 'Evolução dos seres vivos', 'Ecologia e preservação'],
        'Português': ['Orações coordenadas e subordinadas', 'Concordância verbal e nominal', 'Regência e crase', 'Pontuação',
                      'Figuras de linguagem', 'Interpretação de texto', 'Gêneros argumentativos'],
        'História': ['Primeira República no Brasil', 'Primeira Guerra Mundial', 'Revolução Russa', 'Crise de 1929',
                     'Era Vargas', 'Segunda Guerra Mundial', 'Guerra Fria', 'Ditadura militar no Brasil', 'Redemocratização'],
        'Geografia': ['Globalização', 'Regionalização do mundo', 'Geopolítica mundial', 'Blocos econômicos',
                      'Recursos naturais e energia', 'Questões ambientais globais'],
        'Inglês': ['Tempos verbais (presente, passado e futuro)', 'Leitura e interpretação de textos', 'Falsos cognatos', 'Conectivos'],
    },
    '1em': {
        'Matemática': ['Conjuntos e conjuntos numéricos', 'Funções: conceito, domínio e imagem', 'Função afim', 'Função quadrática',
                       'Função exponencial', 'Logaritmos e função logarítmica', 'Progressões aritméticas e geométricas',
                       'Trigonometria no triângulo retângulo', 'Matemática financeira'],
        'Física': ['Cinemática: MU e MUV', 'Vetores', 'Lançamentos e movimento circular', 'Leis de Newton',
                   'Trabalho, energia e potência', 'Impulso e quantidade de movimento', 'Gravitação universal', 'Hidrostática'],
        'Química': ['Matéria e suas propriedades', 'Separação de misturas', 'Modelos atômicos', 'Distribuição eletrônica',
                    'Tabela periódica', 'Ligações químicas', 'Funções inorgânicas', 'Reações químicas e balanceamento',
                    'Mol e estequiometria'],
        'Biologia': ['Origem da vida', 'Bioquímica celular', 'Citologia: membrana e organelas', 'Respiração celular e fotossíntese',
                     'DNA e síntese de proteínas', 'Mitose e meiose', 'Histologia', 'Embriologia'],
        'Português': ['Fonética e fonologia', 'Ortografia e acentuação', 'Estrutura e formação de palavras', 'Classes de palavras',
                      'Funções da linguagem', 'Variação linguística', 'Gêneros textuais'],
        'Literatura': ['Gêneros literários', 'Trovadorismo', 'Humanismo', 'Classicismo', 'Quinhentismo', 'Barroco', 'Arcadismo'],
        'História': ['Pré-história', 'Antiguidade oriental', 'Grécia Antiga', 'Roma Antiga', 'Idade Média e feudalismo',
                     'Renascimento e Reformas religiosas', 'Grandes navegações', 'Brasil colonial: início da colonização'],
        'Geografia': ['Cartografia', 'Estrutura geológica e relevo', 'Clima', 'Hidrografia', 'Vegetação e biomas', 'Questões ambientais'],
        'Filosofia': ['Mito e filosofia', 'Pré-socráticos', 'Sócrates, Platão e Aristóteles', 'Filosofia helenística'],
        'Sociologia': ['Surgimento da sociologia', 'Durkheim, Weber e Marx', 'Cultura e identidade', 'Socialização e instituições sociais'],
        'Inglês': ['Verb to be e presente simples', 'Passado simples', 'Pronomes', 'Estratégias de leitura'],
        'Redação': ['Estrutura do texto dissertativo-argumentativo', 'Tese e argumentação', 'Coesão e coerência'],
    },
    '2em': {
        'Matemática': ['Matrizes e determinantes', 'Sistemas lineares', 'Trigonometria no ciclo', 'Funções trigonométricas',
                       'Geometria plana: áreas', 'Geometria espacial', 'Análise combinatória', 'Probabilidade', 'Binômio de Newton'],
        'Física': ['Termometria e dilatação', 'Calorimetria', 'Termodinâmica', 'Óptica geométrica: reflexão e espelhos',
                   'Refração e lentes', 'Ondulatória', 'Acústica'],
        'Química': ['Soluções e concentrações', 'Propriedades coligativas', 'Termoquímica', 'Cinética química', 'Equilíbrio químico',
                    'pH e pOH', 'Eletroquímica: pilhas e eletrólise', 'Radioatividade'],
        'Biologia': ['Classificação dos seres vivos', 'Vírus', 'Bactérias e protistas', 'Fungos', 'Botânica',
                     'Zoologia: invertebrados', 'Zoologia: vertebrados', 'Fisiologia humana'],
        'Português': ['Termos da oração', 'Período composto', 'Concordância', 'Regência', 'Crase', 'Pontuação'],
        'Literatura': ['Romantismo: poesia', 'Romantismo: prosa', 'Realismo', 'Naturalismo', 'Parnasianismo', 'Simbolismo'],
        'História': ['Brasil colônia: açúcar e mineração', 'Iluminismo', 'Revoluções inglesas', 'Revolução Francesa',
                     'Independência dos EUA', 'Revolução Industrial', 'Independência do Brasil', 'Brasil Império'],
        'Geografia': ['População', 'Urbanização', 'Industrialização', 'Espaço agrário', 'Energia', 'Transportes', 'Regiões do Brasil'],
        'Filosofia': ['Filosofia medieval', 'Filosofia moderna', 'Racionalismo e empirismo', 'Kant'],
        'Sociologia': ['Trabalho e sociedade', 'Desigualdade social', 'Movimentos sociais', 'Política, poder e Estado'],
        'Inglês': ['Presente perfeito', 'Voz passiva', 'Verbos modais', 'Interpretação de textos'],
        'Redação': ['Proposta de intervenção', 'Repertório sociocultural', 'Competências da redação do ENEM'],
    },
    '3em': {
        'Matemática': ['Geometria analítica: ponto e reta', 'Circunferência e cônicas', 'Números complexos', 'Polinômios e equações algébricas',
                       'Estatística', 'Revisão de funções'],
        'Física': ['Eletrostática', 'Corrente elétrica e resistores', 'Circuitos elétricos', 'Magnetismo', 'Indução eletromagnética',
                   'Física moderna'],
        'Química': ['Introdução à química orgânica', 'Hidrocarbonetos', 'Funções orgânicas', 'Isomeria', 'Reações orgânicas',
                    'Polímeros', 'Bioquímica'],
        'Biologia': ['Genética mendeliana', 'Genética pós-Mendel', 'Biotecnologia', 'Evolução', 'Ecologia: cadeias e ciclos',
                     'Ecologia: populações e comunidades', 'Problemas ambientais'],
        'Português': ['Interpretação de texto', 'Semântica', 'Revisão de sintaxe', 'Gêneros textuais'],
        'Literatura': ['Pré-Modernismo', 'Modernismo: 1ª fase', 'Modernismo: 2ª fase', 'Geração de 45', 'Literatura contemporânea',
                       'Obras indicadas pelos vestibulares'],
        'História': ['República Velha', 'Era Vargas', 'Totalitarismos e Segunda Guerra', 'Guerra Fria', 'Ditadura militar',
                     'Redemocratização', 'História da Amazônia e do Pará'],
        'Geografia': ['Globalização', 'Geopolítica e conflitos', 'Blocos econômicos', 'Geografia da Amazônia e do Pará'],
        'Filosofia': ['Filosofia contemporânea', 'Ética e política', 'Existencialismo', 'Escola de Frankfurt'],
        'Sociologia': ['Sociologia brasileira', 'Cidadania e direitos', 'Cultura de massa', 'Questões étnico-raciais e de gênero'],
        'Inglês': ['Interpretação de textos', 'Conectivos', 'Vocabulário em contexto'],
        'Redação': ['Prática de redação no modelo ENEM', 'Temas sociais atuais'],
    },
}

HABITS = {
    'focus': ('15', '25', '40', '60'),
    'review': ('reread', 'exercises', 'recall', 'none'),
    'hard': ('start', 'remember', 'apply', 'constancy'),
}


def _norm(value):
    import unicodedata
    raw = str(value or '').strip().lower()
    raw = ''.join(ch for ch in unicodedata.normalize('NFD', raw) if unicodedata.category(ch) != 'Mn')
    return ' '.join(raw.split())


def _text(value, limit):
    return re.sub(r'\s+', ' ', str(value if value is not None else '')).strip()[:limit]


# ---------- assuntos ----------
def exam_topics(app, c, target_id):
    """Assuntos das questões respondidas nos simulados, por disciplina, com quantas questões e quantos erros."""
    import model_data as M
    out = {}
    rows = app.db.execute(c, 'SELECT * FROM hmay_performance WHERE user_id=? ORDER BY applied_on,activity,id', (target_id,)).fetchall()
    cache = {}
    for src in rows:
        row = dict(src)
        metadata = M._er_load(row.get('metadata'), {})
        metrics = M._er_load(row.get('metrics'), {})
        exam_id = str(metadata.get('_exam_id') or '')
        if not exam_id:
            continue
        if exam_id not in cache:
            ex = app.db.execute(c, 'SELECT * FROM hmay_exams WHERE id=?', (exam_id,)).fetchone()
            cache[exam_id] = dict(ex) if ex else None
        exam = cache.get(exam_id)
        if not exam:
            continue
        student_lang = M._er_lang(metadata.get('L.E') or metadata.get('LINGUA ESTRANGEIRA') or '')
        for item in M._er_load(exam.get('items'), []):
            if not isinstance(item, dict):
                continue
            try:
                number = int(item.get('number') or 0)
            except Exception:
                continue
            if not 1 <= number <= 180:
                continue
            item_lang = M._er_lang(item.get('language') or '')
            if item_lang and student_lang and item_lang != student_lang:
                continue
            if not str(item.get('answer') or '').strip() or str(item.get('answer')).strip().upper() == 'ANULADA':
                continue
            metric = metrics.get('questao:%03d' % number, {})
            if not isinstance(metric, dict):
                continue
            try:
                correct = int(metric.get('correct'))
            except Exception:
                continue
            area = str(item.get('area') or '').strip().upper()
            discipline = str(item.get('discipline') or 'Não informado').strip()
            topic = str(item.get('topic') or '').strip()
            title = str(item.get('subject') or '').strip() or topic or str(item.get('skill') or '').strip() or ('Erros de ' + discipline)
            # A mesma chave das revisões criadas a partir dos erros (model_data._er_sync_target).
            key = '|'.join([M._er_norm(area), M._er_norm(discipline), M._er_norm(topic), M._er_norm(title)])
            bucket = out.setdefault(key, {'discipline': discipline, 'title': title, 'topic': topic, 'asked': 0, 'wrong': 0,
                                          'contentId': 'examerr_' + hashlib.sha1(key.encode('utf-8')).hexdigest()[:16]})
            bucket['asked'] += 1
            bucket['wrong'] += 1 if correct == 0 else 0
    disciplines = {}
    for bucket in out.values():
        disciplines.setdefault(bucket['discipline'], []).append(bucket)
    result = []
    for name in sorted(disciplines, key=_norm):
        items = sorted(disciplines[name], key=lambda x: (-x['wrong'], _norm(x['title'])))[:80]
        result.append({'name': name, 'topics': [{**x, 'contentId': x['contentId'] if x['wrong'] else ''} for x in items]})
    return result


# ---------- conteúdos-base por série, editáveis pelo Master (v3.35.0) ----------
EDITABLE_GRADES = ('9ef', '1em', '2em', '3em')
_SETTING = 'grade_topics:'


def _clean_catalog(disciplines):
    if not isinstance(disciplines, list) or len(disciplines) > 40:
        raise ValueError('Envie até 40 disciplinas por série.')
    out, seen = [], set()
    for d in disciplines:
        if not isinstance(d, dict):
            raise ValueError('Disciplina inválida.')
        name = _text(d.get('name'), 80)
        if not name:
            continue
        if _norm(name) in seen:
            raise ValueError(f'A disciplina {name} aparece duas vezes.')
        seen.add(_norm(name))
        raw = d.get('topics') if isinstance(d.get('topics'), list) else []
        items, keys = [], set()
        for t in raw:
            t = _text(t, 120)
            if t and _norm(t) not in keys:
                keys.add(_norm(t))
                items.append(t)
        if len(items) > 60:
            raise ValueError(f'{name}: até 60 conteúdos.')
        if items:
            out.append({'name': name, 'topics': items})
    if not out:
        raise ValueError('Cadastre pelo menos uma disciplina com conteúdos.')
    return out


def grade_catalog(app, c, grade):
    """Conteúdos da série: o cadastro do Master, ou a lista padrão do sistema."""
    import json
    import school_year as SY
    SY.schema(app, c)
    row = app.db.execute(c, 'SELECT value FROM hmay_settings WHERE key=?', (_SETTING + grade,)).fetchone()
    if row:
        try:
            value = json.loads(row['value'])
            if isinstance(value, list) and value:
                return value, True
        except (TypeError, ValueError):
            pass
    return [{'name': n, 'topics': list(t)} for n, t in GRADE_TOPICS.get(grade, {}).items()], False


def grade_topics_route(app, c, user, path, data):
    import json
    import school_year as SY
    if path == '/api/first-access/grade-topics':
        return {'grades': [{'id': g, 'label': GRADE_NAMES[g], 'disciplines': grade_catalog(app, c, g)[0],
                            'custom': grade_catalog(app, c, g)[1]} for g in EDITABLE_GRADES],
                'canEdit': user.get('role') == 'master'}
    if user.get('role') != 'master':
        raise PermissionError('Somente o Master edita os conteúdos-base por série.')
    grade = str(data.get('grade') or '')
    if grade not in EDITABLE_GRADES:
        raise ValueError('Série inválida.')
    if path == '/api/first-access/grade-topics/save':
        clean = _clean_catalog(data.get('disciplines'))
        SY.set_setting(app, c, _SETTING + grade, json.dumps(clean, ensure_ascii=False, separators=(',', ':')), user['id'])
        app.event(c, user, user['id'], 'grade_topics_saved')
    elif path == '/api/first-access/grade-topics/reset':
        SY.schema(app, c)
        app.db.execute(c, 'DELETE FROM hmay_settings WHERE key=?', (_SETTING + grade,))
        app.event(c, user, user['id'], 'grade_topics_reset')
    else:
        raise ValueError('Ação desconhecida.')
    return grade_topics_route(app, c, user, '/api/first-access/grade-topics', {})


def topics(app, c, user, data):
    import model_data as M
    target = M._er_target(app, c, user, data.get('user') or user.get('id'))
    exams = exam_topics(app, c, target['id'])
    if exams:
        return {'source': 'exams', 'disciplines': exams}
    grade = str(data.get('grade') or '')
    grades = [{'id': k, 'label': v[0]} for k, v in GRADES.items()]
    if grade not in GRADES:
        return {'source': 'grade', 'grades': grades, 'disciplines': []}
    previous = GRADES[grade][1]
    merged = {}
    for g in previous:
        for d in grade_catalog(app, c, g)[0]:
            entry = merged.setdefault(_norm(d['name']), {'name': d['name'], 'topics': []})
            entry['topics'] += [{'title': t, 'year': GRADE_SHORT[g], 'grade': g} for t in d['topics']]
    if len(previous) == 1:
        label = GRADE_NAMES[previous[0]]
    else:
        names = [GRADE_SHORT[g] for g in previous]
        label = ', '.join(names[:-1]) + ' e ' + names[-1] + ' do Ensino Médio'
    return {'source': 'grade', 'grades': grades, 'grade': grade, 'previous': list(previous), 'previousLabel': label,
            'disciplines': list(merged.values())}


def route(app, c, user, path, method, data):
    if path == '/api/first-access/topics' and method == 'POST':
        return topics(app, c, user, data)
    if path.startswith('/api/first-access/grade-topics'):
        if path == '/api/first-access/grade-topics' and method != 'GET':
            raise ValueError('Use GET.')
        return grade_topics_route(app, c, user, path, data)
    raise ValueError('Ação do primeiro acesso desconhecida.')


# ---------- cursos de interesse ----------
def save_course_goals(p, data):
    if not isinstance(data, dict):
        raise ValueError('Cursos inválidos.')
    choices = data.get('choices') if isinstance(data.get('choices'), list) else []
    if len(choices) > 3:
        raise ValueError('Escolha até três opções de curso.')
    clean, seen = [], set()
    for raw in choices:
        if not isinstance(raw, dict):
            raise ValueError('Curso inválido.')
        university = _text(raw.get('university'), 10).upper()
        course, campus = _text(raw.get('course'), 120), _text(raw.get('campus'), 120)
        if university not in ('UFPA', 'UEPA') or not course or not campus:
            raise ValueError('Cada opção precisa de universidade, curso e campus.')
        key = (university, _norm(course), _norm(campus))
        if key in seen:
            raise ValueError('Há opções de curso repetidas.')
        seen.add(key)
        clean.append({'university': university, 'course': course, 'campus': campus, 'modality': _text(raw.get('modality'), 160)})
    deciding = data.get('deciding') is True or not clean
    s = p.setdefault('settings', {})
    s['courseGoals'] = {'choices': clean, 'deciding': deciding, 'updatedAt': P.today()}
    s['onboardingGoal'] = ('Ainda estou decidindo' if not clean else
                           '; '.join(f"{x['course']} · {x['university']} · {x['campus']}" for x in clean))[:240]
    if p.get('planMeta'):
        p['planMeta']['dirty'] = True
    P.audit(p, 'course_goals', 'Cursos de interesse atualizados.')
    return P.validate(p)


# ---------- primeira semana ----------
def _subject(p, name, level=None):
    key = _norm(name)
    for s in p['subjects']:
        if _norm(s.get('name')) == key:
            if level:
                s['difficulty'] = level
                s['importance'] = max(4 if level >= 4 else 3, int(s.get('importance') or 3))
            s['active'] = True
            return s
    level = level or 3
    s = dict(id=P.uid(), name=_text(name, 150), kind='study', action='Estudar e praticar',
             weeklyMin=120 if level >= 4 else 90 if level == 3 else 60, difficulty=level,
             importance=4 if level >= 4 else 3, examDate='', active=True)
    p['subjects'].append(s)
    return s


def _content(p, subject, title, status, review_min, difficulty, note, content_id='', topic=''):
    today = P.today()
    item = dict(id=content_id or P.uid(), subjectId=subject['id'], title=_text(title, 300), topic=_text(topic, 200),
                status=status, paused=False, stage=0, studyMinutes=0, reviewMinutes=review_min, difficulty=difficulty,
                studiedOn=today, studiedTime='12:00', nextDue=today if status == 'studied' else '',
                material='', notes=note, sourceType='first_access')
    if content_id.startswith('examerr_'):
        # Mesma identidade das revisões criadas a partir dos erros: a sincronização posterior completa os dados.
        item.update(sourceType='exam_error', sourceKey=content_id, sourceDiscipline=subject['name'])
    p['contents'].append(item)
    return item


def apply_first_week(p, data):
    if not isinstance(data, dict):
        raise ValueError('Dados do primeiro acesso inválidos.')
    levels = data.get('levels') if isinstance(data.get('levels'), dict) else {}
    if len(levels) > 80:
        raise ValueError('Disciplinas demais.')
    for name, level in levels.items():
        if type(level) is not int or not 1 <= level <= 5 or not _text(name, 150):
            raise ValueError('O nível de dificuldade vai de 1 a 5.')
        _subject(p, name, level)
    level_of = {_norm(k): v for k, v in levels.items()}
    topics_in = data.get('topics') if isinstance(data.get('topics'), list) else []
    if len(topics_in) > 400:
        raise ValueError('Assuntos demais de uma vez.')
    s = p.get('settings', {})
    try:
        review_min = max(10, min(180, int(s.get('reviewMin', 20))))
    except Exception:
        review_min = 20
    by_id = {x.get('id'): x for x in p['contents'] if isinstance(x, dict)}
    counts = {'reviews': 0, 'studies': 0}
    for raw in topics_in:
        if not isinstance(raw, dict):
            raise ValueError('Assunto inválido.')
        state = raw.get('state')
        if state not in ('studied', 'not_studied', 'difficult'):
            raise ValueError('Marque cada assunto como já estudado, ainda não estudado ou difícil.')
        discipline, title = _text(raw.get('discipline'), 150), _text(raw.get('title'), 300)
        if not discipline or not title:
            raise ValueError('Assunto sem disciplina ou título.')
        wrong = raw.get('wrong') if type(raw.get('wrong')) is int and raw.get('wrong') >= 0 else 0
        content_id = str(raw.get('contentId') or '')
        if content_id and not re.fullmatch(r'examerr_[0-9a-f]{16}', content_id):
            raise ValueError('Assunto do simulado inválido.')
        subject = _subject(p, discipline)
        difficulty = level_of.get(_norm(discipline), int(subject.get('difficulty') or 3))
        existing = by_id.get(content_id) if content_id else None
        if state == 'studied' and not wrong:
            continue  # Já estudado e sem erro: nada novo nesta semana.
        if state == 'not_studied':
            if existing:
                existing.update(status='planned', studiedOn=P.today(), nextDue='', paused=False)
            else:
                _content(p, subject, title, 'planned', review_min, difficulty,
                                                         'Marcado no primeiro acesso como ainda não estudado.', content_id, raw.get('topic'))
            counts['studies'] += 1
        else:
            note = ('Conteúdo da série anterior marcado como difícil no primeiro acesso.' if state == 'difficult'
                    else 'Já estudado, com erro em simulado: revisão marcada no primeiro acesso.')
            if existing:
                existing.update(status='studied', nextDue=P.today(), paused=False)
            else:
                _content(p, subject, title, 'studied', review_min, difficulty, note, content_id, raw.get('topic'))
            counts['reviews'] += 1
    habits = data.get('habits')
    if isinstance(habits, dict):
        clean = {k: str(habits.get(k)) for k in HABITS if str(habits.get(k)) in HABITS[k]}
        s['studyHabits'] = {**clean, 'answeredAt': P.today()}
    grade = str(data.get('grade') or '')
    if grade in GRADES:
        s['schoolGrade'] = grade
    if data.get('finish') is True and not s.get('onboardedAt'):
        s['onboardedAt'] = P.today()
    p['settings'] = s
    if p.get('planMeta'):
        p['planMeta']['dirty'] = True
    P.audit(p, 'first_week', f"Primeiro acesso: {counts['reviews']} revisão(ões) e {counts['studies']} estudo(s) marcados.")
    return P.validate(p)


# ---------- "Quero revisar um conteúdo" (v3.36.1) ----------
def add_review(p, data):
    """O aluno pede a revisão de um conteúdo: vira revisão na data escolhida (hoje por padrão)."""
    if not isinstance(data, dict):
        raise ValueError('Dados inválidos.')
    discipline, title = _text(data.get('discipline'), 150), _text(data.get('title'), 300)
    if not discipline or not title:
        raise ValueError('Informe a disciplina e o conteúdo que você quer revisar.')
    when = str(data.get('date') or P.today())
    P.date(when)
    if when < P.today():
        raise ValueError('Escolha hoje ou uma data futura para a revisão.')
    if when > P.add(P.today(), 90):
        raise ValueError('Escolha uma data nos próximos 90 dias.')
    subject = _subject(p, discipline)
    s = p.get('settings', {})
    try:
        review_min = max(10, min(180, int(s.get('reviewMin', 20))))
    except Exception:
        review_min = 20
    key = _norm(title)
    item = next((x for x in p['contents'] if isinstance(x, dict) and x.get('subjectId') == subject['id'] and _norm(x.get('title')) == key), None)
    if item:
        if item.get('status') != 'studied':
            item.update(status='studied', studiedOn=P.today())
        item.update(nextDue=when, paused=False)
    else:
        item = _content(p, subject, title, 'studied', review_min, int(subject.get('difficulty') or 3),
                        'Incluído pelo aluno em "Quero revisar um conteúdo".', '', data.get('topic'))
        item.update(nextDue=when, sourceType='student_request')
    if p.get('planMeta'):
        p['planMeta']['dirty'] = True
    P.audit(p, 'review_request', f'Revisão pedida: {title} ({discipline}) para {when}.')
    return P.validate(p)
