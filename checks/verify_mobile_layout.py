"""Telas do aluno no celular (v3.28.0).

Confere no código: Quadro semanal em lista com dias livres compactos e o dia de hoje marcado,
tabelas em cartões no celular (sem mexer em grades e matrizes), alvos de toque de 44px e a
legenda de cores depois da semana.
"""
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def main():
    js = (ROOT / 'static' / 'mobile_layout.js').read_text(encoding='utf-8')
    for marker in ['is-empty', 'is-today', 'Hoje', '· livre', 'stack-table', 'data-label', '.rt-matrix', '.week-grid',
                   'discipline-color-legend', 'calendar-empty', 'MutationObserver']:
        require(marker in js, f'Mobile layout marker missing: {marker}')
    css = (ROOT / 'static' / 'style.css').read_text(encoding='utf-8')
    block = css[css.index('/* === v3.28.0'):]
    phone = block[block.index('@media (max-width:760px){'):]
    require('min-height:44px' in phone, 'Touch targets of 44px on phones.')
    require(re.search(r'input\[type=checkbox\][^{]*\{width:22px;height:22px', phone), 'Larger checkboxes on phones.')
    require('table.stack-table td::before{content:attr(data-label)' in phone, 'Tables become cards on phones.')
    require('.agenda-day .time small{display:none}' in block and '.time small{display:block' in block, 'Time and date no longer run together.')
    html = (ROOT / 'static' / 'app.html').read_text(encoding='utf-8')
    require('/static/mobile_layout.js?v=' in html and html.index('mobile_layout.js') > html.index('today_home.js'), 'Script loaded last.')
    require("'mobile_layout.js':'application/javascript; charset=utf-8'" in (ROOT / 'webapp.py').read_text(encoding='utf-8'), 'Script served.')
    require("mode=innerWidth<760?'list':'grid'" in (ROOT / 'static' / 'app.js').read_text(encoding='utf-8'), 'Phones open the weekly board as a list.')
    print('MEUCRONOGRAMA_MOBILE_LAYOUT_CHECK_OK: weekly list, stacked tables, 44px targets and color legend placement.', flush=True)


if __name__ == '__main__':
    main()
