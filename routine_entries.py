"""Structured weekly routine. Reuses commitments; no schema or account changes."""
from __future__ import annotations
import copy
import re
import planner as P


def save_table(profile, data):
    if not isinstance(data, dict):
        raise ValueError('Dados da rotina inválidos.')
    if set(data) - {'settings', 'availability', 'entries', 'days', 'recurrence', 'anchor'}:
        raise ValueError('Campo não permitido na rotina.')
    if not isinstance(data.get('settings'), dict) or not isinstance(data.get('availability'), list):
        raise ValueError('Informe disponibilidade e limites da rotina.')
    result = copy.deepcopy(profile)
    if set(data['settings']) - set(result['settings']):
        raise ValueError('Configuração de rotina não reconhecida.')
    result['settings'].update(data['settings'])
    result['availability'] = copy.deepcopy(data['availability'])
    P.validate(result)
    for item in result['availability']:
        if item['status'] != 'available':
            continue
        intervals = sorted((P.minute(r['start']), P.minute(r['end'])) for r in item['ranges'])
        if not intervals:
            raise ValueError(P.DAY_NAMES[item['day']] + ': informe pelo menos um horário livre ou selecione Não informado.')
        if any(a2 < b1 for (_, b1), (a2, _) in zip(intervals, intervals[1:])):
            raise ValueError(P.DAY_NAMES[item['day']] + ': há horários livres sobrepostos. Revise início e término.')
    entries = data.get('entries', [])
    if not isinstance(entries, list) or len(entries) > 50:
        raise ValueError('Cadastre até 50 atividades por vez.')
    clean = []
    for number, row in enumerate(entries, 1):
        if not isinstance(row, dict) or set(row) - {'start', 'end', 'title'}:
            raise ValueError(f'Atividade {number}: registro inválido.')
        if any(not isinstance(row.get(k, ''), str) for k in ('start', 'end', 'title')):
            raise ValueError(f'Atividade {number}: horário e atividade precisam ser textos.')
        start, end, title = (row.get(k, '').strip() for k in ('start', 'end', 'title'))
        if not any((start, end, title)):
            continue
        if not start or not end or not title:
            raise ValueError(f'Atividade {number}: preencha horário de início, horário de término e atividade.')
        if len(title) > 250:
            raise ValueError(f'Atividade {number}: descreva a atividade em até 250 caracteres.')
        if not re.fullmatch(r'\d{2}:\d{2}', start) or not re.fullmatch(r'\d{2}:\d{2}', end):
            raise ValueError(f'Atividade {number}: use horários no formato HH:MM.')
        if P.minute(end) <= P.minute(start):
            raise ValueError(f'Atividade {number}: o término precisa ser depois do início. Para atravessar a meia-noite, use Compromisso detalhado.')
        clean.append({'start': start, 'end': end, 'title': title})
    added = 0
    if clean:
        recurrence = data.get('recurrence', 'weekly')
        if recurrence not in ('weekly', 'biweekly', 'once'):
            raise ValueError('Selecione uma repetição válida para as atividades.')
        anchor = data.get('anchor')
        try:
            if not isinstance(anchor, str) or len(anchor) != 10:
                raise ValueError()
            P.date(anchor)
        except (ValueError, TypeError):
            raise ValueError('Informe a data inicial ou a data da atividade.') from None
        days = data.get('days', [])
        if recurrence == 'once':
            days = [P.date(anchor).weekday()]
        elif (not isinstance(days, list) or not 1 <= len(days) <= 7 or
              any(type(d) is not int or not 0 <= d <= 6 for d in days) or len(set(days)) != len(days)):
            raise ValueError('Marque os dias em que essas atividades acontecem.')
        days = sorted(days)
        def same(existing, entry):
            return (existing['title'].strip().casefold() == entry['title'].casefold() and
                    existing['start'] == entry['start'] and existing['end'] == entry['end'] and
                    existing['recurrence'] == recurrence and existing['anchor'] == anchor and
                    sorted(existing['days']) == days and not existing.get('until'))
        for entry in clean:
            if any(same(x, entry) for x in result['fixed']):
                continue
            result['fixed'].append(dict(entry, id=P.uid(), category='Rotina', before=0, after=0,
                                        recurrence=recurrence, days=days, anchor=anchor, until=''))
            added += 1
    if result.get('planMeta'):
        result['planMeta']['dirty'] = True
    P.audit(result, 'routine_table', f'Rotina salva: {added} atividade(s) acrescentada(s); disponibilidade e limites conferidos. Horários de estudo existentes preservados.')
    return P.validate(result)


# === AGENDA SEMANAL (v3.33.0) ===
# Fluxo do primeiro acesso e da tela Rotina e horários: o aluno monta a semana com blocos
# "livre para revisão", compromissos e o horário escolar (aulas e intervalos).
# - Blocos livres viram a disponibilidade (availability) usada pelo cronograma.
# - Compromissos e a escola viram compromissos semanais (fixed), que o Quadro mostra e o
#   cronograma evita. Aulas seguidas viram um único bloco "Escola" por grupo de dias.
# - A agenda completa (aulas, professores e configuração da escola) fica em
#   settings['weekAgenda'] para ser reaberta e editada.
AGENDA_CATEGORIES = ('Agenda', 'Escola')
_HHMM = re.compile(r'^([01]\d|2[0-3]):[0-5]\d$')


def _agenda_text(value, limit):
    if value is None:
        return ''
    if not isinstance(value, str):
        raise ValueError('Agenda: texto inválido.')
    return value.strip()[:limit]


def _clean_agenda_entry(raw, number):
    if not isinstance(raw, dict):
        raise ValueError(f'Agenda: bloco {number} inválido.')
    day = raw.get('day')
    if type(day) is not int or not 0 <= day <= 6:
        raise ValueError(f'Agenda: bloco {number} com dia inválido.')
    start, end = raw.get('start'), raw.get('end')
    if not isinstance(start, str) or not isinstance(end, str) or not _HHMM.match(start) or not (_HHMM.match(end) or end == '24:00'):
        raise ValueError(f'Agenda: bloco {number} com horário inválido.')
    if P.minute(end if end != '24:00' else '23:59') <= P.minute(start) and end != '24:00':
        raise ValueError(f'Agenda: no bloco {number}, o fim precisa ser depois do início.')
    kind = raw.get('kind')
    if kind not in ('free', 'busy'):
        raise ValueError(f'Agenda: bloco {number} com tipo inválido.')
    school = raw.get('school') is True
    item = {'day': day, 'start': start, 'end': end, 'kind': 'busy' if school else kind,
            'activity': _agenda_text(raw.get('activity'), 80 if school else 20000), 'school': school}
    if school:
        item['break'] = raw.get('break') is True
        for key in ('teacher', 'teacherCount'):
            value = raw.get(key)
            item[key] = value if type(value) is int and 1 <= value <= 99 else 1
        item['teacherName'] = _agenda_text(raw.get('teacherName'), 80)
        item['front'] = _agenda_text(raw.get('front'), 80)
    return item


def _clean_school_config(raw):
    if raw in (None, {}):
        return None
    if not isinstance(raw, dict) or raw.get('mode') not in ('all', 'specific'):
        raise ValueError('Agenda: configuração da escola inválida.')
    groups = []
    for group in raw.get('groups') or []:
        if not isinstance(group, dict):
            raise ValueError('Agenda: grupo de dias inválido.')
        days = group.get('days')
        if not isinstance(days, list) or any(type(d) is not int or not 0 <= d <= 6 for d in days):
            raise ValueError('Agenda: dias da escola inválidos.')
        times = {k: group.get(k) for k in ('start', 'end', 'breakStart', 'breakEnd')}
        if any(not isinstance(v, str) or not _HHMM.match(v) for v in times.values()):
            raise ValueError('Agenda: horários da escola inválidos.')
        duration = group.get('duration')
        if type(duration) is not int or not 1 <= duration <= 720:
            raise ValueError('Agenda: duração da aula inválida.')
        groups.append({'days': sorted(set(days)), **times, 'duration': duration})
    roster = []
    for subject in raw.get('roster') or []:
        if not isinstance(subject, dict):
            raise ValueError('Agenda: disciplina inválida.')
        teachers = [{'name': _agenda_text(t.get('name'), 80), 'front': _agenda_text(t.get('front'), 80)}
                    for t in (subject.get('teachers') or []) if isinstance(t, dict)][:20]
        roster.append({'name': _agenda_text(subject.get('name'), 80), 'teachers': teachers})
    return {'mode': raw['mode'], 'groups': groups[:7], 'roster': roster[:60]}


def _merge(intervals):
    merged = []
    for a, b in sorted(intervals):
        if merged and a <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], b)
        else:
            merged.append([a, b])
    return merged


def _hhmm(minutes):
    return f'{minutes // 60:02d}:{minutes % 60:02d}' if minutes < 1440 else '23:59'


def save_week_agenda(profile, data):
    if not isinstance(data, dict) or set(data) - {'entries', 'schoolConfig', 'settings', 'anchor'}:
        raise ValueError('Dados da agenda inválidos.')
    entries_raw = data.get('entries')
    if not isinstance(entries_raw, list) or len(entries_raw) > 400:
        raise ValueError('A agenda aceita até 400 blocos.')
    entries = [_clean_agenda_entry(raw, n) for n, raw in enumerate(entries_raw, 1)]
    school_config = _clean_school_config(data.get('schoolConfig'))
    # Sem sobreposição no mesmo dia (o editor já impede; aqui é a garantia do servidor).
    for day in range(7):
        spans = sorted((P.minute(e['start']), P.minute(e['end']) if e['end'] != '24:00' else 1440) for e in entries if e['day'] == day)
        if any(a2 < b1 for (_, b1), (a2, _) in zip(spans, spans[1:])):
            raise ValueError(P.DAY_NAMES[day] + ': há blocos sobrepostos na agenda.')
    result = copy.deepcopy(profile)
    settings = data.get('settings') or {}
    if not isinstance(settings, dict) or set(settings) - {'onboardedAt', 'onboardingGoal', 'preferred', 'weeklyGoal'}:
        raise ValueError('Configuração da agenda não reconhecida.')
    result['settings'].update(settings)

    availability = []
    for day in range(7):
        free = _merge([[P.minute(e['start']), P.minute(e['end']) if e['end'] != '24:00' else 1440]
                       for e in entries if e['day'] == day and e['kind'] == 'free'])
        if len(free) > 12:
            raise ValueError(P.DAY_NAMES[day] + ': use até 12 blocos livres por dia.')
        ranges = [{'start': _hhmm(a), 'end': _hhmm(b)} for a, b in free]
        availability.append({'day': day, 'status': 'available' if ranges else 'unavailable', 'ranges': ranges})
    result['availability'] = availability

    # Vale desde o domingo da semana atual, para o Quadro mostrar a rotina na semana inteira.
    anchor = data.get('anchor') or P.week(P.today())
    P.date(anchor)
    result['fixed'] = [x for x in result['fixed'] if x.get('category') not in AGENDA_CATEGORIES]
    def add_fixed(title, start, end, days, category):
        result['fixed'].append({'id': P.uid(), 'title': title[:20000], 'category': category, 'start': start, 'end': end,
                                'before': 0, 'after': 0, 'recurrence': 'weekly', 'days': sorted(days),
                                'anchor': anchor, 'until': ''})
    # Compromissos do aluno: um por bloco, agrupando dias com o mesmo horário e título.
    busy = {}
    for e in entries:
        if e['kind'] == 'busy' and not e['school']:
            busy.setdefault((e['activity'] or 'Compromisso', e['start'], e['end']), set()).add(e['day'])
    for (title, start, end), days in busy.items():
        add_fixed(title, start, end, days, 'Agenda')
    # Escola: aulas e intervalos seguidos viram um bloco por dia; dias com o mesmo turno se juntam.
    school_spans = {}
    for day in range(7):
        spans = _merge([[P.minute(e['start']), P.minute(e['end']) if e['end'] != '24:00' else 1440]
                        for e in entries if e['day'] == day and e['school']])
        for a, b in spans:
            school_spans.setdefault((_hhmm(a), _hhmm(b)), set()).add(day)
    for (start, end), days in school_spans.items():
        add_fixed('Escola', start, end, days, 'Escola')

    result['settings']['weekAgenda'] = {'entries': entries, 'schoolConfig': school_config, 'savedAt': P.now().isoformat()}
    # Os horários marcados como livres definem o tempo de estudo (v3.35.0): ver planner.marked_free_limits.
    result['settings']['useMarkedFree'] = True
    # v3.43.0: os ajustes "Sempre" feitos pela coordenação no Quadro continuam valendo.
    from fixed_adjust import reapply
    reapply(result)
    if result.get('planMeta'):
        result['planMeta']['dirty'] = True
    free_minutes = sum(P.minute(r['end']) - P.minute(r['start']) for a in availability for r in a['ranges'])
    P.audit(result, 'week_agenda', f'Agenda semanal salva: {len(entries)} bloco(s), {free_minutes} min livres por semana.')
    return P.validate(result)
