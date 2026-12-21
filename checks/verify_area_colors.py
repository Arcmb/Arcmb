"""Cores por área, agenda legível e "Quero revisar um conteúdo" (v3.37.0). Sem banco de dados."""
from pathlib import Path

import planner as P

ROOT = Path(__file__).resolve().parents[1]


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def refused(profile, data, needle):
    try:
        P.action(profile, 'review_request', data)
    except ValueError as error:
        require(needle in str(error), f'Unexpected message: {error}')
        return
    raise AssertionError(f'Expected refusal containing: {needle}')


def main():
    today, tomorrow = P.today(), P.add(P.today(), 1)
    p = P.default_profile('Ana', 'x')
    P.validate(p)
    p = P.action(p, 'week_agenda', {'entries': [{'day': d, 'start': '08:00', 'end': '22:00', 'kind': 'free'} for d in range(7)]})
    p = P.action(p, 'review_request', {'discipline': 'Química', 'title': 'Equilíbrio químico', 'date': today})
    item = p['contents'][0]
    require(item['status'] == 'studied' and item['nextDue'] == today and item['sourceType'] == 'student_request', f'Review created: {item}')
    require([s['name'] for s in p['subjects'] if s['kind'] == 'study'] == ['Química'], 'A missing discipline is created.')
    p = P.action(p, 'review_request', {'discipline': 'quimica', 'title': 'EQUILIBRIO QUIMICO', 'date': tomorrow})
    require(len(p['contents']) == 1 and p['contents'][0]['nextDue'] == tomorrow, 'Asking again moves the review instead of duplicating it.')
    week = P.generate(p, P.week(tomorrow))
    require(any(x['kind'] == 'review' and 'Equilíbrio químico' in x['title'] for x in week['sessions']), 'The review goes to the weekly board.')
    refused(p, {'discipline': '', 'title': 'x'}, 'Informe a disciplina')
    refused(p, {'discipline': 'Química', 'title': 'x', 'date': P.add(today, -1)}, 'data futura')
    refused(p, {'discipline': 'Química', 'title': 'x', 'date': P.add(today, 91)}, '90 dias')

    colors = (ROOT / 'static' / 'discipline_colors.js').read_text(encoding='utf-8')
    for marker in ("label:'Linguagens',tones:['#cfe3f8'", "label:'Ciências Humanas',tones:['#cdeac9'", "label:'Ciências da Natureza',tones:['#f9edc0'",
                   "label:'Matemática',tones:['#f8cbcb'", 'function chosenColor(subject)', 'globalThis.qiAreaColor', 'discipline-area'):
        require(marker in colors, f'Area color marker missing: {marker}')
    require(colors.index('/educacao fisica') < colors.index('/fisic|quimic'), 'Educação Física is Linguagens, not Natureza.')
    agenda = (ROOT / 'static' / 'onboarding_agenda.js').read_text(encoding='utf-8')
    for marker in ('window.qiAreaColor(subject,teacher)', '<span class="lc">Linguagens</span>', '<span class="mt">Matemática</span>', 'ag-prof'):
        require(marker in agenda, f'Agenda marker missing: {marker}')
    css = (ROOT / 'static' / 'qi_extras.css').read_text(encoding='utf-8')
    require('--ag-hour:84px' in css and 'button.ag-entry{gap:0;' in css, 'Agenda rows are tall enough for the text.')
    routine = (ROOT / 'static' / 'routine_page.js').read_text(encoding='utf-8')
    for marker in ('grid-event free-time cont', 'Quero revisar um conteúdo', "op:'review_request'"):
        require(marker in routine, f'Routine page marker missing: {marker}')
    print('MEUCRONOGRAMA_AREA_COLORS_CHECK_OK: colors by knowledge area, readable agenda and reviews requested by the student.', flush=True)


if __name__ == '__main__':
    main()
