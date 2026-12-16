"""API del nodo MATRIZ (Publicador / Distribuidor).

Controla los catalogos maestros (CRUD), las operaciones propias de la Matriz
(IdSucursal = 1), el estado de los 3 nodos y el control de la replicacion.

Ejecutar de forma independiente:
    python matriz/servidor.py
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from comun.api import rutas_generales, rutas_matriz          # noqa: E402
from comun.config import Config                               # noqa: E402
from comun.servidor_http import Enrutador, crear_servidor     # noqa: E402

ETIQUETA = "MATRIZ"


def crear_enrutador(cfg=None):
    cfg = cfg or Config()
    nodo = cfg.nodo_por_rol("matriz")
    enrutador = Enrutador()
    rutas_generales(enrutador, cfg, nodo)
    rutas_matriz(enrutador, cfg, nodo)
    return enrutador, nodo


def main():
    enrutador, nodo = crear_enrutador()
    servidor = crear_servidor(enrutador, nodo["puerto"])
    print(f"[{ETIQUETA}] {nodo['base']} -> http://{nodo['host']}:{nodo['puerto']}", flush=True)
    servidor.serve_forever()


if __name__ == "__main__":
    main()
