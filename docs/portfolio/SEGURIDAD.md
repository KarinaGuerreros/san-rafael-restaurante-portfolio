# Controles de acceso y protección de datos

## Sesión

El [inicio de sesión](../../backend/app/Http/Controllers/SessionController.php) limita intentos por IP, valida la contraseña mediante Hash y comprueba si la cuenta sigue activa. El servicio invalida la sesión previa del navegador y regenera el identificador. La versión de acceso se compara con la caché en cada solicitud protegida. Una nueva entrada de Cocina cambia esa versión y deja sin vigencia la anterior.

La configuración de desarrollo fija 30 minutos de inactividad y el [servicio de sesiones](../../backend/app/Services/Sessions.php) limita la duración total a ocho horas. La acción de actividad está separada del sondeo de datos. Las cookies de sesión usan Secure, HttpOnly y SameSite Lax.

## Escrituras y canales privados

[ApiProtection](../../backend/app/Http/Middleware/ApiProtection.php) comprueba el contexto de origen y el token CSRF en métodos de escritura. Los controladores validan los campos y autorizan el cargo. Las operaciones sensibles vuelven a comprobar al actor bajo bloqueo. El mecanismo de idempotencia comprueba actor, operación y huella para distinguir un reintento de un uso conflictivo de la clave.

La firma de los canales privados requiere sesión y permiso sobre el canal. Los eventos solo indican el pedido. La lectura de datos vuelve a pasar por la API. [Secuencia de comunicación](../architecture/COMUNICACION_TIEMPO_REAL.md).

## Infraestructura

[Compose](../../compose.yaml) publica el puerto HTTPS de Nginx en la dirección configurada. Las conexiones a MySQL, PHP y Reverb permanecen internas. [Nginx](../../docker/nginx/nginx.conf) separa el acceso WebSocket a `/app/` de la publicación interna bajo `/apps/`. Los certificados y las credenciales se generan en el entorno de evaluación y se excluyen de Git.

Estos controles se describen a partir del código. Una revisión de configuración y pruebas de autorización no sustituyen una evaluación independiente de seguridad del despliegue.
