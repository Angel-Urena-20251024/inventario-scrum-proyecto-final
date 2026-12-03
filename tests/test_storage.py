"""Regresión del cierre de SQLite y del comportamiento de sus transacciones."""
from pathlib import Path
import sqlite3
import tempfile
import unittest

import app


class StorageTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.previous_db = app.DB
        app.DB = Path(self.temp.name) / 'storage.db'
        app.initialize()

    def tearDown(self):
        app.DB = self.previous_db
        self.temp.cleanup()

    def test_connection_is_closed_after_commit(self):
        with app.connection() as db:
            db.execute('INSERT INTO products(name,price_cents,stock) VALUES(?,?,?)',
                       ('Cuaderno', 15025, 10))
        with self.assertRaises(sqlite3.ProgrammingError):
            db.execute('SELECT 1')
        with app.connection() as check:
            self.assertEqual(check.execute('SELECT name FROM products').fetchone()['name'], 'Cuaderno')

    def test_failed_transaction_is_rolled_back_and_closed(self):
        with self.assertRaisesRegex(ValueError, 'cancelar'):
            with app.connection() as db:
                db.execute('INSERT INTO products(name,price_cents,stock) VALUES(?,?,?)',
                           ('Cuaderno', 15025, 10))
                raise ValueError('cancelar')
        with self.assertRaises(sqlite3.ProgrammingError):
            db.execute('SELECT 1')
        with app.connection() as check:
            self.assertEqual(check.execute('SELECT COUNT(*) FROM products').fetchone()[0], 0)
