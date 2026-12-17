# Cinco decisiones explicadas desde el código

[Volver al recorrido](README_PORTAFOLIO.md) · [Evidencia y límites](PRUEBAS.md)

## 1. Dos cajeros intentan cobrar una cuenta

Ambos ven la misma revisión y envían solicitudes desde sus respectivos turnos. Aunque usen claves de idempotencia diferentes, compiten por la misma cuenta.

1. [CashRegister](../../backend/app/Services/CashRegister.php#L71) inicia una transacción, comprueba al actor y reserva la intención. Valida el turno antes del cobro.
2. [CashBills::lock](../../backend/app/Services/CashBills.php#L10) bloquea la mesa si existe y luego la cuenta. El segundo intento espera por el mismo recurso.
3. [settle](../../backend/app/Services/CashRegister.php#L128) comprueba el cierre, los cobros previos, la revisión, el estado cobrable y el total íntegro. Registra el pago y el cierre en la misma transacción.
4. Si el primero confirma, el segundo encuentra la cuenta cerrada y recibe HTTP 409. Si el primero revierte, el siguiente reevalúa la cuenta. La clave única sobre `cobros.cuenta_id` impide duplicar el registro.

Una clave de idempotencia resuelve otro problema. Si se pierde la respuesta a un cobro confirmado, repetir exactamente la misma intención permite recuperar el resultado. [Prueba con dos turnos](../../scripts/cash/test_cash.py#L225).

## 2. Atención envía un pedido y Cocina lo resuelve

El cambio se confirma por HTTPS. [OrderSent](../../backend/app/Events/OrderSent.php) anuncia `pedido.enviado` a Cocina. [OrderResolved](../../backend/app/Events/OrderResolved.php) comunica `pedido.resuelto` a Cocina y al mozo autor. El mensaje contiene únicamente `pedido_id`. La pantalla consulta los datos autorizados por HTTP.

[Echo](../../frontend/src/features/kitchen/live.ts) negocia WSS con Nginx usando el nombre y puerto del navegador. HTTP 101 acredita el cambio de protocolo. Para recibir eventos privados también se necesita la firma de Laravel y la confirmación de suscripción de Reverb.

Al perder la suscripción, la vista activa pasa de consultar cada 15 segundos a hacerlo cada 3. Los reintentos aumentan hasta 15 segundos. Al recuperar la suscripción se consulta de nuevo. Se recupera el estado persistido, sin depender de que el servidor reproduzca cada mensaje perdido. [Secuencia y canales](../architecture/COMUNICACION_TIEMPO_REAL.md).

## 3. Inventario con vencimientos diferentes

La [consulta de existencias](../../backend/app/Services/Inventory.php#L19) calcula el remanente de cada entrada restando los consumos a la cantidad aceptada. Prioriza la fecha de vencimiento más cercana (FEFO). Deja las entradas sin fecha al final. A igual fecha aplica FIFO por instante de confirmación y desempata por recepción y línea.

El [ensayo de inventario](../../scripts/inventory/test_inventory.py#L76) registra primero 8 unidades que vencen en ocho días, después 5 que vencen en cuatro y otras 2 ya vencidas. Al entregar 7, el reparto esperado es 5 de la segunda entrada y 2 de la primera. Quedan 6 disponibles y 2 vencidas. FIFO puro habría descontado las 7 de la primera entrada.

Antes de escribir se bloquean el producto y sus entradas, se recalcula la revisión y se valida la fecha de Lima. [withdraw](../../backend/app/Services/Inventory.php#L111) guarda la composición en `consumos_recepcion`. Solo la baja por vencimiento consume unidades vencidas. Si falta saldo, la operación devuelve 409 sin confirmar un reparto parcial.

## 4. Una recepción con faltante y devolución

En la [captura de recepción](capturas/09-recepcion.png) se compraron 10 kg, llegaron 9 y se aceptaron 7. El faltante es la diferencia positiva entre compra y recepción, 1 kg. La devolución es la diferencia entre lo recibido y lo aceptado, 2 kg. Los 7 kg aceptados constituyen la entrada de inventario.

[Purchases](../../backend/app/Services/Purchases.php#L250) rechaza una línea ya recibida o una aceptación superior a lo recibido. Exige la observación del faltante y el motivo de devolución cuando corresponde. La recepción conserva las cantidades por línea y el inventario calcula el saldo a partir de ellas. [Ensayo de Compras](../../scripts/purchases/test_purchases.py).

## 5. Un usuario intenta consultar avisos ajenos

[SessionController](../../backend/app/Http/Controllers/SessionController.php) comprueba el hash, el estado activo y los datos vigentes bajo bloqueo. [Sessions](../../backend/app/Services/Sessions.php) regenera la sesión y registra una versión de acceso. [Access](../../backend/app/Http/Middleware/Access.php) comprueba su vigencia en solicitudes posteriores.

En [KitchenController](../../backend/app/Http/Controllers/KitchenController.php#L42), la autorización de Atención exige el cargo correcto y el nombre exacto del canal construido con el identificador del usuario autenticado. Cambiar ese identificador en el navegador provoca 403. Un token CSRF válido por sí solo no concede permisos. [Prueba negativa](../../scripts/kitchen/test_kitchen.py#L56).
