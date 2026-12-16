"""Operaciones de negocio compartidas por todos los nodos.

Catalogos (tablas maestras): se administran en la Matriz y se replican a las
sucursales. Tablas operativas (Inventarios, Ventas, DetallesVenta): son
locales de cada nodo y quedan aisladas por su IdSucursal.
"""

from comun import bd, esquema


def _tabla(tabla):
    if tabla not in esquema.CATALOGOS:
        raise ValueError(f"Tabla no reconocida: {tabla}")
    return tabla


# ------------------------------------------------------------------ estado
def estado_nodo(nodo):
    """Estado basico del nodo: conexion y conteo de sus tablas."""
    ok, detalle = bd.prueba_conexion(nodo)
    info = {
        "rol": nodo["rol"],
        "id_sucursal": nodo["id_sucursal"],
        "base": nodo["base"],
        "host": nodo["host"],
        "puerto": nodo["puerto"],
        "prefijo_folio": nodo.get("prefijo_folio", ""),
        "conectado": ok,
        "detalle": detalle,
        "tablas": {},
    }
    if ok:
        with bd.conectar(nodo) as conn:
            for tabla in list(esquema.CATALOGOS) + esquema.TABLAS_OPERATIVAS:
                if bd.escalar(conn, "SELECT OBJECT_ID(?)", (f"dbo.{tabla}",)):
                    info["tablas"][tabla] = bd.escalar(conn, f"SELECT COUNT(*) FROM dbo.{bd.ident(tabla)}")
    return info


# --------------------------------------------------------------- catalogos
def listar_catalogo(nodo, tabla):
    _tabla(tabla)
    with bd.conectar(nodo) as conn:
        return bd.leer(conn, f"SELECT * FROM dbo.{bd.ident(tabla)} ORDER BY {bd.ident(esquema.pk(tabla))}")


def insertar_catalogo(nodo, tabla, datos):
    _tabla(tabla)
    columnas = esquema.columnas(tabla)
    valores = [datos.get(c) for c in columnas]
    sql = (
        f"INSERT INTO dbo.{bd.ident(tabla)} ({','.join(bd.ident(c) for c in columnas)}) "
        f"VALUES ({','.join('?' * len(columnas))})"
    )
    with bd.conectar(nodo) as conn:
        bd.ejecutar(conn, sql, valores)
    return {"ok": True, "tabla": tabla, "accion": "insertado"}


def actualizar_catalogo(nodo, tabla, valor_pk, datos):
    _tabla(tabla)
    clave = esquema.pk(tabla)
    columnas = [c for c in esquema.columnas(tabla) if c != clave]
    sql = (
        f"UPDATE dbo.{bd.ident(tabla)} SET {', '.join(f'{bd.ident(c)} = ?' for c in columnas)} "
        f"WHERE {bd.ident(clave)} = ?"
    )
    valores = [datos.get(c) for c in columnas] + [valor_pk]
    with bd.conectar(nodo) as conn:
        afectados = bd.ejecutar(conn, sql, valores)
    if not afectados:
        raise ValueError(f"No existe el registro {valor_pk} en {tabla}.")
    return {"ok": True, "tabla": tabla, "accion": "actualizado", "pk": valor_pk}


def eliminar_catalogo(nodo, tabla, valor_pk):
    _tabla(tabla)
    clave = esquema.pk(tabla)
    with bd.conectar(nodo) as conn:
        afectados = bd.ejecutar(conn, f"DELETE FROM dbo.{bd.ident(tabla)} WHERE {bd.ident(clave)} = ?", (valor_pk,))
    if not afectados:
        raise ValueError(f"No existe el registro {valor_pk} en {tabla}.")
    return {"ok": True, "tabla": tabla, "accion": "eliminado", "pk": valor_pk}


# ------------------------------------------------------------------ ventas
def listar_ventas(nodo):
    sql = (
        "SELECT v.IdVenta, v.FolioVenta, v.IdSucursal, v.IdCliente, c.Nombre AS Cliente, "
        "v.Fecha, v.Total, "
        "(SELECT COUNT(*) FROM dbo.DetallesVenta d WHERE d.IdVenta = v.IdVenta) AS Partidas "
        "FROM dbo.Ventas v LEFT JOIN dbo.Clientes c ON c.IdCliente = v.IdCliente "
        "WHERE v.IdSucursal = ? ORDER BY v.IdVenta DESC"
    )
    with bd.conectar(nodo) as conn:
        return bd.leer(conn, sql, (nodo["id_sucursal"],))


def detalle_venta(nodo, id_venta):
    with bd.conectar(nodo) as conn:
        venta = bd.leer(conn, "SELECT * FROM dbo.Ventas WHERE IdVenta = ?", (id_venta,))
        if not venta:
            raise ValueError(f"No existe la venta {id_venta}.")
        detalles = bd.leer(
            conn,
            "SELECT d.IdDetalle, d.IdProducto, p.Nombre AS Producto, d.Cantidad, "
            "d.PrecioUnitario, d.Subtotal FROM dbo.DetallesVenta d "
            "LEFT JOIN dbo.Productos p ON p.IdProducto = d.IdProducto "
            "WHERE d.IdVenta = ? ORDER BY d.IdDetalle",
            (id_venta,),
        )
    return {"venta": venta[0], "detalles": detalles}


def crear_venta(nodo, datos):
    """Registra una venta con sus partidas y descuenta el inventario local."""
    detalles = datos.get("Detalles") or []
    id_cliente = datos.get("IdCliente")
    if id_cliente in (None, ""):
        raise ValueError("Falta el cliente de la venta.")
    if not detalles:
        raise ValueError("La venta debe incluir al menos un producto.")

    id_sucursal = nodo["id_sucursal"]
    prefijo = nodo.get("prefijo_folio", "")
    conn = bd.conectar(nodo, autocommit=False)
    try:
        numero = bd.escalar(conn, "SELECT ISNULL(MAX(IdVenta), 0) + 1 FROM dbo.Ventas")
        folio = f"{prefijo}{numero:06d}"

        lineas = []
        total = 0.0
        for partida in detalles:
            id_producto = partida.get("IdProducto")
            cantidad = int(partida.get("Cantidad") or 0)
            if id_producto in (None, "") or cantidad <= 0:
                raise ValueError("Cada partida requiere IdProducto y una Cantidad mayor a 0.")
            precio = partida.get("PrecioUnitario")
            if precio in (None, ""):
                precio = bd.escalar(conn, "SELECT Precio FROM dbo.Productos WHERE IdProducto = ?", (id_producto,))
            if precio is None:
                raise ValueError(f"El producto {id_producto} no existe.")
            precio = float(precio)
            subtotal = round(precio * cantidad, 2)
            total = round(total + subtotal, 2)
            lineas.append((id_producto, cantidad, precio, subtotal))

        id_venta = bd.escalar(
            conn,
            "INSERT INTO dbo.Ventas (FolioVenta, IdSucursal, IdCliente, Fecha, Total) "
            "OUTPUT INSERTED.IdVenta VALUES (?, ?, ?, GETDATE(), ?)",
            (folio, id_sucursal, id_cliente, total),
        )
        for id_producto, cantidad, precio, subtotal in lineas:
            bd.ejecutar(
                conn,
                "INSERT INTO dbo.DetallesVenta (IdVenta, IdProducto, Cantidad, PrecioUnitario, Subtotal) "
                "VALUES (?, ?, ?, ?, ?)",
                (id_venta, id_producto, cantidad, precio, subtotal),
            )
            bd.ejecutar(
                conn,
                "UPDATE dbo.Inventarios SET StockActual = StockActual - ? "
                "WHERE IdSucursal = ? AND IdProducto = ?",
                (cantidad, id_sucursal, id_producto),
            )
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

    return {
        "ok": True,
        "IdVenta": id_venta,
        "FolioVenta": folio,
        "IdSucursal": id_sucursal,
        "Total": total,
    }


# -------------------------------------------------------------- inventario
def listar_inventario(nodo):
    sql = (
        "SELECT i.IdInventario, i.IdSucursal, i.IdProducto, p.Nombre AS Producto, "
        "i.StockActual, i.StockMinimo "
        "FROM dbo.Inventarios i LEFT JOIN dbo.Productos p ON p.IdProducto = i.IdProducto "
        "WHERE i.IdSucursal = ? ORDER BY i.IdProducto"
    )
    with bd.conectar(nodo) as conn:
        return bd.leer(conn, sql, (nodo["id_sucursal"],))


def ajustar_inventario(nodo, datos):
    """Crea o actualiza el stock de un producto en este nodo.

    Acepta StockActual/StockMinimo (valores absolutos) o Delta (suma/resta).
    """
    id_producto = datos.get("IdProducto")
    if id_producto in (None, ""):
        raise ValueError("Falta el producto a ajustar.")
    id_sucursal = nodo["id_sucursal"]

    with bd.conectar(nodo) as conn:
        actual = bd.escalar(
            conn,
            "SELECT StockActual FROM dbo.Inventarios WHERE IdSucursal = ? AND IdProducto = ?",
            (id_sucursal, id_producto),
        )
        minimo_actual = bd.escalar(
            conn,
            "SELECT StockMinimo FROM dbo.Inventarios WHERE IdSucursal = ? AND IdProducto = ?",
            (id_sucursal, id_producto),
        )

        if datos.get("Delta") not in (None, ""):
            stock = (actual or 0) + int(datos["Delta"])
        elif datos.get("StockActual") not in (None, ""):
            stock = int(datos["StockActual"])
        else:
            stock = actual or 0

        minimo = datos.get("StockMinimo")
        minimo = int(minimo) if minimo not in (None, "") else (minimo_actual or 0)

        if actual is None:
            bd.ejecutar(
                conn,
                "INSERT INTO dbo.Inventarios (IdSucursal, IdProducto, StockActual, StockMinimo) VALUES (?, ?, ?, ?)",
                (id_sucursal, id_producto, stock, minimo),
            )
        else:
            bd.ejecutar(
                conn,
                "UPDATE dbo.Inventarios SET StockActual = ?, StockMinimo = ? "
                "WHERE IdSucursal = ? AND IdProducto = ?",
                (stock, minimo, id_sucursal, id_producto),
            )

    return {"ok": True, "IdSucursal": id_sucursal, "IdProducto": id_producto,
            "StockActual": stock, "StockMinimo": minimo}
