"""Mini servidor HTTP con enrutador y respuestas JSON.

Usa unicamente la libreria estandar de Python. Los manejadores de ruta reciben:
    consulta -> dict con los parametros de la query string
    cuerpo   -> dict con el cuerpo JSON de la peticion (POST/PUT)
    **params -> las variables capturadas en el patron de la ruta
y deben devolver una estructura serializable a JSON.
"""

import json
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs


class Enrutador:
    def __init__(self):
        self._rutas = []

    def ruta(self, metodo, patron):
        regex = re.compile("^" + re.sub(r"\{(\w+)\}", r"(?P<\1>[^/]+)", patron) + "$")

        def decorador(fn):
            self._rutas.append((metodo.upper(), regex, fn))
            return fn

        return decorador

    def resolver(self, metodo, ruta):
        for m, regex, fn in self._rutas:
            if m != metodo:
                continue
            coincidencia = regex.match(ruta)
            if coincidencia:
                return fn, coincidencia.groupdict()
        return None, None


class _Manejador(BaseHTTPRequestHandler):
    enrutador = None

    def do_GET(self):
        self._despachar("GET")

    def do_POST(self):
        self._despachar("POST")

    def do_PUT(self):
        self._despachar("PUT")

    def do_DELETE(self):
        self._despachar("DELETE")

    def do_OPTIONS(self):
        self.send_response(204)
        self._cabeceras_cors()
        self.end_headers()

    def _despachar(self, metodo):
        parsed = urlparse(self.path)
        fn, params = self.enrutador.resolver(metodo, parsed.path)
        if fn is None:
            self._responder(404, {"error": "Ruta no encontrada", "ruta": parsed.path})
            return
        try:
            cuerpo = self._leer_cuerpo()
            resultado = fn(consulta=parse_qs(parsed.query), cuerpo=cuerpo, **params)
            self._responder(200, resultado if resultado is not None else {"ok": True})
        except Exception as error:  # noqa: BLE001
            self._responder(500, {"error": str(error), "tipo": type(error).__name__})

    def _leer_cuerpo(self):
        largo = int(self.headers.get("Content-Length") or 0)
        if largo == 0:
            return {}
        datos = self.rfile.read(largo)
        try:
            return json.loads(datos.decode("utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError):
            return {}

    def _cabeceras_cors(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, PUT, DELETE, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")

    def _responder(self, codigo, datos):
        payload = json.dumps(datos, default=str, ensure_ascii=False).encode("utf-8")
        self.send_response(codigo)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self._cabeceras_cors()
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, formato, *args):  # silenciar el log por defecto
        return


def crear_servidor(enrutador, puerto, host="0.0.0.0"):
    # Se crea una subclase por servidor para que cada uno conserve su propio
    # enrutador (asi pueden convivir los 3 nodos en un mismo proceso).
    manejador = type("ManejadorEnrutado", (_Manejador,), {"enrutador": enrutador})
    return ThreadingHTTPServer((host, puerto), manejador)
