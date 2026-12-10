"""v3.43.0: a coordenação ajusta o horário de um compromisso do aluno direto no Quadro semanal.

- "Só neste dia": vira um bloqueio pontual (exceptions) com `replaces`, e o compromisso de sempre some
  apenas nessa data (planner.fixed_on). Na semana seguinte vale de novo o horário original.
- "Sempre": muda o compromisso naquele dia da semana (ou em todos os dias dele). Quando o compromisso vem
  da agenda "Como é a sua semana?" (Escola, Agenda), o ajuste fica guardado em settings.fixedAdjust e é
  reaplicado sempre que o aluno salvar a agenda de novo; se o aluno mudar aquele horário, vale o dele.
"""
import copy

import planner as P
from routine_entries import AGENDA_CATEGORIES


def _time(value, label):
    value = str(value or '')
    try:
        P.minute(value)
    except (TypeError, ValueError, KeyError):
        raise ValueError(label + ' inválido.')
    return value


def _adjustments(p):
    raw = p['settings'].get('fixedAdjust')
    return [dict(x) for x in raw if isinstance(x, dict)] if isinstance(raw, list) else []


def _split(p, f, days, start, end):
    """Leva os dias `days` do compromisso `f` para o novo horário; os outros dias continuam como estavam."""
    days = sorted(set(days) & set(f['days']))
    if not days:
        return None
    if set(days) == set(f['days']):
        f['start'], f['end'] = start, end
        return f
    f['days'] = [d for d in f['days'] if d not in days]
    new = copy.deepcopy(f)
    new.update(id=P.uid(), days=days, start=start, end=end)
    p['fixed'].append(new)
    return new


def reapply(p):
    """Depois que a agenda recria os compromissos dela, devolve os ajustes "Sempre" que ainda se aplicam."""
    kept = []
    for a in _adjustments(p):
        f = next((x for x in p['fixed'] if x.get('category') == a.get('category') and x.get('title') == a.get('title')
                  and x['start'] == a.get('start') and x['end'] == a.get('end') and a.get('day') in x['days']), None)
        if f and _split(p, f, [a['day']], a['newStart'], a['newEnd']):
            kept.append(a)
    p['settings']['fixedAdjust'] = kept
    return p


def _remember(p, f, days, start, end):
    """Guarda o ajuste de um compromisso da agenda pelo horário original, dia a dia."""
    if f.get('category') not in AGENDA_CATEGORIES:
        return
    adjust = _adjustments(p)
    for day in days:
        old = next((a for a in adjust if a.get('category') == f.get('category') and a.get('title') == f['title'] and a.get('day') == day
                    and a.get('newStart') == f['start'] and a.get('newEnd') == f['end']), None)
        if old:
            old.update(newStart=start, newEnd=end)
            if old['start'] == start and old['end'] == end:
                adjust.remove(old)
        else:
            adjust.append({'category': f['category'], 'title': f['title'], 'day': day, 'start': f['start'], 'end': f['end'],
                           'newStart': start, 'newEnd': end})
    p['settings']['fixedAdjust'] = adjust[-200:]


def adjust(p, data, actor=''):
    if not isinstance(data, dict):
        raise ValueError('Dados do ajuste inválidos.')
    p = copy.deepcopy(p)
    start, end = _time(data.get('start'), 'Início'), _time(data.get('end'), 'Fim')
    if P.minute(end) <= P.minute(start):
        raise ValueError('O fim precisa ser depois do início.')
    day = str(data.get('date') or '')
    P.date(day)
    item_id = str(data.get('id') or '')
    x = next((e for e in p['exceptions'] if e['id'] == item_id), None)
    if x:
        if x.get('enrollment'):
            raise ValueError('Esta atividade vem de uma inscrição. Para trocar a data, abra a atividade no Quadro semanal.')
        x['start'], x['end'] = start, end
        message = f'Horário de "{x["title"][:80]}" em {day} ajustado para {start}–{end}.'
    else:
        f = next((e for e in p['fixed'] if e['id'] == item_id), None)
        if not f:
            raise ValueError('Compromisso não encontrado. Atualize a página e tente de novo.')
        if not P.occurs(f, day):
            raise ValueError('Esse compromisso não acontece nesse dia.')
        scope = data.get('scope')
        if f['recurrence'] == 'once':
            f['start'], f['end'] = start, end
            message = f'Horário de "{f["title"][:80]}" ajustado para {start}–{end}.'
        elif scope == 'day':
            p['exceptions'] = [e for e in p['exceptions'] if not (e['date'] == day and isinstance(e.get('replaces'), dict) and e['replaces'].get('id') == f['id'])]
            p['exceptions'].append({'id': P.uid(), 'date': day, 'start': start, 'end': end, 'title': f['title'][:250],
                                    'replaces': {'id': f['id'], 'title': f['title'], 'start': f['start'], 'end': f['end']}, 'by': actor})
            message = f'"{f["title"][:80]}" só em {day}: {start}–{end} (o horário de sempre continua {f["start"]}–{f["end"]}).'
        elif scope == 'always':
            days = list(f['days']) if data.get('allDays') else [P.date(day).weekday()]
            _remember(p, f, days, start, end)
            _split(p, f, days, start, end)
            message = f'"{f["title"][:80]}" passa a ser {start}–{end} ' + ('em todos os dias dele.' if data.get('allDays') else 'nesse dia da semana.')
        else:
            raise ValueError('Escolha se a mudança vale só neste dia ou sempre.')
    if p.get('planMeta'):
        p['planMeta']['dirty'] = True
    P.audit(p, 'fixed_adjust', message)
    return P.validate(p)
