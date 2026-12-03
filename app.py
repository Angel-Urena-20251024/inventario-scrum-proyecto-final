"""Inventario académico individual, release 1.0. Ejecución local con SQLite."""
from __future__ import annotations

import hashlib
import hmac
import importlib
import json
import os
from pathlib import Path
import secrets
import sqlite3
import sys
import threading
import time
from contextlib import contextmanager
from decimal import Decimal, InvalidOperation
from http.cookies import SimpleCookie, CookieError
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

ROOT = Path(__file__).resolve().parent
DB = Path(os.environ.get('CATALOGO_DB', ROOT / 'catalogo.db'))
USERNAME = os.environ.get('CATALOGO_USER', 'admin')
PASSWORD = os.environ.get('CATALOGO_PASSWORD', 'Catalogo2026!')
SALT = secrets.token_bytes(16)
PASSWORD_HASH = hashlib.pbkdf2_hmac('sha256', PASSWORD.encode(), SALT, 200_000)
SESSION_SECONDS = 1800
SESSIONS: dict[str, float] = {}
SESSION_LOCK = threading.Lock()
ROUTES = {}


@contextmanager
def connection():
    db = sqlite3.connect(DB)
    db.row_factory = sqlite3.Row
    db.execute('PRAGMA foreign_keys=ON')
    db.create_function('casefold', 1, str.casefold, deterministic=True)
    try:
        with db:
            yield db
    finally:
        db.close()


def initialize():
    with connection() as db:
        db.execute('''CREATE TABLE IF NOT EXISTS products (
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          name TEXT NOT NULL,
          price_cents INTEGER NOT NULL CHECK(price_cents>=0),
          stock INTEGER NOT NULL CHECK(stock>=0))''')

        columns = {row['name'] for row in db.execute('PRAGMA table_info(products)')}
        if 'category' not in columns:
            db.execute("ALTER TABLE products ADD COLUMN category TEXT NOT NULL DEFAULT 'General'")
        if 'min_stock' not in columns:
            db.execute('ALTER TABLE products ADD COLUMN min_stock INTEGER NOT NULL DEFAULT 5')
        db.execute("CREATE TABLE IF NOT EXISTS movements (\n            id INTEGER PRIMARY KEY AUTOINCREMENT,\n            product_id INTEGER NOT NULL REFERENCES products(id) ON DELETE CASCADE,\n            delta INTEGER NOT NULL, reason TEXT NOT NULL,\n            created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')))")


def validate(data):
    if not isinstance(data, dict):
        raise ValueError('Se espera un objeto con nombre, precio y existencias.')
    name = data.get('name')
    if not isinstance(name, str) or not 1 <= len(name.strip()) <= 100:
        raise ValueError('El nombre debe tener entre 1 y 100 caracteres.')
    try:
        price = Decimal(str(data.get('price')))
        if not price.is_finite() or not 0 <= price <= 9999999 or price.as_tuple().exponent < -2:
            raise ValueError()
    except (InvalidOperation, ValueError):
        raise ValueError('El precio debe estar entre 0 y 9999999 y tener como máximo dos decimales.')
    stock = data.get('stock')
    if isinstance(stock, bool) or not isinstance(stock, int) or not 0 <= stock <= 1000000:
        raise ValueError('Las existencias deben ser un entero entre 0 y 1000000.')
    return name.strip(), int(price * 100), stock


def public(row):
    return dict(id=row['id'], name=row['name'], price=f"{row['price_cents']/100:.2f}", stock=row['stock'], category=row['category'], min_stock=row['min_stock'], low_stock=row['stock']<=row['min_stock'])


def product_id(path):
    try:
        ident = int(path.rsplit('/', 1)[-1])
        if ident <= 0:
            raise ValueError()
        return ident
    except ValueError:
        raise ValueError('El identificador del producto no es válido.')


class Handler(BaseHTTPRequestHandler):
    def reply(self, status, data, cookie=None):
        payload = json.dumps(data, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(payload)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        if cookie:
            self.send_header('Set-Cookie', cookie)
        self.end_headers()
        self.wfile.write(payload)

    def redirect(self, location):
        self.send_response(302)
        self.send_header('Location', location)
        self.send_header('Content-Length', '0')
        self.end_headers()

    def session_token(self):
        cookie = SimpleCookie()
        try:
            cookie.load(self.headers.get('Cookie', ''))
            return cookie['session'].value if 'session' in cookie else ''
        except CookieError:
            return ''

    def authenticated(self):
        token = self.session_token()
        with SESSION_LOCK:
            now = time.monotonic()
            expired = [key for key, until in SESSIONS.items() if until <= now]
            for key in expired:
                del SESSIONS[key]
            return SESSIONS.get(token, 0) > now

    def read_json(self):
        if self.headers.get('Content-Type', '').split(';')[0].strip() != 'application/json':
            self.reply(415, {'error': 'Se requiere application/json.'})
            return None
        try:
            size = int(self.headers.get('Content-Length', '0'))
            if not 0 < size <= 8192:
                raise ValueError()
            body = json.loads(self.rfile.read(size))
            if not isinstance(body, dict):
                raise ValueError()
            return body
        except (ValueError, json.JSONDecodeError):
            self.reply(400, {'error': 'El cuerpo JSON de la solicitud no es válido.'})
            return None

    def login(self, body):
        if not isinstance(body, dict):
            self.reply(400, {'error': 'Introduce usuario y contraseña.'})
            return
        username, password = body.get('username'), body.get('password')
        if not isinstance(username, str) or not 5 <= len(username) <= 30:
            self.reply(400, {'error': 'El usuario debe tener entre 5 y 30 caracteres.'})
            return
        if not isinstance(password, str) or not 8 <= len(password) <= 64:
            self.reply(400, {'error': 'La contraseña debe tener entre 8 y 64 caracteres.'})
            return
        candidate = hashlib.pbkdf2_hmac('sha256', password.encode(), SALT, 200_000)
        valid_password = hmac.compare_digest(candidate, PASSWORD_HASH)
        valid_username = hmac.compare_digest(username.encode(), USERNAME.encode())
        if not (valid_password and valid_username):
            self.reply(401, {'error': 'Usuario o contraseña incorrectos.'})
            return
        token = secrets.token_urlsafe(32)
        with SESSION_LOCK:
            # Sustituir la sesión anterior de este navegador al volver a entrar.
            SESSIONS.pop(self.session_token(), None)
            SESSIONS[token] = time.monotonic() + SESSION_SECONDS
        self.reply(200, {'message': 'Sesión iniciada.'},
                   f'session={token}; HttpOnly; SameSite=Strict; Path=/; Max-Age={SESSION_SECONDS}')

    def dispatch(self):
        parsed = urlparse(self.path)
        path = parsed.path
        if self.command == 'GET':
            static = {'/login': ('login.html', 'text/html'), '/': ('index.html', 'text/html'),
                      '/static/styles.css': ('styles.css', 'text/css'),
                      '/static/catalog.js': ('catalog.js', 'text/javascript'),
                      '/static/login.js': ('login.js', 'text/javascript')}
            if path in static:
                if path == '/' and not self.authenticated():
                    self.redirect('/login')
                    return
                filename, mime = static[path]
                data = (ROOT / 'static' / filename).read_bytes()
                self.send_response(200)
                self.send_header('Content-Type', mime + '; charset=utf-8')
                self.send_header('Content-Length', str(len(data)))
                self.send_header('Cache-Control', 'no-store')
                self.end_headers()
                self.wfile.write(data)
                return
        if self.command in ('POST', 'PUT', 'DELETE'):
            origin = self.headers.get('Origin')
            if origin and origin != 'http://' + self.headers.get('Host', ''):
                self.reply(403, {'error': 'Origen no permitido.'})
                return
        if self.command == 'POST' and path == '/api/login':
            body = self.read_json()
            if body is not None:
                self.login(body)
            return
        if not self.authenticated():
            self.reply(401, {'error': 'Debes iniciar sesión.'})
            return
        if self.command == 'POST' and path == '/api/logout':
            with SESSION_LOCK:
                SESSIONS.pop(self.session_token(), None)
            self.reply(200, {'message': 'Sesión cerrada.'},
                       'session=; HttpOnly; SameSite=Strict; Path=/; Max-Age=0')
            return
        body = None
        if self.command in ('POST', 'PUT'):
            body = self.read_json()
            if body is None:
                return
        try:
            key = '/api/products/:id' if path.startswith('/api/products/') else path
            route = ROUTES.get((self.command, key))
            if route is None:
                self.reply(404, {'error': 'Recurso no encontrado.'})
                return
            status, data = route(path, parse_qs(parsed.query), body)
            self.reply(status, data)
        except ValueError as error:
            self.reply(400, {'error': str(error)})
        except sqlite3.Error:
            self.reply(500, {'error': 'No fue posible completar la operación.'})

    do_GET = do_POST = do_PUT = do_DELETE = dispatch


if __name__ == '__main__':
    sys.modules['app'] = sys.modules[__name__]
for module in sorted(ROOT.glob('feature_*.py')):
    importlib.import_module(module.stem).register(ROUTES)
if __name__ == '__main__':
    initialize()
    port = int(os.environ.get('PORT', '8000'))
    print(f'Inventario disponible en http://127.0.0.1:{port}', flush=True)
    print('Acceso de demostración: admin / Catalogo2026! (si no se configuraron variables).', flush=True)
    ThreadingHTTPServer(('127.0.0.1', port), Handler).serve_forever()
