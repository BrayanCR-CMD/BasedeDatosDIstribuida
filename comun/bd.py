"""Acceso a SQL Server mediante pyodbc."""

import re

import pyodbc

DRIVER_PREFERIDO = "ODBC Driver 17 for SQL Server"


def ident(nombre):
    """Valida y protege un nombre de objeto de SQL Server ([Nombre])."""
    if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", nombre or ""):
        raise ValueError(f"Identificador no valido: {nombre}")
    return f"[{nombre}]"


def _driver_disponible():
    disponibles = [d for d in pyodbc.drivers() if "SQL Server" in d]
    if DRIVER_PREFERIDO in disponibles:
        return DRIVER_PREFERIDO
    if "SQL Server" in disponibles:
        return "SQL Server"
    return disponibles[0] if disponibles else DRIVER_PREFERIDO


def cadena_conexion(nodo, base=None):
    """Construye la cadena de conexion ODBC a partir de la config de un nodo."""
    servidor = nodo["host"]
    instancia = (nodo.get("instancia") or "MSSQLSERVER").upper()
    if instancia != "MSSQLSERVER":
        servidor = f"{nodo['host']}\\{nodo['instancia']}"

    partes = [
        f"DRIVER={{{_driver_disponible()}}}",
        f"SERVER={servidor}",
        f"DATABASE={base or nodo['base']}",
    ]
    if nodo.get("usar_windows", True):
        partes.append("Trusted_Connection=yes")
    else:
        partes.append(f"UID={nodo.get('usuario', 'sa')}")
        partes.append(f"PWD={nodo.get('password', '')}")
    partes.append("Encrypt=no")
    partes.append("TrustServerCertificate=yes")
    return ";".join(partes) + ";"


def conectar(nodo, base=None, autocommit=True, timeout=15):
    return pyodbc.connect(cadena_conexion(nodo, base), autocommit=autocommit, timeout=timeout)


def conectar_maestro(nodo, autocommit=True):
    return conectar(nodo, base="master", autocommit=autocommit)


def leer(conn, sql, params=()):
    """Ejecuta un SELECT y devuelve una lista de diccionarios."""
    cur = conn.cursor()
    cur.execute(sql, params)
    if cur.description is None:
        return []
    columnas = [c[0] for c in cur.description]
    filas = [dict(zip(columnas, fila)) for fila in cur.fetchall()]
    cur.close()
    return filas


def escalar(conn, sql, params=()):
    cur = conn.cursor()
    cur.execute(sql, params)
    fila = cur.fetchone()
    cur.close()
    return fila[0] if fila else None


def ejecutar(conn, sql, params=()):
    cur = conn.cursor()
    cur.execute(sql, params)
    afectados = cur.rowcount
    cur.close()
    return afectados


def dividir_lotes(script):
    """Divide un script T-SQL en lotes separados por la palabra GO."""
    lotes, actual = [], []
    for linea in script.splitlines():
        if linea.strip().upper() == "GO":
            lotes.append("\n".join(actual))
            actual = []
        else:
            actual.append(linea)
    if actual:
        lotes.append("\n".join(actual))
    return [x for x in (lote.strip() for lote in lotes) if x]


def ejecutar_script(conn, script):
    """Ejecuta un script completo (con GO) y devuelve los mensajes generados."""
    mensajes = []
    for lote in dividir_lotes(script):
        cur = conn.cursor()
        cur.execute(lote)
        while True:
            try:
                for m in cur.messages:
                    mensajes.append(m[1] if len(m) > 1 else str(m))
            except Exception:
                pass
            if cur.description is not None:
                cur.fetchall()
            if not cur.nextset():
                break
        cur.close()
    return mensajes


def prueba_conexion(nodo, base=None):
    """Verifica que se pueda conectar. Devuelve (ok, mensaje)."""
    try:
        with conectar(nodo, base=base) as conn:
            version = escalar(conn, "SELECT @@VERSION")
        return True, (version or "").splitlines()[0]
    except Exception as error:  # noqa: BLE001
        return False, str(error)
