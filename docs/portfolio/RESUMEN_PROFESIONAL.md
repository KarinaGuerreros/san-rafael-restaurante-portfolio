# SAN RAFAEL RESTAURANTE · Karina Guerreros Huanca

## CV breve

Desarrollé una aplicación de gestión para restaurantes con Laravel, React, TypeScript y MySQL. Integré ocho módulos, desde la toma de pedidos hasta el inventario y los reportes, en un proyecto individual con asistencia de IA.

## CV técnico

- Diseñé los flujos y permisos de cinco cargos en una aplicación local con Laravel 13 y React 19.
- Implementé controles de concurrencia e idempotencia para cobros y movimientos de inventario en MySQL 8.4.
- Integré WebSocket y Laravel Reverb con canales privados y recuperación por HTTPS.
- Configuré Docker y Nginx para servir el cliente TypeScript compilado con Vite y la API PHP.
- Desarrollé el proyecto individualmente con apoyo de IA. Los ensayos de laboratorio cubrieron permisos, operaciones simultáneas y pérdida de conexión.

## LinkedIn

¿Qué pasa si Cocina pierde la conexión justo después de que Atención envía un pedido?

Esa pregunta resume una de las decisiones que tomé en SAN RAFAEL RESTAURANTE. Laravel confirma el pedido en MySQL y envía un aviso por un canal privado. Si ese aviso se pierde, la pantalla puede recuperar la cola desde la API. En laboratorio, al detener y reactivar Reverb, se observó que el pedido seguía disponible y las pantallas se reconectaban sin repetir el inicio de sesión.

Desarrollé esta aplicación de forma individual. Definí los requerimientos, los permisos por cargo y los recorridos de Atención, Cocina, Caja y administración. Utilicé herramientas de inteligencia artificial como apoyo en el análisis, diseño, programación, documentación y validación.

El proyecto integra ocho módulos con React, TypeScript, Laravel, MySQL, Docker y Nginx. Otro reto fue distinguir una compra de una entrada real al inventario. Registrar lo recibido, lo devuelto y lo aceptado permite explicar de qué recepción procede cada salida.

El trabajo reúne decisiones de arquitectura, reglas de negocio y pruebas de laboratorio. La validación en los dispositivos físicos del establecimiento sigue pendiente.
