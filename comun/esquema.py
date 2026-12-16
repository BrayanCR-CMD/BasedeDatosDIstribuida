"""Definicion de las tablas del modelo (usada para validar el CRUD generico).

Tablas Maestras (Catalogos)  -> se replican de la Matriz a las sucursales.
Tablas Operativas            -> locales de cada nodo (aisladas por IdSucursal).
"""

# Catalogo: nombre de tabla -> {pk, columnas, solo_matriz}
CATALOGOS = {
    "Sucursales": {"pk": "IdSucursal", "columnas": ["IdSucursal", "Nombre", "Direccion", "Telefono"]},
    "Marcas": {"pk": "IdMarca", "columnas": ["IdMarca", "Nombre"]},
    "Lineas": {"pk": "IdLinea", "columnas": ["IdLinea", "Nombre"]},
    "Medidas": {"pk": "IdMedida", "columnas": ["IdMedida", "Nombre", "Abreviatura"]},
    "Clientes": {"pk": "IdCliente", "columnas": ["IdCliente", "Nombre", "RFC", "Telefono", "Email"]},
    "Productos": {
        "pk": "IdProducto",
        "columnas": ["IdProducto", "Nombre", "Precio", "IdMarca", "IdLinea", "IdMedida"],
    },
}

# Nombres de las bases operativas
TABLAS_OPERATIVAS = ["Inventarios", "Ventas", "DetallesVenta"]


def es_catalogo(tabla):
    return tabla in CATALOGOS


def columnas(tabla):
    return CATALOGOS[tabla]["columnas"]


def pk(tabla):
    return CATALOGOS[tabla]["pk"]
