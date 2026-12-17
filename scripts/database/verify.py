"""Comparar el catálogo de MySQL con el diccionario y las claves aprobadas."""
from model import tables, relations, indexes


def check(ok, detail):
    if not ok:
        raise ValueError(detail)


def inventory(sql, *, legacy=False, previous=False):
    version, count = ('1.1', 133) if legacy else (('1.2', 134) if previous else ('1.3', 135))
    delta = int(count == 135)
    def rows(query):
        return [line.split('\t') for line in sql(query).splitlines()]

    actual = rows('SELECT table_name,engine,table_collation FROM information_schema.tables '
                  'WHERE table_schema=DATABASE()')
    check(sorted(actual) == [[t, 'InnoDB', 'utf8mb4_0900_ai_ci'] for t in sorted(tables)], actual)
    cols = rows('SELECT table_name,column_name,column_type,is_nullable,column_default,extra,'
                'collation_name,generation_expression FROM information_schema.columns '
                'WHERE table_schema=DATABASE() ORDER BY table_name,ordinal_position')
    keys = rows("SELECT table_name,index_name,group_concat(column_name ORDER BY seq_in_index),"
                "non_unique,index_type,MIN(collation),MIN(is_visible) FROM information_schema.statistics "
                "WHERE table_schema=DATABASE() GROUP BY table_name,index_name,non_unique,index_type "
                "ORDER BY table_name,index_name")
    fks = rows('SELECT k.table_name,k.constraint_name,k.column_name,k.referenced_table_name,'
               'k.referenced_column_name,r.update_rule,r.delete_rule FROM information_schema.key_column_usage k '
               'JOIN information_schema.referential_constraints r USING (constraint_schema,table_name,constraint_name) '
               'WHERE k.table_schema=DATABASE() AND k.referenced_table_schema=DATABASE() ORDER BY 1,2')
    checks = rows("SELECT t.table_name,t.constraint_name,c.check_clause,t.enforced "
                  "FROM information_schema.table_constraints t JOIN information_schema.check_constraints c "
                  "USING (constraint_schema,constraint_name) WHERE t.table_schema=DATABASE() "
                  "AND t.constraint_type='CHECK' ORDER BY 1,2")
    check(len(cols) == count and len(keys) == 68 + delta and len(fks) == 30 + delta and len(checks) == 76,
          (len(cols), len(keys), len(fks), len(checks)))
    out = [f'# Inventario obtenido de MySQL 8.4 · v{version}', '',
           f'20 tablas InnoDB · {count} columnas · 20 PK · {30 + delta} FK restrictivas · {48 + delta} índices secundarios · 76 CHECK activos.',
           '', 'Las columnas de texto usan utf8mb4. Se indica la intercalación en cada fila.', '']
    for t, spec in tables.items():
        if not delta and t == 'lineas_compra':
            spec = {k: v for k, v in spec.items() if k != 'necesidad_id'}
        if legacy and t == 'articulos':
            spec = {k: v for k, v in spec.items() if k != 'descripcion'}
        out += [f'## {t}', '', '| Campo | Tipo | Nulo | Predeterminado | Atributos o expresión | Intercalación |',
                '|---|---|---|---|---|---|']
        fields = [v for v in cols if v[0] == t]
        check([v[1] for v in fields] == list(spec), fields)
        for _, name, kind, null, default, extra, coll, expr in fields:
            typ, optional, value, binary = spec[name]
            expected = {'—': 'NULL', 'AI': 'NULL', 'Virtual': 'NULL', 'now': 'CURRENT_TIMESTAMP(6)'}.get(value, value)
            attr = {'AI': 'auto_increment', 'Virtual': 'VIRTUAL GENERATED', 'now': 'DEFAULT_GENERATED'}.get(value, '')
            charset = ('utf8mb4_0900_bin' if binary else 'utf8mb4_0900_ai_ci') if typ.startswith('VARCHAR') else 'NULL'
            check((kind.upper(), null, default, extra, coll) ==
                  (typ, 'YES' if optional else 'NO', expected, attr, charset),
                  (t, name, kind, null, default, extra, coll))
            if not optional or value == 'Virtual':
                default = '—' if default == 'NULL' else default
            out.append(f'| {name} | {kind} | {null} | {default} | {expr or extra or "—"} | {coll if coll != "NULL" else "—"} |')
        out.append('')
        for _, key, fields, non_unique, method, order, visible in (v for v in keys if v[0] == t):
            check(indexes[t][key] == fields and non_unique == str(int(key.startswith('ix_'))) and
                  (method, order, visible) == ('BTREE', 'A', 'YES'), (t, key, fields))
            out.append(f'- `{key}` {"INDEX" if non_unique == "1" else "UNIQUE"} ({fields})')
        for _, fk, child, parent, target, update, delete in (v for v in fks if v[0] == t):
            check(relations[t][fk] == (child, parent) and target == 'id' and
                  {update, delete} <= {'NO ACTION', 'RESTRICT'}, (t, fk))
            out.append(f'- `{fk}` {child} → {parent}.{target}')
        for i, (_, ck, clause, enforced) in enumerate((v for v in checks if v[0] == t), 1):
            check(ck == f'ck_{t}_{i:02}' and enforced == 'YES', ck)
            out.append(f'- `{ck}` {clause}')
        out.append('')
    print(f'Verificado: 20 tablas, {count} columnas, {30 + delta} FK, 20 PK, {48 + delta} secundarios, 76 CHECK')
    return '\n'.join(out)
