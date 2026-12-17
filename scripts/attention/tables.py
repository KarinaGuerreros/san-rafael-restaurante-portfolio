"""Carga fija de las diez mesas. Solo inserta números que falten."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'database'))
from run import docker, instance, PROJECT, sql, verify


def populate(cid):
    verify(cid)
    numbers = range(1, 11)
    values = ','.join(f'({n})' for n in numbers)
    # La clave única sobre numero impide duplicar la carga.
    sql(cid, f'START TRANSACTION; INSERT INTO mesas(numero) VALUES {values} '
             'ON DUPLICATE KEY UPDATE numero=numero; COMMIT;')
    if sql(cid, 'SELECT numero FROM mesas ORDER BY numero') != '\n'.join(map(str, numbers)):
        raise RuntimeError('Plano incompleto')
    print('Plano 01–10 verificado')


if __name__ == '__main__':
    target = docker('compose', '-p', PROJECT, 'ps', '-q', 'mysql')
    instance(target, False)
    populate(target)
