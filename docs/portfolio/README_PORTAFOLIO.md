# Ruta de evaluación técnica

[Presentación](../../README.md) · [Galería](GALERIA.md) · [Instalación autorizada](INSTALACION_DESARROLLO.md)

## Primera lectura

1. Identificar los límites de confianza en los [diagramas](../architecture/DIAGRAMAS.md). El punto de entrada es Nginx. PHP y Reverb atienden solicitudes diferentes sobre el mismo servidor local.
2. Seguir una acción en los [procesos operativos](PROCESOS.md). Comparar el alcance de cada [cargo](PERMISOS.md) con las [rutas HTTP](API.md).
3. Elegir uno de los [cinco casos técnicos](CASOS_TECNICOS.md). Cada ejemplo enlaza la implementación y un escenario de prueba.

## Profundizar

- **Cliente.** [App](../../frontend/src/app/App.tsx) mantiene la sesión y coordina las vistas. [El cliente HTTP](../../frontend/src/api/access.ts) serializa peticiones. La lógica de cada pantalla se concentra en [features](../../frontend/src/features).
- **Servidor.** Las [rutas](../../backend/routes/web.php) pasan por middleware y controladores. Los [servicios](../../backend/app/Services) reúnen las reglas transaccionales. [User](../../backend/app/Models/User.php) representa la identidad en Eloquent. Para el dominio predomina el constructor de consultas de Laravel.
- **Persistencia.** Consultar el [modelo ER](../database/MODELO_ER.md), el [diccionario](../database/DICCIONARIO_DATOS.md), las [restricciones](../database/INDICES_Y_RESTRICCIONES.md) y la [estrategia de concurrencia](../database/ESTRATEGIA_CONCURRENCIA.md). Los inventarios anteriores sirven al ejecutor de validación del esquema.
- **Comunicación.** La [secuencia de Reverb](../architecture/COMUNICACION_TIEMPO_REAL.md) distingue el aviso WSS de la lectura autenticada. La [seguridad](SEGURIDAD.md) explica qué valida cada capa.
- **Calidad.** [Evidencias de pruebas](PRUEBAS.md), [auditoría técnica](AUDITORIA_TECNICA.md), [dependencias](DEPENDENCIAS.md) y [revisión de publicación](AUDITORIA_PUBLICACION.md).

## Presentación profesional

[Autoría](AUTORIA_Y_ALCANCE.md) · [CV y LinkedIn](RESUMEN_PROFESIONAL.md) · [Entrevista](PREGUNTAS_ENTREVISTA.md) · [Guion de cinco minutos](GUION_DEMOSTRACION.md) · [Derechos](LICENCIA_Y_DERECHOS.md)
