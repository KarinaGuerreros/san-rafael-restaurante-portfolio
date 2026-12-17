# SAN RAFAEL RESTAURANTE · Guion de cinco minutos

Locución prevista para Karina Guerreros Huanca. Las referencias numéricas remiten a la [galería](GALERIA.md). Preparar solo material sintético y ocultar identificadores, pestañas privadas y credenciales. Las imágenes proceden de ensayos independientes. Si no hay grabación de una transición, explicar el recorrido sobre las imágenes identificadas como capturas de laboratorio.

## 0:00–0:25 · Presentación y problema
**Plano.** Título, pedido 05 y cola 06.

Soy Karina Guerreros Huanca. Desarrollé SAN RAFAEL RESTAURANTE de forma individual con asistencia de inteligencia artificial. En una mesa pueden convivir varios pedidos. Atención necesita conocer su estado, Cocina necesita organizar el trabajo y Caja necesita cobrar lo que realmente se registró. El objetivo de esta aplicación es que las tres áreas trabajen sobre la misma información.

## 0:25–0:50 · Arquitectura
**Plano.** Señalar las conexiones del diagrama del README.

La interfaz se abre en un navegador dentro de la red local. Nginx recibe las solicitudes, Laravel comprueba las reglas y MySQL conserva los datos. Hay también un canal para avisar de cambios. Así, una pantalla puede consultar el estado actualizado de un pedido aunque haya perdido una notificación.

## 0:50–1:10 · Acceso y permisos
**Plano.** Acceso 01, alta de usuario 02 y carta 03.

El inicio de sesión identifica a la persona y su cargo. Administración gestiona las cuentas. Gerencia actualiza la carta y la disponibilidad de los platos. Atención consulta esa carta para armar un pedido. Los permisos también se verifican en el servidor.

## 1:10–1:45 · Atención
**Plano.** Detalle de mesas 04 y borrador 05. Detenerse en las cantidades y la observación.

Desde el salón, el mozo abre una mesa disponible. En este ejemplo vemos un borrador con un plato, un adicional y una indicación de preparación. Antes de enviarlo puede revisar las cantidades y el total. El sistema vuelve a comprobar la disponibilidad y conserva los datos enviados. Si más tarde cambia el precio de la carta, la cuenta mantiene los importes registrados.

## 1:45–2:25 · Cocina y comunicación
**Plano.** Cola 06 y diagrama de secuencia de Reverb. Señalar la acción de marcar listo.

Cada pedido confirmado pasa a la cola de Cocina. Las tarjetas permiten identificar el destino, leer las observaciones y resolver la preparación. Al marcar un pedido como listo, Laravel avisa al mozo responsable por un canal privado. La pantalla vuelve a consultar los datos autorizados.

En un ensayo se detuvo Reverb. La consulta de respaldo recuperó el pedido y, al reactivar el servicio, las pantallas volvieron a suscribirse. El ensayo se realizó en laboratorio.

## 2:25–2:55 · Caja
**Plano.** Detalle 07. Señalar los medios de pago y la revisión del total.

Caja trabaja con un turno abierto y confirma el importe completo de la cuenta. Una dificultad fue proteger el cobro si dos personas intentan realizarlo a la vez. El servidor bloquea la cuenta durante la operación y vuelve a comprobar su estado. La base de datos también impide registrar dos cobros para la misma cuenta.

## 2:55–3:30 · Compras y recepción
**Plano.** Compra 08 y recepción 09. Dejar unos segundos para comparar las cantidades.

En administración, registrar una compra y recibirla son pasos distintos. En la captura se compraron diez kilos y llegaron nueve. Falta uno. De los nueve recibidos se devuelven dos, de modo que solo siete entran al almacén. El sistema conserva la observación del faltante y el motivo de devolución para que se pueda reconstruir la diferencia.

## 3:30–3:55 · Inventario
**Plano.** Existencias 10. Señalar las alertas y el saldo.

El inventario muestra los remanentes de cada recepción. Al entregar un producto a Cocina, el sistema prioriza las entradas que vencen antes. A igual vencimiento utiliza primero la más antigua. Las cantidades vencidas se separan de las disponibles y requieren una baja registrada.

## 3:55–4:25 · Gastos y reportes
**Plano.** Registro 11 e informe 12. Mostrar los filtros y las opciones de exportación.

Administración puede clasificar los gastos y distinguir los pendientes de los pagados. En el informe de ventas se puede elegir un periodo, comparar resultados y exportar la información. Los reportes disponibles dependen del cargo. Todos los importes que se ven aquí son datos sintéticos de demostración.

## 4:25–5:00 · Tecnologías y cierre
**Plano.** Diagrama entidad-relación, estructura de carpetas y título final.

Implementé la interfaz con React y TypeScript, y el backend con PHP y Laravel. Utilicé MySQL para la integridad de los datos, Reverb para las notificaciones y Docker con Nginx para la ejecución local.

El portafolio incluye el código, los diagramas y los escenarios de prueba. Todavía quedan verificaciones con los dispositivos físicos, la impresora y el acceso desde Windows. Gracias por acompañarme en este recorrido.
