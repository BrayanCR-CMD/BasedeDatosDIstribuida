/* =====================================================================
   Tablas Operativas (Transaccionales)
   NO se replican: cada nodo maneja las suyas y quedan aisladas por
   IdSucursal (1 Matriz, 2 Sucursal A, 3 Sucursal B).
   Se crean en las 3 bases (central y sucursales).
   ===================================================================== */

SET NOCOUNT ON;
GO

IF OBJECT_ID('dbo.Inventarios', 'U') IS NULL
CREATE TABLE dbo.Inventarios (
    IdInventario INT IDENTITY(1, 1) NOT NULL CONSTRAINT PK_Inventarios PRIMARY KEY,
    IdSucursal   INT NOT NULL,
    IdProducto   INT NOT NULL,
    StockActual  INT NOT NULL CONSTRAINT DF_Inv_StockActual DEFAULT (0),
    StockMinimo  INT NOT NULL CONSTRAINT DF_Inv_StockMinimo DEFAULT (0),
    CONSTRAINT UQ_Inventarios UNIQUE (IdSucursal, IdProducto)
);
GO

IF OBJECT_ID('dbo.Ventas', 'U') IS NULL
CREATE TABLE dbo.Ventas (
    IdVenta    INT IDENTITY(1, 1) NOT NULL CONSTRAINT PK_Ventas PRIMARY KEY,
    FolioVenta NVARCHAR(30) NOT NULL,
    IdSucursal INT NOT NULL,
    IdCliente  INT NOT NULL,
    Fecha      DATETIME NOT NULL CONSTRAINT DF_Ventas_Fecha DEFAULT (GETDATE()),
    Total      DECIMAL(12, 2) NOT NULL CONSTRAINT DF_Ventas_Total DEFAULT (0)
);
GO

IF OBJECT_ID('dbo.DetallesVenta', 'U') IS NULL
CREATE TABLE dbo.DetallesVenta (
    IdDetalle      INT IDENTITY(1, 1) NOT NULL CONSTRAINT PK_DetallesVenta PRIMARY KEY,
    IdVenta        INT NOT NULL,
    IdProducto     INT NOT NULL,
    Cantidad       INT NOT NULL,
    PrecioUnitario DECIMAL(12, 2) NOT NULL,
    Subtotal       DECIMAL(12, 2) NOT NULL,
    CONSTRAINT FK_Detalles_Ventas FOREIGN KEY (IdVenta) REFERENCES dbo.Ventas (IdVenta)
);
GO
