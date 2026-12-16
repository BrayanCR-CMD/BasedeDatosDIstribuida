/* =====================================================================
   Tablas Maestras (Catalogos)
   Se administran en la Matriz y se replican de forma identica a las
   sucursales. Se crean UNICAMENTE en la base central (BD_Empresa_Central).
   ===================================================================== */

SET NOCOUNT ON;
GO

IF OBJECT_ID('dbo.Sucursales', 'U') IS NULL
CREATE TABLE dbo.Sucursales (
    IdSucursal INT           NOT NULL CONSTRAINT PK_Sucursales PRIMARY KEY,
    Nombre     NVARCHAR(100) NOT NULL,
    Direccion  NVARCHAR(200) NULL,
    Telefono   NVARCHAR(30)  NULL
);
GO

IF OBJECT_ID('dbo.Marcas', 'U') IS NULL
CREATE TABLE dbo.Marcas (
    IdMarca INT           NOT NULL CONSTRAINT PK_Marcas PRIMARY KEY,
    Nombre  NVARCHAR(100) NOT NULL
);
GO

IF OBJECT_ID('dbo.Lineas', 'U') IS NULL
CREATE TABLE dbo.Lineas (
    IdLinea INT           NOT NULL CONSTRAINT PK_Lineas PRIMARY KEY,
    Nombre  NVARCHAR(100) NOT NULL
);
GO

IF OBJECT_ID('dbo.Medidas', 'U') IS NULL
CREATE TABLE dbo.Medidas (
    IdMedida    INT          NOT NULL CONSTRAINT PK_Medidas PRIMARY KEY,
    Nombre      NVARCHAR(80) NOT NULL,
    Abreviatura NVARCHAR(20) NULL
);
GO

IF OBJECT_ID('dbo.Clientes', 'U') IS NULL
CREATE TABLE dbo.Clientes (
    IdCliente INT           NOT NULL CONSTRAINT PK_Clientes PRIMARY KEY,
    Nombre    NVARCHAR(150) NOT NULL,
    RFC       NVARCHAR(20)  NULL,
    Telefono  NVARCHAR(30)  NULL,
    Email     NVARCHAR(120) NULL
);
GO

IF OBJECT_ID('dbo.Productos', 'U') IS NULL
CREATE TABLE dbo.Productos (
    IdProducto INT            NOT NULL CONSTRAINT PK_Productos PRIMARY KEY,
    Nombre     NVARCHAR(150)  NOT NULL,
    Precio     DECIMAL(12, 2) NOT NULL,
    IdMarca    INT            NOT NULL,
    IdLinea    INT            NOT NULL,
    IdMedida   INT            NOT NULL,
    CONSTRAINT FK_Productos_Marcas  FOREIGN KEY (IdMarca)  REFERENCES dbo.Marcas (IdMarca),
    CONSTRAINT FK_Productos_Lineas  FOREIGN KEY (IdLinea)  REFERENCES dbo.Lineas (IdLinea),
    CONSTRAINT FK_Productos_Medidas FOREIGN KEY (IdMedida) REFERENCES dbo.Medidas (IdMedida)
);
GO
