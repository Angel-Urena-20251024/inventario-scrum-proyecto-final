"""Ejecuta Selenium y genera evidencias reales, incluso cuando hay fallos."""
from __future__ import annotations

import argparse
import base64
from datetime import datetime, timezone
import html
import json
from pathlib import Path
import platform
import sys
import time
import unittest

import selenium
from tests.test_final_selenium import FinalTests as SeleniumTests

ROOT = Path(__file__).resolve().parent


class EvidenceResult(unittest.TextTestResult):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.records = []
        self.run_dir = None
        self.started = {}
        self.environment = {}

    def startTest(self, test):
        self.started[test.id()] = time.perf_counter()
        meta = getattr(getattr(test, test._testMethodName), 'scenario', {})
        self.stream.writeln(f"\n{meta.get('id', '')} · {meta.get('title', test.id())}")
        super().startTest(test)

    def evidence(self, test, status, detail=''):
        meta = getattr(getattr(test, getattr(test, '_testMethodName', ''), None), 'scenario', {})
        record = {**meta, 'test': test.id(), 'status': status, 'detail': detail,
                  'seconds': round(time.perf_counter() - self.started.get(test.id(), time.perf_counter()), 3),
                  'screenshot': None, 'screenshot_error': None}
        screenshot_bytes = getattr(test, 'screenshot_bytes', None)
        if screenshot_bytes:
            try:
                screenshot = self.run_dir / 'capturas' / f"{meta.get('id', 'error')}.png"
                screenshot.parent.mkdir(parents=True, exist_ok=True)
                screenshot.write_bytes(screenshot_bytes)
                record['screenshot'] = screenshot.relative_to(self.run_dir).as_posix()
                self.environment.update(getattr(test, 'browser_info', {}))
            except Exception as error:
                record['screenshot_error'] = str(error)
        else:
            record['screenshot_error'] = getattr(test, 'screenshot_error', 'El navegador no llegó a estar disponible.')
        self.records.append(record)

    def addSuccess(self, test):
        self.evidence(test, 'APROBADO')
        super().addSuccess(test)

    def addFailure(self, test, err):
        self.evidence(test, 'FALLÓ', self._exc_info_to_string(err, test))
        super().addFailure(test, err)

    def addError(self, test, err):
        self.evidence(test, 'ERROR', self._exc_info_to_string(err, test))
        super().addError(test, err)

    def addSkip(self, test, reason):
        self.evidence(test, 'OMITIDO', reason)
        super().addSkip(test, reason)


def report(result, run_dir, started):
    environment = {'python': platform.python_version(), 'sistema': platform.platform(),
                   'selenium': selenium.__version__, 'modo': 'visible' if SeleniumTests.visible else 'sin ventana',
                   **result.environment}
    approved = sum(item['status'] == 'APROBADO' for item in result.records)
    payload = dict(started=started.isoformat(), finished=datetime.now(timezone.utc).isoformat(),
                   environment=environment, total=result.testsRun, approved=approved,
                   failures=len(result.failures), errors=len(result.errors), skipped=len(result.skipped),
                   scenarios=result.records)
    (run_dir / 'resultados.json').write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding='utf-8')
    escape = lambda text: html.escape(str(text))
    cards = []
    for item in sorted(result.records, key=lambda row: row.get('id', '')):
        capture = '<p>No se obtuvo una captura.</p>'
        if item['screenshot']:
            image = base64.b64encode((run_dir / item['screenshot']).read_bytes()).decode()
            capture = f'<img loading="lazy" alt="Captura automática {escape(item.get("id"))}" src="data:image/png;base64,{image}">'
        detail = f'<pre>{escape(item["detail"])}</pre>' if item['detail'] else ''
        cards.append(f'''<article data-status="{escape(item['status'])}"><h2>{escape(item.get('id',''))} · {escape(item.get('title',item['test']))}</h2>
<p class="meta">{escape(item.get('story',''))} · {escape(item.get('kind',''))} · {item['seconds']:.2f} s</p>
<p class="badge {'pass' if item['status']=='APROBADO' else 'fail'}">{escape(item['status'])}</p>
<p><strong>Resultado esperado:</strong> {escape(item.get('expected',''))}</p>{detail}
<details><summary>Ver captura automática del escenario</summary>{capture}</details></article>''')
    document = f'''<!doctype html><html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Resultados Selenium · Proyecto final</title>
<style>body{{font:16px system-ui;line-height:1.5;margin:0;background:#f3f6f2;color:#17302a}}main{{max-width:1060px;margin:36px auto;padding:0 24px}}h1{{font-size:32px}}h2{{font-size:20px}}article,header{{background:white;border:1px solid #dbe3dc;border-radius:12px;padding:24px;margin:18px 0}}img{{display:block;width:100%;height:auto;margin-top:16px}}.meta{{color:#61716b}}.badge{{display:inline-block;padding:4px 12px;border-radius:20px;font-weight:700}}.pass{{background:#dcf3e3;color:#185334}}.fail{{background:#ffe1e1;color:#922}}pre{{white-space:pre-wrap;overflow-wrap:anywhere}}summary{{cursor:pointer}}select{{font:inherit;padding:8px}}@media print{{details:not([open]) img{{display:block}}article{{break-inside:avoid}}}}</style></head>
<body><main><header><p>Ángel Javier Ureña Valenzuela · 2025-1024 · Programación III · Proyecto final</p><h1>Pruebas automatizadas del catálogo</h1>
<p><strong>{approved} aprobados de {result.testsRun}</strong> · {len(result.failures)} fallos · {len(result.errors)} errores · {len(result.skipped)} omitidos</p>
<p>Inicio UTC: {escape(payload['started'])}<br>Fin UTC: {escape(payload['finished'])}</p>
<p class="meta">{' · '.join(escape(f'{k}: {v}') for k,v in environment.items())}</p>
<p>Los datos se preparan en una base temporal. Cada escenario utiliza una sesión nueva del navegador. Las capturas se toman automáticamente al terminar cada escenario.</p></header>
<label for="filter">Mostrar: </label><select id="filter"><option value="">Todos</option><option>APROBADO</option><option>FALLÓ</option><option>ERROR</option><option>OMITIDO</option></select>
{''.join(cards)}<footer><p>Evidencias generadas por Selenium WebDriver y unittest. Proyecto académico individual.</p></footer></main>
<script>document.getElementById('filter').onchange=function(){{for(const item of document.querySelectorAll('article'))item.hidden=!!this.value&&item.dataset.status!==this.value;}};</script></body></html>'''
    (run_dir / 'reporte.html').write_text(document, encoding='utf-8')
    (ROOT / 'reports' / 'index.html').write_text(document, encoding='utf-8')
    print(f'\nReporte HTML: {run_dir / "reporte.html"}')
    print(f'Capturas: {run_dir / "capturas"}')
    return payload


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--visible', action='store_true', help='Mostrar el navegador para grabar el video.')
    parser.add_argument('--pausa', type=float, default=0, help='Segundos al finalizar cada escenario, solo para facilitar la lectura en el video.')
    parser.add_argument('--caso', help='Ejecutar un escenario por su ID, por ejemplo CP04.')
    args = parser.parse_args()
    if args.pausa < 0 or args.pausa > 10:
        parser.error('--pausa debe estar entre 0 y 10 segundos.')
    SeleniumTests.visible = args.visible
    SeleniumTests.pause = args.pausa
    started = datetime.now(timezone.utc)
    run_dir = ROOT / 'reports' / started.strftime('%Y%m%dT%H%M%S%fZ')
    run_dir.mkdir(parents=True)
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(SeleniumTests)
    if args.caso:
        cases = [test for test in suite if getattr(getattr(test, test._testMethodName), 'scenario', {}).get('id') == args.caso.upper()]
        if not cases:
            parser.error('No existe ese caso. Usa CP01 a CP15.')
        suite = unittest.TestSuite(cases)
    class Runner(unittest.TextTestRunner):
        resultclass = EvidenceResult
        def _makeResult(self):
            result = super()._makeResult()
            result.run_dir = run_dir
            return result
    result = Runner(verbosity=2).run(suite)
    payload = report(result, run_dir, started)
    complete = (result.testsRun > 0 and len(payload['scenarios']) == result.testsRun
                and all(item['screenshot'] for item in payload['scenarios']))
    return 0 if result.wasSuccessful() and complete and not result.skipped else 1


if __name__ == '__main__':
    sys.exit(main())
