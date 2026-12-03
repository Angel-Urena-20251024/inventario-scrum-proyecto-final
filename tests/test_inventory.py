"""Pruebas de reglas, transacciones, persistencia y exportación sin navegador."""
import csv
import io
from pathlib import Path
import sqlite3
import tempfile
import threading
import unittest
import app
from inventory import metadata, move, csv_text
from feature_crear import create
from feature_editar import update
from feature_inventory import filtered, export


class InventoryTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.old=app.DB
        app.DB=Path(self.temp.name)/'inventory.db';app.initialize()

    def tearDown(self):
        app.DB=self.old;self.temp.cleanup()

    def product(self,**changes):
        body=dict(name='Cuaderno',price='150.25',stock=10,category='Papelería',min_stock=5)
        body.update(changes);return create('',{},body)[1]

    def test_create_preserves_category_minimum_and_initial_movement(self):
        p=self.product()
        self.assertEqual((p['category'],p['min_stock'],p['price']),('Papelería',5,'150.25'))
        with app.connection() as db:self.assertEqual(db.execute('SELECT delta FROM movements').fetchone()[0],10)

    def test_bad_category_does_not_write(self):
        with self.assertRaises(ValueError):self.product(category='Inexistente')
        with app.connection() as db:self.assertEqual(db.execute('SELECT COUNT(*) FROM products').fetchone()[0],0)

    def test_bad_minimum_rejected(self):
        for minimum in [-1,1000001,True,2.5,'2']:
            with self.subTest(minimum=minimum),self.assertRaises(ValueError):metadata({'min_stock':minimum})

    def test_zero_and_maximum_minimum_accepted(self):
        for minimum in [0,1000000]:self.assertEqual(metadata({'min_stock':minimum})[1],minimum)

    def test_move_entry_then_exit(self):
        p=self.product();self.assertEqual(move(p['id'],2,'Compra')[1]['stock'],12)
        self.assertEqual(move(p['id'],-3,'Salida')[1]['stock'],9)

    def test_insufficient_stock_rolls_back_movement(self):
        p=self.product()
        with self.assertRaises(ValueError):move(p['id'],-11,'Salida')
        with app.connection() as db:
            self.assertEqual(db.execute('SELECT stock FROM products').fetchone()[0],10)
            self.assertEqual(db.execute('SELECT COUNT(*) FROM movements').fetchone()[0],1)

    def test_move_upper_boundary(self):
        p=self.product(stock=999999)
        self.assertEqual(move(p['id'],1,'Recepción')[1]['stock'],1000000)
        with self.assertRaises(ValueError):move(p['id'],1,'Exceso')

    def test_zero_stock_boundary(self):
        p=self.product(stock=1);self.assertEqual(move(p['id'],-1,'Salida')[1]['stock'],0)

    def test_invalid_movements_leave_stock(self):
        p=self.product()
        for delta in [0,True,1.5,'1',1000001]:
            with self.subTest(delta=delta),self.assertRaises(ValueError):move(p['id'],delta,'Prueba')
        with self.assertRaises(ValueError):move(p['id'],1,' ')
        self.assertEqual(move(999,1,'Prueba')[0],404)

    def test_concurrent_exits_cannot_make_negative_stock(self):
        p=self.product(stock=1);outcomes=[]
        def withdraw():
            try:outcomes.append(move(p['id'],-1,'Salida concurrente')[0])
            except ValueError:outcomes.append(400)
        threads=[threading.Thread(target=withdraw) for _ in range(2)]
        for t in threads:t.start()
        for t in threads:t.join()
        self.assertCountEqual(outcomes,[200,400])
        with app.connection() as db:self.assertEqual(db.execute('SELECT stock FROM products').fetchone()[0],0)

    def test_filter_category_and_unicode_name(self):
        self.product(name='Lápiz');self.product(name='Lámpara',category='Hogar')
        rows=filtered('',{'q':['LÁPIZ'],'category':['Papelería']},None)[1]
        self.assertEqual([r['name'] for r in rows],['Lápiz'])

    def test_low_stock_includes_equality(self):
        self.product(name='Exacto',stock=5);self.product(name='Suficiente',stock=6)
        self.assertEqual([r['name'] for r in filtered('',{'low':['1']},None)[1]],['Exacto'])

    def test_empty_alerts(self):
        self.product(stock=6);self.assertEqual(filtered('',{'low':['1']},None)[1],[])

    def test_csv_quotes_unicode_and_formula_neutralization(self):
        self.product(name='Lápiz, "HB"');self.product(name='=SUM(1+1)')
        data=export('',{},None)[1]
        rows=list(csv.reader(io.StringIO(data['csv'])))
        self.assertEqual(rows[1][1],'Lápiz, "HB"');self.assertEqual(rows[2][1],"'=SUM(1+1)")
        self.assertEqual(data['count'],2)

    def test_empty_export_rejected(self):
        self.assertEqual(export('',{},None)[0],400)

    def test_edits_are_audited_and_retain_identifier(self):
        p=self.product();code,result=update('/api/products/'+str(p['id']),{},dict(name='Otro',price='20',stock=8,category='Hogar',min_stock=2))
        self.assertEqual((code,result['id'],result['stock']),(200,p['id'],8))
        with app.connection() as db:self.assertEqual(db.execute('SELECT delta FROM movements ORDER BY id DESC').fetchone()[0],-2)

    def test_delete_cascades_only_own_history(self):
        one=self.product();two=self.product(name='Otro')
        with app.connection() as db:db.execute('DELETE FROM products WHERE id=?',(one['id'],))
        with app.connection() as db:
            rows=db.execute('SELECT product_id FROM movements').fetchall()
        self.assertEqual([r[0] for r in rows],[two['id']])

    def test_reinitialize_keeps_data(self):
        self.product();app.initialize()
        self.assertEqual(len(filtered('',{},None)[1]),1)


if __name__=='__main__':unittest.main(verbosity=2)
