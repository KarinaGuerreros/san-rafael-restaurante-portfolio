# El punto de entrada oficial carga este archivo solo al inicializar el volumen vacío.
docker_process_sql <<'SQL'
REVOKE ALL PRIVILEGES, GRANT OPTION FROM 'sr_app'@'%';
GRANT SELECT, INSERT, UPDATE, DELETE ON `san\_rafael\_restaurante`.* TO 'sr_app'@'%';
SQL
