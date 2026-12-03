
"""15 escenarios de UI: cinco historias, tres tipos de prueba por historia."""
from __future__ import annotations

import os
from pathlib import Path
import tempfile
import threading
import time
import unittest

from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC

import app
from tests.pages import CatalogPage


def scenario(ident, story, kind, title, expected):
    def decorate(method):
        method.scenario = dict(
            id=ident, story=story, kind=kind,
            title=title, expected=expected
        )
        return method
    return decorate


class SeleniumTests(unittest.TestCase):
    visible = False
    pause = 0

    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(prefix='catalogo-selenium-')
        cls.original_db = app.DB
        app.DB = Path(cls.temp.name) / 'test.db'
        app.initialize()
        cls.server = app.ThreadingHTTPServer(('127.0.0.1', 0), app.Handler)
        cls.server.daemon_threads = True
        cls.base_url = f'http://127.0.0.1:{cls.server.server_port}'
        cls.thread = threading.Thread(
            target=cls.server.serve_forever, daemon=True
        )
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=5)
        app.DB = cls.original_db
        cls.temp.cleanup()

    def setUp(self):
        self.driver = None

        with app.connection() as db:
            db.execute('DELETE FROM products')

        with app.SESSION_LOCK:
            app.SESSIONS.clear()

        options = webdriver.ChromeOptions()
        options.add_argument('--window-size=1440,1100')
        options.add_argument('--disable-search-engine-choice-screen')
        options.add_argument('--no-first-run')
        options.add_argument('--disable-dev-shm-usage')
        options.add_experimental_option('prefs', {
            'credentials_enable_service': False,
            'profile.password_manager_enabled': False,
            'download.default_directory': str(Path(self.temp.name) / 'downloads'),
            'download.prompt_for_download': False
        })

        if not self.visible:
            options.add_argument('--headless=new')

        if os.environ.get('CHROME_BINARY'):
            options.binary_location = os.environ['CHROME_BINARY']
        else:
            options.browser_version = 'stable'

        service = (
            Service(executable_path=os.environ['CHROMEDRIVER'])
            if os.environ.get('CHROMEDRIVER')
            else Service()
        )

        self.driver = webdriver.Chrome(
            options=options, service=service
        )

        self.addCleanup(self.driver.quit)
        self.addCleanup(self.capture_evidence)
        self.driver.set_window_size(1440, 1100)
        self.page = CatalogPage(self.driver, self.base_url)

        if not self._testMethodName.startswith('test_01_'):
            self.page.login()
            self.page.catalog()

    def capture_evidence(self):
        try:
            self.screenshot_bytes = self.driver.get_screenshot_as_png()
            self.browser_info = dict(
                browser=self.driver.capabilities.get('browserName'),
                browser_version=self.driver.capabilities.get('browserVersion')
            )
        except Exception as error:
            self.screenshot_error = str(error)

        if self.pause:
            time.sleep(self.pause)

    def seed(self, *names):
        with app.connection() as db:
            db.executemany(
                'INSERT INTO products(name,price_cents,stock) VALUES(?,15025,10)',
                [(name,) for name in names]
            )

        self.driver.get(self.base_url)
        self.page.catalog()
        self.page.count(len(names))

    def stored(self):
        with app.connection() as db:
            return [
                dict(row) for row in
                db.execute('SELECT * FROM products ORDER BY id')
            ]

    @scenario(
        'CP01', 'HU01', 'Camino feliz',
        'Acceder con credenciales válidas',
        'Se abre el catálogo, la sesión persiste al recargar y cerrar sesión devuelve al login.'
    )
    def test_01_login_feliz(self):
        self.page.login()
        self.page.catalog()
        self.assertIsNotNone(self.driver.get_cookie('session'))
        self.driver.refresh()
        self.page.catalog()
        self.page.click('logout')
        self.page.element('login-submit')
        self.assertIsNone(self.driver.get_cookie('session'))
        self.page.login()
        self.page.catalog()

    @scenario(
        'CP02', 'HU01', 'Negativa',
        'Rechazar una contraseña incorrecta',
        'Se informa el error, permanece el login y no se crea una sesión.'
    )
    def test_01_login_negativo(self):
        self.page.login(password='Incorrecta2026!')
        self.page.message(
            'Usuario o contraseña incorrectos.', 'login-notice'
        )
        self.assertIn('/login', self.driver.current_url)
        self.assertIsNone(self.driver.get_cookie('session'))

    @scenario(
        'CP03', 'HU01', 'Límites',
        'Contraseña de siete caracteres frente al mínimo de ocho',
        'Se rechaza la contraseña de siete caracteres y no se permite acceder sin sesión.'
    )
    def test_01_login_limites(self):
        self.driver.get(self.base_url)
        self.page.element('login-submit')
        self.assertIn('/login', self.driver.current_url)
        self.page.login(password='Abc123!')
        self.page.message(
            'La contraseña debe tener entre 8 y 64 caracteres.',
            'login-notice'
        )
        self.assertIsNone(self.driver.get_cookie('session'))

    @scenario(
        'CP04', 'HU02', 'Camino feliz',
        'Crear un producto válido',
        'Cuaderno se registra con RD$150.25 y diez unidades; permanece al recargar.'
    )
    def test_02_crear_feliz(self):
        self.page.form('Cuaderno', '150.25', 10)
        self.page.message('Producto guardado correctamente.')
        self.page.count(1)
        self.assertEqual(self.page.names(), ['Cuaderno'])
        self.driver.refresh()
        self.page.catalog()
        self.page.count(1)
        self.assertEqual(self.stored()[0]['price_cents'], 15025)
        self.assertEqual(self.stored()[0]['stock'], 10)

    @scenario(
        'CP05', 'HU02', 'Negativa',
        'Rechazar un precio negativo al crear',
        'Aparece el error de precio y no se incorpora ningún registro.'
    )
    def test_02_crear_negativo(self):
        self.page.form('Cuaderno', '-1', 10)
        self.page.message('El precio debe estar entre 0 y 9999999')
        self.assertEqual(self.stored(), [])
        self.assertEqual(self.page.names(), [])

    @scenario(
        'CP06', 'HU02', 'Límites',
        'Crear con los máximos permitidos',
        'Acepta nombre de 100 caracteres, precio 9999999 y existencias 1000000; no admite un carácter 101.'
    )
    def test_02_crear_limites(self):
        name = 'Producto ' + 'X' * 91
        self.assertEqual(len(name), 100)
        self.page.fill('name', name + 'Z')
        self.assertEqual(
            self.page.element('name').get_attribute('value'), name
        )
        self.page.fill('price', '9999999')
        self.page.fill('stock', 1000000)
        self.page.click('save')
        self.page.message('Producto guardado correctamente.')
        self.page.count(1)

        record = self.stored()[0]

        self.assertEqual(
            (record['name'], record['price_cents'], record['stock']),
            (name, 999999900, 1000000)
        )

    @scenario(
        'CP07', 'HU03', 'Camino feliz',
        'Consultar y buscar por nombre con tildes',
        'LÁPIZ encuentra Lápiz; Todos vuelve a mostrar los dos productos.'
    )
    def test_03_consultar_feliz(self):
        self.seed('Cuaderno', 'Lápiz')
        self.page.search('LÁPIZ')
        self.page.count(1)
        self.assertEqual(self.page.names(), ['Lápiz'])
        self.page.click('all')
        self.page.count(2)
        self.assertCountEqual(
            self.page.names(), ['Cuaderno', 'Lápiz']
        )

    @scenario(
        'CP08', 'HU03', 'Negativa',
        'Buscar un nombre inexistente',
        'Se muestran cero coincidencias y se conservan los dos registros originales.'
    )
    def test_03_consultar_negativo(self):
        self.seed('Cuaderno', 'Lápiz')
        self.page.search('Producto inexistente')
        self.page.count(0)
        self.page.wait.until(
            EC.text_to_be_present_in_element(
                (By.ID, 'rows'),
                'No hay productos que coincidan.'
            )
        )
        self.assertEqual(len(self.stored()), 2)

    @scenario(
        'CP09', 'HU03', 'Límites',
        'Buscar un nombre de cien caracteres',
        'Acepta la consulta de 100 caracteres, impide el carácter 101 y encuentra el nombre completo.'
    )
    def test_03_consultar_limites(self):
        name = 'Limite ' + 'A' * 93
        self.seed(name)
        self.page.fill('query', name + 'Z')

        self.assertEqual(
            self.page.element('query').get_attribute('value'), name
        )

        old_row = self.page.rows()[0]
        self.page.click('search-submit')

        self.page.wait.until(EC.staleness_of(old_row))
        self.page.count(1)
        self.assertEqual(self.page.names(), [name])

    @scenario(
        'CP10', 'HU04', 'Camino feliz',
        'Editar precio y existencias',
        'El registro conserva su identificador y pasa a RD$175.50 y ocho unidades.'
    )
    def test_04_editar_feliz(self):
        self.seed('Cuaderno')
        ident = self.stored()[0]['id']
        self.page.edit('Cuaderno')
        self.page.form('Cuaderno', '175.50', 8)
        self.page.message('Producto actualizado correctamente.')
        self.assertEqual(len(self.stored()), 1)

        record = self.stored()[0]

        self.assertEqual(
            (record['id'], record['price_cents'], record['stock']),
            (ident, 17550, 8)
        )

        self.assertIn('175.50', self.page.rows()[0].text)

    @scenario(
        'CP11', 'HU04', 'Negativa',
        'Rechazar un precio con tres decimales al editar',
        'Se informa el error y se conservan RD$150.25 y diez unidades.'
    )
    def test_04_editar_negativo(self):
        self.seed('Cuaderno')
        self.page.edit('Cuaderno')
        self.page.form('Cuaderno', '1.123', 8)
        self.page.message('como máximo dos decimales.')

        self.assertEqual(
            (self.stored()[0]['price_cents'], self.stored()[0]['stock']),
            (15025, 10)
        )

        self.assertIn('150.25', self.page.rows()[0].text)

    @scenario(
        'CP12', 'HU04', 'Límites',
        'Editar con los mínimos permitidos',
        'Acepta un nombre de un carácter, precio cero y existencias cero.'
    )
    def test_04_editar_limites(self):
        self.seed('Cuaderno')
        self.page.edit('Cuaderno')
        self.page.form('A', '0', 0)
        self.page.message('Producto actualizado correctamente.')
        self.assertEqual(self.page.names(), ['A'])

        record = self.stored()[0]

        self.assertEqual(
            (record['name'], record['price_cents'], record['stock']),
            ('A', 0, 0)
        )

    @scenario(
        'CP13', 'HU05', 'Camino feliz',
        'Confirmar la eliminación de un producto',
        'Se elimina Cuaderno y se conserva el otro producto.'
    )
    def test_05_eliminar_feliz(self):
        self.seed('Cuaderno', 'Lápiz')
        self.page.delete('Cuaderno')
        self.page.count(1)
        self.assertEqual(self.page.names(), ['Lápiz'])
        self.assertEqual(
            [row['name'] for row in self.stored()], ['Lápiz']
        )

    @scenario(
        'CP14', 'HU05', 'Negativa',
        'Cancelar una eliminación solicitada',
        'La eliminación se cancela y el producto permanece sin cambios.'
    )
    def test_05_eliminar_negativo(self):
        self.seed('Cuaderno')
        before = self.stored()
        self.page.delete('Cuaderno', confirm=False)
        self.assertEqual(self.page.names(), ['Cuaderno'])
        self.assertEqual(self.stored(), before)

    @scenario(
        'CP15', 'HU05', 'Límites',
        'Eliminar el último producto',
        'El listado queda vacío, el contador muestra cero y la pantalla permite crear otro producto.'
    )
    def test_05_eliminar_limites(self):
        self.seed('Último producto')
        self.page.delete('Último producto')
        self.page.count(0)

        self.page.wait.until(
            EC.text_to_be_present_in_element(
                (By.ID, 'rows'), 'Todavía no hay productos.'
            )
        )

        self.assertEqual(self.page.element('count').text, '0 productos')
        self.assertEqual(self.stored(), [])
        self.assertTrue(self.page.element('save').is_enabled())
