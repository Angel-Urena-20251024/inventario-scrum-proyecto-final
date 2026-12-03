"""Reglas de inventario independientes de la presentación y del transporte HTTP."""
import csv
import io

CATEGORIES = ('General', 'Papelería', 'Electrónica', 'Hogar')


def metadata(body):
    category = body.get('category', 'General')
    minimum = body.get('min_stock', 5)
    if category not in CATEGORIES:
        raise ValueError('Selecciona una categoría válida.')
    if isinstance(minimum, bool) or not isinstance(minimum, int) or not 0 <= minimum <= 1000000:
        raise ValueError('El mínimo debe ser un entero entre 0 y 1000000.')
    return category, minimum


def move(product_id, delta, reason):
    from app import connection, public
    if isinstance(product_id, bool) or not isinstance(product_id, int) or product_id < 1:
        raise ValueError('Selecciona un producto válido.')
    if isinstance(delta, bool) or not isinstance(delta, int) or delta == 0 or abs(delta) > 1000000:
        raise ValueError('El movimiento debe ser un entero distinto de cero, hasta un millón.')
    if not isinstance(reason, str) or not 1 <= len(reason.strip()) <= 120:
        raise ValueError('El motivo debe tener entre 1 y 120 caracteres.')
    with connection() as db:
        # Bloqueo antes de leer para que dos salidas simultáneas no pierdan datos.
        db.execute('BEGIN IMMEDIATE')
        row = db.execute('SELECT * FROM products WHERE id=?',(product_id,)).fetchone()
        if not row:
            return 404, {'error':'Producto no encontrado.'}
        new_stock = row['stock'] + delta
        if not 0 <= new_stock <= 1000000:
            raise ValueError('El movimiento dejaría existencias fuera del rango permitido.')
        db.execute('UPDATE products SET stock=? WHERE id=?',(new_stock,product_id))
        db.execute('INSERT INTO movements(product_id,delta,reason) VALUES(?,?,?)',
                   (product_id,delta,reason.strip()))
        result = db.execute('SELECT * FROM products WHERE id=?',(product_id,)).fetchone()
    return 200, public(result)


def csv_text(rows):
    output = io.StringIO(newline='')
    writer = csv.writer(output)
    writer.writerow(['ID','Producto','Categoría','Precio RD$','Existencias','Mínimo'])
    for row in rows:
        name = row['name']
        # Un nombre no debe convertirse en fórmula al abrir el archivo en Excel.
        if name.lstrip().startswith(('=','+','-','@','\t','\r')):
            name = "'" + name
        writer.writerow([row['id'],name,row['category'],
                         f"{row['price_cents']/100:.2f}",row['stock'],row['min_stock']])
    return output.getvalue()
