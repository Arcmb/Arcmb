"""Visão geral do aluno abre pelo bloco "Hoje" (v3.27.0).

Confere no código: o bloco Hoje (passos para montar a semana ou os blocos do dia), o cartão de
boas-vindas e os contadores zerados fora da tela, o foco de estudos recolhido depois do Hoje, a
orientação no Quadro semanal vazio e o carregamento do script.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def main():
    js = (ROOT / 'static' / 'today_home.js').read_text(encoding='utf-8')
    for marker in ['Vamos montar sua semana', 'Informe seus horários livres', 'Cadastre suas disciplinas', 'Gere sua semana',
                   "'feedback'", 'revisão(ões)', 'Nenhum estudo planejado para hoje.', 'Próximo:', 'Esta semana ainda está vazia',
                   'managementDashboardAllowed', 'card hero', 'class="stats"', "acts['today-go']"]:
        require(marker in js, f'Today block marker missing: {marker}')
    motor = (ROOT / 'static' / 'motor_profiles.js').read_text(encoding='utf-8')
    require('<details class="card mp-card"' in motor and '</details>`;' in motor, 'Study focus card is collapsible.')
    require("querySelector('.today-card')" in motor, 'Study focus card goes after the Today block.')
    require('escolhido pelo motor' not in motor and 'sugerido pelo sistema' in motor, 'Plain wording for the automatic focus.')
    html = (ROOT / 'static' / 'app.html').read_text(encoding='utf-8')
    require('/static/today_home.js?v=' in html and html.index('today_home.js') > html.index('student_summary.js'), 'Script loaded after the summary.')
    require("'today_home.js':'application/javascript; charset=utf-8'" in (ROOT / 'webapp.py').read_text(encoding='utf-8'), 'Script served.')
    css = (ROOT / 'static' / 'style.css').read_text(encoding='utf-8')
    require('.today-card' in css and '.calendar-empty' in css and '.today-card .primary' in css, 'Today styles present.')
    print('MEUCRONOGRAMA_TODAY_HOME_CHECK_OK: student home opens with Today, setup steps, collapsed focus and empty-week guidance.', flush=True)


if __name__ == '__main__':
    main()
