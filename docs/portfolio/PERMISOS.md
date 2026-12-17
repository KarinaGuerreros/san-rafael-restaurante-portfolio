# Permisos efectivos por cargo

Las [rutas](../../backend/routes/web.php), el [middleware](../../backend/app/Http/Middleware/Access.php) y las comprobaciones de controladores y servicios forman el límite de acceso. Los cargos son independientes. Un guion indica que el módulo no ofrece una operación directa a ese cargo.

| Módulo | Administración | Gerencia | Atención | Cocina | Caja |
|---|---|---|---|---|---|
| Usuarios | Crear, editar, cambiar clave y estado | — | — | — | — |
| Carta | — | Gestionar artículos, fotos y disponibilidad | Consultar | — | — |
| Mesas y Atención | — | — | Abrir mesa, preparar y enviar pedidos propios | — | — |
| Cocina y avisos | — | — | Consultar avisos propios | Consultar y resolver cola | — |
| Caja | — | Anulaciones, consulta y gastos menores | — | — | Turnos, cobros y comprobantes |
| Compras | Registrar y consultar datos básicos | Necesidades, compras, importes, pagos y recepción | — | — | — |
| Inventario | — | Existencias, productos, entregas y bajas | — | — | — |
| Gastos y reportes | Gastos, categorías, pagos y siete informes | Ventas, compras e ingresos | — | — | — |

El reporte de existencias de Administración no habilita las salidas de almacén. La autorización del canal de Cocina está en [AttentionController](../../backend/app/Http/Controllers/AttentionController.php). La del mozo está en [KitchenController](../../backend/app/Http/Controllers/KitchenController.php). Para cobros y anulaciones revisar el [mapa de operaciones de Caja](../../backend/app/Services/CashRegister.php#L12).
