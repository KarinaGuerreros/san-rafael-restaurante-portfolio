# Inventario obtenido de MySQL 8.4 · v1.3

20 tablas InnoDB · 135 columnas · 20 PK · 31 FK restrictivas · 49 índices secundarios · 76 CHECK activos.

Las columnas de texto usan utf8mb4. Se indica la intercalación en cada fila.

## usuarios

| Campo | Tipo | Nulo | Predeterminado | Atributos o expresión | Intercalación |
|---|---|---|---|---|---|
| id | bigint unsigned | NO | — | auto_increment | — |
| nombre | varchar(120) | NO | — | — | utf8mb4_0900_ai_ci |
| login | varchar(80) | NO | — | — | utf8mb4_0900_ai_ci |
| password | varchar(255) | NO | — | — | utf8mb4_0900_bin |
| cargo | varchar(16) | NO | — | — | utf8mb4_0900_bin |
| activo | tinyint unsigned | NO | 1 | — | — |
| marca_cocina | tinyint unsigned | YES | — | if((`cargo` = _utf8mb4\'COCINA\'),1,NULL) | — |

- `PRIMARY` UNIQUE (id)
- `uq_usuarios_01` UNIQUE (login)
- `uq_usuarios_02` UNIQUE (marca_cocina)
- `ck_usuarios_01` (char_length(trim(`nombre`)) > 0)
- `ck_usuarios_02` (char_length(trim(`login`)) > 0)
- `ck_usuarios_03` (char_length(trim(`password`)) > 0)
- `ck_usuarios_04` (`cargo` in (_utf8mb4\'ADMINISTRADOR\',_utf8mb4\'GERENTE\',_utf8mb4\'CAJERO\',_utf8mb4\'ATENCION\',_utf8mb4\'COCINA\'))
- `ck_usuarios_05` (`activo` in (0,1))

## solicitudes

| Campo | Tipo | Nulo | Predeterminado | Atributos o expresión | Intercalación |
|---|---|---|---|---|---|
| clave | binary(16) | NO | — | — | — |
| actor_id | bigint unsigned | NO | — | — | — |
| operacion | varchar(64) | NO | — | — | utf8mb4_0900_ai_ci |
| huella | binary(32) | NO | — | — | — |
| resultado_id | bigint unsigned | YES | NULL | — | — |
| registrada_en | datetime(6) | NO | CURRENT_TIMESTAMP(6) | DEFAULT_GENERATED | — |

- `ix_solicitudes_01` INDEX (actor_id)
- `PRIMARY` UNIQUE (clave)
- `fk_solicitudes_01` actor_id → usuarios.id
- `ck_solicitudes_01` (char_length(trim(`operacion`)) > 0)

## articulos

| Campo | Tipo | Nulo | Predeterminado | Atributos o expresión | Intercalación |
|---|---|---|---|---|---|
| id | bigint unsigned | NO | — | auto_increment | — |
| tipo | varchar(10) | NO | — | — | utf8mb4_0900_bin |
| categoria | varchar(12) | YES | NULL | — | utf8mb4_0900_bin |
| nombre | varchar(120) | NO | — | — | utf8mb4_0900_ai_ci |
| foto | varchar(512) | YES | NULL | — | utf8mb4_0900_bin |
| precio | decimal(14,2) | NO | — | — | — |
| disponible | tinyint unsigned | NO | 1 | — | — |
| descripcion | varchar(255) | YES | NULL | — | utf8mb4_0900_ai_ci |

- `ix_articulos_01` INDEX (categoria,disponible)
- `PRIMARY` UNIQUE (id)
- `ck_articulos_01` (char_length(trim(`nombre`)) > 0)
- `ck_articulos_02` ((`foto` is null) or (char_length(trim(`foto`)) > 0))
- `ck_articulos_03` (`tipo` in (_utf8mb4\'PLATO\',_utf8mb4\'ADICIONAL\'))
- `ck_articulos_04` ((`categoria` is null) or (`categoria` in (_utf8mb4\'Parrillas\',_utf8mb4\'Carnes\',_utf8mb4\'Pollo\',_utf8mb4\'Pescados\',_utf8mb4\'Entradas\',_utf8mb4\'Ensaladas\',_utf8mb4\'Bebidas\',_utf8mb4\'Postres\')))
- `ck_articulos_05` (`precio` >= 0)
- `ck_articulos_06` (`disponible` in (0,1))
- `ck_articulos_07` ((`tipo` <> _utf8mb4\'PLATO\') or (`categoria` is not null))

## mesas

| Campo | Tipo | Nulo | Predeterminado | Atributos o expresión | Intercalación |
|---|---|---|---|---|---|
| id | bigint unsigned | NO | — | auto_increment | — |
| numero | tinyint unsigned | NO | — | — | — |

- `PRIMARY` UNIQUE (id)
- `uq_mesas_01` UNIQUE (numero)
- `ck_mesas_01` (`numero` between 1 and 10)

## cuentas

| Campo | Tipo | Nulo | Predeterminado | Atributos o expresión | Intercalación |
|---|---|---|---|---|---|
| id | bigint unsigned | NO | — | auto_increment | — |
| modalidad | varchar(8) | NO | — | — | utf8mb4_0900_bin |
| mesa_id | bigint unsigned | YES | NULL | — | — |
| mozo_id | bigint unsigned | NO | — | — | — |
| abierta_en | datetime(6) | NO | CURRENT_TIMESTAMP(6) | DEFAULT_GENERATED | — |
| cerrada_en | datetime(6) | YES | NULL | — | — |
| mesa_activa | bigint unsigned | YES | — | if((`cerrada_en` is null),`mesa_id`,NULL) | — |
| nombre_entrega | varchar(120) | YES | NULL | — | utf8mb4_0900_ai_ci |
| telefono | varchar(32) | YES | NULL | — | utf8mb4_0900_ai_ci |
| direccion | varchar(255) | YES | NULL | — | utf8mb4_0900_ai_ci |
| anulada_en | datetime(6) | YES | NULL | — | — |
| anulada_por | bigint unsigned | YES | NULL | — | — |
| motivo_anulacion | varchar(255) | YES | NULL | — | utf8mb4_0900_ai_ci |

- `ix_cuentas_01` INDEX (cerrada_en,abierta_en)
- `ix_cuentas_02` INDEX (mesa_id)
- `ix_cuentas_03` INDEX (mozo_id)
- `ix_cuentas_04` INDEX (anulada_por)
- `PRIMARY` UNIQUE (id)
- `uq_cuentas_01` UNIQUE (mesa_activa)
- `fk_cuentas_01` mesa_id → mesas.id
- `fk_cuentas_02` mozo_id → usuarios.id
- `fk_cuentas_03` anulada_por → usuarios.id
- `ck_cuentas_01` ((`nombre_entrega` is null) or (char_length(trim(`nombre_entrega`)) > 0))
- `ck_cuentas_02` ((`telefono` is null) or (char_length(trim(`telefono`)) > 0))
- `ck_cuentas_03` ((`direccion` is null) or (char_length(trim(`direccion`)) > 0))
- `ck_cuentas_04` ((`motivo_anulacion` is null) or (char_length(trim(`motivo_anulacion`)) > 0))
- `ck_cuentas_05` (`modalidad` in (_utf8mb4\'MESA\',_utf8mb4\'RECOJO\',_utf8mb4\'DELIVERY\'))
- `ck_cuentas_06` (((`modalidad` = _utf8mb4\'DELIVERY\') and (`nombre_entrega` is not null) and (`telefono` is not null) and (`direccion` is not null)) or ((`modalidad` <> _utf8mb4\'DELIVERY\') and (`nombre_entrega` is null) and (`telefono` is null) and (`direccion` is null)))
- `ck_cuentas_07` ((`cerrada_en` is null) or (`cerrada_en` >= `abierta_en`))
- `ck_cuentas_08` ((`motivo_anulacion` is null) = (`anulada_en` is null))
- `ck_cuentas_09` ((`anulada_en` is null) or ((`cerrada_en` is not null) and (`cerrada_en` = `anulada_en`)))

## pedidos

| Campo | Tipo | Nulo | Predeterminado | Atributos o expresión | Intercalación |
|---|---|---|---|---|---|
| id | bigint unsigned | NO | — | auto_increment | — |
| cuenta_id | bigint unsigned | NO | — | — | — |
| mozo_id | bigint unsigned | NO | — | — | — |
| observacion | varchar(255) | YES | NULL | — | utf8mb4_0900_ai_ci |
| version | int unsigned | NO | 1 | — | — |
| estado_cocina | varchar(14) | YES | NULL | — | utf8mb4_0900_bin |
| enviado_en | datetime(6) | YES | NULL | — | — |
| finalizado_en | datetime(6) | YES | NULL | — | — |

- `ix_pedidos_01` INDEX (cuenta_id)
- `ix_pedidos_02` INDEX (estado_cocina,enviado_en)
- `ix_pedidos_03` INDEX (mozo_id)
- `PRIMARY` UNIQUE (id)
- `fk_pedidos_01` cuenta_id → cuentas.id
- `fk_pedidos_02` mozo_id → usuarios.id
- `ck_pedidos_01` ((`observacion` is null) or (char_length(trim(`observacion`)) > 0))
- `ck_pedidos_02` ((`estado_cocina` is null) or (`estado_cocina` in (_utf8mb4\'EN_PREPARACION\',_utf8mb4\'LISTO\',_utf8mb4\'CANCELADO\')))
- `ck_pedidos_03` (((`estado_cocina` is null) and (`enviado_en` is null) and (`finalizado_en` is null)) or ((`estado_cocina` is not null) and (`estado_cocina` = _utf8mb4\'EN_PREPARACION\') and (`enviado_en` is not null) and (`finalizado_en` is null)) or ((`estado_cocina` is not null) and (`estado_cocina` in (_utf8mb4\'LISTO\',_utf8mb4\'CANCELADO\')) and (`enviado_en` is not null) and (`finalizado_en` is not null) and (`finalizado_en` >= `enviado_en`)))
- `ck_pedidos_04` (`version` >= 1)

## lineas_pedido

| Campo | Tipo | Nulo | Predeterminado | Atributos o expresión | Intercalación |
|---|---|---|---|---|---|
| id | bigint unsigned | NO | — | auto_increment | — |
| pedido_id | bigint unsigned | NO | — | — | — |
| articulo_id | bigint unsigned | NO | — | — | — |
| nombre | varchar(120) | NO | — | — | utf8mb4_0900_ai_ci |
| cantidad | int unsigned | NO | — | — | — |
| precio_unitario | decimal(14,2) | NO | — | — | — |

- `ix_lineas_pedido_01` INDEX (pedido_id)
- `ix_lineas_pedido_02` INDEX (articulo_id)
- `PRIMARY` UNIQUE (id)
- `fk_lineas_pedido_01` pedido_id → pedidos.id
- `fk_lineas_pedido_02` articulo_id → articulos.id
- `ck_lineas_pedido_01` (char_length(trim(`nombre`)) > 0)
- `ck_lineas_pedido_02` (`precio_unitario` >= 0)
- `ck_lineas_pedido_03` (`cantidad` > 0)

## turnos_caja

| Campo | Tipo | Nulo | Predeterminado | Atributos o expresión | Intercalación |
|---|---|---|---|---|---|
| id | bigint unsigned | NO | — | auto_increment | — |
| fecha | date | NO | — | — | — |
| numero | tinyint unsigned | NO | — | — | — |
| cajero_id | bigint unsigned | NO | — | — | — |
| dinero_inicial | decimal(14,2) | NO | — | — | — |
| abierto_en | datetime(6) | NO | CURRENT_TIMESTAMP(6) | DEFAULT_GENERATED | — |
| cerrado_en | datetime(6) | YES | NULL | — | — |

- `ix_turnos_caja_01` INDEX (cajero_id,cerrado_en)
- `PRIMARY` UNIQUE (id)
- `uq_turnos_caja_01` UNIQUE (fecha,numero)
- `fk_turnos_caja_01` cajero_id → usuarios.id
- `ck_turnos_caja_01` (`dinero_inicial` >= 0)
- `ck_turnos_caja_02` (`numero` in (1,2))
- `ck_turnos_caja_03` ((`cerrado_en` is null) or (`cerrado_en` >= `abierto_en`))

## cobros

| Campo | Tipo | Nulo | Predeterminado | Atributos o expresión | Intercalación |
|---|---|---|---|---|---|
| id | bigint unsigned | NO | — | auto_increment | — |
| cuenta_id | bigint unsigned | NO | — | — | — |
| turno_id | bigint unsigned | NO | — | — | — |
| medio | varchar(8) | NO | — | — | utf8mb4_0900_bin |
| importe | decimal(14,2) | NO | — | — | — |
| cobrado_en | datetime(6) | NO | CURRENT_TIMESTAMP(6) | DEFAULT_GENERATED | — |
| anulado_en | datetime(6) | YES | NULL | — | — |
| anulado_por | bigint unsigned | YES | NULL | — | — |
| motivo_anulacion | varchar(255) | YES | NULL | — | utf8mb4_0900_ai_ci |

- `ix_cobros_01` INDEX (turno_id,cobrado_en)
- `ix_cobros_02` INDEX (cobrado_en)
- `ix_cobros_03` INDEX (anulado_por)
- `PRIMARY` UNIQUE (id)
- `uq_cobros_01` UNIQUE (cuenta_id)
- `fk_cobros_01` cuenta_id → cuentas.id
- `fk_cobros_02` turno_id → turnos_caja.id
- `fk_cobros_03` anulado_por → usuarios.id
- `ck_cobros_01` ((`motivo_anulacion` is null) or (char_length(trim(`motivo_anulacion`)) > 0))
- `ck_cobros_02` (`medio` in (_utf8mb4\'EFECTIVO\',_utf8mb4\'YAPE\',_utf8mb4\'PLIN\',_utf8mb4\'TARJETA\'))
- `ck_cobros_03` (`importe` >= 0)
- `ck_cobros_04` ((`anulado_en` is null) = (`motivo_anulacion` is null))
- `ck_cobros_05` ((`anulado_en` is null) or (`anulado_en` >= `cobrado_en`))

## comprobantes

| Campo | Tipo | Nulo | Predeterminado | Atributos o expresión | Intercalación |
|---|---|---|---|---|---|
| id | bigint unsigned | NO | — | auto_increment | — |
| cuenta_id | bigint unsigned | NO | — | — | — |
| tipo | varchar(7) | NO | — | — | utf8mb4_0900_bin |
| numero | varchar(64) | YES | NULL | — | utf8mb4_0900_bin |
| ruc | varchar(11) | YES | NULL | — | utf8mb4_0900_bin |
| razon_social | varchar(255) | YES | NULL | — | utf8mb4_0900_ai_ci |
| registrado_por | bigint unsigned | NO | — | — | — |
| registrado_en | datetime(6) | NO | CURRENT_TIMESTAMP(6) | DEFAULT_GENERATED | — |

- `ix_comprobantes_01` INDEX (registrado_por)
- `PRIMARY` UNIQUE (id)
- `uq_comprobantes_01` UNIQUE (cuenta_id)
- `fk_comprobantes_01` cuenta_id → cuentas.id
- `fk_comprobantes_02` registrado_por → usuarios.id
- `ck_comprobantes_01` ((`numero` is null) or (char_length(trim(`numero`)) > 0))
- `ck_comprobantes_02` ((`ruc` is null) or (char_length(trim(`ruc`)) > 0))
- `ck_comprobantes_03` ((`razon_social` is null) or (char_length(trim(`razon_social`)) > 0))
- `ck_comprobantes_04` (`tipo` in (_utf8mb4\'BOLETA\',_utf8mb4\'FACTURA\'))
- `ck_comprobantes_05` (((`tipo` = _utf8mb4\'BOLETA\') and (`ruc` is null) and (`razon_social` is null)) or ((`tipo` = _utf8mb4\'FACTURA\') and (`ruc` is not null) and (char_length(`ruc`) = 11) and regexp_like(`ruc`,_utf8mb4\'^[0-9]{11}$\') and (`razon_social` is not null)))

## productos

| Campo | Tipo | Nulo | Predeterminado | Atributos o expresión | Intercalación |
|---|---|---|---|---|---|
| id | bigint unsigned | NO | — | auto_increment | — |
| nombre | varchar(120) | NO | — | — | utf8mb4_0900_ai_ci |
| categoria | varchar(20) | NO | — | — | utf8mb4_0900_bin |
| unidad | varchar(8) | NO | — | — | utf8mb4_0900_bin |
| clasificacion | varchar(12) | NO | — | — | utf8mb4_0900_bin |

- `ix_productos_01` INDEX (nombre)
- `PRIMARY` UNIQUE (id)
- `ck_productos_01` (char_length(trim(`nombre`)) > 0)
- `ck_productos_02` (`categoria` in (_utf8mb4\'CARNES\',_utf8mb4\'POLLO\',_utf8mb4\'PESCADOS_MARISCOS\',_utf8mb4\'VERDURAS\',_utf8mb4\'FRUTAS\',_utf8mb4\'BEBIDAS\',_utf8mb4\'ABARROTES\',_utf8mb4\'LIMPIEZA\',_utf8mb4\'OTROS\'))
- `ck_productos_03` (`unidad` in (_utf8mb4\'KG\',_utf8mb4\'UNIDAD\',_utf8mb4\'PAQUETE\',_utf8mb4\'CAJA\',_utf8mb4\'LITRO\'))
- `ck_productos_04` (`clasificacion` in (_utf8mb4\'REFRIGERADO\',_utf8mb4\'CONGELADO\',_utf8mb4\'SECO\'))
- `ck_productos_05` ((`categoria` <> _utf8mb4\'CARNES\') or (`unidad` = _utf8mb4\'KG\'))

## necesidades

| Campo | Tipo | Nulo | Predeterminado | Atributos o expresión | Intercalación |
|---|---|---|---|---|---|
| id | bigint unsigned | NO | — | auto_increment | — |
| fecha | date | NO | — | — | — |
| producto_id | bigint unsigned | NO | — | — | — |
| cantidad | decimal(14,3) | NO | — | — | — |
| gerente_id | bigint unsigned | NO | — | — | — |

- `ix_necesidades_01` INDEX (fecha)
- `ix_necesidades_02` INDEX (producto_id)
- `ix_necesidades_03` INDEX (gerente_id)
- `PRIMARY` UNIQUE (id)
- `fk_necesidades_01` producto_id → productos.id
- `fk_necesidades_02` gerente_id → usuarios.id
- `ck_necesidades_01` (`cantidad` > 0)

## compras

| Campo | Tipo | Nulo | Predeterminado | Atributos o expresión | Intercalación |
|---|---|---|---|---|---|
| id | bigint unsigned | NO | — | auto_increment | — |
| fecha | date | NO | — | — | — |
| registrada_por | bigint unsigned | NO | — | — | — |
| total_manual | decimal(14,2) | YES | NULL | — | — |
| estado | varchar(18) | NO | PENDIENTE_DE_PAGO | — | utf8mb4_0900_bin |
| medio | varchar(13) | YES | NULL | — | utf8mb4_0900_bin |
| pagada_en | datetime(6) | YES | NULL | — | — |
| pagada_por | bigint unsigned | YES | NULL | — | — |

- `ix_compras_01` INDEX (fecha)
- `ix_compras_02` INDEX (registrada_por)
- `ix_compras_03` INDEX (pagada_por)
- `PRIMARY` UNIQUE (id)
- `fk_compras_01` registrada_por → usuarios.id
- `fk_compras_02` pagada_por → usuarios.id
- `ck_compras_01` ((`total_manual` is null) or (`total_manual` >= 0))
- `ck_compras_02` (`estado` in (_utf8mb4\'PENDIENTE_DE_PAGO\',_utf8mb4\'PAGADA\'))
- `ck_compras_03` ((`medio` is null) or (`medio` in (_utf8mb4\'EFECTIVO\',_utf8mb4\'TRANSFERENCIA\')))
- `ck_compras_04` (((`estado` = _utf8mb4\'PENDIENTE_DE_PAGO\') and (`medio` is null) and (`pagada_en` is null)) or ((`estado` = _utf8mb4\'PAGADA\') and (`medio` is not null) and (`pagada_en` is not null) and (`total_manual` is not null)))

## lineas_compra

| Campo | Tipo | Nulo | Predeterminado | Atributos o expresión | Intercalación |
|---|---|---|---|---|---|
| id | bigint unsigned | NO | — | auto_increment | — |
| compra_id | bigint unsigned | NO | — | — | — |
| producto_id | bigint unsigned | NO | — | — | — |
| proveedor | varchar(160) | NO | — | — | utf8mb4_0900_ai_ci |
| cantidad | decimal(14,3) | NO | — | — | — |
| precio_manual | decimal(16,4) | YES | NULL | — | — |
| importe_manual | decimal(14,2) | YES | NULL | — | — |
| necesidad_id | bigint unsigned | YES | NULL | — | — |

- `ix_lineas_compra_01` INDEX (compra_id)
- `ix_lineas_compra_02` INDEX (producto_id)
- `PRIMARY` UNIQUE (id)
- `uq_lineas_compra_01` UNIQUE (necesidad_id)
- `fk_lineas_compra_01` compra_id → compras.id
- `fk_lineas_compra_02` producto_id → productos.id
- `fk_lineas_compra_03` necesidad_id → necesidades.id
- `ck_lineas_compra_01` (char_length(trim(`proveedor`)) > 0)
- `ck_lineas_compra_02` ((`precio_manual` is null) or (`precio_manual` >= 0))
- `ck_lineas_compra_03` ((`importe_manual` is null) or (`importe_manual` >= 0))
- `ck_lineas_compra_04` (`cantidad` > 0)
- `ck_lineas_compra_05` ((`precio_manual` is null) = (`importe_manual` is null))

## recepciones

| Campo | Tipo | Nulo | Predeterminado | Atributos o expresión | Intercalación |
|---|---|---|---|---|---|
| id | bigint unsigned | NO | — | auto_increment | — |
| gerente_id | bigint unsigned | NO | — | — | — |
| confirmada_en | datetime(6) | NO | CURRENT_TIMESTAMP(6) | DEFAULT_GENERATED | — |

- `ix_recepciones_01` INDEX (confirmada_en)
- `ix_recepciones_02` INDEX (gerente_id)
- `PRIMARY` UNIQUE (id)
- `fk_recepciones_01` gerente_id → usuarios.id

## lineas_recepcion

| Campo | Tipo | Nulo | Predeterminado | Atributos o expresión | Intercalación |
|---|---|---|---|---|---|
| id | bigint unsigned | NO | — | auto_increment | — |
| recepcion_id | bigint unsigned | NO | — | — | — |
| linea_compra_id | bigint unsigned | NO | — | — | — |
| recibida | decimal(14,3) | NO | — | — | — |
| aceptada | decimal(14,3) | NO | — | — | — |
| observacion_faltante | varchar(255) | YES | NULL | — | utf8mb4_0900_ai_ci |
| motivo_devolucion | varchar(255) | YES | NULL | — | utf8mb4_0900_ai_ci |
| vence_el | date | YES | NULL | — | — |

- `ix_lineas_recepcion_01` INDEX (recepcion_id)
- `ix_lineas_recepcion_02` INDEX (vence_el)
- `PRIMARY` UNIQUE (id)
- `uq_lineas_recepcion_01` UNIQUE (linea_compra_id)
- `fk_lineas_recepcion_01` recepcion_id → recepciones.id
- `fk_lineas_recepcion_02` linea_compra_id → lineas_compra.id
- `ck_lineas_recepcion_01` ((`observacion_faltante` is null) or (char_length(trim(`observacion_faltante`)) > 0))
- `ck_lineas_recepcion_02` ((`motivo_devolucion` is null) or (char_length(trim(`motivo_devolucion`)) > 0))
- `ck_lineas_recepcion_03` (`recibida` >= 0)
- `ck_lineas_recepcion_04` (`aceptada` >= 0)
- `ck_lineas_recepcion_05` (`aceptada` <= `recibida`)
- `ck_lineas_recepcion_06` (((`recibida` > `aceptada`) and (`motivo_devolucion` is not null)) or ((`recibida` = `aceptada`) and (`motivo_devolucion` is null)))

## salidas

| Campo | Tipo | Nulo | Predeterminado | Atributos o expresión | Intercalación |
|---|---|---|---|---|---|
| id | bigint unsigned | NO | — | auto_increment | — |
| gerente_id | bigint unsigned | NO | — | — | — |
| tipo | varchar(14) | NO | — | — | utf8mb4_0900_bin |
| motivo | varchar(255) | YES | NULL | — | utf8mb4_0900_ai_ci |
| registrada_en | datetime(6) | NO | CURRENT_TIMESTAMP(6) | DEFAULT_GENERATED | — |

- `ix_salidas_01` INDEX (gerente_id)
- `PRIMARY` UNIQUE (id)
- `fk_salidas_01` gerente_id → usuarios.id
- `ck_salidas_01` ((`motivo` is null) or (char_length(trim(`motivo`)) > 0))
- `ck_salidas_02` (`tipo` in (_utf8mb4\'ENTREGA_COCINA\',_utf8mb4\'VENCIDO\',_utf8mb4\'MALOGRADO\'))
- `ck_salidas_03` (((`tipo` = _utf8mb4\'ENTREGA_COCINA\') and (`motivo` is null)) or ((`tipo` in (_utf8mb4\'VENCIDO\',_utf8mb4\'MALOGRADO\')) and (`motivo` is not null)))

## consumos_recepcion

| Campo | Tipo | Nulo | Predeterminado | Atributos o expresión | Intercalación |
|---|---|---|---|---|---|
| id | bigint unsigned | NO | — | auto_increment | — |
| salida_id | bigint unsigned | NO | — | — | — |
| linea_recepcion_id | bigint unsigned | NO | — | — | — |
| cantidad | decimal(14,3) | NO | — | — | — |

- `ix_consumos_recepcion_01` INDEX (linea_recepcion_id)
- `PRIMARY` UNIQUE (id)
- `uq_consumos_recepcion_01` UNIQUE (salida_id,linea_recepcion_id)
- `fk_consumos_recepcion_01` salida_id → salidas.id
- `fk_consumos_recepcion_02` linea_recepcion_id → lineas_recepcion.id
- `ck_consumos_recepcion_01` (`cantidad` > 0)

## categorias_gasto

| Campo | Tipo | Nulo | Predeterminado | Atributos o expresión | Intercalación |
|---|---|---|---|---|---|
| id | bigint unsigned | NO | — | auto_increment | — |
| nombre | varchar(100) | NO | — | — | utf8mb4_0900_ai_ci |

- `PRIMARY` UNIQUE (id)
- `uq_categorias_gasto_01` UNIQUE (nombre)
- `ck_categorias_gasto_01` (char_length(trim(`nombre`)) > 0)

## gastos

| Campo | Tipo | Nulo | Predeterminado | Atributos o expresión | Intercalación |
|---|---|---|---|---|---|
| id | bigint unsigned | NO | — | auto_increment | — |
| categoria_id | bigint unsigned | NO | — | — | — |
| tipo | varchar(15) | NO | — | — | utf8mb4_0900_bin |
| concepto | varchar(255) | NO | — | — | utf8mb4_0900_ai_ci |
| importe | decimal(14,2) | NO | — | — | — |
| fecha | date | NO | — | — | — |
| codigo_comprobante | varchar(64) | NO | — | — | utf8mb4_0900_bin |
| registrado_por | bigint unsigned | NO | — | — | — |
| turno_id | bigint unsigned | YES | NULL | — | — |
| estado | varchar(9) | NO | PENDIENTE | — | utf8mb4_0900_bin |
| pagado_el | date | YES | NULL | — | — |
| medio | varchar(40) | YES | NULL | — | utf8mb4_0900_ai_ci |
| pagado_por | bigint unsigned | YES | NULL | — | — |

- `ix_gastos_01` INDEX (fecha)
- `ix_gastos_02` INDEX (tipo,fecha)
- `ix_gastos_03` INDEX (turno_id,fecha)
- `ix_gastos_04` INDEX (pagado_el)
- `ix_gastos_05` INDEX (categoria_id)
- `ix_gastos_06` INDEX (registrado_por)
- `ix_gastos_07` INDEX (pagado_por)
- `PRIMARY` UNIQUE (id)
- `fk_gastos_01` categoria_id → categorias_gasto.id
- `fk_gastos_02` registrado_por → usuarios.id
- `fk_gastos_03` turno_id → turnos_caja.id
- `fk_gastos_04` pagado_por → usuarios.id
- `ck_gastos_01` (char_length(trim(`concepto`)) > 0)
- `ck_gastos_02` (char_length(trim(`codigo_comprobante`)) > 0)
- `ck_gastos_03` ((`medio` is null) or (char_length(trim(`medio`)) > 0))
- `ck_gastos_04` (`tipo` in (_utf8mb4\'GENERAL\',_utf8mb4\'EXTRAORDINARIO\',_utf8mb4\'MENOR_CAJA\'))
- `ck_gastos_05` (`estado` in (_utf8mb4\'PENDIENTE\',_utf8mb4\'PAGADO\'))
- `ck_gastos_06` ((((`estado` = _utf8mb4\'PENDIENTE\') and (`pagado_el` is null) and (`medio` is null)) or ((`estado` = _utf8mb4\'PAGADO\') and (`pagado_el` is not null) and (`medio` is not null))) and ((`tipo` <> _utf8mb4\'MENOR_CAJA\') or ((`estado` = _utf8mb4\'PAGADO\') and (`medio` = _utf8mb4\'EFECTIVO\'))))
- `ck_gastos_07` (`importe` > 0)
