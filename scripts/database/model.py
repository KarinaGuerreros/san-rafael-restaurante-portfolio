"""Lectura independiente de las especificaciones aprobadas para comprobar MySQL."""
from pathlib import Path
import re

DOC = Path('docs/database')
tables = {}
indexes = {}
relations = {}
groups = {}
for line in (DOC / 'PLAN_MIGRACIONES.md').read_text().splitlines():
    if line.startswith('| ') and '.php`' in line:
        name, members = line.split('|')[2:4]
        groups[name.strip(' `')] = members.strip().split(', ')

for line in (DOC / 'DICCIONARIO_DATOS.md').read_text().splitlines():
    if line.startswith('## ') and len(line.split()) == 2:
        table = line.split()[1]
        tables[table] = {}
        indexes[table] = {}
        relations[table] = {}
    if line.startswith('| `'):
        name, kind, nullable, default, key, notes = [v.strip() for v in line.split('|')[1:7]]
        name = name.strip('`')
        binary = 'VARCHAR' in kind and ('`' in notes or name in {
            'password', 'foto', 'numero', 'ruc', 'codigo_comprobante'
        })
        tables[table][name] = kind, nullable == 'Sí', default, binary
        if 'PK' in key:
            indexes[table]['PRIMARY'] = name
        if 'FK' in key:
            ordinal = len(relations[table]) + 1
            relations[table][f'fk_{table}_{ordinal:02}'] = (name, key.split('→ ')[1].split('.')[0])

for line in (DOC / 'INDICES_Y_RESTRICCIONES.md').read_text().splitlines():
    if line.startswith('### '):
        table = line.split()[1]
    for label, prefix in (('UNIQUE', 'uq'), ('INDEX', 'ix')):
        if line.startswith('- ' + label + ' '):
            for ordinal, cols in enumerate(re.findall(r'`\(([^)]+)\)`', line), 1):
                indexes[table][f'{prefix}_{table}_{ordinal:02}'] = cols

if (len(groups), len(tables), sum(map(len, tables.values())),
        sum(map(len, relations.values())), sum(map(len, indexes.values()))) != (7, 20, 135, 31, 69):
    raise ValueError('El catálogo leído no coincide con la versión aprobada')

link = '2026_12_17_000009_vincular_necesidades.php'
extension = '2026_12_15_000008_agregar_descripcion_a_articulos.php'
if tables['articulos'].get('descripcion') != ('VARCHAR(255)', True, 'NULL', False):
    raise ValueError('Definición de descripcion incompatible con v1.2')
