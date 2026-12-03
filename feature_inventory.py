"""Incremento del release 1.0: filtros, movimientos, alertas y exportación."""
from app import connection, public
from inventory import CATEGORIES, move, csv_text


def filtered(path, query, body):
    text=query.get('q',[''])[0].strip()
    category=query.get('category',[''])[0]
    low=query.get('low',[''])[0]=='1'
    if len(text)>100:
        raise ValueError('La búsqueda no puede superar 100 caracteres.')
    if category and category not in CATEGORIES:
        raise ValueError('Selecciona una categoría válida.')
    with connection() as db:
        rows=db.execute('''SELECT * FROM products WHERE instr(casefold(name),casefold(?))>0
            AND (?='' OR category=?) AND (?=0 OR stock<=min_stock) ORDER BY id DESC''',
            (text,category,category,int(low))).fetchall()
    return 200,[public(r) for r in rows]


def movement(path,query,body):
    return move(body.get('product_id'),body.get('delta'),body.get('reason'))


def history(path,query,body):
    with connection() as db:
        rows=db.execute('''SELECT m.*,p.name FROM movements m JOIN products p
            ON p.id=m.product_id ORDER BY m.id DESC LIMIT 100''').fetchall()
    return 200,[dict(r) for r in rows]


def export(path,query,body):
    with connection() as db:
        rows=db.execute('SELECT * FROM products ORDER BY id').fetchall()
    if not rows:
        return 400,{'error':'No hay productos para exportar.'}
    return 200,{'csv':csv_text(rows),'count':len(rows)}


def register(routes):
    routes['GET','/api/inventory']=filtered
    routes['POST','/api/movements']=movement
    routes['GET','/api/movements']=history
    routes['GET','/api/export']=export
