"""API del nodo SUCURSAL A (Suscriptor Pull).

Registra las ventas y el inventario locales (IdSucursal = 2) y consulta los
catalogos que recibe por replicacion desde la Matriz.

Ejecutar de forma independiente:
    python sucursal_a/servidor.py
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from comun.api import rutas_generales                          # noqa: E402
from comun.config import Config                                 # noqa: E402
from comun.servidor_http import Enrutador, crear_servidor       # noqa: E402

ETIQUETA = "SUCURSAL A"


def crear_enrutador(cfg=None):
    cfg = cfg or Config()
    nodo = cfg.nodo("sucursal_a")
    enrutador = Enrutador()
    rutas_generales(enrutador, cfg, nodo)
    return enrutador, nodo


def main():
    enrutador, nodo = crear_enrutador()
    servidor = crear_servidor(enrutador, nodo["puerto"])
    print(f"[{ETIQUETA}] {nodo['base']} -> http://{nodo['host']}:{nodo['puerto']}", flush=True)
    servidor.serve_forever()


if __name__ == "__main__":
    main()
