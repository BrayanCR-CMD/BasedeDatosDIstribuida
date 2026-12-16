"""Estado y control de la replicacion transaccional (Publicador/Suscriptor).

La Matriz actua como Publicador/Distribuidor; cada sucursal es un Suscriptor
de tipo Pull. Aqui viven las funciones que consultan y disparan esa
replicacion para exponerla por la API.
"""

from comun import bd

_ESTADOS_TRABAJO = {
    0: "Error",
    1: "Correcto",
    2: "Reintentando",
    3: "Cancelado",
    4: "En ejecucion",
}


def resolver_base_distribucion(cfg):
    """Base de distribucion a usar.

    Reutiliza el distribuidor que ya exista en el equipo (por ejemplo de otra
    publicacion); si no hay ninguno usa el nombre definido en config.txt.
    """
    matriz = cfg.nodo_por_rol("matriz")
    configurada = cfg.general("base_distribucion", "distribucion")
    with bd.conectar_maestro(matriz) as conn:
        candidatas = [f["name"] for f in bd.leer(conn, "SELECT name FROM sys.databases WHERE is_distributor = 1")]
        for nombre in candidatas:
            if bd.escalar(conn, f"SELECT COUNT(*) FROM {bd.ident(nombre)}.dbo.MSpublisher_databases"):
                return nombre
        if configurada in candidatas:
            return configurada
        if candidatas:
            return candidatas[0]
    return configurada


def _estado_trabajo(valor):
    return _ESTADOS_TRABAJO.get(valor, str(valor))


def _formatear_fecha(valor):
    texto = str(valor or "").strip()
    if len(texto) == 8 and texto.isdigit():
        return f"{texto[0:4]}-{texto[4:6]}-{texto[6:8]}"
    return texto or "—"


def ultima_ejecucion(conn, trabajo):
    """Ultimo resultado del trabajo del Agente SQL indicado."""
    filas = bd.leer(
        conn,
        "SELECT TOP 1 h.run_status, h.run_date, h.run_time, h.message "
        "FROM msdb.dbo.sysjobhistory h "
        "WHERE h.job_id = (SELECT job_id FROM msdb.dbo.sysjobs WHERE name = ?) AND h.step_id = 0 "
        "ORDER BY h.run_date DESC, h.run_time DESC",
        (trabajo,),
    )
    if not filas:
        return {"estado": "Sin ejecuciones", "fecha": "—"}
    fila = filas[0]
    hora = str(fila["run_time"] or 0).rjust(6, "0")
    return {
        "estado": _estado_trabajo(fila["run_status"]),
        "fecha": f"{_formatear_fecha(fila['run_date'])} {hora[0:2]}:{hora[2:4]}:{hora[4:6]}",
        "mensaje": (fila.get("message") or "").strip(),
    }


def _agentes(conn, base_dist, publicacion):
    return bd.leer(
        conn,
        f"SELECT a.name, a.subscriber_db, j.name AS trabajo "
        f"FROM {bd.ident(base_dist)}.dbo.MSdistribution_agents a "
        f"JOIN msdb.dbo.sysjobs j ON j.job_id = a.job_id "
        f"WHERE a.publication = ? AND a.subscriber_db <> 'virtual'",
        (publicacion,),
    )


# --------------------------------------------------------------- Matriz
def estado_publicador(cfg):
    matriz = cfg.nodo_por_rol("matriz")
    base_dist = resolver_base_distribucion(cfg)
    publicacion = cfg.general("publicacion", "Pub_Empresa_Sucursales")
    estado = {
        "rol": "matriz",
        "publicacion": publicacion,
        "base_distribucion": base_dist,
        "suscriptores": [],
        "agentes": [],
    }
    with bd.conectar_maestro(matriz) as conn:
        suscripciones = bd.leer(
            conn,
            f"SELECT DISTINCT subscriber_db, subscription_type FROM {bd.ident(base_dist)}.dbo.MSsubscriptions "
            f"WHERE publisher_db = ? AND subscriber_db <> 'virtual'",
            (matriz["base"],),
        )
        for s in suscripciones:
            estado["suscriptores"].append({
                "suscriptor": s["subscriber_db"],
                "tipo": "Pull" if s["subscription_type"] == 1 else "Push",
            })
        for agente in _agentes(conn, base_dist, publicacion):
            estado["agentes"].append({
                "trabajo": agente["trabajo"],
                "suscriptor": agente["subscriber_db"],
                "ultima": ultima_ejecucion(conn, agente["trabajo"]),
            })
    return estado


# --------------------------------------------------------------- Sucursal
def estado_suscriptor(cfg, nodo):
    estado = {"rol": nodo["rol"], "base": nodo["base"], "suscripcion": None, "agente": None}
    with bd.conectar(nodo) as conn:
        if bd.escalar(conn, "SELECT OBJECT_ID(?)", ("dbo.MSreplication_subscriptions",)):
            filas = bd.leer(
                conn,
                "SELECT publisher, publisher_db, publication, subscription_type, "
                "update_mode, [time], [description] FROM dbo.MSreplication_subscriptions",
            )
            if filas:
                fila = filas[0]
                estado["suscripcion"] = {
                    "publicador": fila["publisher"],
                    "base_publicador": fila["publisher_db"],
                    "publicacion": fila["publication"],
                    "modo": fila["update_mode"],
                    "ultima_sincronizacion": str(fila.get("time") or "—"),
                    "estado": (fila.get("description") or "").strip(),
                }
        trabajo = bd.escalar(
            conn,
            "SELECT TOP 1 name FROM msdb.dbo.sysjobs WHERE name LIKE ? ORDER BY name",
            (f"%{nodo['base']}%",),
        )
        if trabajo:
            estado["agente"] = {"trabajo": trabajo, "ultima": ultima_ejecucion(conn, trabajo)}
    return estado


def estado_replicacion(cfg, nodo):
    if nodo["rol"] == "matriz":
        return estado_publicador(cfg)
    return estado_suscriptor(cfg, nodo)


# --------------------------------------------------------------- control
def generar_snapshot(cfg):
    matriz = cfg.nodo_por_rol("matriz")
    publicacion = cfg.general("publicacion", "Pub_Empresa_Sucursales")
    with bd.conectar(matriz) as conn:
        bd.ejecutar(conn, "EXEC sp_startpublication_snapshot @publication = ?", (publicacion,))
    return {"ok": True, "mensaje": f"Se solicito una nueva instantanea de '{publicacion}'."}


def sincronizar_agentes(cfg):
    """Dispara los agentes de distribucion para propagar los cambios ya hechos."""
    matriz = cfg.nodo_por_rol("matriz")
    base_dist = resolver_base_distribucion(cfg)
    publicacion = cfg.general("publicacion", "Pub_Empresa_Sucursales")
    iniciados = []
    with bd.conectar_maestro(matriz) as conn:
        for agente in _agentes(conn, base_dist, publicacion):
            try:
                bd.ejecutar(conn, "EXEC msdb.dbo.sp_start_job @job_name = ?", (agente["trabajo"],))
                iniciados.append(agente["trabajo"])
            except Exception as error:  # noqa: BLE001
                iniciados.append(f"{agente['trabajo']}: {error}")
    return {"ok": True, "iniciados": iniciados}
