"""Levanta toda la estructura del proyecto si no existe.

Pasos:
  1. Crear las 3 bases de datos (Matriz, Sucursal A, Sucursal B) si faltan.
  2. Crear el esquema (catalogos en la Matriz, operativas en todos) y cargar
     los datos de los catalogos.
  3. Configurar el Distribuidor, la Publicacion y las Suscripciones Pull.

Uso:
    python bootstrap/provisionar.py               # levanta todo lo que falte
    python bootstrap/provisionar.py --solo-bases  # solo bases + esquema + datos
    python bootstrap/provisionar.py --replicacion # solo la replicacion
    python bootstrap/provisionar.py --verificar   # solo reporta el estado
"""

import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from comun.config import Config          # noqa: E402
from comun import bd                     # noqa: E402
from comun import replicacion as comun_repl  # noqa: E402

SQL_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sql")

ident = bd.ident

# Mensajes de error que se consideran "ya configurado" (idempotencia).
_MENSAJES_TOLERADOS = (
    "already listed as a publisher",
    "already exists",
    "already has a subscription",
    "ya existe",
    "14074",
    "20021",
)


# ------------------------------------------------------------------ salida
def log(texto=""):
    print(texto, flush=True)


def titulo(texto):
    log("")
    log("=" * 74)
    log("  " + texto)
    log("=" * 74)


# ------------------------------------------------------------------ ayudas
def leer_sql(nombre):
    with open(os.path.join(SQL_DIR, nombre), encoding="utf-8") as archivo:
        return archivo.read()


def seguridad(nodo):
    """(modo, usuario, password) para las conexiones de los agentes."""
    if nodo.get("usar_windows", True):
        return 1, None, None
    return 0, nodo.get("usuario", "sa"), nodo.get("password", "")


def ejecutar_tolerante(conn, sql, params=()):
    try:
        bd.ejecutar(conn, sql, params)
        return True
    except Exception as error:  # noqa: BLE001
        texto = str(error).lower()
        if any(mensaje in texto for mensaje in _MENSAJES_TOLERADOS):
            return False
        raise


def ruta_snapshots_visibles(cfg):
    """Carpeta de instantaneas que veran las suscripciones.

    Si los 3 nodos estan en el mismo equipo se usa la ruta local; si estan en
    equipos distintos se usa la carpeta compartida \\Equipo\\ReplData.
    """
    matriz = cfg.nodo_por_rol("matriz")
    sucursales = cfg.nodos_sucursal()
    carpeta_local = cfg.general("carpeta_snapshots", r"C:\ReplData")
    if not sucursales:
        return carpeta_local
    mismo_equipo = all(s["host"].strip().lower() == matriz["host"].strip().lower() for s in sucursales)
    if mismo_equipo:
        return carpeta_local
    return "\\\\{}\\{}".format(matriz["host"], cfg.general("recurso_snapshots", "ReplData"))


def resolver_base_distribucion(cfg):
    """Se reutiliza el distribuidor existente del equipo cuando ya esta armado."""
    return comun_repl.resolver_base_distribucion(cfg)


# --------------------------------------------------------- 1. bases de datos
def crear_base_si_falta(nodo):
    with bd.conectar_maestro(nodo) as conn:
        if bd.escalar(conn, "SELECT DB_ID(?)", (nodo["base"],)):
            log(f"  [=] La base '{nodo['base']}' ya existe.")
            return False
        bd.ejecutar(conn, f"CREATE DATABASE {ident(nodo['base'])}")
        log(f"  [+] Base '{nodo['base']}' creada.")
        return True


def aplicar_esquema(nodo, catalogos, operativas, sembrar):
    with bd.conectar(nodo) as conn:
        if catalogos:
            bd.ejecutar_script(conn, leer_sql("esquema_catalogos.sql"))
            log("      - Esquema de CATALOGOS aplicado.")
        if operativas:
            bd.ejecutar_script(conn, leer_sql("esquema_operativas.sql"))
            log("      - Esquema OPERATIVO aplicado.")
        if sembrar:
            bd.ejecutar_script(conn, leer_sql("datos_catalogos.sql"))
            log("      - Datos de catalogos cargados.")


def levantar_bases(cfg):
    titulo("1) BASES DE DATOS, ESQUEMA Y DATOS")
    matriz = cfg.nodo_por_rol("matriz")
    log(f"  -> Matriz ({matriz['base']})")
    crear_base_si_falta(matriz)
    aplicar_esquema(matriz, catalogos=True, operativas=True, sembrar=True)

    for suc in cfg.nodos_sucursal():
        log(f"  -> Nodo {suc['clave']} ({suc['base']})")
        crear_base_si_falta(suc)
        # Los catalogos llegan por la instantanea de replicacion; aqui solo se
        # crean las tablas operativas propias de la sucursal.
        aplicar_esquema(suc, catalogos=False, operativas=True, sembrar=False)


# ------------------------------------------------------------- 2. distribuidor
def configurar_distribuidor(cfg):
    titulo("2) DISTRIBUIDOR Y PUBLICADOR")
    matriz = cfg.nodo_por_rol("matriz")
    servidor = matriz["host"]
    pwd_dist = cfg.general("password_distribuidor", "Distrib1!2024")
    ruta_snap = ruta_snapshots_visibles(cfg)
    base_dist = resolver_base_distribucion(cfg)

    log(f"  Publicador/Distribuidor : {servidor}")
    log(f"  Base de distribucion    : {base_dist}")
    log(f"  Carpeta de instantaneas : {ruta_snap}")

    carpeta_local = cfg.general("carpeta_snapshots", r"C:\ReplData")
    if not ruta_snap.startswith("\\\\"):
        os.makedirs(carpeta_local, exist_ok=True)
        log(f"  [+] Carpeta local de instantaneas asegurada: {carpeta_local}")

    with bd.conectar_maestro(matriz) as conn:
        ya_dist = bd.escalar(conn, "SELECT ISNULL((SELECT 1 FROM sys.servers WHERE is_distributor = 1), 0)")
        if not ya_dist:
            log("  [+] Registrando el Distribuidor...")
            bd.ejecutar(conn, "EXEC sp_adddistributor @distributor = ?, @password = ?", (servidor, pwd_dist))
        else:
            log("  [=] El Distribuidor ya estaba registrado (se reutiliza).")

        if not bd.escalar(conn, "SELECT DB_ID(?)", (base_dist,)):
            log(f"  [+] Creando la base de distribucion '{base_dist}'...")
            bd.ejecutar(conn, "EXEC sp_adddistributiondb @database = ?, @security_mode = 1", (base_dist,))
        else:
            log(f"  [=] La base de distribucion '{base_dist}' ya existe.")

        modo, usuario, password = seguridad(matriz)
        ya_pub = bd.escalar(
            conn,
            f"SELECT ISNULL((SELECT 1 FROM {ident(base_dist)}.dbo.MSpublisher_databases WHERE publisher_db = ?), 0)",
            (matriz["base"],),
        )
        if not ya_pub:
            if modo == 1:
                creado = ejecutar_tolerante(
                    conn,
                    "EXEC sp_adddistpublisher @publisher = ?, @distribution_db = ?, "
                    "@working_directory = ?, @security_mode = 1",
                    (servidor, base_dist, ruta_snap),
                )
            else:
                creado = ejecutar_tolerante(
                    conn,
                    "EXEC sp_adddistpublisher @publisher = ?, @distribution_db = ?, "
                    "@working_directory = ?, @security_mode = 0, @login = ?, @password = ?",
                    (servidor, base_dist, ruta_snap, usuario, password),
                )
            log("  [+] Publicador registrado." if creado else "  [=] Publicador ya registrado.")
        else:
            log("  [=] El Publicador ya estaba registrado.")

        ejecutar_tolerante(
            conn,
            "EXEC sp_changedistpublisher @publisher = ?, @property = N'working_directory', @value = ?",
            (servidor, ruta_snap),
        )
        log("  [=] Carpeta de instantaneas verificada.")


# -------------------------------------------------------------- 3. publicacion
def configurar_publicacion(cfg):
    titulo("3) PUBLICACION TRANSACCIONAL")
    matriz = cfg.nodo_por_rol("matriz")
    base_dist = resolver_base_distribucion(cfg)
    publicacion = cfg.general("publicacion", "Pub_Empresa_Sucursales")
    articulos = cfg.lista("articulos_replicados")

    with bd.conectar(matriz) as conn:
        bd.ejecutar(conn, "EXEC sp_replicationdboption @dbname = ?, @optname = N'publish', @value = N'true'",
                    (matriz["base"],))

        existe = bd.escalar(
            conn,
            f"SELECT ISNULL((SELECT 1 FROM {ident(base_dist)}.dbo.MSpublications WHERE publication = ?), 0)",
            (publicacion,),
        )
        if not existe:
            log(f"  [+] Creando la publicacion '{publicacion}'...")
            bd.ejecutar(
                conn,
                "EXEC sp_addpublication @publication = ?, @status = N'active', @repl_freq = N'continuous', "
                "@sync_method = N'native', @allow_push = N'true', @allow_pull = N'true', "
                "@independent_agent = N'true', @immediate_sync = N'true', @retention = 72",
                (publicacion,),
            )
            bd.ejecutar(
                conn,
                "EXEC sp_addpublication_snapshot @publication = ?, @frequency_type = 1",
                (publicacion,),
            )
        else:
            log(f"  [=] La publicacion '{publicacion}' ya existe.")

        for tabla in articulos:
            ya = bd.escalar(
                conn,
                f"SELECT ISNULL((SELECT 1 FROM {ident(base_dist)}.dbo.MSarticles "
                f"WHERE publisher_db = ? AND article = ?), 0)",
                (matriz["base"], tabla),
            )
            if ya:
                log(f"      [=] Articulo '{tabla}' ya publicado.")
                continue
            bd.ejecutar(
                conn,
                "EXEC sp_addarticle @publication = ?, @article = ?, @source_object = ?, "
                "@destination_table = ?, @destination_owner = N'dbo', @source_owner = N'dbo', "
                "@type = N'logbased', @schema_option = 0x000000000803509F, "
                "@pre_creation_cmd = N'drop', @force_invalidate_snapshot = 1",
                (publicacion, tabla, tabla, tabla),
            )
            log(f"      [+] Articulo '{tabla}' publicado.")

        log("  [+] Generando la instantanea inicial...")
        bd.ejecutar(conn, "EXEC sp_startpublication_snapshot @publication = ?", (publicacion,))


# -------------------------------------------------------------- 4. suscripciones
def configurar_suscripciones(cfg):
    titulo("4) SUSCRIPCIONES PULL")
    matriz = cfg.nodo_por_rol("matriz")
    base_dist = resolver_base_distribucion(cfg)
    publicacion = cfg.general("publicacion", "Pub_Empresa_Sucursales")
    servidor_pub = matriz["host"]
    base_pub = matriz["base"]
    job_login = cfg.general("job_login") or None
    job_password = cfg.general("job_password") or None
    modo_pub, usuario_pub, password_pub = seguridad(matriz)
    mismo_equipo = all(s["host"].strip().lower() == servidor_pub.strip().lower() for s in cfg.nodos_sucursal())

    for suc in cfg.nodos_sucursal():
        log(f"  -> Suscripcion de '{suc['clave']}' ({suc['base']})")
        destino = suc["base"]
        suscriptor = suc["host"]

        # (a) En el Publicador: alta del suscriptor y de la suscripcion pull.
        with bd.conectar(matriz) as conn:
            ya_sub = bd.escalar(
                conn,
                f"SELECT ISNULL((SELECT 1 FROM {ident(base_dist)}.dbo.MSsubscriber_info WHERE subscriber = ?), 0)",
                (suscriptor,),
            ) if _existe_tabla(conn, base_dist, "MSsubscriber_info") else 0
            if not ya_sub:
                if modo_pub == 1:
                    creado = ejecutar_tolerante(
                        conn, "EXEC sp_addsubscriber @subscriber = ?, @type = 0, @security_mode = 1", (suscriptor,))
                else:
                    creado = ejecutar_tolerante(
                        conn,
                        "EXEC sp_addsubscriber @subscriber = ?, @type = 0, @security_mode = 0, "
                        "@login = ?, @password = ?",
                        (suscriptor, usuario_pub, password_pub),
                    )
                log("      [+] Suscriptor registrado." if creado else "      [=] Suscriptor ya registrado.")

            ya_suscripcion = bd.escalar(
                conn,
                f"SELECT ISNULL((SELECT TOP 1 1 FROM {ident(base_dist)}.dbo.MSsubscriptions "
                f"WHERE publisher_db = ? AND subscriber_db = ?), 0)",
                (base_pub, destino),
            )
            if not ya_suscripcion:
                parametros = (
                    "EXEC sp_addsubscription @publication = ?, @subscriber = ?, @destination_db = ?, "
                    "@subscription_type = N'pull', @sync_type = N'automatic', @article = N'all', "
                    "@update_mode = N'read only'"
                )
                if mismo_equipo:
                    parametros += ", @loopback_detection = N'false'"
                bd.ejecutar(conn, parametros, (publicacion, suscriptor, destino))
                log("      [+] Suscripcion registrada en el Publicador.")

        # (b) En el Suscriptor: crear la suscripcion pull y su agente.
        with bd.conectar(suc) as conn:
            # La tabla MSreplication_subscriptions solo existe despues de crear
            # la primera suscripcion pull en este nodo.
            tiene_tabla = bool(bd.escalar(conn, "SELECT OBJECT_ID(?)", ("dbo.MSreplication_subscriptions",)))
            ya_pull = 0
            if tiene_tabla:
                ya_pull = bd.escalar(
                    conn,
                    "SELECT ISNULL((SELECT 1 FROM dbo.MSreplication_subscriptions "
                    "WHERE publisher = ? AND publication = ?), 0)",
                    (servidor_pub, publicacion),
                )
            if not ya_pull:
                bd.ejecutar(
                    conn,
                    "EXEC sp_addpullsubscription @publisher = ?, @publication = ?, @publisher_db = ?, "
                    "@independent_agent = N'true', @subscription_type = N'pull', "
                    "@update_mode = N'read only', @immediate_sync = N'true'",
                    (servidor_pub, publicacion, base_pub),
                )
                log("      [+] Suscripcion pull creada.")

            parametros_agente = (
                "EXEC sp_addpullsubscription_agent @publisher = ?, @publisher_db = ?, "
                "@publication = ?, @distributor = ?, @distributor_security_mode = 1, "
                "@job_login = ?, @job_password = ?"
            )
            valores = [servidor_pub, base_pub, publicacion, servidor_pub, job_login, job_password]
            creado = ejecutar_tolerante(conn, parametros_agente, tuple(valores))
            log("      [+] Agente de distribucion (pull) creado." if creado else "      [=] Agente ya existente.")


def _existe_tabla(conn, base, tabla):
    return bool(bd.escalar(conn, "SELECT OBJECT_ID(?)", (f"{base}.dbo.{tabla}",)))


# ------------------------------------------------------------------ verificar
def verificar(cfg):
    titulo("ESTADO ACTUAL DEL SISTEMA")
    for nombre in cfg.nombres_nodos:
        nodo = cfg.nodo(nombre)
        ok, detalle = bd.prueba_conexion(nodo)
        if not ok:
            log(f"  [{nodo['rol']:8}] {nodo['base']:20} SIN CONEXION: {detalle}")
            continue
        with bd.conectar(nodo) as conn:
            log(f"  [{nodo['rol']:8}] {nodo['base']}")
            for tabla in ("Sucursales", "Marcas", "Lineas", "Medidas", "Clientes", "Productos",
                          "Inventarios", "Ventas", "DetallesVenta"):
                if bd.escalar(conn, "SELECT OBJECT_ID(?)", (f"dbo.{tabla}",)):
                    total = bd.escalar(conn, f"SELECT COUNT(*) FROM dbo.{ident(tabla)}")
                    log(f"               {tabla:15} -> {total} registros")
        log("")

    base_dist = resolver_base_distribucion(cfg)
    matriz = cfg.nodo_por_rol("matriz")
    with bd.conectar_maestro(matriz) as conn:
        log("  REPLICACION")
        log(f"    Base de distribucion : {base_dist}")
        for fila in bd.leer(conn, f"SELECT publisher_db, publication FROM {ident(base_dist)}.dbo.MSpublications"):
            log(f"    Publicacion          : {fila['publication']} ({fila['publisher_db']})")
        for fila in bd.leer(
            conn,
            f"SELECT DISTINCT publisher_db, subscriber_db, subscription_type, status "
            f"FROM {ident(base_dist)}.dbo.MSsubscriptions WHERE publisher_db = ?",
            (matriz["base"],),
        ):
            log(f"    Suscripcion          : {fila['subscriber_db']}  (tipo={fila['subscription_type']}, estado={fila['status']})")


# ------------------------------------------------------------------ principal
def main():
    parser = argparse.ArgumentParser(description="Levanta la estructura del proyecto.")
    parser.add_argument("--solo-bases", action="store_true", help="solo bases, esquema y datos")
    parser.add_argument("--replicacion", action="store_true", help="solo configurar replicacion")
    parser.add_argument("--verificar", action="store_true", help="solo mostrar el estado")
    args = parser.parse_args()

    cfg = Config()
    titulo("PROYECTO BASE DE DATOS DISTRIBUIDA - ARRANQUE DE LA ESTRUCTURA")

    if args.verificar:
        verificar(cfg)
        return

    if args.replicacion:
        configurar_distribuidor(cfg)
        configurar_publicacion(cfg)
        configurar_suscripciones(cfg)
        verificar(cfg)
        return

    if args.solo_bases:
        levantar_bases(cfg)
        verificar(cfg)
        return

    levantar_bases(cfg)
    configurar_distribuidor(cfg)
    configurar_publicacion(cfg)
    configurar_suscripciones(cfg)
    verificar(cfg)

    titulo("LISTO. Estructura levantada correctamente.")
    log("  Levanta los nodos con:  python iniciar.py")
    log("")


if __name__ == "__main__":
    main()
