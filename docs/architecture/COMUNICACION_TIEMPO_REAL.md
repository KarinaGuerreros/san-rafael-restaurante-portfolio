# Comunicación inmediata entre Atención y Cocina

## Decisión

Usar [Laravel Reverb](https://laravel.com/docs/13.x/reverb) en un proceso local con Laravel Echo y pusher-js empaquetados en React. WebSocket permite avisar al confirmar una operación sin esperar al siguiente intervalo de consulta. Un único proceso es suficiente como punto de partida en este diseño. Evita incorporar Redis, un servicio remoto o una cola persistente. Las versiones se fijan en los archivos de bloqueo.

Las escrituras viajan por HTTPS autenticado hacia Laravel. Las notificaciones viajan por WSS y solo indican que la pantalla debe refrescarse. El servidor conserva los datos en MySQL. Perder un aviso no pierde la operación confirmada.

## Recorrido de un pedido

```mermaid
sequenceDiagram
    participant A as Atención
    participant L as Laravel
    participant M as MySQL local
    participant R as Reverb
    participant C as Cocina
    A->>L: Enviar pedido con clave y versión
    L->>M: Validar asignación, bloquear y confirmar envío
    M-->>L: Confirmación definitiva
    L->>R: Avisar cambio de cola
    R-->>C: Actualizar
    C->>L: Consultar cola autorizada
    L-->>C: Pedidos completos por antigüedad
    C->>L: Marcar LISTO con clave propia
    L->>M: Bloquear cuenta y pedido, confirmar estado y hora
    M-->>L: Confirmación definitiva
    L->>R: Avisar a Atención y actualizar cola
    R-->>A: Revisar pedidos propios
    R-->>C: Actualizar
    A->>L: Consultar estados autorizados
    L-->>A: Mostrar pedido listo
```

El diagrama representa el camino normal. Cada acción recibe respuesta HTTP con su resultado confirmado aunque falle la difusión. Los navegadores nunca modifican el estado mediante mensajes del canal.

## Contrato de comunicación

| Cambio persistido | Canal privado lógico y destinatario | Lectura posterior |
|---|---|---|
| Primer envío válido | cocina, solo sesión vigente de Cocina | Pedidos con estado EN_PREPARACION y envío presente. Orden ascendente por enviado_en e id. |
| LISTO | cocina y atencion.{mozo_id}, solo el autor autorizado | Retirar de la cola activa, refrescar estados y avisar al mozo. |
| CANCELADO | cocina y atencion.{mozo_id} | Retirar de la cola y actualizar la cuenta abierta. Conservar pedido y líneas. Sin aviso de listo. |

- Laravel obtiene el destinatario desde el pedido. Cada suscripción privada pasa por autorización de sesión y cargo, sin aceptar identificadores ajenos. Para pedidos presenciales la lectura de la cuenta exige asignación vigente. Para recojo y delivery se respeta el autor. Si el pedido se completa después del cobro, se avisa al autor sin reabrir ni exponer una cuenta cerrada.
- Usar mensajes mínimos de cambio sin líneas, importes, datos personales ni credenciales. Tras recibirlos, solicitar la vista autorizada. La actualización HTTP del emisor también refresca su pantalla. La consulta de Cocina incluye platos, adicionales, anotación y referencia de atención necesarios para preparar el pedido.
- El envío congela contenido y marca inicio. Desde EN_PREPARACION solo se admite una transición final a LISTO o CANCELADO. Conservar la hora final y calcular duración con tiempos del servidor. No cancelar un pedido cuya cancelación modificaría una venta ya cobrada. La anulación de cuenta corresponde a Gerencia.
- Publicar tras salir con éxito de la transacción más externa, mediante difusión síncrona de Laravel con [ShouldBroadcastNow](https://laravel.com/docs/13.x/broadcasting). Aplicar un tiempo de espera interno de un segundo, capturar el fallo y mantener el resultado del negocio. No reabrir la transacción, repetir la escritura ni anunciar cambios revertidos.

## Transporte, fallos y recuperación

Nginx recibe WSS en 443. Para la ruta de conexión de Reverb bajo `/app/`, reenviar la [negociación WebSocket](https://nginx.org/en/docs/http/websocket.html) con HTTP/1.1, Upgrade y Connection. El tráfico de publicación bajo `/apps/` queda exclusivamente entre Laravel y Reverb. La ruta de autorización de canales pasa por Laravel con sesión y CSRF. Configurar origen permitido exacto y nombre local en ambos extremos. Deshabilitar estadísticas externas y transportes que contacten infraestructura pública.

1. Abrir la suscripción y obtener una vista actual al entrar o reconectar. Si llega un aviso durante la lectura, pedir una nueva vista al finalizar. Evitar lecturas solapadas y descartar respuestas anteriores a la última vista aplicada.
2. En operación normal actualizar inmediatamente tras el aviso y releer cada 15 segundos como comprobación ante avisos perdidos, incluso si el socket parece sano. Si el proceso cae entre confirmar y publicar, esa relectura recoge el cambio. Comparar identificador de pedido, estado y finalizado_en para evitar duplicar avisos visuales dentro de la sesión.
3. Si falla WSS pero responde la API, consultar cada 3 segundos mientras la pantalla esté activa. Reintentar la conexión con espera creciente de 1, 2, 4, 8 y hasta 15 segundos, con pequeña variación entre dispositivos. Si falla también HTTPS, aplicar el modo de desconexión LAN. Suspender sondeos de datos hasta recuperar el servidor.
4. Al volver a primer plano, renovar autorización, reconstruir las vistas y recuperar avisos relevantes desde los estados actuales. Al expirar la sesión detener consultas, abandonar canales y retirar datos protegidos. Un mensaje tardío no sustituye el estado vigente.


## Puerto del navegador

El cliente de [Echo](../../frontend/src/features/kitchen/live.ts) usa el nombre de la página y toma el puerto de HTTPS con `Number(location.port || 443)`. Si un entorno de prueba redirige 8443 a 443, Echo debe conectarse al 8443 externo. El proceso de Reverb permanece en la red interna de Docker. Una prueba con Firefox en el puerto 8443 confirmó que ambas pantallas recuperan sus suscripciones tras una interrupción.
