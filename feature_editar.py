"""Actualización de un producto existente."""
from app import connection, validate, public, product_id
from inventory import metadata

def update(path, query, body):
    values = validate(body)
    category, minimum = metadata(body)
    ident = product_id(path)
    with connection() as db:
        previous = db.execute('SELECT stock FROM products WHERE id=?',(ident,)).fetchone()
        result = db.execute('UPDATE products SET name=?,price_cents=?,stock=?,category=?,min_stock=? WHERE id=?', (*values,category,minimum,ident))
        if not result.rowcount:
            return 404, {'error': 'Producto no encontrado.'}
        if previous and previous['stock'] != values[2]:
            db.execute('INSERT INTO movements(product_id,delta,reason) VALUES(?,?,?)',(ident,values[2]-previous['stock'],'Ajuste por edición'))
        row = db.execute('SELECT * FROM products WHERE id=?', (ident,)).fetchone()
    return 200, public(row)

def register(routes):
    routes['PUT', '/api/products/:id'] = update
