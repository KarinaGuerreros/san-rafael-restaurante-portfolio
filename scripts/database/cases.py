"""Escenarios sintéticos exclusivos para el servidor efímero sin red."""
from concurrent.futures import ThreadPoolExecutor


def exercise(sql):
    def expect(query, expected):
        value = sql(query)
        if value != expected:
            raise ValueError((query, expected, value))

    expect('SELECT @@hostname', 'sr08-test')
    rejected = 0

    def reject(query, code=3819):
        nonlocal rejected
        try:
            sql(query)
        except RuntimeError as exc:
            if f'ERROR {code} ' not in str(exc):
                raise
            rejected += 1
        else:
            raise ValueError('MySQL aceptó '+query)

    sql("""
        INSERT INTO usuarios(id,nombre,login,password,cargo) VALUES
        (1,'A','a',SHA2(UUID(),256),'ATENCION'),(2,'B','b',SHA2(UUID(),256),'GERENTE'),
        (3,'C','c',SHA2(UUID(),256),'CAJERO'),(4,'D','d',SHA2(UUID(),256),'COCINA');
        INSERT INTO mesas(id,numero) VALUES (1,1);
        INSERT INTO solicitudes(clave,actor_id,operacion,huella,resultado_id)
        VALUES (0x01,1,'test',0x02,1);
        INSERT INTO cuentas(id,modalidad,mesa_id,mozo_id) VALUES (1,'MESA',1,1);
        INSERT INTO pedidos(id,cuenta_id,mozo_id,estado_cocina,enviado_en)
        VALUES (1,1,1,'EN_PREPARACION',NOW(6)),(2,1,1,'EN_PREPARACION',NOW(6));
        INSERT INTO articulos(id,tipo,categoria,nombre,precio) VALUES (1,'PLATO','Carnes','X',10);
        INSERT INTO lineas_pedido(pedido_id,articulo_id,nombre,cantidad,precio_unitario)
        VALUES (1,1,'X',1,10),(2,1,'X',1,10);
        INSERT INTO turnos_caja(id,fecha,numero,cajero_id,dinero_inicial) VALUES (1,CURDATE(),1,3,0);
    """)
    reject("UPDATE usuarios SET cargo='COCINA' WHERE id=1", 1062)
    reject("UPDATE usuarios SET cargo='gerente' WHERE id=2")
    reject("INSERT INTO solicitudes(clave,actor_id,operacion,huella) VALUES (0x01,1,'test',0x02)", 1062)
    reject('INSERT INTO mesas(numero) VALUES (11)')
    reject("INSERT INTO cuentas(modalidad,mesa_id,mozo_id) VALUES ('MESA',1,1)", 1062)
    reject("INSERT INTO cuentas(modalidad,mozo_id) VALUES ('DELIVERY',1)")
    reject('DELETE FROM mesas WHERE id=1', 1451)
    reject('INSERT INTO pedidos(cuenta_id,mozo_id) VALUES (999,1)', 1452)
    reject("UPDATE pedidos SET estado_cocina=NULL WHERE id=1")
    reject("UPDATE pedidos SET estado_cocina='LISTO' WHERE id=1")
    reject("UPDATE cuentas SET cerrada_en=NOW(6),anulada_en=NOW(6),motivo_anulacion='  '")
    reject("UPDATE cuentas SET anulada_en=NOW(6),motivo_anulacion='X'")
    reject("INSERT INTO comprobantes(cuenta_id,tipo,ruc,razon_social,registrado_por) VALUES (1,'FACTURA','1234567890A','X',3)")
    reject("INSERT INTO comprobantes(cuenta_id,tipo,ruc,registrado_por) VALUES (1,'BOLETA','12345678901',3)")
    sql("INSERT INTO comprobantes(cuenta_id,tipo,ruc,razon_social,registrado_por) VALUES (1,'FACTURA','12345678901','X',3)")
    # El cierre y el cobro se ven o revierten juntos.
    close = """
        START TRANSACTION;
        SELECT id INTO @turno FROM turnos_caja WHERE id=1 FOR UPDATE;
        SELECT id INTO @mesa FROM mesas WHERE id=1 FOR UPDATE;
        SELECT id INTO @cuenta FROM cuentas WHERE id=1 FOR UPDATE;
        SET @instante=NOW(6);
        INSERT INTO cobros(cuenta_id,turno_id,medio,importe,cobrado_en)
            VALUES (1,1,'EFECTIVO',20,@instante);
        UPDATE cuentas SET cerrada_en=@instante WHERE id=1;
    """
    expect(close+'ROLLBACK; SELECT mesa_activa,(SELECT COUNT(*) FROM cobros) FROM cuentas', '1\t0')
    expect(close+'COMMIT; SELECT mesa_activa IS NULL FROM cuentas', '1')
    reject("INSERT INTO cobros(cuenta_id,turno_id,medio,importe) VALUES (1,1,'YAPE',20)", 1062)
    sql("""UPDATE comprobantes SET numero='F-001' WHERE cuenta_id=1;
           INSERT INTO cuentas(id,modalidad,mesa_id,mozo_id) VALUES (2,'MESA',1,1);
           INSERT INTO pedidos(id,cuenta_id,mozo_id,estado_cocina,enviado_en)
           VALUES (3,2,1,'EN_PREPARACION',NOW(6))""")
    cancel = """
        START TRANSACTION;
        SELECT id INTO @mesa FROM mesas WHERE id=1 FOR UPDATE;
        SELECT id INTO @cuenta FROM cuentas WHERE id=2 FOR UPDATE;
        SELECT id INTO @pedido FROM pedidos WHERE cuenta_id=2 FOR UPDATE;
        UPDATE cuentas SET anulada_en=NOW(6),cerrada_en=NOW(6),anulada_por=2,motivo_anulacion='X'
        WHERE id=2 AND cerrada_en IS NULL AND NOT EXISTS (SELECT 1 FROM cobros WHERE cuenta_id=2)
        AND NOT EXISTS (SELECT 1 FROM pedidos WHERE cuenta_id=2 AND estado_cocina='EN_PREPARACION');
        COMMIT;
        SELECT mesa_activa IS NULL,(SELECT COUNT(*) FROM cobros WHERE cuenta_id=2) FROM cuentas WHERE id=2
    """
    expect(cancel, '0\t0')
    sql("UPDATE pedidos SET estado_cocina='LISTO',finalizado_en=NOW(6) WHERE id=3")
    expect(cancel, '1\t0')
    sql("""
        INSERT INTO productos(id,nombre,categoria,unidad,clasificacion)
        VALUES (1,'X','CARNES','KG','REFRIGERADO');
        INSERT INTO compras(id,fecha,registrada_por,total_manual)
        VALUES (1,CURDATE(),2,95),(2,CURDATE(),2,18);
        INSERT INTO lineas_compra(id,compra_id,producto_id,proveedor,cantidad,precio_manual,importe_manual)
        VALUES (1,1,1,'A',10,12,91),(2,2,1,'B',5,3,18);
    """)
    reject("UPDATE productos SET unidad='UNIDAD'")
    reject("UPDATE compras SET estado='PAGADA'")
    reject("UPDATE lineas_compra SET precio_manual=NULL")
    expect("""UPDATE compras SET estado='PAGADA',medio='TRANSFERENCIA',pagada_en=NOW(6),pagada_por=2 WHERE id=1;
              SELECT total_manual,importe_manual FROM compras JOIN lineas_compra ON compras.id=compra_id
              WHERE compras.id=1""", '95.00\t91.00')
    expect("SELECT COUNT(DISTINCT proveedor) FROM lineas_compra GROUP BY compra_id ORDER BY compra_id", '1\n1')
    sql("""
        INSERT INTO recepciones(id,gerente_id,confirmada_en)
        VALUES (2,2,'2026-01-01'),(1,2,'2026-01-02');
        INSERT INTO lineas_recepcion(id,recepcion_id,linea_compra_id,recibida,aceptada,
                                     observacion_faltante,motivo_devolucion)
        VALUES (1,2,1,9,7,'1','X'),(2,1,2,5,5,NULL,NULL);
    """)
    reject("INSERT INTO lineas_recepcion(recepcion_id,linea_compra_id,recibida,aceptada) VALUES (1,1,9,9)", 1062)
    reject("UPDATE lineas_recepcion SET aceptada=10 WHERE id=1")
    reject("UPDATE lineas_recepcion SET motivo_devolucion=NULL WHERE id=1")
    reject("INSERT INTO salidas(gerente_id,tipo) VALUES (2,'VENCIDO')")
    reject("INSERT INTO salidas(gerente_id,tipo,motivo) VALUES (2,'MALOGRADO',' ')")
    reject("INSERT INTO salidas(gerente_id,tipo,motivo) VALUES (2,'ENTREGA_COCINA','X')")
    reject("INSERT INTO salidas(gerente_id,tipo) VALUES (2,'AJUSTE')")
    fifo = """
        SELECT l.id,l.aceptada-COALESCE((SELECT SUM(cantidad) FROM consumos_recepcion
        WHERE linea_recepcion_id=l.id),0) FROM lineas_recepcion l
        JOIN recepciones r ON r.id=l.recepcion_id JOIN lineas_compra p ON p.id=l.linea_compra_id
        WHERE p.producto_id=1 ORDER BY r.confirmada_en,r.id,l.id
    """
    expect(fifo, '1\t7.000\n2\t5.000')
    sql("""
        START TRANSACTION;
        INSERT INTO salidas(id,gerente_id,tipo) VALUES (1,2,'ENTREGA_COCINA');
        INSERT INTO consumos_recepcion(salida_id,linea_recepcion_id,cantidad) VALUES (1,1,7),(1,2,1);
        COMMIT;
    """)
    expect(fifo, '1\t0.000\n2\t4.000')
    reject("INSERT INTO consumos_recepcion(salida_id,linea_recepcion_id,cantidad) VALUES (1,1,1)", 1062)
    reject("UPDATE consumos_recepcion SET cantidad=0 WHERE salida_id=1")
    sql("""
        INSERT INTO salidas(id,gerente_id,tipo,motivo) VALUES (2,2,'MALOGRADO','X'),(3,2,'VENCIDO','Y');
        INSERT INTO consumos_recepcion(salida_id,linea_recepcion_id,cantidad) VALUES (2,2,2),(3,2,0.750);
    """)
    expect(fifo, '1\t0.000\n2\t1.250')
    # Dos conexiones independientes. La segunda relee el saldo después del bloqueo.
    take = """
        START TRANSACTION;
        SELECT id INTO @producto FROM productos WHERE id=1 FOR UPDATE;
        SELECT aceptada INTO @entrada FROM lineas_recepcion WHERE id=2 FOR UPDATE;
        SELECT @entrada-SUM(cantidad) INTO @saldo FROM consumos_recepcion WHERE linea_recepcion_id=2;
        DO SLEEP(0.2);
        INSERT INTO salidas(gerente_id,tipo) SELECT 2,'ENTREGA_COCINA' WHERE @saldo>=0.800;
        INSERT INTO consumos_recepcion(salida_id,linea_recepcion_id,cantidad)
        SELECT LAST_INSERT_ID(),2,0.800 WHERE @saldo>=0.800;
        SELECT ROW_COUNT();
        COMMIT;
    """
    with ThreadPoolExecutor(2) as workers:
        if sorted(workers.map(sql, [take, take])) != ['0', '1']:
            raise ValueError('Se esperaba una sola entrega')
    expect(fifo, '1\t0.000\n2\t0.450')
    expect('SELECT COUNT(*) FROM salidas', '4')
    sql("INSERT INTO categorias_gasto(id,nombre) VALUES (1,'X')")
    reject("""INSERT INTO gastos(categoria_id,tipo,concepto,importe,fecha,codigo_comprobante,registrado_por)
              VALUES (1,'MENOR_CAJA','X',1,CURDATE(),'X',2)""")
    print(f'{rejected} rechazos verificados. Cierre, reversión, anulación, FIFO y concurrencia correctos.')
