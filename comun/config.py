"""Lectura de la configuracion del proyecto (config.txt)."""

import os
from configparser import ConfigParser

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RUTA_CONFIG = os.path.join(RAIZ, "config.txt")

_VERDADEROS = {"si", "sí", "s", "yes", "y", "true", "1", "on"}


def _a_booleano(valor, por_defecto=True):
    if valor is None:
        return por_defecto
    return str(valor).strip().lower() in _VERDADEROS


class Config:
    """Envoltorio sencillo sobre config.txt (formato INI)."""

    def __init__(self, ruta=RUTA_CONFIG):
        self.ruta = ruta
        self._cp = ConfigParser()
        if not os.path.exists(ruta):
            raise FileNotFoundError(f"No se encontro el archivo de configuracion: {ruta}")
        self._cp.read(ruta, encoding="utf-8")

    # -- General ---------------------------------------------------------
    def general(self, clave, por_defecto=None):
        return self._cp["general"].get(clave, por_defecto)

    def lista(self, clave, por_defecto=None):
        valor = self.general(clave, "")
        elementos = [x.strip() for x in valor.split(",") if x.strip()]
        return elementos or (por_defecto or [])

    # -- Nodos -----------------------------------------------------------
    @property
    def nombres_nodos(self):
        return [s for s in self._cp.sections() if s != "general"]

    def nodo(self, nombre):
        """Devuelve la configuracion de un nodo como diccionario."""
        if not self._cp.has_section(nombre):
            raise KeyError(f"El nodo '{nombre}' no existe en config.txt")
        s = self._cp[nombre]
        return {
            "clave": nombre,
            "rol": s.get("rol", "sucursal"),
            "id_sucursal": s.getint("id_sucursal", fallback=0),
            "host": s.get("host", "localhost"),
            "instancia": s.get("instancia", "MSSQLSERVER"),
            "base": s.get("base", ""),
            "prefijo_folio": s.get("prefijo_folio", ""),
            "puerto": s.getint("puerto", fallback=0),
            "usar_windows": _a_booleano(s.get("usar_windows"), True),
            "usuario": s.get("usuario", "sa"),
            "password": s.get("password", ""),
        }

    def nodo_por_rol(self, rol):
        for nombre in self.nombres_nodos:
            if self.nodo(nombre)["rol"] == rol:
                return self.nodo(nombre)
        raise KeyError(f"No hay un nodo con rol '{rol}' en config.txt")

    def nodos_sucursal(self):
        return [self.nodo(n) for n in self.nombres_nodos if self.nodo(n)["rol"] == "sucursal"]

    def nombre_nodo_por_id(self, id_sucursal):
        for nombre in self.nombres_nodos:
            if self.nodo(nombre)["id_sucursal"] == id_sucursal:
                return nombre
        return None
