"""Capa dos modelos de relatório (v3.32.0).

Antes, imagem acima de 600 KB era recusada sem aviso e o modelo era salvo sem capa; links externos
eram aceitos, mas a política de segurança impede que apareçam. Agora a imagem é reduzida no
navegador e salva na hora, e o servidor aceita só imagem enviada. Sempre num SQLite temporário.
"""
from pathlib import Path
import tempfile

import model_data as MODEL
from webapp import App

ROOT = Path(__file__).resolve().parents[1]


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def main():
    with tempfile.TemporaryDirectory() as tmp:
        app = App({'LOCAL_TEST': '1', 'LOCAL_DB': str(Path(tmp) / 'cover.sqlite3'), 'MASTER_USERNAME': 'arcmb',
                   'MASTER_PASSWORD': 'MasterTest991!', 'SECRET_KEY': 'x' * 48, 'ALLOWED_HOSTS': 'testserver'})
        app.db.initialize(app.owner, 'MasterTest991!', '')
        with app.db.connection(write=True) as c:
            MODEL._reports_ensure(app, c)
            master = dict(app.db.execute(c, "SELECT * FROM hmay_users WHERE username='arcmb'").fetchone())
            app.db.execute(c, "INSERT INTO hmay_report_types(id,name,sort_order,active,created_at,updated_at) VALUES ('t','Simulado',0,1,'x','x')")
            app.db.execute(c, "INSERT INTO hmay_report_models(id,type_id,activity,applied_on,title,created_at,updated_at) VALUES ('m','t','A','','A','x','x')")
            cover = lambda: app.db.execute(c, "SELECT cover FROM hmay_report_models WHERE id='m'").fetchone()['cover']
            try:
                MODEL._reports_save_model(app, c, master, {'id': 'm', 'title': 'A', 'cover': 'https://exemplo.com/capa.jpg'})
            except ValueError as error:
                require('Escolher imagem' in str(error), str(error))
            else:
                raise AssertionError('External links must be refused: they never show to students.')
            MODEL._reports_save_model(app, c, master, {'id': 'm', 'title': 'A', 'cover': 'data:image/jpeg;base64,' + 'A' * 300000})
            require(cover().startswith('data:image/jpeg;base64,'), 'A reduced image (about 225 KB) is saved.')
            MODEL._reports_save_model(app, c, master, {'id': 'm', 'title': 'A', 'cover': ''})
            require(cover() == '', 'The cover can be removed.')

    js = (ROOT / 'static' / 'student_summary.js').read_text(encoding='utf-8')
    for marker in ('reportCoverResize', 'createImageBitmap', "toDataURL('image/jpeg'", '600/w,800/h', 'Capa salva.', 'Escolher imagem',
                   'report-cover-remove', "toast(err.message||'Não foi possível salvar a capa.',true)"):
        require(marker in js, f'Cover UI marker missing: {marker}')
    require("file.size>600000" not in js, 'Large images are reduced instead of silently refused.')
    require('placeholder="URL da capa' not in js, 'The external link field is gone.')
    print('MEUCRONOGRAMA_REPORT_COVER_CHECK_OK: covers are reduced in the browser, saved right away and shown to students.', flush=True)


if __name__ == '__main__':
    main()
