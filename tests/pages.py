"""Interacciones de Selenium. Las esperas dependen del estado visible de la página."""
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait


class CatalogPage:
    def __init__(self, driver, base_url):
        self.driver = driver
        self.base_url = base_url
        self.wait = WebDriverWait(driver, 10)

    def element(self, ident):
        return self.wait.until(EC.visibility_of_element_located((By.ID, ident)))

    def fill(self, ident, value):
        element = self.element(ident)
        element.clear()
        element.send_keys(str(value))

    def click(self, ident):
        self.wait.until(EC.element_to_be_clickable((By.ID, ident))).click()

    def login(self, username='admin', password='Catalogo2026!'):
        self.driver.get(self.base_url + '/login')
        self.fill('username', username)
        self.fill('password', password)
        self.click('login-submit')

    def catalog(self):
        self.element('logout')
        self.wait.until(lambda driver: driver.find_element(By.ID, 'count').text != '')

    def form(self, name, price, stock):
        self.fill('name', name)
        self.fill('price', price)
        self.fill('stock', stock)
        self.click('save')

    def message(self, text, ident='notice'):
        self.wait.until(EC.text_to_be_present_in_element((By.ID, ident), text))

    def rows(self):
        return self.driver.find_elements(By.CSS_SELECTOR, '#rows tr[data-id]')

    def names(self):
        return [row.find_element(By.CSS_SELECTOR, 'td').text for row in self.rows()]

    def count(self, expected):
        self.wait.until(lambda driver: len(self.rows()) == expected)

    def search(self, query):
        self.fill('query', query)
        self.click('search-submit')

    def edit(self, name):
        row = self.wait.until(lambda driver: next((row for row in self.rows() if row.find_element(By.CSS_SELECTOR, 'td').text == name), False))
        row.find_element(By.CSS_SELECTOR, '.edit').click()
        self.message('Editando')

    def delete(self, name, confirm=True):
        row = self.wait.until(lambda driver: next((row for row in self.rows() if row.find_element(By.CSS_SELECTOR, 'td').text == name), False))
        row.find_element(By.CSS_SELECTOR, '.remove').click()
        self.element('delete-dialog')
        self.click('delete-confirm' if confirm else 'delete-cancel')
        self.message('Producto eliminado correctamente.' if confirm else 'Eliminación cancelada.')
