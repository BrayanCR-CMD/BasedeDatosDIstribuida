"""Arranca en un solo comando la Matriz, las Sucursales A/B y la interfaz web.

Levanta las APIs de los 3 nodos (Matriz = Publicador/Distribuidor, Sucursales A
y B = Suscriptores Pull) y el servidor de la interfaz, cada uno en su propio
puerto y en un hilo independiente dentro del mismo proceso.

Uso:
    python iniciar.py

Detener:
    Ctrl+C
"""

import os
import sys
import threading

RAIZ = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, RAIZ)

from comun.config import Config                          # noqa: E402
from comun.servidor_http import crear_servidor           # noqa: E402

from matriz import servidor as servidor_matriz           # noqa: E402
from sucursal_a import servidor as servidor_a            # noqa: E402
from sucursal_b import servidor as servidor_b            # noqa: E402
from interfaz import servidor as servidor_interfaz       # noqa: E402

MODULOS_NODO = [
    ("Matriz", servidor_matriz),
    ("Sucursal A", servidor_a),
    ("Sucursal B", servidor_b),
]


def main():
    cfg = Config()
    servidores = []

    print("=" * 64)
    print("  BASE DE DATOS DISTRIBUIDA - ARRANQUE DE NODOS E INTERFAZ")
    print("=" * 64)

    for etiqueta, modulo in MODULOS_NODO:
        enrutador, nodo = modulo.crear_enrutador(cfg)
        servidor = crear_servidor(enrutador, nodo["puerto"])
        servidores.append(servidor)
        threading.Thread(
            target=servidor.serve_forever, name=nodo["clave"], daemon=True
        ).start()
        print(f"  [{etiqueta:11}] API -> http://{nodo['host']}:{nodo['puerto']}  ({nodo['base']})")

    puerto_interfaz = int(cfg.general("puerto_interfaz", "8080"))
    servidor_web = servidor_interfaz.crear_servidor_interfaz(cfg, puerto_interfaz)
    servidores.append(servidor_web)
    threading.Thread(
        target=servidor_web.serve_forever, name="interfaz", daemon=True
    ).start()
    print(f"  [Interfaz   ] Web -> http://localhost:{puerto_interfaz}")

    print("=" * 64)
    print("  Presiona Ctrl+C para detener todo.")
    print()

    try:
        threading.Event().wait()
    except KeyboardInterrupt:
        print("\nDeteniendo servidores...")
        for servidor in servidores:
            servidor.shutdown()


if __name__ == "__main__":
    main()
