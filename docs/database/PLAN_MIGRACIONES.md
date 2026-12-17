# Plan de migraciones · v1.3

Los siete grupos originales forman la base v1.1. Las migraciones octava y novena se aplican en orden sobre cada versión verificada, incluso en una instalación nueva.

## Secuencia

Crear las tablas de cada grupo de izquierda a derecha. Las dependencias de la cuarta columna son las FK externas al grupo. La última columna resume las claves únicas adicionales a las PK.

| N.º | Archivo base | Tablas en orden | Padres externos | UNIQUE |
|---|---|---|---|---|
| 1 | `2026_12_15_000001_crear_accesos.php` | usuarios, solicitudes | Ninguna | usuarios(login), usuarios(marca_cocina) |
| 2 | `2026_12_15_000002_crear_carta_y_mesas.php` | articulos, mesas | Ninguna | mesas(numero) |
| 3 | `2026_12_15_000003_crear_atencion.php` | cuentas, pedidos, lineas_pedido | mesas, usuarios, articulos | cuentas(mesa_activa) |
| 4 | `2026_12_15_000004_crear_caja.php` | turnos_caja, cobros, comprobantes | usuarios, cuentas | turnos_caja(fecha,numero), cobros(cuenta_id), comprobantes(cuenta_id) |
| 5 | `2026_12_15_000005_crear_compras.php` | productos, necesidades, compras, lineas_compra | usuarios | — |
| 6 | `2026_12_15_000006_crear_inventario.php` | recepciones, lineas_recepcion, salidas, consumos_recepcion | usuarios, lineas_compra | lineas_recepcion(linea_compra_id), consumos_recepcion(salida_id,linea_recepcion_id) |
| 7 | `2026_12_15_000007_crear_gastos.php` | categorias_gasto, gastos | usuarios, turnos_caja | categorias_gasto(nombre) |

## Cambio incremental v1.3

9. `2026_12_17_000009_vincular_necesidades.php` aplica un ALTER sobre lineas_compra después de verificar v1.2. Los históricos quedan en NULL. Reversión solo en aislamiento sin vínculos. Ver procedimiento.

## Cambio incremental v1.2

8. `2026_12_15_000008_agregar_descripcion_a_articulos.php` añade al final de articulos una descripción opcional de 255 caracteres. Sin cambios de índices, relaciones ni CHECK. El paso de v1.1 a v1.2 corresponde solo a este archivo.

## Alcance de los siete archivos base

Los siete archivos incluyen los campos originales de v1.1, valores por defecto, PK y FK del [diccionario](DICCIONARIO_DATOS.md) y cada INDEX, UNIQUE y CHECK de las secciones homónimas del [catálogo de restricciones](INDICES_Y_RESTRICCIONES.md). Crear columnas base antes de las virtuales, índices antes de FK y respetar los nombres físicos en Laravel sin inferir plurales ni columnas de tiempo.

1. **Accesos.** El actor debe existir antes de deduplicar solicitudes. En solicitudes declarar clave como PK binaria no incremental, sin id adicional. Restringir el cargo y comprobar la unicidad virtual de Cocina. Comprobar por separado que el servidor local admite una sola sesión de Cocina y que la pantalla se bloquea durante ausencias.
2. **Carta y mesas.** Son catálogos independientes. Fijar dominios de carta y rango de mesas antes de crear las cuentas. Preparar la carga controlada de las diez mesas y los accesos iniciales, sin inventario inicial.
3. **Atención.** Crear la cuenta con ocupación única, después el pedido con índice de cola y finalmente las líneas con sus dos FK. Usar mozo_id para asignación automática al abrir. Incluir la restricción de cierre motivado sin pago. Verificar ambos cierres con Caja en el grupo 4.
4. **Caja.** El turno precede al cobro. Aplicar unicidad por turno diario y por cuenta cobrada. Crear comprobantes con numero que admite NULL hasta la emisión, ruc y razon_social obligatorios solo en factura y las restricciones de tipo. Verificar que el cobro no depende de emisión externa. Probar cierre excepcional sin cobro y sin pedidos en preparación.
5. **Compras.** Productos anteceden a necesidades y líneas. La cabecera lleva la restricción de pago y las líneas conservan importes manuales. Validar en la aplicación una compra por documento y desembolso, con proveedor textual común a sus líneas. Separar proveedores o documentos independientes.
6. **Inventario.** La recepción requiere líneas de compra. Declarar primero las entradas y salidas y luego su distribución única. Mantener la unicidad del origen por línea comprada. Verificar índices de vencimiento y acceso por entrada.
7. **Gastos.** La categoría nominal y el turno deben existir antes de vincular gastos. Aplicar coherencia de pago y acceso por fecha, tipo y turno.

## Verificación y reversión

La sincronización externa pendiente queda fuera de los siete grupos locales. En una base de prueba independiente verificar metadatos efectivos y los [casos de concurrencia](ESTRATEGIA_CONCURRENCIA.md). Revisar que ninguna migración predeterminada de Laravel duplique tablas. No importar esquemas anteriores.

En pruebas deshacer en orden inverso de grupos y tablas, sin desactivar las FK. Ante una aplicación parcial inspeccionar los objetos existentes antes de reanudar. En un entorno con datos conservar respaldo y prever recuperación sin borrar documentos de negocio.
