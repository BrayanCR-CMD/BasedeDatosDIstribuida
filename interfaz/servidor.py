"""Servidor de la interfaz web.

Sirve los archivos estaticos de esta carpeta (index.html, estilos.css, app.js)
y expone /config.json con los nodos definidos en config.txt para que el
navegador sepa a que API conectarse.

Ejecutar de forma independiente:
    python interfaz/servidor.py
"""

import json
import os
import sys
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from comun.config import Config  # noqa: E402

DIRECTORIO = os.path.dirname(os.path.abspath(__file__))


class ManejadorInterfaz(SimpleHTTPRequestHandler):
    def __init__(self, *args, cfg=None, **kwargs):
        self.cfg = cfg
        super().__init__(*args, directory=DIRECTORIO, **kwargs)

    def do_GET(self):
        if self.path.split("?")[0] == "/config.json":
            self._responder_json(self._nodos())
            return
        return super().do_GET()

    def _nodos(self):
        nodos = []
        for nombre in self.cfg.nombres_nodos:
            nodo = self.cfg.nodo(nombre)
            nodos.append({
                "nodo": nombre,
                "rol": nodo["rol"],
                "id_sucursal": nodo["id_sucursal"],
                "host": nodo["host"],
                "puerto": nodo["puerto"],
                "base": nodo["base"],
                "prefijo_folio": nodo.get("prefijo_folio", ""),
            })
        return {"nodos": nodos, "puerto_interfaz": self.cfg.general("puerto_interfaz", "8080")}

    def _responder_json(self, datos):
        payload = json.dumps(datos, ensure_ascii=False).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, *args):  # silenciar el log por defecto
        return


def crear_servidor_interfaz(cfg, puerto):
    manejador = partial(ManejadorInterfaz, cfg=cfg)
    return ThreadingHTTPServer(("0.0.0.0", puerto), manejador)


def main():
    cfg = Config()
    puerto = int(cfg.general("puerto_interfaz", "8080"))
    servidor = crear_servidor_interfaz(cfg, puerto)
    print(f"[INTERFAZ] -> http://localhost:{puerto}", flush=True)
    servidor.serve_forever()


if __name__ == "__main__":
    main()
