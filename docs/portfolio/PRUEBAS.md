# Registro de pruebas y alcance

## Repetido en la revisión de portafolio

- **Frontend.** Node.js 24.23.0 ejecutó `npm run build` con las dependencias locales existentes. TypeScript terminó sin errores y Vite 8.4.4 transformó 48 módulos. Las nueve dependencias directas coincidieron con el archivo de bloqueo. El npm local es parcial y no incluye `ls`.
- **Backend.** En un contenedor temporal sin red, Composer validó el manifiesto con advertencias por las versiones exactas de Laravel 13.47.0 y Reverb 1.15.0. Pasaron el análisis de sintaxis 52 archivos PHP de aplicación, configuración, rutas y migraciones. No se arrancó Laravel contra una base operativa.
- **Modelo.** La lectura de la especificación con [model.py](../../scripts/database/model.py) siguió reconociendo las 20 tablas y la estructura esperada tras aclarar la prioridad de vencimiento. Esta comprobación lee documentos. El contraste con el servidor MySQL corresponde a la auditoría anterior.
- **Repositorio.** Se revisaron los archivos de bloqueo, los contenidos históricos, las imágenes y los enlaces locales. [Alcance del control de publicación](AUDITORIA_PUBLICACION.md).

## Ensayos anteriores con datos sintéticos

| Evidencia | Resultado registrado |
|---|---|
| [Atención](../../scripts/attention/test_attention.py) y [Cocina](../../scripts/kitchen/test_kitchen.py) | Apertura simultánea de mesa, transiciones incompatibles, idempotencia y aislamiento de avisos. |
| [Caja](../../scripts/cash/test_cash.py#L225) | Dos turnos intentaron cobrar la misma cuenta. Se comprobó la exclusividad y se ensayó la anulación posterior. |
| [Compras](../../scripts/purchases/test_purchases.py) e [Inventario](../../scripts/inventory/test_inventory.py#L76) | Recepciones con diferencias, rechazo de operaciones incompatibles y reparto de 7 unidades en 5 y 2. |
| [Gastos y reportes](../../scripts/finance/test_finance.py) | Pagos, visibilidad por cargo, filtros, exportación y pantallas de navegador. |

Los enlaces indican dónde revisar escenarios. Los registros privados, perfiles de prueba y exportaciones no se distribuyen con el portafolio.

## Reverb y Windows

El puerto WSS fijo en 443 ignoraba el 8443 del navegador. El cliente ahora usa `Number(location.port || 443)`. En Firefox, sobre una pila aislada en el invitado con HTTPS en 8443, se obtuvo HTTP 101, se autorizaron Cocina y dos mozos y solo el autor recibió el aviso de listo. Se rechazaron accesos cruzados y una escritura sin CSRF.

Durante la interrupción de Reverb se observaron 3,04 segundos entre dos consultas. Tras reactivarlo llegó un segundo aviso sin volver a iniciar sesión. Se trata de una observación de laboratorio. Falta recorrer el NAT real desde Windows, comprobar la confianza del certificado, revisar la consola y confirmar ambas suscripciones.

## Pendientes

- Instalación independiente desde un clon limpio en un motor Docker vacío y repetición completa de los scripts.
- Pruebas unitarias independientes en PHP y TypeScript. Por ahora predominan los ensayos de integración.
- Validación en tablets, puesto de Caja, pantalla de Cocina y red física. El PDF térmico de ensayo no acredita impresión en una impresora real.
- Medición de carga, supervisión de errores, recuperación ante fallos del servidor y procedimientos de operación antes de evaluar un despliegue de producción.

Durante la revisión documental no se ejecutaron migraciones, pedidos, cobros ni ensayos sobre la base de la autora.
