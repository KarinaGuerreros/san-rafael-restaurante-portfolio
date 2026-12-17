# SAN RAFAEL RESTAURANTE

**Karina Guerreros Huanca** · Desarrollo individual con asistencia de inteligencia artificial · Validado en laboratorio

Desarrollé una aplicación web para coordinar el servicio y la administración de un restaurante de carnes y parrillas. El objetivo era que Atención, Cocina y Caja trabajaran sobre la misma cuenta, y que Gerencia pudiera distinguir lo comprado de lo que realmente ingresó al almacén.

**PHP 8.4 · Laravel 13 · React 19 · TypeScript · MySQL 8.4 · Reverb · Docker · Nginx**

[Ver 12 capturas](docs/portfolio/GALERIA.md) · [Revisar el código](docs/portfolio/README_PORTAFOLIO.md) · [Cinco casos técnicos](docs/portfolio/CASOS_TECNICOS.md) · [Instalación](docs/portfolio/INSTALACION_DESARROLLO.md)

<p align="center">
  <img src="docs/portfolio/capturas/05-pedido.png" width="45%" alt="Atención prepara un pedido de mesa con platos y adicionales">
  <img src="docs/portfolio/capturas/06-preparacion.png" width="53%" alt="Cocina consulta la cola y puede marcar un pedido listo o cancelado">
</p>

## Dos recorridos, ocho módulos

**Servicio.** En **Carta y platos**, Gerencia mantiene precios y disponibilidad. **Mesas y Atención** registra pedidos y conserva las líneas enviadas. **Cocina** organiza la preparación y avisa al mozo. **Caja y cobros** reúne los consumos de la cuenta, registra el pago íntegro y controla los turnos.

**Administración.** **Usuarios y permisos** asigna los accesos por cargo. **Compras y recepción** distingue faltantes y devoluciones. **Inventario** registra el saldo por entrada y prioriza el vencimiento. **Gastos y reportes** separa compromisos de pagos y ofrece siete informes con exportación a PDF y Excel.

## Tres decisiones que se pueden comprobar en el código

- **Dos cajeros, una cuenta.** Una transacción bloquea la cuenta, revisa el importe y comprueba si ya se cobró. Una restricción única aporta una segunda protección. [Revisar el cobro](backend/app/Services/CashRegister.php#L128).
- **Un aviso puede perderse.** Laravel confirma el pedido antes de notificar por WebSocket. Si falla Reverb, la pantalla activa consulta la API cada tres segundos. [Revisar la reconexión](frontend/src/features/kitchen/live.ts).
- **Una entrega puede usar varias entradas.** El sistema conserva cuánto descontó de cada recepción. Los productos vencidos quedan separados del saldo disponible. [Revisar el reparto](backend/app/Services/Inventory.php#L111).

## Arquitectura y seguridad

```mermaid
flowchart LR
    B["React y TypeScript"] <-->|HTTPS y WSS| N[Nginx]
    subgraph Docker
      N -->|FastCGI| L[Laravel]
      L <-->|Transacciones| M[(MySQL)]
      L -->|Avisos| R[Reverb]
      N <-->|WebSocket| R
    end
```

Laravel comprueba contraseñas con bcrypt, verifica la sesión y el cargo y exige protección CSRF en las escrituras. Los canales privados limitan cada aviso a sus destinatarios. Las claves de idempotencia permiten reconocer reintentos de una misma operación.

El modelo **MySQL v1.3** incluye 20 tablas, 135 columnas, 31 claves foráneas, 49 índices secundarios y 76 restricciones CHECK. [Diagrama entidad-relación](docs/database/MODELO_ER.md) · [Diccionario](docs/database/DICCIONARIO_DATOS.md) · [Permisos](docs/portfolio/PERMISOS.md)

## Evidencia y límites

En laboratorio, un pedido apareció en Cocina y el aviso de listo llegó al mozo autor. Tras interrumpir Reverb, las dos pantallas recuperaron la suscripción. Los scripts también cubren intentos simultáneos de cobro y salidas de almacén. [Qué se probó y qué falta](docs/portfolio/PRUEBAS.md).

La instalación independiente desde cero, la validación en Windows mediante NAT y las pruebas con dispositivos e impresora físicos siguen pendientes. El proyecto se presenta como desarrollo de laboratorio.

## Cómo evaluarlo

El [recorrido técnico](docs/portfolio/README_PORTAFOLIO.md) enlaza los controladores y servicios de `backend/`, la interfaz de `frontend/`, la infraestructura de `docker/` y `compose.yaml`, los ensayos de `scripts/` y los diagramas de `docs/`. Puede revisarse sin instalarlo. Para una ejecución autorizada, la [guía de desarrollo](docs/portfolio/INSTALACION_DESARROLLO.md) requiere una VM con Docker independiente.

[Autoría y uso de IA](docs/portfolio/AUTORIA_Y_ALCANCE.md) · [Condiciones de revisión](LICENSE)

Este código se publica para revisión profesional. La reutilización, modificación y distribución requieren autorización previa y expresa de la autora, con las salvedades de [LICENSE](LICENSE).

Copyright © 2026 Karina Guerreros Huanca. All rights reserved.
