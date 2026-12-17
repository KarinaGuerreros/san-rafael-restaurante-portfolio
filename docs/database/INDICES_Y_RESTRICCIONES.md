# Índices y restricciones · MySQL 8.4 · v1.3

## Reglas comunes

- La PRIMARY KEY es `id` excepto en `solicitudes`, donde es `clave`. Hay 49 índices secundarios en total. Los índices son BTREE ascendentes en el orden indicado. — indica ausencia de índices adicionales de esa clase. Los índices que empiezan por una FK ya cubren su búsqueda. Crear los índices antes de declarar las FK para evitar duplicados.
- Cada campo marcado FK en el [diccionario](DICCIONARIO_DATOS.md) referencia exactamente el `id` indicado, con tipo y signo idénticos. Omitir acciones explícitas ON UPDATE y ON DELETE para mantener el comportamiento restrictivo de InnoDB. Sin cascadas ni puesta a NULL. No modificar PK. Solo admitir retiradas de borradores o líneas de trabajo según el diccionario.
- Nombrar los objetos con prefijo fk, uq, ix o ck, seguido de tabla y ordinal de dos dígitos separados por guion bajo. Numerar por clase en orden de aparición, empezando en 01. Para FK seguir el orden de columnas. Para CHECK aplicar primero, por orden de campo, un control de texto no vacío tras recortar espacios a cada VARCHAR sin dominio enumerado excepto articulos.descripcion, que admite texto vacío en v1.2. Después aplicar los predicados específicos en orden, agrupando cada regla compuesta en un solo CHECK.
- CHECK siempre activo. Para un campo opcional admitir explícitamente su ausencia cuando proceda. Cuando una rama lo exige, requerir presencia además de comparar el valor, evitando que UNKNOWN acepte un conjunto incompleto. Las listas de códigos son cerradas. No incluir en CHECK consultas a otras filas, reloj, identificadores autoincrementales ni comprobaciones de cargo. Los controles que involucran FK opcionales se detallan al final como obligaciones transaccionales.
- Las dos columnas virtuales del diccionario aprovechan la [unicidad con múltiples NULL en MySQL](https://dev.mysql.com/doc/refman/8.4/en/create-index.html). Una limita Cocina a una cuenta y otra impide dos ocupaciones abiertas de la misma mesa, sin limitar el histórico ni los pedidos sin mesa.

## Catálogo por tabla

### usuarios

- UNIQUE `(login)`, `(marca_cocina)`
- INDEX —
- CHECK cargo ∈ {ADMINISTRADOR, GERENTE, CAJERO, ATENCION, COCINA}. activo en {0,1}.

### solicitudes

- UNIQUE —
- INDEX `(actor_id)`
- CHECK Sin comprobaciones adicionales.

### articulos

- UNIQUE —
- INDEX `(categoria,disponible)`
- CHECK tipo ∈ {PLATO, ADICIONAL}. categoria ∈ {Parrillas, Carnes, Pollo, Pescados, Entradas, Ensaladas, Bebidas, Postres}. precio ≥ 0. disponible en {0,1}. PLATO exige categoria presente.

### mesas

- UNIQUE `(numero)`
- INDEX —
- CHECK numero entre 1 y 10 inclusive.

### cuentas

- UNIQUE `(mesa_activa)`
- INDEX `(cerrada_en,abierta_en)`, `(mesa_id)`, `(mozo_id)`, `(anulada_por)`
- CHECK modalidad ∈ {MESA, RECOJO, DELIVERY}. DELIVERY exige los tres datos de entrega presentes, en otras modalidades los tres son nulos. cerrada_en ausente o posterior o igual a abierta_en. motivo_anulacion y anulada_en ambos presentes o ambos ausentes. Anular la cuenta sin pago exige cerrada_en presente e igual a anulada_en. El motivo debe contener texto. Un cierre ordinario deja nulos los datos de anulación de cuenta.

### pedidos

- UNIQUE —
- INDEX `(cuenta_id)`, `(estado_cocina,enviado_en)`, `(mozo_id)`
- CHECK estado_cocina ∈ {EN_PREPARACION, LISTO, CANCELADO}. Exactamente una rama del ciclo de Cocina descrito abajo. version ≥ 1.

### lineas_pedido

- UNIQUE —
- INDEX `(pedido_id)`, `(articulo_id)`
- CHECK precio_unitario ≥ 0. cantidad > 0.

### turnos_caja

- UNIQUE `(fecha,numero)`
- INDEX `(cajero_id,cerrado_en)`
- CHECK dinero_inicial ≥ 0. numero en {1,2}. cerrado_en ausente o ≥ abierto_en.

### cobros

- UNIQUE `(cuenta_id)`
- INDEX `(turno_id,cobrado_en)`, `(cobrado_en)`, `(anulado_por)`
- CHECK medio ∈ {EFECTIVO, YAPE, PLIN, TARJETA}. importe ≥ 0. anulado_en y motivo_anulacion ambos ausentes o presentes. Si existe, anulado_en ≥ cobrado_en.

### comprobantes

- UNIQUE `(cuenta_id)`
- INDEX `(registrado_por)`
- CHECK tipo ∈ {BOLETA, FACTURA}. Aplicar la regla fiscal de fila indicada abajo.

### productos

- UNIQUE —
- INDEX `(nombre)`
- CHECK categoria ∈ {CARNES, POLLO, PESCADOS_MARISCOS, VERDURAS, FRUTAS, BEBIDAS, ABARROTES, LIMPIEZA, OTROS}. unidad ∈ {KG, UNIDAD, PAQUETE, CAJA, LITRO}. clasificacion ∈ {REFRIGERADO, CONGELADO, SECO}. CARNES exige KG.

### necesidades

- UNIQUE —
- INDEX `(fecha)`, `(producto_id)`, `(gerente_id)`
- CHECK cantidad > 0.

### compras

- UNIQUE —
- INDEX `(fecha)`, `(registrada_por)`, `(pagada_por)`
- CHECK total_manual ≥ 0. estado ∈ {PENDIENTE_DE_PAGO, PAGADA}. medio ∈ {EFECTIVO, TRANSFERENCIA}. Estado y datos de desembolso según regla de compra inferior.

### lineas_compra

- UNIQUE `(necesidad_id)` · varios NULL permitidos
- INDEX `(compra_id)`, `(producto_id)`
- CHECK precio_manual ≥ 0. importe_manual ≥ 0. cantidad > 0. precio_manual e importe_manual ambos presentes o ambos ausentes.

### recepciones

- UNIQUE —
- INDEX `(confirmada_en)`, `(gerente_id)`
- CHECK Sin comprobaciones adicionales.

### lineas_recepcion

- UNIQUE `(linea_compra_id)`
- INDEX `(recepcion_id)`, `(vence_el)`
- CHECK recibida ≥ 0. aceptada ≥ 0. aceptada ≤ recibida. recibida > aceptada exige motivo_devolucion y la igualdad exige motivo nulo.

### salidas

- UNIQUE —
- INDEX `(gerente_id)`
- CHECK tipo ∈ {ENTREGA_COCINA, VENCIDO, MALOGRADO}. ENTREGA_COCINA exige motivo nulo. VENCIDO o MALOGRADO exige motivo presente.

### consumos_recepcion

- UNIQUE `(salida_id,linea_recepcion_id)`
- INDEX `(linea_recepcion_id)`
- CHECK cantidad > 0.

### categorias_gasto

- UNIQUE `(nombre)`
- INDEX —
- CHECK Sin comprobaciones adicionales.

### gastos

- UNIQUE —
- INDEX `(fecha)`, `(tipo,fecha)`, `(turno_id,fecha)`, `(pagado_el)`, `(categoria_id)`, `(registrado_por)`, `(pagado_por)`
- CHECK tipo ∈ {GENERAL, EXTRAORDINARIO, MENOR_CAJA}. estado ∈ {PENDIENTE, PAGADO}. Estado y tipo según regla de gasto inferior. importe > 0.

## Predicados compuestos de fila

1. **Ciclo de Cocina.** Borrador con los tres campos estado_cocina, enviado_en y finalizado_en nulos. En preparación con estado presente EN_PREPARACION, envío presente y final nulo. Terminado con estado presente LISTO o CANCELADO, envío y final presentes y final ≥ envío. Solo se admite una rama.
2. **Compra.** PENDIENTE_DE_PAGO implica medio y pagada_en nulos. PAGADA exige medio, pagada_en y total_manual presentes. No calcular importes, ni siquiera como validación de igualdad.
3. **Gasto.** PENDIENTE exige pagado_el y medio ausentes. PAGADO exige ambos presentes. MENOR_CAJA exige además PAGADO y medio EFECTIVO.

4. **Comprobante.** En FACTURA exigir ruc presente, de longitud 11 y formado solo por dígitos del 0 al 9, y razon_social presente y no vacía tras recortar espacios. En BOLETA exigir ambos nulos. En ambos tipos numero es nulo hasta la emisión o contiene texto no vacío. La aplicación exige el número al registrar la emisión y protege el valor ya registrado.

## Controles fuera de CHECK

- En servicio presencial, asignar al usuario de Atención que abre la cuenta. Prohibir cambios de mozo o mesa durante la atención. La ocupación y el acceso por asignación terminan al fijar cerrada_en. Conservar la FK al mozo.
- Un cierre ordinario exige un cobro íntegro y único. Para anular sin pago exigir Gerente, motivo, ausencia de cobro y de pedidos EN_PREPARACION. Verificar todo bajo bloqueo antes de cerrar. La anulación posterior de un cobro solo afecta a cobros.
- Cada compra agrupa un único documento y proveedor. Validar la coherencia de los nombres por línea en el conjunto de la compra. Separar proveedores o documentos independientes. No inferir la identidad de un documento por nombre, fecha o total.
- La unicidad de marca_cocina limita las cuentas. La exclusión de sesiones simultáneas se aplica en el servidor local y el bloqueo durante ausencias en la pantalla.

Las [limitaciones de CHECK](https://dev.mysql.com/doc/refman/8.4/en/create-table-check-constraints.html) hacen necesario distinguir controles de fila de operaciones entre registros. Laravel debe verificar, bajo los [bloqueos previstos](ESTRATEGIA_CONCURRENCIA.md), que mesa_id esté presente exactamente en MESA, que cada autor de anulación o pago exista exactamente cuando haya tal evento y que turno_id de gastos exista exactamente en MENOR_CAJA. Exigir los cargos autorizados, los diez números de mesa y una cuenta de Cocina al inicializar. La unicidad garantiza máximos, no la población inicial.

Los índices de cola y recepción apoyan el acceso por estado y antigüedad. Ordenar las entradas del producto por vencimiento, con fechas nulas al final, y luego por confirmación, id de recepción e id de línea. El índice de cabecera por sí solo no garantiza el orden de la consulta combinada. Los de fecha y turno acotan reportes. La unicidad de linea_compra_id impide contabilizar dos veces la misma línea de origen. No hay unicidad por nombre de proveedor, fecha de compra ni monto.

## Revisión de índices del diseño v1.0

- Se suprime la clave única secundaria de solicitudes al promover la clave de reintento a primaria. No hay referencias al identificador anterior. Se mantiene el índice del actor. La PK binaria amplía la referencia en ese índice y las inserciones aleatorias pueden dispersarse. La simplificación elimina un identificador y un índice sin prometer una mejora medida.
- Se retira el índice aislado de compras por pagada_en. El reporte aprobado usa fecha de compra y el desembolso se registra por PK. Permanecen los accesos por fecha de gasto, pago de gasto, turno y cobro porque responden a consultas distintas.
- Se omite el sufijo id en seis declaraciones secundarias de pedidos, líneas de pedido, líneas de compra, recepciones y líneas de recepción. [InnoDB extiende los índices secundarios con la PK](https://dev.mysql.com/doc/refman/8.4/en/index-extensions.html). Es una simplificación de la declaración. Conservar el desempate explícito por id en las consultas, incluida la cola ordenada por enviado_en e id.
- Un CHECK de fila no prueba la existencia del cobro ni la suficiencia del saldo acumulado. Una FK tampoco impide cambiar la mesa por otra existente. Estos controles exigen el protocolo de escritura documentado. El diseño no autoriza editar directamente los saldos o cierres.
