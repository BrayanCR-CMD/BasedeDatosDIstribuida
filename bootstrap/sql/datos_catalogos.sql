/* =====================================================================
   Datos iniciales de los catalogos (solo en la Matriz).
   Idempotente: se puede ejecutar varias veces sin duplicar registros.
   ===================================================================== */

SET NOCOUNT ON;
GO

/* ---------------------------- Sucursales ---------------------------- */
MERGE dbo.Sucursales AS d
USING (VALUES
    (1, N'Matriz',     N'Culiacan, Sinaloa', N'667-100-0001'),
    (2, N'Sucursal A', N'Los Mochis, Sinaloa', N'668-100-0002'),
    (3, N'Sucursal B', N'Guasave, Sinaloa',  N'687-100-0003')
) AS s (IdSucursal, Nombre, Direccion, Telefono)
ON d.IdSucursal = s.IdSucursal
WHEN NOT MATCHED BY TARGET THEN
    INSERT (IdSucursal, Nombre, Direccion, Telefono)
    VALUES (s.IdSucursal, s.Nombre, s.Direccion, s.Telefono);
GO

/* ------------------------------- Marcas ----------------------------- */
MERGE dbo.Marcas AS d
USING (VALUES
    (1, N'Coca-Cola'),
    (2, N'Bimbo'),
    (3, N'Lala'),
    (4, N'Gamesa'),
    (5, N'Sabritas')
) AS s (IdMarca, Nombre)
ON d.IdMarca = s.IdMarca
WHEN NOT MATCHED BY TARGET THEN INSERT (IdMarca, Nombre) VALUES (s.IdMarca, s.Nombre);
GO

/* ------------------------------- Lineas ----------------------------- */
MERGE dbo.Lineas AS d
USING (VALUES
    (1, N'Bebidas'),
    (2, N'Panaderia'),
    (3, N'Lacteos'),
    (4, N'Botanas')
) AS s (IdLinea, Nombre)
ON d.IdLinea = s.IdLinea
WHEN NOT MATCHED BY TARGET THEN INSERT (IdLinea, Nombre) VALUES (s.IdLinea, s.Nombre);
GO

/* ------------------------------- Medidas ---------------------------- */
MERGE dbo.Medidas AS d
USING (VALUES
    (1, N'Pieza',    N'PZA'),
    (2, N'Caja',     N'CJA'),
    (3, N'Kilogramo', N'KG'),
    (4, N'Litro',    N'L'),
    (5, N'Paquete',  N'PAQ')
) AS s (IdMedida, Nombre, Abreviatura)
ON d.IdMedida = s.IdMedida
WHEN NOT MATCHED BY TARGET THEN
    INSERT (IdMedida, Nombre, Abreviatura) VALUES (s.IdMedida, s.Nombre, s.Abreviatura);
GO

/* ------------------------------ Clientes ---------------------------- */
MERGE dbo.Clientes AS d
USING (VALUES
    (1, N'Publico General',   N'XAXX010101000', N'667-000-0000', N'publico@empresa.mx'),
    (2, N'Abarrotes del Valle', N'ABV850101AB1', N'668-111-1111', N'compras@abarrotes.mx'),
    (3, N'Super Mercadito',   N'SME920202CD2', N'687-222-2222', N'contacto@mercadito.mx'),
    (4, N'Tienda La Esquina', N'TLE900303EF3', N'667-333-3333', N'laesquina@correo.mx'),
    (5, N'Distribuidora Norte', N'DNO880404GH4', N'668-444-4444', N'norte@distribuidora.mx')
) AS s (IdCliente, Nombre, RFC, Telefono, Email)
ON d.IdCliente = s.IdCliente
WHEN NOT MATCHED BY TARGET THEN
    INSERT (IdCliente, Nombre, RFC, Telefono, Email)
    VALUES (s.IdCliente, s.Nombre, s.RFC, s.Telefono, s.Email);
GO

/* ------------------------------ Productos --------------------------- */
MERGE dbo.Productos AS d
USING (VALUES
    (1,  N'Refresco Cola 600ml',     18.50, 1, 1, 1),
    (2,  N'Agua Natural 1L',          12.00, 1, 1, 4),
    (3,  N'Pan Blanco Grande',        42.00, 2, 2, 1),
    (4,  N'Pan Integral',             48.50, 2, 2, 1),
    (5,  N'Leche Entera 1L',          25.00, 3, 3, 4),
    (6,  N'Yogurt Fresa 900g',        38.00, 3, 3, 1),
    (7,  N'Galletas de Chocolate',    16.50, 4, 4, 5),
    (8,  N'Galletas de Vainilla',     15.00, 4, 4, 5),
    (9,  N'Papas Sal 45g',            14.00, 5, 4, 5),
    (10, N'Papas Fuego 45g',          14.50, 5, 4, 5),
    (11, N'Refresco Naranja 2L',      32.00, 1, 1, 1),
    (12, N'Queso Panela 400g',        55.00, 3, 3, 3)
) AS s (IdProducto, Nombre, Precio, IdMarca, IdLinea, IdMedida)
ON d.IdProducto = s.IdProducto
WHEN NOT MATCHED BY TARGET THEN
    INSERT (IdProducto, Nombre, Precio, IdMarca, IdLinea, IdMedida)
    VALUES (s.IdProducto, s.Nombre, s.Precio, s.IdMarca, s.IdLinea, s.IdMedida);
GO
