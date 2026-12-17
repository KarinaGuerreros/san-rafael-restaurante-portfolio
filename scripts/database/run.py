"""Instalar o actualizar a v1.3 con el ejecutor Laravel sin tabla de migraciones."""
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import secrets
import subprocess
import sys
import time

os.chdir(Path(__file__).resolve().parents[2])
from model import DOC, link, extension, groups, tables
from verify import inventory

DB = 'san_rafael_restaurante'
PROJECT = 'san-rafael-restaurante'
IMAGE = 'mysql:8.4@sha256:8c233bad33d520a7aae1c1e619c3a9775f4a1ba2d463d692fada04ec7f40be00'
ACCOUNT = "'sr_migrate'@'127.0.0.1'"
ROOT = Path.cwd()


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def docker(*args, data='', env=None):
    result = subprocess.run(['docker', *args], input=data, text=True, env=env,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if result.returncode:
        if "IDENTIFIED BY" in data:
            raise RuntimeError("No se pudo crear la identidad temporal")
        raise RuntimeError(result.stderr or result.stdout)
    return result.stdout.rstrip('\n')


def sql(cid, statement, admin=False):
    # Las credenciales de la instancia permanecen dentro de su contenedor.
    client = ('MYSQL_PWD="$MYSQL_ROOT_PASSWORD" mysql -uroot' if admin else
              'MYSQL_PWD="$MYSQL_PASSWORD" mysql -usr_app -h127.0.0.1')
    return docker('exec', '-i', cid, 'sh', '-ec',
                  client + ' -BNr --default-character-set=utf8mb4 ' + DB, data=statement)


def instance(cid, test):
    meta = json.loads(docker('inspect', '--format',
        '{{json .Config.Labels}}', cid))
    if test:
        require(meta.get('sr08') == 'disposable', 'Instancia de prueba incorrecta')
    else:
        require(meta.get('com.docker.compose.project') == PROJECT and
                meta.get('com.docker.compose.service') == 'mysql' and
                meta.get('com.docker.compose.project.working_dir') == str(ROOT) and
                docker('inspect', '--format', '{{.Name}}', cid) == '/'+PROJECT+'-mysql-1',
                'Proyecto o contenedor incorrecto')
        mounts = json.loads(docker('inspect', '--format', '{{json .Mounts}}', cid))
        require(any(m['Destination'] == '/var/lib/mysql' and
                    m.get('Name') == PROJECT+'_mysql_data' for m in mounts), 'Volumen ajeno')
    require(docker('inspect', '--format', '{{.Config.Image}}', cid) == IMAGE, 'Imagen inesperada')
    info = sql(cid, 'SELECT DATABASE(),VERSION(),@@server_uuid,@@transaction_isolation,'
               '@@time_zone,@@partial_revokes,@@foreign_key_checks')
    schema, version, uuid, *options = info.split('\t')
    require(schema == DB and version.startswith('8.4.') and
            options == ['READ-COMMITTED', '+00:00', '0', '1'], info)
    print('MySQL', version, schema, cid[:12])
    grants = sql(cid, 'SHOW GRANTS').splitlines()
    require(set(grants) == {'GRANT USAGE ON *.* TO `sr_app`@`%`',
            r'GRANT SELECT, INSERT, UPDATE, DELETE ON `san\_rafael\_restaurante`.* TO `sr_app`@`%`'},
            'Permisos de aplicación inesperados')
    return uuid


def empty(cid):
    for kind, field in [('tables', 'table_schema'), ('routines', 'routine_schema'),
                        ('events', 'event_schema')]:
        require(sql(cid, f'SELECT COUNT(*) FROM information_schema.{kind} WHERE {field}=DATABASE()',
                    admin=True) == '0', 'Se exige esquema vacío')


def verify(cid, legacy=False, previous=False):
    report = inventory(lambda q: sql(cid, q), legacy=legacy, previous=previous)
    version = 'V11' if legacy else ('V12' if previous else 'V13')
    require(report == (DOC / f'INVENTARIO_MYSQL_{version}.md').read_text(), 'Deriva del esquema '+version)
    return report


def execute(cid, uuid, action, incremental=False, purchase=False):
    files = [link] if purchase else [extension] if incremental else list(groups)
    if action == 'down':
        require(instance(cid, True) == uuid, 'Reversión exclusiva del servidor de prueba')
    if purchase:
        scope = '`san_rafael_restaurante`.`lineas_compra`'
        privileges = 'ALTER, CREATE, INSERT, INDEX, SELECT'
    elif incremental:
        # ALTER TABLE requiere CREATE e INSERT. El alcance se limita a esta tabla.
        scope = '`san_rafael_restaurante`.`articulos`'
        privileges = 'ALTER, CREATE, INSERT'
    else:
        scope = r'`san\_rafael\_restaurante`.*'
        privileges = 'DROP' if action == 'down' else 'CREATE, REFERENCES'
    password = secrets.token_hex(32)
    sql(cid, f"CREATE USER {ACCOUNT} IDENTIFIED BY '{password}'", admin=True)
    try:
        sql(cid, f'GRANT {privileges} ON {scope} TO {ACCOUNT}', admin=True)
        if purchase:
            sql(cid, f'GRANT REFERENCES ON `san_rafael_restaurante`.`necesidades` TO {ACCOUNT}', admin=True)
        grants = sql(cid, 'SHOW GRANTS FOR '+ACCOUNT, admin=True)
        require('SUPER' not in grants and 'GRANT OPTION' not in grants and
                ('DROP' not in grants or action == 'down'), 'Privilegios incorrectos')
        print(grants)
        output = docker('run', '--rm', '--pull=never', '--network', 'container:'+cid,
                        '--user', f'{os.getuid()}:{os.getgid()}', '--read-only',
                        '-v', f'{ROOT}/backend:/var/www/backend:ro',
                        '-v', f'{ROOT}/scripts/database:/check:ro',
                        '-e', 'LOG_CHANNEL=stderr', '-i', PROJECT+'-php:dev', 'php', '/check/migrate.php', action,
                        data=json.dumps([password, uuid, files]))
        print(output)
        order = files if action == 'up' else reversed(files)
        require(output.splitlines() == [action+' '+f for f in order], 'Ejecución incompleta')
    finally:
        sql(cid, 'DROP USER '+ACCOUNT, admin=True)
        print('Identidad temporal retirada')


def articles(cid):
    # Comparación exacta de los siete valores originales sin imprimir contenido.
    return sql(cid, "SELECT SHA2(JSON_ARRAY(id,tipo,categoria,nombre,foto,precio,disponible),256) "
               "FROM articulos ORDER BY id")


def upgrade(cid, uuid):
    verify(cid, legacy=True)
    before = articles(cid)
    execute(cid, uuid, 'up', incremental=True)
    report = verify(cid, previous=True)
    require(articles(cid) == before and sql(cid, 'SELECT COUNT(descripcion) FROM articulos') == '0',
            'Se detectaron cambios en los artículos')
    print('Artículos conservados con descripción NULL:', len(before.splitlines()))
    return report


def link_needs(cid, uuid):
    verify(cid, previous=True)
    def history():
        return (sql(cid, 'SELECT SHA2(JSON_ARRAY(id,compra_id,producto_id,proveedor,cantidad,'
                         'precio_manual,importe_manual),256) FROM lineas_compra ORDER BY id'),
                sql(cid, 'SELECT SHA2(JSON_ARRAY(id,fecha,registrada_por,total_manual,estado,medio,'
                         'pagada_en,pagada_por),256) FROM compras ORDER BY id'))
    before = history()
    execute(cid, uuid, 'up', purchase=True)
    report = verify(cid)
    require(history() == before and sql(cid, 'SELECT COUNT(necesidad_id) FROM lineas_compra') == '0',
            'Histórico de compras alterado')
    print('Compras y líneas conservadas:', len(before[1].splitlines()), len(before[0].splitlines()))
    return report


def install(cid, uuid):
    empty(cid)
    execute(cid, uuid, 'up')
    upgrade(cid, uuid)
    return link_needs(cid, uuid)


@contextmanager
def isolated():
    cid = docker('run', '-d', '--rm', '--pull=never', '--network', 'none',
                 '--hostname', 'sr08-test', '--label', 'sr08=disposable',
                 '--tmpfs', '/var/lib/mysql:rw,size=1g',
                 '-v', f'{ROOT}/docker/mysql/local.cnf:/etc/mysql/conf.d/local.cnf:ro',
                 '-v', f'{ROOT}/docker/mysql/10-permisos.sh:/docker-entrypoint-initdb.d/10-permisos.sh:ro',
                 '-e', 'MYSQL_DATABASE='+DB, '-e', 'MYSQL_USER=sr_app', '-e', 'MYSQL_ROOT_HOST=localhost',
                 '-e', 'MYSQL_PASSWORD', '-e', 'MYSQL_ROOT_PASSWORD', IMAGE,
                 env=dict(os.environ, MYSQL_PASSWORD=secrets.token_hex(32),
                          MYSQL_ROOT_PASSWORD=secrets.token_hex(32)))
    try:
        for _ in range(90):
            if docker('exec', cid, 'sh', '-c',
                      'MYSQL_PWD="$MYSQL_PASSWORD" mysql -h127.0.0.1 -usr_app -N '
                      + DB + ' -e "SELECT 1" 2>/dev/null || true') == '1':
                break
            time.sleep(1)
        else:
            raise RuntimeError('MySQL aislado no inició')
        yield cid, instance(cid, True)
    finally:
        docker('stop', cid)


def test_cycle():
    from cases import exercise

    with isolated() as (cid, uuid):
        empty(cid)
        execute(cid, uuid, 'up')
        verify(cid, legacy=True)
        sql(cid, """INSERT INTO articulos(tipo,categoria,nombre,foto,precio,disponible) VALUES
            ('PLATO','Carnes','Prueba ñ','carta/prueba.jpg',23.45,0),
            ('ADICIONAL',NULL,'Prueba adicional',NULL,4.50,1)""")
        old = articles(cid)
        upgrade(cid, uuid)
        sql(cid, "UPDATE articulos SET descripcion='Descripción de prueba' WHERE id=1;"
                 "INSERT INTO articulos(tipo,nombre,precio,descripcion) "
                 "VALUES ('ADICIONAL','Otra prueba',1.20,REPEAT('ñ',255))")
        execute(cid, uuid, 'up', incremental=True)
        require(sql(cid, 'SELECT descripcion FROM articulos WHERE id=1') == 'Descripción de prueba'
                and sql(cid, 'SELECT descripcion IS NULL FROM articulos WHERE id=2') == '1'
                and sql(cid, 'SELECT CHAR_LENGTH(descripcion) FROM articulos WHERE id=3') == '255',
                'Error de persistencia o reejecución')
        print('Texto, NULL, 255 caracteres y reejecución verificados')
        execute(cid, uuid, 'down', incremental=True)
        verify(cid, legacy=True)
        require(articles(cid).splitlines()[:2] == old.splitlines(), 'Cambios tras revertir')
        execute(cid, uuid, 'down')
        empty(cid)
        print('Reversión a cero tablas confirmada. Instalación limpia de las nueve migraciones')
        install(cid, uuid)
        execute(cid, uuid, 'down', purchase=True)
        verify(cid, previous=True)
        exercise(lambda q: sql(cid, q))
        report = link_needs(cid, uuid)
        execute(cid, uuid, 'up', purchase=True)
        verify(cid)
        sql(cid, "INSERT INTO necesidades(fecha,producto_id,cantidad,gerente_id) VALUES(CURDATE(),1,10,2)")
        for statement, code in [('UPDATE lineas_compra SET necesidad_id=999 WHERE id=1', 1452),
                                ('UPDATE lineas_compra SET necesidad_id=1 WHERE id=2', 1062)]:
            if code == 1062:
                sql(cid, 'UPDATE lineas_compra SET necesidad_id=1 WHERE id=1')
            try:
                sql(cid, statement)
            except RuntimeError as exc:
                require(f'ERROR {code} ' in str(exc), str(exc))
            else:
                raise ValueError('Se esperaba rechazo de FK o UNIQUE')
        print('OK FK, UNIQUE, NULL y reejecución')
        return report


def dump(cid):
    return docker('exec', cid, 'sh', '-ec',
                  'MYSQL_PWD="$MYSQL_ROOT_PASSWORD" mysqldump -uroot --single-transaction '
                  '--no-tablespaces --skip-comments --hex-blob --order-by-primary --skip-add-drop-table '
                  '--default-character-set=utf8mb4 --set-gtid-purged=OFF '+DB)+'\n'


def backup(cid, mode):
    path = Path('.local', f'antes-v13-{time.time_ns()}.sql')
    snapshot = dump(cid)
    with path.open('x', encoding='utf8') as f:
        f.write(snapshot)
        f.flush()
        os.fsync(f.fileno())
    saved = path.read_bytes()
    require(saved == snapshot.encode() and snapshot.count('CREATE TABLE `') == (0 if mode == 'apply' else 20),
            'Respaldo incompleto')
    digest = hashlib.sha256(saved).hexdigest()
    with isolated() as (restore, restore_uuid):
        empty(restore)
        sql(restore, saved.decode(), admin=True)
        if mode != 'apply':
            verify(restore, legacy=mode == 'upgrade', previous=mode == 'upgrade13')
        else:
            empty(restore)
        require(dump(restore) == snapshot, 'No coincide la restauración del respaldo')
        if mode == 'upgrade13':
            link_needs(restore, restore_uuid)
            execute(restore, restore_uuid, 'down', purchase=True)
            verify(restore, previous=True)
            require(dump(restore) == snapshot, 'Reversión distinta del respaldo')
            link_needs(restore, restore_uuid)
    print('Respaldo restaurado y verificado', path, 'SHA256', digest)
    return digest


def main(mode):
    os.umask(0o077)
    require(sorted(p.name for p in Path('backend/database/migrations').glob('*.php')) ==
            [*groups, extension, link], 'Migraciones distintas del plan')
    if mode in ('test', 'apply', 'upgrade', 'upgrade13'):
        expected = test_cycle()
        print('Ciclo aislado completo')
        if mode == 'test':
            return
    cid = docker('compose', '-p', PROJECT, 'ps', '-q', 'mysql')
    uuid = instance(cid, False)
    if mode == 'verify':
        verify(cid)
        return
    if mode in ('upgrade', 'upgrade13'):
        verify(cid, legacy=mode == 'upgrade', previous=mode == 'upgrade13')
        for kind, field in [('triggers', 'trigger_schema'), ('routines', 'routine_schema'), ('events', 'event_schema')]:
            require(sql(cid, f'SELECT COUNT(*) FROM information_schema.{kind} WHERE {field}=DATABASE()',
                        admin=True) == '0', 'Objeto no previsto en '+kind)
    else:
        empty(cid)
    digest = backup(cid, mode)
    require(instance(cid, False) == uuid and hashlib.sha256(dump(cid).encode()).hexdigest() == digest,
            'El servidor o su contenido cambió tras el respaldo')
    if mode == 'upgrade':
        upgrade(cid, uuid)
    report = install(cid, uuid) if mode == 'apply' else link_needs(cid, uuid)
    require(report == expected, 'Diferencia frente al servidor desechable')
    print('Modelo v1.3 verificado. Nueve migraciones representadas en el catálogo.')


if __name__ == '__main__':
    require(sys.argv[1:] in [['test'], ['apply'], ['upgrade'], ['upgrade13'], ['verify']],
            'Usar test, apply, upgrade, upgrade13 o verify')
    main(sys.argv[1])
