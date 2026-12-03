"""Registro de productos con validación en el servidor."""
from app import connection, validate, public
from inventory import metadata

def create(path, query, body):
    values = validate(body)
    category, minimum = metadata(body)
    with connection() as db:
        result = db.execute('INSERT INTO products(name,price_cents,stock) VALUES(?,?,?)', values)
        db.execute('UPDATE products SET category=?,min_stock=? WHERE id=?',(category,minimum,result.lastrowid))
        if values[2]:
            db.execute('INSERT INTO movements(product_id,delta,reason) VALUES(?,?,?)',(result.lastrowid,values[2],'Existencias iniciales'))
        row = db.execute('SELECT * FROM products WHERE id=?', (result.lastrowid,)).fetchone()
    return 201, public(row)

def register(routes):
    routes['POST', '/api/products'] = create
