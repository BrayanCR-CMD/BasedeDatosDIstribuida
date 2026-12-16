"""Construccion de las rutas HTTP (API REST) que expone cada nodo.

Todos los nodos comparten las operaciones de su propia sucursal (ventas e
inventario) y la lectura de los catalogos; la Matriz agrega ademas el CRUD de
los catalogos, el estado de los nodos y el control de la replicacion.
"""

from comun import esquema, negocio, replicacion


def _entero(valor):
    try:
        return int(valor)
    except (TypeError, ValueError):
        return valor


def _catalogos_info():
    return [
        {"tabla": nombre, "pk": datos["pk"], "columnas": datos["columnas"]}
        for nombre, datos in esquema.CATALOGOS.items()
    ]


def rutas_generales(enrutador, cfg, nodo):
    """Rutas presentes en cualquier nodo (Matriz o Sucursal)."""

    @enrutador.ruta("GET", "/api/estado")
    def estado(consulta, cuerpo):
        return {"nodo": nodo["clave"], "estado": negocio.estado_nodo(nodo)}

    @enrutador.ruta("GET", "/api/catalogos")
    def catalogos(consulta, cuerpo):
        return {"catalogos": _catalogos_info(), "escritura": nodo["rol"] == "matriz"}

    @enrutador.ruta("GET", "/api/catalogos/{tabla}")
    def catalogo(consulta, cuerpo, tabla):
        return {"tabla": tabla, "filas": negocio.listar_catalogo(nodo, tabla)}

    @enrutador.ruta("GET", "/api/ventas")
    def ventas(consulta, cuerpo):
        return {"ventas": negocio.listar_ventas(nodo)}

    @enrutador.ruta("POST", "/api/ventas")
    def registrar_venta(consulta, cuerpo):
        return negocio.crear_venta(nodo, cuerpo)

    @enrutador.ruta("GET", "/api/ventas/{id_venta}")
    def venta(consulta, cuerpo, id_venta):
        return negocio.detalle_venta(nodo, _entero(id_venta))

    @enrutador.ruta("GET", "/api/inventarios")
    def inventarios(consulta, cuerpo):
        return {"inventarios": negocio.listar_inventario(nodo)}

    @enrutador.ruta("POST", "/api/inventarios")
    def ajustar_inventario(consulta, cuerpo):
        return negocio.ajustar_inventario(nodo, cuerpo)

    @enrutador.ruta("GET", "/api/replicacion/estado")
    def estado_replicacion(consulta, cuerpo):
        return replicacion.estado_replicacion(cfg, nodo)


def rutas_matriz(enrutador, cfg, nodo):
    """Rutas exclusivas de la Matriz (Publicador/Distribuidor)."""

    @enrutador.ruta("POST", "/api/catalogos/{tabla}")
    def insertar(consulta, cuerpo, tabla):
        return negocio.insertar_catalogo(nodo, tabla, cuerpo)

    @enrutador.ruta("PUT", "/api/catalogos/{tabla}/{pk}")
    def actualizar(consulta, cuerpo, tabla, pk):
        return negocio.actualizar_catalogo(nodo, tabla, _entero(pk), cuerpo)

    @enrutador.ruta("DELETE", "/api/catalogos/{tabla}/{pk}")
    def eliminar(consulta, cuerpo, tabla, pk):
        return negocio.eliminar_catalogo(nodo, tabla, _entero(pk))

    @enrutador.ruta("GET", "/api/nodos")
    def nodos(consulta, cuerpo):
        return {"nodos": estado_nodos(cfg)}

    @enrutador.ruta("POST", "/api/replicacion/snapshot")
    def snapshot(consulta, cuerpo):
        return replicacion.generar_snapshot(cfg)

    @enrutador.ruta("POST", "/api/replicacion/sincronizar")
    def sincronizar(consulta, cuerpo):
        return replicacion.sincronizar_agentes(cfg)


def estado_nodos(cfg):
    """Estado consolidado de los 3 nodos: conexion, tablas y replicacion."""
    resultado = []
    for nombre in cfg.nombres_nodos:
        actual = cfg.nodo(nombre)
        info = negocio.estado_nodo(actual)
        info["nodo"] = nombre
        if info["conectado"]:
            try:
                info["replicacion"] = replicacion.estado_replicacion(cfg, actual)
            except Exception as error:  # noqa: BLE001
                info["replicacion"] = {"error": str(error)}
        resultado.append(info)
    return resultado
