# Auditoría técnica del código

Revisión del árbol de portafolio del 17 de diciembre de 2026. Las observaciones distinguen mecanismos visibles en el código, riesgos que conviene investigar y resultados de [pruebas](PRUEBAS.md). No se cambiaron las reglas funcionales.

## Aplicación Laravel

**Fortaleza.** La separación entre [rutas](../../backend/routes/web.php), controladores y [servicios](../../backend/app/Services) permite seguir cada escritura. Los controladores validan entradas y los servicios vuelven a comprobar condiciones sensibles dentro de transacciones. El middleware de acceso distingue sesiones públicas, autenticadas y administrativas. El modelo User integra la autenticación.

**Mantenimiento.** La lectura de Idempotency-Key se repite en varios controladores. Los mecanismos de reserva y recuperación son parecidos, aunque tienen diferencias por operación. Antes de extraer código común convendría probar por módulo las claves repetidas, los cambios de actor y el contenido incompatible. La autorización cruzada de canales en los controladores de Atención y Cocina hace especialmente útil conservar el [mapa de permisos](PERMISOS.md).

## React y TypeScript

**Fortaleza.** La configuración exige tipado estricto. App coordina sesión y actividad, las funcionalidades mantienen su propio estado y [useQueue](../../frontend/src/features/kitchen/live.ts) administra suscripciones, temporizadores y lecturas pendientes. [Las acciones de Cocina](../../frontend/src/features/kitchen/actions.ts) conservan en IndexedDB la referencia de una decisión para reutilizar su clave.

**Riesgos por evaluar.** En [access.ts](../../frontend/src/api/access.ts) la cola de peticiones protege el orden de las cookies. Una solicitud lenta puede retrasar la siguiente lectura. El límite de diez segundos corresponde a la solicitud una vez iniciada. El tipo genérico de la respuesta no valida la estructura recibida. Un error de análisis de JSON puede acabar presentado como fallo de conexión. Probar respuestas no JSON, latencia, doble clic y cambio de sesión permitiría valorar el impacto antes de intervenir.

## MySQL y concurrencia

**Fortaleza.** El constructor de consultas combina bloqueos de filas, transacciones, versiones y restricciones únicas. El servicio de Caja vuelve a calcular la cuenta bajo bloqueo. En Inventario se usan cantidades decimales a escala tres y se conserva el origen de cada consumo. [Casos técnicos](CASOS_TECNICOS.md).

**Observación corregida en documentación.** Algunas notas del modelo describían FIFO general. La consulta efectiva ordena primero por vencimiento y después por confirmación e identificadores. El escenario de inventario exige esa prioridad. Se ajustó la explicación sin modificar SQL, migraciones ni el inventario físico.

**Por medir.** La agregación de consumos por línea y la ordenación de entradas pueden crecer con el histórico. Comparar planes de consulta y esperas por bloqueo con volúmenes sintéticos graduales antes de proponer índices o saldos precalculados. No hay cifras de carga acreditadas.

## Transporte, permisos e infraestructura

**Fortaleza.** Nginx concentra HTTPS y WSS. La publicación de eventos permanece en la red interna. Se verifica la identidad del destinatario y el cuerpo del evento lleva solo el identificador del pedido. La API consulta el estado con autorización vigente.

**Alcance.** Atención y Cocina capturan excepciones de difusión después de confirmar y registran una advertencia con el identificador del pedido. La pantalla por sí sola no distingue una caída de Reverb de un fallo de autorización. Conviene contrastar esas advertencias con los estados HTTP de negociación y autorización sin registrar cookies ni claves. Comprobar también qué ocurre con sockets existentes al revocar una cuenta y con el límite de acceso por IP cuando varios equipos comparten una dirección.

Compose usa nombres fijos y montajes locales. Una VM con motor propio evita mezclar volúmenes y puertos. Los diagramas de red y respaldo incluyen elementos previstos que requieren validación física.

## Pruebas y prioridades

Los scripts cubren escenarios integrados con navegador y concurrencia. La preparación de perfiles y pilas auxiliares se repite. La clase base de Laravel y el directorio de pruebas de cliente no constituyen suites unitarias. Priorizar una instalación limpia y repetible, casos unitarios sobre importes y reparto por entrada y pruebas de contrato del cliente. Después, medir rendimiento y recuperación en los dispositivos previstos.
