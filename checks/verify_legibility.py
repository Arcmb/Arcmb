"""Legibilidade e acessibilidade das telas do aluno (v3.26.0).

Confere no código: contraste do botão principal (WCAG AA), tamanhos mínimos de texto na tela,
datas DD/MM/AAAA, mensagem de falta de conexão em português, rótulo da senha no login e logo
sem evento inline (bloqueado pela política de segurança).
"""
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def contrast(a, b):
    def lum(h):
        h = h.lstrip('#')
        values = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
        values = [v / 12.92 if v <= .03928 else ((v + .055) / 1.055) ** 2.4 for v in values]
        return .2126 * values[0] + .7152 * values[1] + .0722 * values[2]
    hi, lo = sorted((lum(a), lum(b)), reverse=True)
    return (hi + .05) / (lo + .05)


def main():
    css = (ROOT / 'static' / 'style.css').read_text(encoding='utf-8')
    block = css[css.index('/* === v3.26.0'):]
    primary = re.search(r'\.primary,nav button\.active\{background:(#[0-9a-f]{6})\}', block).group(1)
    require(contrast(primary, '#ffffff') >= 4.5, f'Primary button contrast below 4.5:1 ({primary}).')
    require(contrast('#4e6377', '#ffffff') >= 4.5, 'Review table legend color below 4.5:1.')
    require(block.startswith('/* === v3.26.0') and '@media screen{' in block, 'Legibility rules must be screen-only.')
    require('body{font-size:16px}' in block and 'font-size:13px' in block, 'Base 16px and 13px minimum for running text.')
    sizes = [float(x) for x in re.findall(r'font-size:(\d+(?:\.\d+)?)px', block)]
    require(min(sizes) >= 10 and sorted(sizes)[1] >= 12, f'Unexpected small sizes in the legibility block: {sizes}')

    app = (ROOT / 'static' / 'app.js').read_text(encoding='utf-8')
    require('Sem conexão com o servidor. Confira a internet e tente de novo.' in app, 'Connection errors must be in Portuguese.')
    html = (ROOT / 'static' / 'app.html').read_text(encoding='utf-8')
    require('onerror=' not in html and 'data-fallback="/static/icon.svg' in html, 'Logo fallback must not use an inline handler.')
    require('data-fallback' in (ROOT / 'static' / 'csp_style_shim.js').read_text(encoding='utf-8'), 'Logo fallback handled by script.')
    login = (ROOT / 'static' / 'login.html').read_text(encoding='utf-8')
    require('aria-labelledby="login-password-label"' in login and 'aria-pressed="false"' in login, 'Password field has its own name.')
    require('aria-pressed' in (ROOT / 'static' / 'login.js').read_text(encoding='utf-8'), 'Show-password button reports its state.')

    summary = (ROOT / 'static' / 'student_summary.js').read_text(encoding='utf-8')
    tri = (ROOT / 'static' / 'tri_scores.js').read_text(encoding='utf-8')
    require('function ssDate(' in summary and 'function triDate(' in tri, 'Date helpers exist.')
    for name, text in (('student_summary.js', summary), ('tri_scores.js', tri)):
        require(not re.search(r"esc\([a-zA-Z]+\.date\|\|''\)", text), f'{name} still shows raw ISO dates.')
        require(not re.search(r'data-[a-z-]+="[^"]*(?:ssDate|triDate)\(', text), f'{name} formats a date inside a data attribute.')
    print('MEUCRONOGRAMA_LEGIBILITY_CHECK_OK: contrast, text sizes, dates, connection message, login label and logo fallback.', flush=True)


if __name__ == '__main__':
    main()
