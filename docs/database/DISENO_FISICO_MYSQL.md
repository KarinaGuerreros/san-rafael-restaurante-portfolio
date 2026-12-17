# San Rafael · Diseño físico de MySQL 8.4 · v1.3

**Versión consolidada · 17 de diciembre de 2026.** Se conservan 20 tablas, 31 claves foráneas y 49 índices secundarios. La octava migración añade únicamente `articulos.descripcion VARCHAR(255) NULL` para platos y adicionales. La novena incorpora lineas_compra.necesidad_id opcional, FK restrictiva y UNIQUE. El total pasa de 134 a 135 columnas, con 76 CHECK sin cambios. La descripción no se copia a las líneas históricas. Las PK son numéricas salvo la clave binaria de reintento de solicitudes.

La versión de referencia es el [inventario v1.3](INVENTARIO_MYSQL_V13.md).

## Criterio de diseño

Un servidor MySQL local atiende a Laravel dentro de la LAN. InnoDB, modo estricto, claves foráneas y CHECK activos. Usar utf8mb4 con utf8mb4_0900_ai_ci para texto ordinario y utf8mb4_0900_bin para códigos de dominio cerrados, números de documento, hashes de contraseña y rutas. Normalizar espacios externos de nombres antes de guardar. La unicidad de nombres de categorías de gastos ignora mayúsculas y acentos bajo la intercalación propuesta.

El modelo representa una sede y un almacén. La aplicación depende de la disponibilidad del servidor y de la red local.

## Inventario de tablas y justificación

El grupo corresponde al [orden de migración](PLAN_MIGRACIONES.md). Las 20 tablas incluyen una de soporte técnico para idempotencia.

| Grupo | Tabla | Razón para conservarla |
|---|---|---|
| 1 | `usuarios` | Identifica al trabajador o a la cuenta compartida y fija un cargo por acceso. |
| 1 | `solicitudes` | Impide duplicar escrituras al reutilizar la misma clave ante reenvíos y conserva la referencia mínima al resultado. |
| 2 | `articulos` | Unifica platos y adicionales sin repetir precios ni disponibilidad. |
| 2 | `mesas` | Da identidad estable a las diez mesas y permite bloquear una mesa libre. |
| 3 | `cuentas` | Representa una atención y su cuenta indivisible, también para recojo y delivery. |
| 3 | `pedidos` | Conserva autor, contenido común y ciclo de Cocina en una sola fila por pedido. |
| 3 | `lineas_pedido` | Conserva cada plato o adicional con su valoración de venta. |
| 4 | `turnos_caja` | Vincula apertura, fondo inicial y cierre de cada turno al cajero. |
| 4 | `cobros` | Conserva el único cobro de cada cuenta y su eventual anulación. |
| 4 | `comprobantes` | Vincula el tipo, los datos de factura y el número externo a la cuenta sin condicionar el cobro. |
| 5 | `productos` | Identifica cada existencia con unidad y clasificación comunes. |
| 5 | `necesidades` | Representa una línea de la lista diaria sin cabecera vacía. |
| 5 | `compras` | Agrupa las líneas, el total manual y el desembolso único sin tabla de crédito. |
| 5 | `lineas_compra` | Conserva cantidad solicitada, proveedor literal e importes de origen sin fórmulas. |
| 6 | `recepciones` | Agrupa las verificaciones confirmadas conjuntamente por Gerencia. |
| 6 | `lineas_recepcion` | Registra cantidades y excepciones de recepción y sirve de origen para el saldo por vencimiento. |
| 6 | `salidas` | Registra internamente una entrega o una baja motivada sin duplicar cantidades. |
| 6 | `consumos_recepcion` | Distribuye una salida entre entradas existentes para conocer el remanente por fecha. |
| 7 | `categorias_gasto` | Distingue categorías por nombre sin repetir etiquetas en cada gasto. |
| 7 | `gastos` | Registra una sola vez el gasto y su pago, incluido el egreso menor de caja. |

## Límites y decisiones de normalización

- Los cinco cargos y los dominios cerrados usan códigos restringidos. El middleware y los controladores aplican la [matriz de permisos](../portfolio/PERMISOS.md) en cada solicitud. Sin permisos configurables ni herencia implícita. Cocina utiliza una cuenta compartida en su pantalla exclusiva. Laravel controla una sola sesión activa en el servidor local, con protección CSRF y bloqueo de la pantalla durante ausencias. No se añade una tabla de sesiones.
- Cada atención y su cuenta comparten identidad y ciclo de vida. La mesa está ocupada si existe una cuenta de mesa sin cierre. La duración se obtiene desde la apertura hasta el cierre o la hora actual. El mozo que inicia la atención queda asignado automáticamente mediante `cuentas.mozo_id`. Solo conserva acceso por asignación mientras la cuenta esté abierta. El cierre termina la asignación sin borrar el responsable ni la autoría de los pedidos.
- Caja cierra al confirmar el pago íntegro. Excepcionalmente Gerencia puede cerrar sin pago con motivo y sin pedidos EN_PREPARACION. La anulación, el cierre y la liberación de la mesa son atómicos. Los pedidos se conservan. No se genera cobro, ingreso ni movimiento de inventario. Anular un cobro ya confirmado no altera la ocupación posterior.
- El Cajero registra el tipo de comprobante y, para factura, RUC y razón social. Completa el número en la misma fila al emitirse externamente. Sin integración SUNAT ni dependencia de Internet para cobrar.
- Cada compra corresponde a un documento de un proveedor y a un único desembolso. Proveedores distintos o documentos independientes implican compras separadas. El nombre permanece como texto en cada línea. Una recepción conjunta puede referenciar líneas de diferentes compras sin fusionar sus pagos.
- La cola deriva de pedidos enviados en preparación. Su tiempo se mide desde el envío hasta la finalización o la hora actual. El aviso de listo se emite en LAN tras confirmar y la vista se reconstruye desde pedidos. Sin tabla de comandas ni notificaciones persistentes.
- El precio y el nombre de venta preservan lo ofrecido en cada línea aunque cambie la carta. El importe cobrado conserva el hecho financiero. No persistir subtotales de venta ni otro total en la cuenta. En compras, precio, importe y total son tres datos manuales independientes del documento. No derivarlos ni compararlos mediante fórmulas. No crear historial o catálogo de precios de compra.
- El desembolso de compra y el pago de gasto caben en su fila de origen. Sus estados explícitos facilitan validar la transición y se restringen junto con los datos de pago. Un gasto menor pagado en efectivo vinculado al turno es el único egreso por ese concepto. No duplicarlo al consultar Caja.
- La línea de recepción identifica el producto mediante la línea comprada. La entrada existe al confirmar. El remanente de cada entrada es su cantidad aceptada menos la suma de consumos vinculados, tomando cero si no existen. La existencia de un producto suma esos remanentes, incluso si el resultado es cero. Agregar primero por línea de recepción para evitar multiplicar cantidades por cada salida. La distribución permite consumir varias entradas en una entrega sin registrar lotes ni mantener otra copia mutable del saldo.
- Se prioriza la fecha de vencimiento más próxima (FEFO), con las entradas sin fecha al final. A igual vencimiento se usa el orden de confirmación (FIFO) y luego los identificadores de recepción y línea. Mostrar vencimientos aplicables con remanente positivo y alertar desde siete días antes según el calendario de Lima. El descuento requiere la baja registrada. Una alerta, un pedido y una venta carecen de efecto en almacén.

## Reportes sin tablas de resumen

| Consulta | Fuente y criterio |
|---|---|
| Ventas e ingresos | Cobros vigentes por instante de confirmación. Total monetario desde cobros, detalle y cantidades desde pedidos enviados no cancelados de esas cuentas. Agregar por separado para no repetir cobros. Sin desglose por medio. |
| Compras del día | Fecha de compra y valores manuales del documento. Contar cada cabecera una vez. Distinguir un total aún sin transcribir de cero. |
| Gastos y resumen | Gastos por fecha, tipo y estado. Para desembolsos efectivos del gasto utilizar fecha de pago. Separar pendientes. No sumar el gasto menor otra vez desde el turno. |
| Existencias y vencimientos | Productos y remanentes por entrada. Sin historial consultable, mermas ni diferencias de caja. |

Los filtros personalizados y comparaciones semanales y mensuales operan sobre las mismas fuentes que la exportación Excel/PDF. Administrador accede a todos los reportes. Gerente solo a compras, ventas e ingresos, además de sus consultas operativas de inventario.

## Especificaciones relacionadas

El [diccionario](DICCIONARIO_DATOS.md) fija columnas y tipos. El [modelo ER](MODELO_ER.md) identifica las dependencias. Las [restricciones](INDICES_Y_RESTRICCIONES.md) y la [estrategia transaccional](ESTRATEGIA_CONCURRENCIA.md) se aplican conjuntamente.
