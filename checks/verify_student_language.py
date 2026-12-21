"""Menu e linguagem das telas do aluno (v3.29.0).

Confere no código: menu do aluno em dois grupos e sem numeração (a gestão mantém o menu),
textos sem jargão no Quadro semanal, Revisões e Desempenho, ajustes das revisões recolhidos
e o guia rápido abrindo sozinho só no primeiro acesso.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def main():
    nav = (ROOT / 'static' / 'student_nav.js').read_text(encoding='utf-8')
    for marker in ['Meu dia a dia', 'Meu perfil', '.nav-number', "manages()", "'home','calendar','review-table'", "'routine','subjects'"]:
        require(marker in nav, f'Student menu marker missing: {marker}')
    html = (ROOT / 'static' / 'app.html').read_text(encoding='utf-8')
    require('/static/student_nav.js?v=' in html, 'Student menu script loaded.')
    require("'student_nav.js':'application/javascript; charset=utf-8'" in (ROOT / 'webapp.py').read_text(encoding='utf-8'), 'Script served.')

    app = (ROOT / 'static' / 'app.js').read_text(encoding='utf-8')
    require('heurística' not in app and 'não couberam nos seus horários livres' in app, 'Plain wording for pending blocks.')
    require('Seus estudos e revisões da semana.' in app and 'O recálculo preserva' not in app, 'Plain weekly board subtitle.')
    review = (ROOT / 'static' / 'review_table_page.js').read_text(encoding='utf-8')
    require('<details class="rt-start-card rt-settings"><summary>Ajustes: data de início das revisões</summary>' in review and '</details><div class="rt-panel-head">' in review,
            'Review start settings are collapsed under Ajustes.')
    for marker in ('Iniciar minhas revisões em', 'Aplicar e recalcular', 'Usar ciclo original'):
        require(marker in review, f'Review start setting kept: {marker}')
    require('posicionados somente nas datas' not in review, 'Plain review table subtitle.')
    selective = (ROOT / 'static' / 'selective.js').read_text(encoding='utf-8')
    require("manages()?'Importação seletiva" in selective and 'Seus simulados, acertos por área e evolução.' in selective, 'Student performance subtitle.')
    performance = (ROOT / 'static' / 'performance.js').read_text(encoding='utf-8')
    require('Campo vazio = não informado. Zero = nenhum acerto.' in performance and "manages()?'<div class=\"notice\">Vazio significa" in performance,
            'Short notice for students; managers keep the import notice.')
    guide = (ROOT / 'static' / 'use_guide.js').read_text(encoding='utf-8')
    require('firstDoneKey' in guide and "localStorage.getItem(firstDoneKey())!=='1'" in guide, 'Guide opens by itself only on first access.')
    require("localStorage.setItem(firstDoneKey(),'1')" in guide and 'removeItem(firstDoneKey())' in guide, 'First access flag is set and can be reset.')
    print('MEUCRONOGRAMA_STUDENT_LANGUAGE_CHECK_OK: grouped student menu, plain texts, collapsed review settings and first-access guide.', flush=True)


if __name__ == '__main__':
    main()
