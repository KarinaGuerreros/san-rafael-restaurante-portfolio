# Modelo entidad-relación físico · v1.3

Se mantienen las cardinalidades auditadas. Los bloques de atributos destacan claves y campos afectados por la consolidación. El diagrama muestra las 20 tablas y las 31 claves foráneas. Cada etiqueta indica el campo de la tabla derecha que referencia `id` de la izquierda. Los atributos completos están en el [diccionario](DICCIONARIO_DATOS.md).

```mermaid
erDiagram
    articulos {
        bigint id PK
        varchar descripcion "Opcional, hasta 255 caracteres"
    }
    solicitudes {
        binary clave PK
        bigint actor_id FK
    }
    cuentas {
        bigint id PK
        bigint mesa_id FK
        bigint mozo_id FK
        bigint mesa_activa UK
        datetime cerrada_en
        datetime anulada_en
        bigint anulada_por FK
        varchar motivo_anulacion
    }
    comprobantes {
        bigint id PK
        bigint cuenta_id FK, UK
        varchar tipo
        varchar numero
        varchar ruc
        varchar razon_social
        bigint registrado_por FK
    }
    usuarios ||..o{ solicitudes : "actor_id"
    mesas |o..o{ cuentas : "mesa_id"
    usuarios ||..o{ cuentas : "mozo_id"
    usuarios |o..o{ cuentas : "anulada_por"
    cuentas ||..o{ pedidos : "cuenta_id"
    usuarios ||..o{ pedidos : "mozo_id"
    pedidos ||..o{ lineas_pedido : "pedido_id"
    articulos ||..o{ lineas_pedido : "articulo_id"
    usuarios ||..o{ turnos_caja : "cajero_id"
    cuentas ||..o| cobros : "cuenta_id"
    turnos_caja ||..o{ cobros : "turno_id"
    usuarios |o..o{ cobros : "anulado_por"
    cuentas ||..o| comprobantes : "cuenta_id"
    usuarios ||..o{ comprobantes : "registrado_por"
    productos ||..o{ necesidades : "producto_id"
    usuarios ||..o{ necesidades : "gerente_id"
    usuarios ||..o{ compras : "registrada_por"
    usuarios |o..o{ compras : "pagada_por"
    necesidades |o..o| lineas_compra : "necesidad_id"
    compras ||..o{ lineas_compra : "compra_id"
    productos ||..o{ lineas_compra : "producto_id"
    usuarios ||..o{ recepciones : "gerente_id"
    recepciones ||..o{ lineas_recepcion : "recepcion_id"
    lineas_compra ||..o| lineas_recepcion : "linea_compra_id"
    usuarios ||..o{ salidas : "gerente_id"
    salidas ||..o{ consumos_recepcion : "salida_id"
    lineas_recepcion ||..o{ consumos_recepcion : "linea_recepcion_id"
    categorias_gasto ||..o{ gastos : "categoria_id"
    usuarios ||..o{ gastos : "registrado_por"
    turnos_caja |o..o{ gastos : "turno_id"
    usuarios |o..o{ gastos : "pagado_por"
```

## Cardinalidades y lectura

A la izquierda, `||` exige un padre y `|o` admite cero o uno. A la derecha, `o{` admite cero o muchos hijos y `o|` admite cero o uno. Las líneas discontinuas indican que la FK no forma parte de la PK del hijo. Las cardinalidades físicas admiten una cabecera sin detalles durante su creación. Las siguientes condiciones se verifican al confirmar la operación.

| Grupo | Relación de negocio |
|---|---|
| Usuarios | Un usuario puede figurar como actor de muchas operaciones. Los autores de anulaciones y pagos solo existen al ocurrir el hecho. Cocina utiliza una sola cuenta compartida y una sola sesión activa, controlada fuera del esquema. |
| Mesas y cuentas | Una mesa conserva muchas atenciones sucesivas y como máximo una abierta. La cuenta requiere mesa solo en servicio presencial. El mozo de apertura queda asignado hasta el pago o la anulación autorizada sin pago. El cierre libera la mesa y conserva la FK histórica. |
| Pedidos y carta | Cada cuenta admite varios pedidos. Cada pedido enviado exige una o más líneas. Cada línea refiere un artículo. Un adicional es otra línea. |
| Caja | Un turno pertenece a un cajero y reúne cobros y gastos menores. Cada cuenta admite hasta un cobro, aun si este se anula. Una anulación de cuenta sin pago exige cero cobros y ningún pedido en preparación. Cada cuenta admite hasta un comprobante. El número se completa al emitirse y solo la factura requiere RUC y razón social. |
| Necesidades y compras | Cada necesidad refiere un producto y un gerente y se vincula como máximo a una línea. Una línea puede carecer de necesidad. Cada compra corresponde a un documento, con cero desembolsos mientras está pendiente y uno al pagar. Sus líneas apuntan a productos y repiten el nombre textual del mismo proveedor. Separar compras por documento o proveedor independiente. |
| Recepción | Cada recepción confirmada reúne una o más líneas. Cada línea comprada admite cero o una línea recibida. Los detalles enlazan una verificación conjunta con compras independientes sin duplicar los ingresos de almacén. |
| Salidas | Una salida consume una o más entradas del producto afectado. Cada entrada admite varios consumos. El par salida y entrada es único. |
| Gastos | Cada gasto requiere categoría y autor. El pagador se informa al pagar. Solo el menor exige turno. |

El identificador del resultado de una solicitud es una referencia técnica interpretada por la operación, sin FK polimórfica ni uso para calcular saldos. Las columnas virtuales solo soportan unicidad. El [diseño físico](DISENO_FISICO_MYSQL.md) justifica los valores preservados y las redundancias evitadas.
