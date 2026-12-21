"""Agenda semanal no primeiro acesso e em "Editar horários" (v3.33.0).

Blocos livres viram a disponibilidade; compromissos e escola viram horários fixos semanais;
sobreposições são recusadas; salvar de novo substitui os blocos da agenda. Sem banco de dados.
"""
from pathlib import Path

import planner as P

ROOT = Path(__file__).resolve().parents[1]


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def main():
    p = P.default_profile('Ana', 'x')
    P.validate(p)
    lessons = [{'day': d, 'start': s, 'end': e, 'kind': 'busy', 'school': True, 'activity': a, 'break': b}
               for d in range(5) for (s, e, a, b) in [('07:00', '07:40', 'Matemática', False), ('07:40', '08:20', 'Português', False),
                                                      ('10:00', '10:30', 'Intervalo', True), ('10:30', '11:10', 'Física', False)]]
    entries = lessons + [{'day': 0, 'start': '13:15', 'end': '13:45', 'kind': 'busy', 'activity': 'Inglês'},
                         {'day': 0, 'start': '13:45', 'end': '14:00', 'kind': 'free', 'activity': ''}]
    config = {'mode': 'all', 'groups': [{'days': [0, 1, 2, 3, 4], 'start': '07:00', 'end': '13:00', 'breakStart': '10:00',
                                         'breakEnd': '10:30', 'duration': 40}],
              'roster': [{'name': 'Matemática', 'teachers': [{'name': '', 'front': ''}, {'name': 'Ana', 'front': ''}]}]}
    r = P.action(p, 'week_agenda', {'entries': entries, 'schoolConfig': config, 'settings': {'preferred': 'noite'}})
    free = sum(P.minute(x['end']) - P.minute(x['start']) for a in r['availability'] for x in a['ranges'])
    require(free == 15, f'Only the 13:45-14:00 free block counts: {free} min.')
    require(r['availability'][0]['status'] == 'available' and r['availability'][1]['status'] == 'unavailable', 'Days without free blocks are unavailable.')
    titles = sorted((f['title'], f['category']) for f in r['fixed'])
    require(('Inglês', 'Agenda') in titles and ('Escola', 'Escola') in titles, f'Commitments and school become fixed items: {titles}')
    require(all(f['anchor'] == P.week(P.today()) for f in r['fixed']), 'Agenda items count from the start of the current week.')
    require(r['settings']['weekAgenda']['schoolConfig']['roster'][0]['teachers'][1]['name'] == 'Ana', 'School roster is kept for editing.')
    require(r['settings']['preferred'] == 'noite', 'Allowed settings are saved.')
    try:
        P.action(p, 'week_agenda', {'entries': [{'day': 0, 'start': '10:00', 'end': '11:00', 'kind': 'free'},
                                                {'day': 0, 'start': '10:30', 'end': '12:00', 'kind': 'busy', 'activity': 'x'}]})
    except ValueError as error:
        require('sobrepostos' in str(error), str(error))
    else:
        raise AssertionError('Overlapping blocks must be refused.')
    again = P.action(r, 'week_agenda', {'entries': [{'day': 1, 'start': '19:00', 'end': '21:00', 'kind': 'free'}]})
    require(not [f for f in again['fixed'] if f['category'] in ('Agenda', 'Escola')], 'Saving again replaces the agenda fixed items.')

    js = (ROOT / 'static' / 'onboarding_agenda.js').read_text(encoding='utf-8')
    for marker in ('openIntervals', 'makeLessons', 'colorLesson', 'Cadastrar horário escolar', 'Mesmo horário de segunda a sexta',
                   'Dias específicos', 'Livre para estudo', 'Conferir horários', 'Já existe um bloco nesse intervalo', "op:'week_agenda'",
                   'openStandalone', 'Salvar horários', 'loadCalendar', "stopPropagation"):
        require(marker in js, f'Agenda marker missing: {marker}')
    require('window.render();' in js.split('async function saveStandalone()')[1].split('window.qiAgenda.openStandalone')[0],
            'Saving the hours redraws the whole page, not only the agenda.')
    require('style="' not in js and "style='" not in js, 'No inline style attributes (CSP).')
    web = (ROOT / 'webapp.py').read_text(encoding='utf-8')
    require("'onboarding_agenda.js':'application/javascript; charset=utf-8'" in web, 'Agenda script is served.')
    html = (ROOT / 'static' / 'app.html').read_text(encoding='utf-8')
    require(html.index('/static/onboarding_agenda.js?v=') < html.index('/static/onboarding.js?v='), 'Agenda loads before onboarding.')
    print('MEUCRONOGRAMA_WEEK_AGENDA_CHECK_OK: free blocks become availability, commitments and school become fixed items.', flush=True)


if __name__ == '__main__':
    main()
