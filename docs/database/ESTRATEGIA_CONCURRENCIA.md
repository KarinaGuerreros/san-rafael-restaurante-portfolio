# Integridad transaccional y concurrencia · v1.3

## Protocolo de escritura

Diseño para InnoDB con aislamiento READ COMMITTED y transacciones explícitas de Laravel. Las [lecturas con bloqueo de InnoDB](https://dev.mysql.com/doc/refman/8.4/en/innodb-locking-reads.html) se aplican a filas base por PK, dentro de la transacción. Nunca depender de bloquear una suma o una fila inexistente. Toda vía de escritura, incluidas las reejecuciones, debe tomar primero el mismo bloqueo padre. El cliente no tiene acceso directo a MySQL.

1. Autenticar, validar formato, escala y alcance según la [matriz](../portfolio/PERMISOS.md). Iniciar la transacción y verificar de nuevo usuario activo y cargo con bloqueo compartido. Para administración de usuarios, bloquear las filas afectadas por id creciente con bloqueo exclusivo.
2. Para escrituras con efecto de negocio sujetas a reintentos, el emisor genera una clave aleatoria de 16 bytes por intención y la conserva desde el primer envío hasta conocer el resultado, incluso tras doble pulsación, desconexión o reinicio del dispositivo. Verificar exactamente 16 bytes antes de escribir. La clave es la PK de solicitudes. Insertar en `solicitudes` con operación, actor y huella del contenido canónico, incluidos recurso, importes exactos y versión cuando corresponda. Excluir credenciales y datos de sesión. No almacenar cuerpos HTTP ni registrar lecturas o actividad general del personal.
3. Ante duplicado de esa clave, revertir el intento y leer el registro confirmado en una nueva transacción. Si actor, operación y huella coinciden y la autorización sigue vigente, devolver la referencia al resultado ya aplicado. Si difieren, rechazar por conflicto sin divulgar información. Si el primer intento revierte no queda reserva confirmada. No interpretar otras violaciones UNIQUE como reintentos exitosos.
4. Bloquear exclusivamente las filas necesarias mediante FOR UPDATE, siempre en el mismo orden. Para servicio, turno → mesa → cuenta → pedidos → líneas → artículos → cobro → comprobante. Para compras, compra → líneas de compra → productos → líneas de recepción. Para gastos, turno si aplica → gasto. Omitir grupos ajenos a la operación. Dentro de cada grupo usar id ascendente, aun si luego se distribuye por antigüedad. Si se anticiparon identificadores sin bloqueo, releer y validar sus vínculos tras bloquear.
5. Comprobar estados actuales, ejecutar todos los cambios y completar `resultado_id` con el recurso principal. No confirmar reservas sin resultado. Confirmar todo junto. Ante error revertir la transacción completa. Reintentar de forma acotada con la misma clave y una pausa variable solo ante interbloqueo o espera agotada. Con resultado de red incierto consultar la clave antes de repetir. Nunca repetir automáticamente un desembolso externo.
6. Tras confirmar, publicar avisos locales y permitir impresión. Si falla un aviso, refrescar la pantalla desde el estado persistido. No mantener bloqueos esperando al operador, a la impresora o a Internet.

Una intención repetida con claves diferentes requiere además una restricción de negocio o una transición de estado. Dos entregas independientes con igual cantidad pueden ser reales. No deduplicarlas por similitud. Conservar la referencia de idempotencia mientras pueda reenviarse la operación.

## Sesión compartida de Cocina

El servidor local mantiene una única sesión activa para la cuenta de la pantalla exclusiva. Al iniciar sesión por turno, serializar la sustitución de sesión por identidad de Cocina e invalidar la anterior antes de admitir la nueva. En cada operación comprobar la sesión vigente y el cargo, también al confirmar un cambio de estado. No depender únicamente de la unicidad del usuario en MySQL.

Durante una ausencia bloquear la pantalla y requerir desbloqueo para volver a utilizarla. Al cerrar sesión o restablecer la credencial invalidar el acceso anterior. Solo Administrador restablece la cuenta. Tras autenticarse, leer la cola persistida sin reenviar pedidos. Se mantienen los cinco cargos y el almacenamiento local de sesiones.

## Mesas, pedidos y Cocina

- **Ocupación simultánea.** Verificar el cargo de Atención, bloquear la mesa por id y comprobar que esté libre. Abrir la cuenta con el usuario autenticado en `cuentas.mozo_id`, sin aceptar otra asignación del cliente. Solo ese mozo puede consultar como Atención la cuenta de la mesa y registrar pedidos en ella mientras esté abierta. Revalidar la asignación en el servidor en cada acceso. Al cerrar termina el permiso, sin borrar el mozo histórico. La unicidad de `mesa_activa` resuelve incluso dos aperturas competidoras. Si ya existe ocupación, no crear otra ni conceder acceso al segundo mozo. En recojo y delivery exigir mesa nula y validar los datos de entrega.
- **Pedidos simultáneos.** Cada alta bloquea la cuenta y exige que esté abierta, sin anulación ni cobro. Dos pedidos distintos autorizados pueden añadirse en serie sin sobrescribir detalles. Para editar, retirar líneas o enviar, bloquear además el pedido, comparar autor y versión, exigir estado de Cocina nulo e incrementar la versión por cada operación que cambie cabecera o líneas, incluido el envío. Repetir bajo bloqueo la comprobación de cuenta abierta, autorización y pertenencia del pedido a esa cuenta. Nunca reasignar pedido, autor o mesa. Ante versión obsoleta devolver conflicto y recargar.
- **Envío.** Verificar que haya líneas y artículos disponibles. Tomar los valores actuales de la carta para fijar precio y nombre al enviar. Esta elección técnica protege el consumo ya enviado frente a cambios posteriores. Registrar inicio y EN_PREPARACION juntos. No aceptar cambios de contenido después, aunque otra solicitud haya empezado antes. Ordenar la cola por enviado_en, id.
- **Resolución.** Cocina bloquea cuenta y pedido. Desde EN_PREPARACION registra LISTO o CANCELADO y finalizado_en en una sola escritura. El primero que confirma gana. El otro intento no sustituye el estado final. LISTO avisa a Atención. CANCELADO conserva los detalles y deja de sumar al total abierto. Si un cobro ya fijó el importe, rechazar una cancelación que alteraría su detalle, incluso si conserva el mismo total. El paso a LISTO sigue disponible para un pedido en preparación ya cobrado. Una incidencia financiera corresponde a Gerencia. No crear devoluciones automáticas ni anular el cobro desde Cocina.

## Turnos, cobro y anulación

- La apertura inserta el turno del día local con dinero inicial. La combinación fecha y número evita duplicarlo. El cierre bloquea el turno del Cajero y fija la hora solo si seguía abierto. Un cobro o gasto menor competidor debe verificar que el turno continúe abierto tras adquirir el bloqueo. No calcular diferencias.
- Para cobrar, verificar Cajero y turno propio vigente. Bloquear mesa si existe, cuenta y pedidos con sus líneas. Confirmar que la cuenta siga abierta, sin anulación ni cobro previo. No perder borradores en un cierre concurrente. Si hay pedidos sin enviar o cambió el detalle que Caja confirmó, rechazar el intento y refrescar antes de cobrar.
- Exigir al menos una línea enviada y no cancelada. Comparar bajo bloqueo los identificadores de pedidos y líneas, cantidades y precios con los que Caja confirmó. No basta comparar totales iguales. Recalcular **solo la venta** en PEN sumando cantidad por precio unitario congelado de las líneas enviadas y no canceladas. Exigir coincidencia íntegra con el importe confirmado y exactamente un medio permitido. Insertar el cobro y asignar el mismo instante UTC a cobrado_en y cerrada_en en la misma transacción. Rechazar cualquier cierre directo o cambio posterior de cerrada_en. Si falla cualquiera de las dos escrituras, revertir ambas. El cambio de la columna virtual libera la mesa. La unicidad de cuenta en cobros impide un segundo pago incluso con otra clave HTTP.
- Ante carrera entre cobro y cancelación, el bloqueo de cuenta fija el orden. Si gana la cancelación, revisar el nuevo total antes de confirmar. Si gana Caja, el cobro queda preservado. Las anulaciones por Gerencia bloquean primero la cuenta y luego el cobro cuando exista, comprueban que el hecho a anular no esté ya anulado y exigen motivo no vacío, autor e instante juntos. La anulación de cobro conserva el original y lo excluye de los ingresos vigentes. Nunca borrar, insertar un segundo cobro ni reocupar una mesa ya liberada.

### Anulación excepcional de cuenta sin pago

1. Gerencia identifica la cuenta original y consigna un motivo no vacío. Validar su cargo, la clave de reintento y el identificador de cuenta. Nunca operar solo por número de mesa.
2. En la misma transacción bloquear la mesa si existe, la cuenta y sus pedidos en orden estable. Comprobar bajo el bloqueo de cuenta que no existe ningún cobro, ni siquiera uno anulado. Todos los escritores de cobros y pedidos deben tomar antes ese bloqueo. Rechazar si la atención cambió, si ya cerró o si algún pedido está EN_PREPARACION. No cancelar pedidos automáticamente. LISTO y CANCELADO no impiden la anulación.
3. Registrar en cuentas el Gerente en anulada_por, su motivo en motivo_anulacion y el mismo instante UTC en anulada_en y cerrada_en. La columna virtual mesa_activa queda nula. Al confirmar se liberan la mesa y la asignación a la vez. Mantener el autor, los pedidos y sus detalles. No generar cobro ficticio, ingreso, salida de almacén ni reversión automática de existencias.
4. Si falla cualquier validación o escritura, revertir todo. Si gana Caja, el cobro excluye la anulación sin pago. Si gana Gerencia, Caja encuentra la cuenta cerrada. Un reintento de la misma solicitud devuelve el resultado original sin tocar una nueva ocupación. La anulación posterior de un cobro es una operación distinta y no reabre la mesa.

### Registro local del comprobante

El Cajero registra el tipo y, al solicitar factura, el RUC y la razón social en la misma fila. Bloquear la cuenta referenciada y luego su comprobante si existe. Si el sistema externo ya emitió, incluir el número. En caso contrario conservarlo nulo y completarlo en esa fila al emitirse, incluso si la cuenta ya está pagada. No mantener transacciones abiertas durante la espera externa. El registro del número no cambia el cobro, el turno ni la ocupación.

Un segundo intento con el mismo número no crea otra fila. Rechazar intentos de sustituir o borrar un número registrado. La referencia única por cuenta protege las altas concurrentes. Caja puede cobrar sin Internet y sin esperar la emisión. No hay integración SUNAT.

## Compras y recepción

**Alta v1.3.** Tras autenticar y reservar la intención, bloquear por PK ascendente las necesidades indicadas y verificar versión, producto y ausencia de vínculo. Editar exige el mismo bloqueo. Antes de insertar la cabecera, bloquear productos en orden ascendente y leer documentos candidatos bajo READ COMMITTED. Las altas coincidentes comparten al menos un producto. Si se requiere revisión, revertir también la reserva. Revalidar al confirmar. La restricción única impide reutilizar una necesidad incluso con otra clave. Una compra directa no declara necesidad. Ver Compras.

1. Administrador o Gerente registra una cabecera pendiente por documento y desembolso, con el nombre del proveedor como texto en cada línea. Si hay proveedores o documentos independientes, separar las compras incluso si coinciden fechas o importes. Verificar la correspondencia con el documento y la consistencia del proveedor entre líneas al registrar, modificar y pagar. Solo Gerencia transcribe valores monetarios. Los nulos permiten separar estas dos intervenciones. Bloquear cabecera y líneas durante cada cambio. No autocompletar importes, comparar con productos aritméticos ni modificar el total al cambiar cantidades.
2. Para desembolsar exigir estado pendiente, al menos una línea, valores manuales completos y medio permitido. Gerencia cambia estado, medio, autor e instante juntos. El importe del desembolso es el total transcrito. Una segunda orden con otra clave encuentra PAGADA y se rechaza. Después del desembolso impedir nuevas líneas y cambios de cantidades, importes o medio. No tocar existencias.
3. Una verificación conjunta puede incluir líneas de compras distintas sin unir sus desembolsos. Para confirmar recepción bloquear todas las compras de origen en orden de id, después sus líneas y productos, verificar que ninguna línea se repita en la petición ni esté confirmada. Comparar con la cantidad comprada bloqueada. Si la recibida es inferior, exigir observación del faltante y mostrar la diferencia positiva entre comprada y recibida. Sin faltante dejar la observación correspondiente nula. Conservar inmutables el vínculo de compra, el producto y la cantidad comprada tras confirmar, incluso si queda pendiente el desembolso. No imponer igualdad ni confundir una devolución con un faltante.
4. La cantidad devuelta se obtiene de recibida menos aceptada. Exigir motivo si es positiva. Conservar esa diferencia de forma exacta mediante las dos cantidades inmutables. Registrar clasificación del producto y vencimiento aplicable. Insertar cabecera y líneas en una transacción. Una recepción sin líneas no se confirma. No exigir que la compra esté pagada para determinar la entrada.
5. La entrada nace de la fila confirmada. La unicidad de `linea_compra_id` impide que otra recepción contabilice el mismo origen incluso con otra clave. Revertir toda la segunda operación ante solapamiento. La garantía depende de identificar la misma línea de origen, no detecta documentos de compra duplicados con otros identificadores. Véase P3.

## Inventario

Para cada entrega o baja, Gerencia bloquea primero el producto y después las entradas candidatas. Una recepción concurrente adquiere también el bloqueo del producto antes de insertar. Una vez adquirido, releer las aceptaciones y los consumos confirmados. Todos los escritores respetan esta exclusión por producto.

- Calcular cada remanente en escala 3 según el [diseño](DISENO_FISICO_MYSQL.md). Distribuir por vencimiento ascendente, con las entradas sin fecha al final. Desempatar por confirmación, recepción y línea. La baja VENCIDO usa solo entradas vencidas. Las demás salidas usan entradas vigentes. No descontar automáticamente por fecha.
- Exigir al menos una imputación positiva. Rechazar entradas repetidas en la solicitud antes de comparar saldos. Verificar unidad, producto común y que ninguna cantidad aplicada supere el remanente de su entrada. La suma distribuida debe igualar la cantidad solicitada. Si falta saldo, revertir por completo. Insertar una salida y sus consumos, sin segunda actualización de un saldo agregado. No admitir consumos adicionales sobre una salida ya confirmada. La entrega surte efecto en ese registro, sin confirmación de Cocina.
- Dos salidas que compiten por las últimas unidades se serializan. La segunda encuentra el saldo ya reducido. El índice único del par salida y entrada evita duplicar una imputación interna. Ni los vencimientos avisados ni la preparación cambian saldos.

## Gastos

El Administrador registra gastos generales o extraordinarios. Para pagar un pendiente bloquear el gasto y exigir transición única con fecha, medio y responsable. Un gasto menor lo registra Gerencia en el turno abierto, pagado en efectivo y con la fecha del desembolso. Su importe reduce el efectivo disponible una vez desde la misma fila. No insertar un pago de compra ni un segundo egreso.

## Pruebas previstas, sin ejecución

| Caso | Resultado exigido |
|---|---|
| Aperturas concurrentes en la misma mesa | Una cuenta abierta |
| Reintentar envío tras perder la respuesta | Mismo pedido y una aparición en cola |
| Editar mientras se envía | Versión obsoleta rechazada o envío del contenido actualizado tras recargar |
| Dos cobros o cobro contra cierre | Un cobro como máximo y ninguno imputado después del cierre |
| Dos recepciones del mismo origen | Una entrada confirmada |
| Comprar 10, recibir 9, devolver 2, reintentar, entregar 3, vender y dar de baja 1 | Saldos sucesivos 0, 7 al confirmar, 7, 4, 4 y 3 |
| Saldo de 1,250 kg y dos entregas de 0,800 kg | Solo una se confirma y quedan 0,450 kg |
| Fallo tras insertar cabecera antes de completar detalles | Sin cabecera, consumos ni confirmación parcial visibles |
| Dos accesos simultáneos de Cocina y ausencia del operador | Solo la sesión vigente puede actuar. La pantalla bloqueada exige desbloqueo |
| Dos documentos del mismo proveedor o dos proveedores distintos | Compras independientes y un desembolso por cada una |
| Factura sin número al cobrar y emisión posterior | RUC y razón social desde la solicitud. Una fila completada sin repetir el pago |
| Factura sin RUC o boleta con datos de factura | Operación rechazada |
| Anulación sin motivo, por otro cargo o con un pedido en preparación | No hay cambios. La cuenta permanece abierta y asignada |
| Anulación válida con pedidos listos | Cierre y liberación simultáneos sin cobro ni cambio de inventario |
| Cobro y anulación sin pago simultáneos | Solo un cierre confirmado. El perdedor no altera el resultado |
| Reintento de anulación tras reutilizar la mesa | La nueva atención y su mozo no cambian |
