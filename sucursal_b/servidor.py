"""API del nodo SUCURSAL B (Suscriptor Pull).

Registra las ventas y el inventario locales (IdSucursal = 3) y consulta los
catalogos que recibe por replicacion desde la Matriz.

Ejecutar de forma independiente:
    python sucursal_b/servidor.py
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from comun.api import rutas_generales                          # noqa: E402
from comun.config import Config                                 # noqa: E402
from comun.servidor_http import Enrutador, crear_servidor       # noqa: E402

ETIQUETA = "SUCURSAL B"


def crear_enrutador(cfg=None):
    cfg = cfg or Config()
    nodo = cfg.nodo("sucursal_b")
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
