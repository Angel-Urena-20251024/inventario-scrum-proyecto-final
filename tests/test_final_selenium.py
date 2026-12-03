"""30 escenarios de diez historias. Cada resultado depende de aserciones reales."""
import csv
import io
import time
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import Select
from selenium.webdriver.support import expected_conditions as EC
import app
from tests.test_selenium import SeleniumTests, scenario

# Las quince regresiones conservan sus aserciones y se vinculan al nuevo backlog.
for name in dir(SeleniumTests):
    method=getattr(SeleniumTests,name)
    if hasattr(method,'scenario'):
        n=int(method.scenario['id'][2:])
        method.scenario['story']=('HU01' if n<=3 else 'HU03' if n<=6 else 'HU07' if n<=9 else 'HU05' if n<=12 else 'HU06')


class FinalTests(SeleniumTests):
    def prepare(self,stock=10,minimum=5):
        self.seed('Cuaderno')
        with app.connection() as db:db.execute('UPDATE products SET stock=?,min_stock=?',(stock,minimum))
        self.driver.refresh();self.page.catalog();self.page.count(1)

    def movement(self,delta,reason='Compra de prueba'):
        self.page.rows()[0].find_element(By.CSS_SELECTOR,'.movement').click()
        self.page.fill('delta',delta);self.page.fill('reason',reason);self.page.click('movement-save')

    @scenario('CP16','HU02','Camino feliz','Cerrar sesión y volver al login','La sesión desaparece y el catálogo queda protegido.')
    def test_06_logout_happy(self):
        self.page.click('logout');self.page.element('login-submit')
        self.assertIsNone(self.driver.get_cookie('session'))

    @scenario('CP17','HU02','Negativa','Impedir acceso después de cerrar sesión','Volver al catálogo requiere autenticarse de nuevo.')
    def test_06_logout_negative(self):
        self.page.click('logout');self.page.element('login-submit')
        self.driver.get(self.base_url);self.page.element('login-submit');self.assertIn('/login',self.driver.current_url)

    @scenario('CP18','HU02','Límites','Rechazar una sesión justo vencida','El vencimiento impide consultar el catálogo.')
    def test_06_logout_boundary(self):
        token=self.driver.get_cookie('session')['value']
        with app.SESSION_LOCK:app.SESSIONS[token]=time.monotonic()-0.01
        self.driver.get(self.base_url);self.page.element('login-submit');self.assertIn('/login',self.driver.current_url)

    @scenario('CP19','HU04','Camino feliz','Listar y filtrar una categoría','La categoría seleccionada solo muestra sus productos.')
    def test_07_list_happy(self):
        self.seed('Cuaderno','Lámpara')
        with app.connection() as db:db.execute("UPDATE products SET category='Papelería' WHERE name='Cuaderno'")
        old=self.page.rows()[0];Select(self.page.element('category-filter')).select_by_visible_text('Papelería')
        self.page.wait.until(EC.staleness_of(old));self.page.count(1);self.assertEqual(self.page.names(),['Cuaderno'])

    @scenario('CP20','HU04','Negativa','Consultar inventario sin registros','Se muestra un estado vacío comprensible, sin filas falsas.')
    def test_07_list_negative(self):
        self.page.count(0);self.assertIn('Todavía no hay productos.',self.page.element('rows').text)

    @scenario('CP21','HU04','Límites','Conservar un único producto al recargar','Un producto permanece visible y persistido en SQLite.')
    def test_07_list_boundary(self):
        self.seed('Único');self.driver.refresh();self.page.catalog();self.page.count(1)
        self.assertEqual(self.page.names(),['Único']);self.assertEqual(len(self.stored()),1)

    @scenario('CP22','HU08','Camino feliz','Registrar entrada de existencias','Una entrada de dos unidades cambia diez a doce y queda en el historial.')
    def test_08_movement_happy(self):
        self.prepare();self.movement(2);self.page.message('Movimiento registrado correctamente.')
        self.assertEqual(self.stored()[0]['stock'],12)
        self.page.wait.until(EC.text_to_be_present_in_element((By.ID,'history'),'+2'))

    @scenario('CP23','HU08','Negativa','Rechazar una salida sin existencias suficientes','La salida de once unidades se rechaza y conserva diez.')
    def test_08_movement_negative(self):
        self.prepare();self.movement(-11,'Salida de prueba')
        self.page.message('fuera del rango permitido','movement-notice');self.assertEqual(self.stored()[0]['stock'],10)

    @scenario('CP24','HU08','Límites','Alcanzar un millón de unidades','La última unidad permitida se acepta sin superar el máximo.')
    def test_08_movement_boundary(self):
        self.prepare(stock=999999);self.movement(1)
        self.page.message('Movimiento registrado correctamente.');self.assertEqual(self.stored()[0]['stock'],1000000)

    @scenario('CP25','HU09','Camino feliz','Identificar productos por reponer','Un producto con tres unidades y mínimo cinco aparece en las alertas.')
    def test_09_low_happy(self):
        self.prepare(stock=3);old=self.page.rows()[0];self.page.click('low-stock')
        self.page.wait.until(EC.staleness_of(old));self.page.count(1);self.assertIn('Reponer',self.page.rows()[0].text)

    @scenario('CP26','HU09','Negativa','Mostrar ausencia de alertas','Las existencias superiores al mínimo no producen alertas falsas.')
    def test_09_low_negative(self):
        self.prepare(stock=6);self.page.click('low-stock');self.page.count(0)
        self.assertIn('No hay productos con existencias bajas.',self.page.element('rows').text)

    @scenario('CP27','HU09','Límites','Incluir igualdad con el mínimo','Cinco unidades con mínimo cinco requieren reposición.')
    def test_09_low_boundary(self):
        self.prepare(stock=5);old=self.page.rows()[0];self.page.click('low-stock')
        self.page.wait.until(EC.staleness_of(old));self.page.count(1);self.assertIn('Reponer',self.page.rows()[0].text)

    @scenario('CP28','HU10','Camino feliz','Exportar inventario a CSV','El CSV contiene encabezados y todos los productos vigentes.')
    def test_10_export_happy(self):
        self.seed('Cuaderno','Lápiz');self.page.click('export');self.page.message('Exportación generada: 2 productos.')
        rows=list(csv.reader(io.StringIO(self.page.element('export-preview').text)))
        self.assertEqual(len(rows),3);self.assertEqual(rows[0][1],'Producto')

    @scenario('CP29','HU10','Negativa','Rechazar exportación vacía','No se genera un archivo vacío presentado como inventario válido.')
    def test_10_export_negative(self):
        self.page.click('export');self.page.message('No hay productos para exportar.')
        self.assertFalse(self.driver.find_element(By.ID,'export-result').is_displayed())

    @scenario('CP30','HU10','Límites','Escapar comas, comillas y fórmulas en CSV','Conserva tildes y comillas y neutraliza nombres que parecen fórmulas.')
    def test_10_export_boundary(self):
        self.seed('Lápiz, "HB"','=SUM(1+1)');self.page.click('export');self.page.message('Exportación generada: 2 productos.')
        rows=list(csv.reader(io.StringIO(self.page.element('export-preview').text)))
        self.assertEqual(rows[1][1],'Lápiz, "HB"');self.assertEqual(rows[2][1],"'=SUM(1+1)")
