# Mapa de la API HTTP

La [definición ejecutable](../../backend/routes/web.php) utiliza el grupo web de Laravel y el prefijo `/api`. Las rutas siguientes son relativas a ese prefijo. Las llamadas protegidas requieren sesión. Las escrituras incluyen el token CSRF y las operaciones que lo exigen reciben `Idempotency-Key` de 32 caracteres hexadecimales. [Permisos por cargo](PERMISOS.md).

| Área | Métodos y recursos |
|---|---|
| Estado y sesión | GET status · GET, POST y DELETE sesion · POST sesion/actividad |
| Usuarios | GET y POST usuarios · PUT usuarios/{id} · PATCH usuarios/{id}/estado · PUT usuarios/{id}/clave |
| Carta | GET y POST carta · POST carta/{id} · GET carta/{id}/disponible y carta/{id}/foto · PATCH carta/{id}/disponibilidad |
| Atención | GET atencion · POST atencion/mesas/{mesa}/abrir y atencion/pedidos · PUT atencion/pedidos/{pedido} · POST atencion/pedidos/{pedido}/enviar |
| Cocina | GET cocina y cocina/avisos · POST cocina/pedidos/{pedido} |
| Reverb | GET canales/conexion · POST canales/cocina y canales/atencion |
| Caja | GET caja y caja/cobros/{id} · POST bajo caja/ para turnos, turnos/cerrar, cobros, comprobantes, cuentas/anular, cobros/anular y gastos-menores |
| Compras | GET y POST compras · POST bajo compras/ para necesidades, importes, pagos y recepciones |
| Inventario | GET inventario · POST inventario/productos e inventario/salidas · PUT inventario/productos/{id} |
| Gastos | GET y POST gastos · PUT gastos/{id} · POST gastos/{id}/pago y gastos/categorias · PUT gastos/categorias/{id} |
| Informes | GET reportes/{tipo}/{formato?} · Omitir el formato para JSON o indicar pdf o xlsx |
| Resultado de una intención | POST {área}/verificar para atencion, caja, compras, inventario y gastos |

Los parámetros entre llaves representan segmentos variables. La ruta WSS `/app/` se resuelve en Nginx y queda fuera de la API. El [cliente HTTP](../../frontend/src/api/access.ts) trata las respuestas fallidas como ApiError. Distinguir sesión ausente (401), acceso denegado (403), conflicto (409), protección CSRF (419) y datos no válidos (422).
