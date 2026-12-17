# Entrevista técnica · 20 preguntas para practicar

Las respuestas son puntos de partida para explicar el proyecto con el código abierto. Conviene reproducir los ejemplos y distinguir entre lo que se puede demostrar, lo que se entiende por lectura y lo que todavía hace falta estudiar. [Cinco casos con referencias](CASOS_TECNICOS.md).

## Arquitectura y Laravel

### 1. ¿Qué problema se resuelve al centralizar el servicio?
Los pedidos de una misma cuenta pueden estar en estados distintos. Atención necesita consultar cada resultado, Cocina necesita una cola y Caja necesita consolidar consumos. Laravel aplica las reglas sobre una única base local.

### 2. ¿Por qué una aplicación modular en lugar de microservicios?
El cobro, el cierre y la liberación de una mesa se coordinan dentro de una transacción. Una base común simplifica ese límite. A cambio, el servidor local es un punto de fallo. No hay evidencia de que dividir el sistema aumente su rendimiento.

### 3. ¿Cómo llega una solicitud a una regla de negocio?
Nginx reenvía la solicitud a PHP. Las rutas de Laravel inician la sesión y aplican middleware. El controlador valida campos y permisos y el servicio realiza la operación. Para mostrarlo, seguir [CashController](../../backend/app/Http/Controllers/CashController.php) hasta [CashRegister](../../backend/app/Services/CashRegister.php).

### 4. ¿Por qué hay un solo modelo Eloquent?
User integra la identidad con Laravel. El dominio usa principalmente consultas explícitas para combinar tablas, calcular saldos y bloquear filas. Eso facilita ver el SQL que se pretende generar, pero exige mantener coherentes los nombres y conversiones entre capas.

### 5. ¿Cómo se invalida el acceso de una pantalla de Cocina anterior?
El servidor cambia la versión de acceso al iniciar una nueva sesión de Cocina. [Sessions](../../backend/app/Services/Sessions.php) compara esa versión con la de la sesión en las solicitudes siguientes. Esto no demuestra por sí solo la expulsión instantánea de un socket ya abierto.

### 6. ¿Por qué comprobar CSRF si ya hay una sesión?
La cookie acredita una sesión y el navegador puede enviarla automáticamente. La API exige además un token y comprueba el contexto de origen. Después se valida el cargo y el recurso solicitado.

## React y TypeScript

### 7. ¿Dónde reside el estado de la interfaz?
[App](../../frontend/src/app/App.tsx) mantiene el contexto de acceso y conectividad. Cada vista conserva su estado local. En Cocina el hook useQueue controla los datos, la suscripción y los errores. La API proporciona el estado confirmado.

### 8. ¿Qué ocurre si llega un aviso mientras se está leyendo la cola?
useQueue evita una segunda lectura simultánea, marca la vista como pendiente y al terminar solicita otra lectura. Al desmontar el componente limpia la conexión y los temporizadores. Se puede demostrar en [live.ts](../../frontend/src/features/kitchen/live.ts).

### 9. ¿Qué garantiza TypeScript sobre una respuesta HTTP?
El modo estricto comprueba el uso de los tipos en compilación. Declarar api&lt;T&gt; no valida el JSON recibido. Una mejora sería comprobar el contrato de las respuestas críticas en ejecución, con pruebas de respuestas incompletas.

## MySQL y concurrencia

### 10. ¿Por qué se necesita un bloqueo si el cobro ya tiene una clave única?
El bloqueo permite revisar el importe, la revisión y el estado actual antes de cerrar. La restricción única protege la base ante un segundo registro. Dos intenciones diferentes pueden usar claves distintas y competir por la misma cuenta.

### 11. ¿Cómo distinguir un reintento de un segundo cobro?
La clave de la intención se asocia al actor, operación, huella y resultado. Si todo coincide se puede devolver el resultado previo. Si cambia el contenido, la misma clave genera conflicto. Un intento independiente pasa por las reglas de la cuenta.

### 12. ¿Cómo evaluarías una consulta lenta de inventario?
Empezaría por la agregación de consumos y las uniones de [Inventory](../../backend/app/Services/Inventory.php). En una base sintética mediría el plan, filas examinadas y coste de la ordenación con distintos volúmenes. No tengo una medición de carga en producción que permita justificar un índice nuevo.

### 13. ¿El inventario es FIFO?
Usa primero la fecha de vencimiento más cercana y deja las entradas sin fecha al final. A igual vencimiento se prioriza la recepción más antigua. La prueba de siete unidades reparte cinco de la entrada que vence antes y dos de la otra.

### 14. ¿Qué pasa si llegan nueve kilos de diez y se devuelven dos?
El faltante es uno y la devolución es dos. Se aceptan siete. La línea de recepción conserva lo recibido y lo aceptado. Al calcular existencias se restan los consumos ya asociados.

## Docker, red y WebSocket

### 15. ¿Qué función cumplen las redes de Docker?
Nginx expone HTTPS. La red de aplicación conecta Nginx, PHP y Reverb. La red de datos conecta PHP con MySQL. Revisaría [Compose](../../compose.yaml) antes de ejecutar la copia porque los nombres fijos podrían apuntar a otra instalación.

### 16. ¿Por qué podía funcionar HTTPS y fallar WSS?
Con una redirección de 8443 a 443, el navegador veía el puerto 8443 y el cliente intentaba el 443. Se tomó el puerto de la página, usando 443 por defecto. La prueba aislada fue en Firefox dentro del invitado. Falta comprobar Windows a través del NAT real.

### 17. ¿Un HTTP 101 basta para comprobar la comunicación?
Confirma la negociación de WebSocket. También deben comprobarse el establecimiento de la conexión, la autorización del canal, la suscripción y la recepción del evento por el destinatario. Probar otro mozo ayuda a verificar el aislamiento.

### 18. ¿Qué garantía tiene un pedido si falla Reverb?
La escritura se confirma en MySQL antes de la difusión. Si se pierde un aviso, la relectura recupera la vista. No se garantiza entrega de eventos exactamente una vez ni operación completa sin acceso a la API.

## Pruebas y autoría

### 19. ¿Qué falta antes de hablar de producción?
Hay ensayos de integración, concurrencia y navegador. Quedan una instalación limpia, pruebas en Windows y equipos físicos, impresión real y evaluación de carga y recuperación. Para empezar, reproduciría dos cobros concurrentes y comprobaría el resultado en la base aislada.

### 20. ¿Qué hizo la IA y qué decisiones fueron tuyas?
Definí los requisitos, dirigí el proyecto, decidí los permisos y aprobé las implementaciones. Utilicé IA para apoyar el análisis, diseño, programación, documentación y validación. Para explicar mi participación puedo tomar una decisión funcional y seguirla hasta una ruta, un servicio y una prueba. Si no puedo justificar una parte, identificaré qué necesito revisar antes de atribuirme ese conocimiento.
