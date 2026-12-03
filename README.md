# Inventario de productos con Scrum

Proyecto académico individual de Programación III. Release 1.0: autenticación, productos por categoría, mínimos de reposición, entradas y salidas con historial y exportación CSV. Parte del catálogo anterior y añade reglas y pruebas propias del incremento final.

## Instalar y ejecutar

Requiere Python 3.12. El servidor usa solo la biblioteca estándar; Selenium 4.54.0 se utiliza para las pruebas.

Primero descargar el repositorio con Git y entrar en su carpeta:

```bash
git clone https://github.com/Angel-Urena-20251024/inventario-scrum-proyecto-final.git
cd inventario-scrum-proyecto-final
```

Después ejecutar los comandos correspondientes al sistema operativo.

### Windows (PowerShell)

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
```

### macOS

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python app.py
```

Abrir http://127.0.0.1:8000. Usuario de demostración `admin`, contraseña `Catalogo2026!`. Son datos ficticios configurables mediante `CATALOGO_USER` y `CATALOGO_PASSWORD`. Detener con Control+C. SQLite se crea automáticamente y no se incorpora al repositorio.

## Funciones

- Inicio, cierre y vencimiento de sesión.
- Registro, consulta, edición y eliminación con confirmación.
- Categorías General, Papelería, Electrónica y Hogar.
- Búsqueda Unicode y filtros por categoría y reposición.
- Movimientos enteros positivos o negativos con motivo y saldo validado.
- Alertas cuando las existencias son menores o iguales al mínimo individual.
- CSV de todos los productos, con comillas y tildes correctas y prefijos de fórmula neutralizados.

El historial registra existencias iniciales, ajustes por edición y movimientos explícitos. Se muestran los cien registros más recientes de productos vigentes. Eliminar un producto elimina su historial; esta versión no representa una auditoría contable inmutable.

## Pruebas reales

En macOS:

```bash
.venv/bin/python -m unittest -v tests.test_inventory tests.test_storage
.venv/bin/python run_tests.py --visible --pausa 1
```

En Windows, usar `.\.venv\Scripts\python.exe` en lugar de `.venv/bin/python`.

No iniciar el servidor aparte: la suite crea su servidor y base temporal. Son **20 pruebas de reglas/almacenamiento** y **30 escenarios Selenium de diez historias**. Cada escenario tiene sus propias aserciones y captura; el reporte no inventa aprobaciones. Selenium Manager prepara navegador y controlador cuando sea necesario.

El reporte más reciente se consulta en `reports/index.html`; cada ejecución conserva su carpeta con `reporte.html`, `resultados.json` y `capturas/CP01.png` a `CP30.png`. En GitHub el HTML se presenta como código: descargarlo y abrirlo en un navegador. Las capturas ya están incrustadas en el HTML.

La ejecución visible del 2 de diciembre de 2026 en macOS terminó con 30/30 aprobados, sin fallos, errores ni omisiones. Ese resultado no certifica Windows ni otro entorno. `reports/unitarias.json` registra las veinte pruebas independientes de navegador.

## Gestión y trazabilidad

`docs/historias.json` define las diez historias con criterios y cuarenta puntos relativos. `docs/casos_prueba.json` y `docs/matriz_pruebas.csv` vinculan historias con casos y métodos. El tablero separado de Scrum ya está publicado: https://selenium-angel-20251024.atlassian.net/jira/software/projects/INV/boards/2/backlog. Contiene cuatro épicas, diez historias, cuarenta puntos y dos sprints futuros (3–5 y 6–8 de diciembre). No se han iniciado ni completado artificialmente. El profesor y el monitor tienen acceso de consulta como usuarios del sitio. `docs/historias_importar.csv` conserva los datos originales de preparación.

## Límites

Servidor para uso local y académico, una cuenta, un almacén y DOP. No incluye HTTPS de producción, facturación, proveedores, registro de empleados ni múltiples almacenes. Las sesiones están en memoria y se pierden al reiniciar el servidor.

No reutilizar los reportes de las tareas anteriores como evidencia del incremento final. No modificar los archivos entregados después de formalizar la entrega.
