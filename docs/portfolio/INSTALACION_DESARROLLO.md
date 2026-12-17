# Instalación de desarrollo para evaluación

**Estado de la guía.** Procedimiento para una ejecución [autorizada por la titular](../../LICENSE). La instalación completa desde una copia limpia todavía no se ha ensayado. Para inspeccionar el proyecto basta con el [recorrido de lectura](README_PORTAFOLIO.md).

La preparación depende de acceso a registros de imágenes y paquetes. La compilación comprobada usó dependencias locales ya instaladas. Si se utiliza npm en el anfitrión, comprobar que incluye los subcomandos ci y run. No sustituir los archivos de bloqueo ni aplicar actualizaciones forzadas.

## Preparar el entorno

Usar una VM Linux desechable con un motor Docker exclusivo, sin contenedores ni volúmenes de instalaciones anteriores. El archivo Compose y los scripts fijan el proyecto `san-rafael-restaurante`. Cambiar el nombre del directorio o usar únicamente `-p` no aísla todos los comandos. Si hay recursos previos, detener el procedimiento y elegir otra VM. No conectar la base operativa, sus copias ni sus certificados.

Se requiere Bash, Git, Python 3.12, OpenSSL, Docker Engine con Compose v2 compatible con `!override`, acceso a las fuentes de paquetes durante la preparación y el puerto local 443 libre. El usuario necesita acceso al motor Docker. Los contenedores aportan PHP 8.4, Composer 2, MySQL 8.4, Nginx y Node.js 24 para Vite. Para repetir el análisis del cliente fuera de Docker se necesitan Node.js 24 y npm. Para los recorridos de navegador se utiliza Firefox con Marionette.

Desde la raíz de una copia limpia, revisar el contexto efectivo y los recursos antes de iniciar.

```bash
docker context show
docker compose version
docker ps -a
docker volume ls
ss -ltn
```

## Construir y arrancar

En el entorno vacío, ejecutar una sola vez el procedimiento existente.

```bash
scripts/prepare.sh 127.0.0.1
docker compose ps
docker compose exec -T php composer validate --no-check-publish
docker compose exec -T php php artisan --version
```

[prepare.sh](../../scripts/prepare.sh) llama a [init.sh](../../scripts/init.sh), compila las imágenes, ejecuta Composer con el archivo de bloqueo e inicia los servicios. La imagen de Nginx integra el resultado de `npm ci` y `npm run build`. El backend usa `backend/vendor` en la VM. El servidor de desarrollo de Vite no es necesario.

[.env.example](../../.env.example) enumera las variables. El inicializador genera el archivo privado `.env`, las claves y el certificado de laboratorio. No copiar la plantilla vacía encima del archivo generado.

| Variables | Propósito |
|---|---|
| LAN_IP, LOCAL_UID, LOCAL_GID | Dirección de escucha y usuario de ejecución |
| APP_KEY | Cifrado de Laravel |
| DB_PASSWORD, MYSQL_ROOT_PASSWORD | Accesos independientes al MySQL de prueba |
| REVERB_APP_ID, REVERB_APP_KEY, REVERB_APP_SECRET | Identidad y firma de la aplicación de eventos |

## Crear una demostración sin datos reales

El primer arranque prepara una base vacía. Antes de crear las tablas confirmar que el servicio pertenece a la VM desechable y que la consulta devuelve cero. Si devuelve otro valor, detenerse.

```bash
docker compose exec -T mysql sh -c 'MYSQL_PWD="$MYSQL_PASSWORD" mysql -h127.0.0.1 -usr_app -N "$MYSQL_DATABASE" -e "SELECT COUNT(*) FROM information_schema.tables WHERE table_schema=DATABASE()"'
```

Solo en esa base nueva y vacía, el ejecutor del proyecto realiza un ciclo de prueba aislado, comprueba la identidad del servidor, respalda el estado inicial y aplica las nueve migraciones en orden. No combinar este procedimiento con `artisan migrate`. El comando `verify` compara el catálogo con el inventario v1.3.

```bash
python3 -B scripts/database/run.py apply
python3 -B scripts/database/run.py verify
```

Para conservar la base sin registros, detenerse aquí. Para una demostración interactiva, cargar el plano sintético y definir personalmente una identidad ficticia de administración. La entrada de contraseña es interactiva. No se distribuyen cuentas predeterminadas.

```bash
python3 -B scripts/attention/tables.py
docker compose exec php php artisan usuarios:inicial
```

## Acceso y comprobaciones

Verificar la huella del certificado generado antes de aceptar la conexión en un perfil de navegador desechable. Abrir [la interfaz local](https://127.0.0.1/) dentro de la VM. Usar sesiones separadas para Atención y Cocina. Crear únicamente datos ficticios desde la interfaz.

```bash
openssl x509 -in .local/tls/server.crt -noout -fingerprint -sha256
docker compose exec -T nginx nginx -t
python3 -B scripts/check.py
```

La comprobación técnica solicita la página, revisa cookies y prueba un evento WSS. Para repetir la compilación por separado, desde la raíz de la copia de evaluación, ejecutar lo siguiente.

```bash
cd frontend
npm ci
npm run typecheck
npm run build
cd ..
```

Para una prueba funcional aislada, revisar [el ensayo de Cocina](../../scripts/kitchen/test_kitchen.py). Su pila auxiliar necesita 127.0.0.1:443 libre y consulta el esquema de la instalación de laboratorio. En la VM de evaluación, mantener MySQL y PHP activos y liberar solo el puerto del Nginx de demostración. La prueba crea y retira su propia pila, genera capturas y usa cuentas sintéticas. Los scripts históricos de navegador pueden requerir configurar la confianza del certificado en un perfil de prueba.

```bash
docker compose stop nginx
( trap 'docker compose start nginx' EXIT; python3 -B scripts/kitchen/test_kitchen.py )
```

Las capturas de ejecución quedan fuera de Git. Consultar [el alcance de las verificaciones](AUDITORIA_PUBLICACION.md). Esta preparación documental no ejecutó la instalación en una VM nueva.
