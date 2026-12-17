# Diccionario de datos · MySQL 8.4 · v1.3

20 tablas y 135 columnas. Esta especificación se completa con los [índices, claves compuestas y CHECK](INDICES_Y_RESTRICCIONES.md) y las [reglas transaccionales](ESTRATEGIA_CONCURRENCIA.md).

## Convenciones de lectura

- Cada fila declara una columna real o virtual. AI significa AUTO_INCREMENT, now equivale a CURRENT_TIMESTAMP(6) y — significa sin valor predeterminado. NULL es el valor predeterminado de cada campo opcional ordinario. Un código por defecto se interpreta como literal. Virtual es una columna generada sin default ni escritura directa. No agregar timestamps implícitos ni borrado lógico.
- PK es primaria, UQ indica unicidad individual y FK identifica la tabla y columna destino. En todas las FK se restringen borrado y actualización del padre. Los identificadores se mantienen inmutables. La [lista de índices](INDICES_Y_RESTRICCIONES.md) también especifica las unicidades compuestas.
- VARCHAR mide caracteres y BINARY mide bytes. Los enteros UNSIGNED ocupan 1, 4 y 8 bytes para TINYINT, INT y BIGINT. DATE es fecha civil de Lima. DATETIME(6) conserva microsegundos en UTC, con servidor y conexiones en UTC. Convertir a America/Lima solo en presentación y límites de consulta. Usar intervalos desde el inicio local incluido hasta el siguiente inicio excluido, convertidos a UTC. No desplazar fechas civiles.
- Importes y precios de carta en PEN con DECIMAL(14,2), doce posiciones enteras y dos decimales. El precio unitario de compra admite DECIMAL(16,4) por transcripción. Cantidades de almacén en DECIMAL(14,3), once posiciones enteras y tres decimales, hasta el gramo en KG y el mililitro en LITRO. UNIDAD, PAQUETE y CAJA se proponen enteros en la misma escala. Sin conversiones entre unidades.
- Rechazar exceso de precisión o rango antes de persistir. Usar cadenas decimales y aritmética exacta en Laravel. Nunca usar coma flotante para dinero. Validar también el rango del total de venta antes de cobrar.

## usuarios

Identifica al trabajador o a la cuenta compartida y fija un cargo por acceso. Solo Administrador mantiene accesos. La cuenta compartida de Cocina admite una sesión activa controlada por el servidor local y se bloquea la pantalla durante ausencias. Desactivar en vez de borrar.

| Campo | Tipo y tamaño | NULL | Default | Clave | Contenido |
|---|---|---|---|---|---|
| `id` | BIGINT UNSIGNED | No | AI | PK | Identificador |
| `nombre` | VARCHAR(120) | No | — |  | Nombre visible |
| `login` | VARCHAR(80) | No | — |  UQ | Identificador de acceso |
| `password` | VARCHAR(255) | No | — |  | Hash de credencial, nunca texto plano |
| `cargo` | VARCHAR(16) | No | — |  | Cargo de la matriz. `ADMINISTRADOR`, `GERENTE`, `CAJERO`, `ATENCION`, `COCINA` |
| `activo` | TINYINT UNSIGNED | No | 1 |  | Habilitación |
| `marca_cocina` | TINYINT UNSIGNED | Sí | Virtual |  UQ | Generada virtual, 1 si cargo es COCINA, NULL en otro caso |

## solicitudes

Impide duplicar escrituras ante reenvíos y conserva la referencia mínima al resultado. Insertar y finalizar dentro de la misma transacción. Inmutable tras confirmar.

| Campo | Tipo y tamaño | NULL | Default | Clave | Contenido |
|---|---|---|---|---|---|
| `clave` | BINARY(16) | No | — | PK | Clave opaca de reintento, exactamente 16 bytes, sin autoincremento |
| `actor_id` | BIGINT UNSIGNED | No | — | FK → usuarios.id | Usuario autenticado |
| `operacion` | VARCHAR(64) | No | — |  | Acción autorizada |
| `huella` | BINARY(32) | No | — |  | SHA-256 del contenido canónico con destino |
| `resultado_id` | BIGINT UNSIGNED | Sí | NULL |  | Identificador del recurso principal según operación. Solo nulo durante la reserva anterior a la confirmación |
| `registrada_en` | DATETIME(6) | No | now |  | Instante de solicitud |

## articulos

Unifica platos y adicionales sin repetir precios ni disponibilidad. Gerencia edita el catálogo. Conservar los artículos referenciados.

| Campo | Tipo y tamaño | NULL | Default | Clave | Contenido |
|---|---|---|---|---|---|
| `id` | BIGINT UNSIGNED | No | AI | PK | Identificador |
| `tipo` | VARCHAR(10) | No | — |  | Clase de línea. `PLATO`, `ADICIONAL` |
| `categoria` | VARCHAR(12) | Sí | NULL |  | Categoría del plato. `Parrillas`, `Carnes`, `Pollo`, `Pescados`, `Entradas`, `Ensaladas`, `Bebidas`, `Postres` |
| `nombre` | VARCHAR(120) | No | — |  | Nombre actual |
| `foto` | VARCHAR(512) | Sí | NULL |  | Ruta de imagen local |
| `precio` | DECIMAL(14,2) | No | — |  | Precio fijo vigente |
| `disponible` | TINYINT UNSIGNED | No | 1 |  | Disponibilidad inmediata |
| `descripcion` | VARCHAR(255) | Sí | NULL |  | Texto breve opcional para platos y adicionales. La aplicación guarda NULL si se deja vacío. |

## mesas

Da identidad estable a las diez mesas y permite bloquear una mesa libre. Cargar las diez al inicializar. Sin altas, bajas ni renumeración operativas.

| Campo | Tipo y tamaño | NULL | Default | Clave | Contenido |
|---|---|---|---|---|---|
| `id` | BIGINT UNSIGNED | No | AI | PK | Identificador |
| `numero` | TINYINT UNSIGNED | No | — |  UQ | Número del plano |

## cuentas

Representa una atención y su cuenta indivisible, también para recojo y delivery. No trasladar ni borrar. Cierre por cobro y anulación motivada se controlan bajo bloqueo.

| Campo | Tipo y tamaño | NULL | Default | Clave | Contenido |
|---|---|---|---|---|---|
| `id` | BIGINT UNSIGNED | No | AI | PK | Identificador |
| `modalidad` | VARCHAR(8) | No | — |  | Canal de atención. `MESA`, `RECOJO`, `DELIVERY` |
| `mesa_id` | BIGINT UNSIGNED | Sí | NULL | FK → mesas.id | Solo para MESA |
| `mozo_id` | BIGINT UNSIGNED | No | — | FK → usuarios.id | Mozo que abre. En mesa queda asignado automáticamente hasta el cierre. La referencia histórica permanece |
| `abierta_en` | DATETIME(6) | No | now |  | Inicio de atención |
| `cerrada_en` | DATETIME(6) | Sí | NULL |  | Instante del pago confirmado o de la anulación válida sin pago. Termina la asignación y libera la mesa. Inmutable incluso si se anula el cobro |
| `mesa_activa` | BIGINT UNSIGNED | Sí | Virtual |  UQ | Generada virtual, mesa_id si cerrada_en es NULL, NULL en otro caso |
| `nombre_entrega` | VARCHAR(120) | Sí | NULL |  | Destinatario |
| `telefono` | VARCHAR(32) | Sí | NULL |  | Contacto de delivery |
| `direccion` | VARCHAR(255) | Sí | NULL |  | Destino de delivery |
| `anulada_en` | DATETIME(6) | Sí | NULL |  | Anulación de cuenta sin pago. Coincide con cerrada_en |
| `anulada_por` | BIGINT UNSIGNED | Sí | NULL | FK → usuarios.id | Gerente responsable |
| `motivo_anulacion` | VARCHAR(255) | Sí | NULL |  | Motivo obligatorio y no vacío al anular sin pago |

## pedidos

Conserva autor, contenido común y ciclo de Cocina en una sola fila por pedido. Solo su autor edita el borrador. Después del envío solo cambia el ciclo de Cocina. Nunca borrar enviados.

| Campo | Tipo y tamaño | NULL | Default | Clave | Contenido |
|---|---|---|---|---|---|
| `id` | BIGINT UNSIGNED | No | AI | PK | Identificador |
| `cuenta_id` | BIGINT UNSIGNED | No | — | FK → cuentas.id | Cuenta de consumo |
| `mozo_id` | BIGINT UNSIGNED | No | — | FK → usuarios.id | Autor del pedido |
| `observacion` | VARCHAR(255) | Sí | NULL |  | Anotación breve |
| `version` | INT UNSIGNED | No | 1 |  | Control de edición simultánea del pedido y de todas sus líneas |
| `estado_cocina` | VARCHAR(14) | Sí | NULL |  | NULL antes del envío. `EN_PREPARACION`, `LISTO`, `CANCELADO` |
| `enviado_en` | DATETIME(6) | Sí | NULL |  | Envío e inicio de preparación |
| `finalizado_en` | DATETIME(6) | Sí | NULL |  | Instante de listo o cancelación |

## lineas_pedido

Conserva cada plato o adicional con su valoración de venta. Solo editar o retirar en borrador. Congelar al enviar.

| Campo | Tipo y tamaño | NULL | Default | Clave | Contenido |
|---|---|---|---|---|---|
| `id` | BIGINT UNSIGNED | No | AI | PK | Identificador |
| `pedido_id` | BIGINT UNSIGNED | No | — | FK → pedidos.id | Pedido padre |
| `articulo_id` | BIGINT UNSIGNED | No | — | FK → articulos.id | Plato o adicional independiente |
| `nombre` | VARCHAR(120) | No | — |  | Nombre preservado para cuenta y reporte |
| `cantidad` | INT UNSIGNED | No | — |  | Unidades de venta |
| `precio_unitario` | DECIMAL(14,2) | No | — |  | Precio de venta preservado |

## turnos_caja

Vincula apertura, fondo inicial y cierre de cada turno al cajero. Solo cerrar una vez. No recalcular ni sustituir el dinero inicial.

| Campo | Tipo y tamaño | NULL | Default | Clave | Contenido |
|---|---|---|---|---|---|
| `id` | BIGINT UNSIGNED | No | AI | PK | Identificador |
| `fecha` | DATE | No | — |  | Día operativo en Lima |
| `numero` | TINYINT UNSIGNED | No | — |  | Turno del día |
| `cajero_id` | BIGINT UNSIGNED | No | — | FK → usuarios.id | Cajero del turno |
| `dinero_inicial` | DECIMAL(14,2) | No | — |  | Efectivo recibido |
| `abierto_en` | DATETIME(6) | No | now |  | Apertura |
| `cerrado_en` | DATETIME(6) | Sí | NULL |  | Cierre del turno |

## cobros

Conserva el único cobro de cada cuenta y su eventual anulación. Inmutable salvo anulación por Gerencia. Nunca borrar ni reutilizar la clave de cuenta.

| Campo | Tipo y tamaño | NULL | Default | Clave | Contenido |
|---|---|---|---|---|---|
| `id` | BIGINT UNSIGNED | No | AI | PK | Identificador |
| `cuenta_id` | BIGINT UNSIGNED | No | — | FK → cuentas.id UQ | Cuenta pagada íntegramente |
| `turno_id` | BIGINT UNSIGNED | No | — | FK → turnos_caja.id | Turno del cobro |
| `medio` | VARCHAR(8) | No | — |  | Único medio. `EFECTIVO`, `YAPE`, `PLIN`, `TARJETA` |
| `importe` | DECIMAL(14,2) | No | — |  | Total efectivamente cobrado |
| `cobrado_en` | DATETIME(6) | No | now |  | Confirmación de Caja |
| `anulado_en` | DATETIME(6) | Sí | NULL |  | Instante de anulación |
| `anulado_por` | BIGINT UNSIGNED | Sí | NULL | FK → usuarios.id | Gerente responsable |
| `motivo_anulacion` | VARCHAR(255) | Sí | NULL |  | Justificación del cobro anulado |

## comprobantes

El Cajero registra hasta una referencia por cuenta. Puede registrar el tipo antes de la emisión externa y completar el número en la misma fila cuando se emita. El cobro es independiente. Sin eliminación operativa ni integración SUNAT.

| Campo | Tipo y tamaño | NULL | Default | Clave | Contenido |
|---|---|---|---|---|---|
| `id` | BIGINT UNSIGNED | No | AI | PK | Identificador |
| `cuenta_id` | BIGINT UNSIGNED | No | — | FK → cuentas.id UQ | Cuenta referenciada |
| `tipo` | VARCHAR(7) | No | — |  | Tipo externo. `BOLETA`, `FACTURA` |
| `numero` | VARCHAR(64) | Sí | NULL |  | Nulo hasta la emisión. Luego número externo obligatorio como texto, preservando serie y ceros |
| `ruc` | VARCHAR(11) | Sí | NULL |  | FACTURA exige 11 dígitos desde la solicitud. BOLETA exige NULL |
| `razon_social` | VARCHAR(255) | Sí | NULL |  | FACTURA exige texto no vacío desde la solicitud. BOLETA exige NULL |
| `registrado_por` | BIGINT UNSIGNED | No | — | FK → usuarios.id | Cajero responsable |
| `registrado_en` | DATETIME(6) | No | now |  | Primer registro local. Se conserva al completar el número |

## productos

Identifica cada existencia con unidad y clasificación comunes. No cambiar unidad o identidad con operaciones registradas. Conservar referencias.

| Campo | Tipo y tamaño | NULL | Default | Clave | Contenido |
|---|---|---|---|---|---|
| `id` | BIGINT UNSIGNED | No | AI | PK | Identificador |
| `nombre` | VARCHAR(120) | No | — |  | Producto inventariable |
| `categoria` | VARCHAR(20) | No | — |  | Grupo de control. `CARNES`, `POLLO`, `PESCADOS_MARISCOS`, `VERDURAS`, `FRUTAS`, `BEBIDAS`, `ABARROTES`, `LIMPIEZA`, `OTROS` |
| `unidad` | VARCHAR(8) | No | — |  | Unidad base. `KG`, `UNIDAD`, `PAQUETE`, `CAJA`, `LITRO` |
| `clasificacion` | VARCHAR(12) | No | — |  | Almacenamiento obligatorio. `REFRIGERADO`, `CONGELADO`, `SECO` |

## necesidades

Representa una línea de la lista diaria sin cabecera vacía. Gerencia prepara y corrige las líneas de su lista. Sin efecto contable.

| Campo | Tipo y tamaño | NULL | Default | Clave | Contenido |
|---|---|---|---|---|---|
| `id` | BIGINT UNSIGNED | No | AI | PK | Identificador |
| `fecha` | DATE | No | — |  | Día de compra previsto |
| `producto_id` | BIGINT UNSIGNED | No | — | FK → productos.id | Producto requerido |
| `cantidad` | DECIMAL(14,3) | No | — |  | Cantidad en unidad base |
| `gerente_id` | BIGINT UNSIGNED | No | — | FK → usuarios.id | Responsable de la lista |

## compras

Una compra por documento y proveedor, con un total manual y un solo desembolso sin crédito. Separar compras ante documentos o proveedores independientes. Congelar valores al pagar y datos recibidos al confirmar recepción. Sin borrado.

| Campo | Tipo y tamaño | NULL | Default | Clave | Contenido |
|---|---|---|---|---|---|
| `id` | BIGINT UNSIGNED | No | AI | PK | Identificador |
| `fecha` | DATE | No | — |  | Fecha del documento |
| `registrada_por` | BIGINT UNSIGNED | No | — | FK → usuarios.id | Administrador o Gerente |
| `total_manual` | DECIMAL(14,2) | Sí | NULL |  | Transcripción de Gerencia |
| `estado` | VARCHAR(18) | No | PENDIENTE_DE_PAGO |  | Estado del desembolso. `PENDIENTE_DE_PAGO`, `PAGADA` |
| `medio` | VARCHAR(13) | Sí | NULL |  | Medio único de compra. `EFECTIVO`, `TRANSFERENCIA` |
| `pagada_en` | DATETIME(6) | Sí | NULL |  | Instante del desembolso |
| `pagada_por` | BIGINT UNSIGNED | Sí | NULL | FK → usuarios.id | Gerente que desembolsa |

## lineas_compra

Conserva cantidad solicitada, proveedor literal e importes de origen sin fórmulas. No cambiar producto ni cantidad tras recepción o pago. Sin borrado de líneas contabilizadas.

| Campo | Tipo y tamaño | NULL | Default | Clave | Contenido |
|---|---|---|---|---|---|
| `id` | BIGINT UNSIGNED | No | AI | PK | Identificador |
| `compra_id` | BIGINT UNSIGNED | No | — | FK → compras.id | Compra del documento de origen |
| `producto_id` | BIGINT UNSIGNED | No | — | FK → productos.id | Mercadería |
| `proveedor` | VARCHAR(160) | No | — |  | Nombre textual del mismo proveedor en cada línea de la compra |
| `cantidad` | DECIMAL(14,3) | No | — |  | Cantidad comprada |
| `precio_manual` | DECIMAL(16,4) | Sí | NULL |  | Precio unitario transcrito |
| `importe_manual` | DECIMAL(14,2) | Sí | NULL |  | Importe de línea transcrito |
| `necesidad_id` | BIGINT UNSIGNED | Sí | NULL | FK → necesidades.id UQ | Origen de uso único, vacío en compras directas e históricas |

## recepciones

Agrupa las verificaciones confirmadas conjuntamente por Gerencia. Insertar solo al confirmar con sus líneas. Inmutable.

| Campo | Tipo y tamaño | NULL | Default | Clave | Contenido |
|---|---|---|---|---|---|
| `id` | BIGINT UNSIGNED | No | AI | PK | Identificador |
| `gerente_id` | BIGINT UNSIGNED | No | — | FK → usuarios.id | Responsable de recepción |
| `confirmada_en` | DATETIME(6) | No | now |  | Instante de entrada para desempatar vencimientos |

## lineas_recepcion

Registra cantidades y excepciones de recepción y sirve de origen para el saldo por vencimiento. Solo insertar al confirmar. Cada línea comprada admite una recepción de cierre, incluso con faltante documentado.

| Campo | Tipo y tamaño | NULL | Default | Clave | Contenido |
|---|---|---|---|---|---|
| `id` | BIGINT UNSIGNED | No | AI | PK | Identificador |
| `recepcion_id` | BIGINT UNSIGNED | No | — | FK → recepciones.id | Confirmación de origen |
| `linea_compra_id` | BIGINT UNSIGNED | No | — | FK → lineas_compra.id UQ | Fuente de producto y cantidad comprada |
| `recibida` | DECIMAL(14,3) | No | — |  | Cantidad observada antes de devolver. El faltante es la diferencia positiva entre comprada y recibida |
| `aceptada` | DECIMAL(14,3) | No | — |  | Cantidad incorporada. La devolución es recibida menos aceptada |
| `observacion_faltante` | VARCHAR(255) | Sí | NULL |  | Observación del faltante |
| `motivo_devolucion` | VARCHAR(255) | Sí | NULL |  | Observación de devolución por defecto |
| `vence_el` | DATE | Sí | NULL |  | Vencimiento aplicable a lo aceptado |

## salidas

Registra internamente una entrega o una baja motivada sin duplicar cantidades. Solo Gerencia inserta con el consumo correspondiente. Sin edición ni borrado.

| Campo | Tipo y tamaño | NULL | Default | Clave | Contenido |
|---|---|---|---|---|---|
| `id` | BIGINT UNSIGNED | No | AI | PK | Identificador |
| `gerente_id` | BIGINT UNSIGNED | No | — | FK → usuarios.id | Responsable |
| `tipo` | VARCHAR(14) | No | — |  | Causa de salida. `ENTREGA_COCINA`, `VENCIDO`, `MALOGRADO` |
| `motivo` | VARCHAR(255) | Sí | NULL |  | Motivo de baja |
| `registrada_en` | DATETIME(6) | No | now |  | Momento del descuento |

## consumos_recepcion

Distribuye una salida entre entradas existentes para conocer el remanente por fecha. Solo insertar junto con la salida. Sin edición ni borrado.

| Campo | Tipo y tamaño | NULL | Default | Clave | Contenido |
|---|---|---|---|---|---|
| `id` | BIGINT UNSIGNED | No | AI | PK | Identificador |
| `salida_id` | BIGINT UNSIGNED | No | — | FK → salidas.id | Entrega o baja |
| `linea_recepcion_id` | BIGINT UNSIGNED | No | — | FK → lineas_recepcion.id | Entrada afectada |
| `cantidad` | DECIMAL(14,3) | No | — |  | Cantidad descontada de esta entrada |

## categorias_gasto

Distingue categorías por nombre sin repetir etiquetas en cada gasto. Conservar la identidad de categorías usadas. Sin módulo adicional.

| Campo | Tipo y tamaño | NULL | Default | Clave | Contenido |
|---|---|---|---|---|---|
| `id` | BIGINT UNSIGNED | No | AI | PK | Identificador |
| `nombre` | VARCHAR(100) | No | — |  UQ | Nombre diferenciador |

## gastos

Registra una sola vez el gasto y su pago, incluido el egreso menor de caja. Administrador gestiona generales y extraordinarios. Gerencia registra menores. Conservar pagos y vínculos de caja.

| Campo | Tipo y tamaño | NULL | Default | Clave | Contenido |
|---|---|---|---|---|---|
| `id` | BIGINT UNSIGNED | No | AI | PK | Identificador |
| `categoria_id` | BIGINT UNSIGNED | No | — | FK → categorias_gasto.id | Categoría nominal |
| `tipo` | VARCHAR(15) | No | — |  | Clase de gasto. `GENERAL`, `EXTRAORDINARIO`, `MENOR_CAJA` |
| `concepto` | VARCHAR(255) | No | — |  | Descripción |
| `importe` | DECIMAL(14,2) | No | — |  | Importe en PEN |
| `fecha` | DATE | No | — |  | Fecha del gasto |
| `codigo_comprobante` | VARCHAR(64) | No | — |  | Código consignado |
| `registrado_por` | BIGINT UNSIGNED | No | — | FK → usuarios.id | Autor del registro |
| `turno_id` | BIGINT UNSIGNED | Sí | NULL | FK → turnos_caja.id | Solo gasto menor |
| `estado` | VARCHAR(9) | No | PENDIENTE |  | Estado de pago. `PENDIENTE`, `PAGADO` |
| `pagado_el` | DATE | Sí | NULL |  | Fecha del pago |
| `medio` | VARCHAR(40) | Sí | NULL |  | Medio consignado, EFECTIVO en menores |
| `pagado_por` | BIGINT UNSIGNED | Sí | NULL | FK → usuarios.id | Responsable del pago |
