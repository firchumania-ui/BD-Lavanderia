-- =====================================================================
--  Base de datos: lavanderia
--  Lavandería, Tintorería y Autoservicio  -  Cruz Arellano Alma Fernanda
--  Motor: MySQL 8.0 (InnoDB)  |  Se ejecuta automáticamente al crear el contenedor
-- =====================================================================
SET NAMES utf8mb4;
CREATE DATABASE IF NOT EXISTS lavanderia CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE lavanderia;

-- ---------------------------------------------------------------------
--  1. ESTRUCTURA
-- ---------------------------------------------------------------------

CREATE TABLE cliente (
  id_cliente INT PRIMARY KEY AUTO_INCREMENT,
  nombre     VARCHAR(100) NOT NULL,
  telefono   VARCHAR(15)  UNIQUE,                -- identifica al cliente en el mostrador
  correo     VARCHAR(100),
  activo     BOOLEAN NOT NULL DEFAULT TRUE,      -- borrado lógico
  INDEX idx_cliente_nombre (nombre)
) ENGINE=InnoDB;

CREATE TABLE empleado (
  id_empleado INT PRIMARY KEY AUTO_INCREMENT,
  nombre      VARCHAR(100) NOT NULL,
  puesto      VARCHAR(50),
  activo      BOOLEAN NOT NULL DEFAULT TRUE
) ENGINE=InnoDB;

-- Catálogo único de servicios: un servicio nuevo es un INSERT, no un cambio de estructura
CREATE TABLE servicio (
  id_servicio INT PRIMARY KEY AUTO_INCREMENT,
  nombre      VARCHAR(100) NOT NULL,
  categoria   ENUM('AUTOSERVICIO','ENCARGO','TINTORERIA') NOT NULL,
  tipo_cobro  ENUM('CICLO','KG','PIEZA') NOT NULL,
  precio      DECIMAL(10,2) NOT NULL CHECK (precio >= 0),
  activo      BOOLEAN NOT NULL DEFAULT TRUE,
  INDEX idx_servicio_nombre (nombre)
) ENGINE=InnoDB;

CREATE TABLE producto (
  id_producto  INT PRIMARY KEY AUTO_INCREMENT,
  nombre       VARCHAR(100) NOT NULL,
  precio       DECIMAL(10,2) NOT NULL CHECK (precio >= 0),
  stock        INT NOT NULL DEFAULT 0 CHECK (stock >= 0),
  stock_minimo INT NOT NULL DEFAULT 5 CHECK (stock_minimo >= 0),
  activo       BOOLEAN NOT NULL DEFAULT TRUE
) ENGINE=InnoDB;

CREATE TABLE maquina (
  id_maquina   INT PRIMARY KEY AUTO_INCREMENT,
  etiqueta     VARCHAR(30) NOT NULL UNIQUE,      -- "Lavadora 1", "Secadora 2"...
  tipo         ENUM('LAVADORA','SECADORA') NOT NULL,
  capacidad_kg DECIMAL(5,2),
  estado       ENUM('DISPONIBLE','EN_USO','MANTENIMIENTO') NOT NULL DEFAULT 'DISPONIBLE'
) ENGINE=InnoDB;

-- Encabezado de cada operación (venta de mostrador, autoservicio, encargo o tintorería)
CREATE TABLE ticket (
  id_ticket        INT PRIMARY KEY AUTO_INCREMENT,
  id_cliente       INT NULL,                     -- NULL = venta de mostrador
  id_empleado      INT NOT NULL,
  fecha            DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  fecha_compromiso DATETIME NULL,                -- solo encargo y tintorería
  estado           ENUM('RECIBIDO','EN_PROCESO','LISTO','ENTREGADO','CANCELADO')
                   NOT NULL DEFAULT 'RECIBIDO',
  CONSTRAINT fk_ticket_cliente  FOREIGN KEY (id_cliente)  REFERENCES cliente(id_cliente),
  CONSTRAINT fk_ticket_empleado FOREIGN KEY (id_empleado) REFERENCES empleado(id_empleado),
  INDEX idx_ticket_estado (estado, fecha_compromiso)
) ENGINE=InnoDB;

-- Líneas del ticket: cada una es un servicio O un producto (nunca ambos)
CREATE TABLE detalle_ticket (
  id_detalle      INT PRIMARY KEY AUTO_INCREMENT,
  id_ticket       INT NOT NULL,
  id_servicio     INT NULL,
  id_producto     INT NULL,
  cantidad        DECIMAL(8,2) NOT NULL CHECK (cantidad > 0),   -- kg, piezas, ciclos o unidades
  precio_unitario DECIMAL(10,2) NOT NULL CHECK (precio_unitario >= 0),  -- precio congelado al vender
  descripcion     VARCHAR(150),                  -- "Traje gris"
  notas_cuidado   VARCHAR(255),                  -- "Mancha de café en solapa"
  CONSTRAINT fk_detalle_ticket   FOREIGN KEY (id_ticket)   REFERENCES ticket(id_ticket),
  CONSTRAINT fk_detalle_servicio FOREIGN KEY (id_servicio) REFERENCES servicio(id_servicio),
  CONSTRAINT fk_detalle_producto FOREIGN KEY (id_producto) REFERENCES producto(id_producto),
  CONSTRAINT chk_servicio_o_producto CHECK ((id_servicio IS NULL) <> (id_producto IS NULL))
) ENGINE=InnoDB;

-- Qué máquina se usó para cada ciclo de autoservicio
CREATE TABLE uso_maquina (
  id_uso     INT PRIMARY KEY AUTO_INCREMENT,
  id_detalle INT NOT NULL,
  id_maquina INT NOT NULL,
  inicio     DATETIME NOT NULL,
  fin        DATETIME NULL,                      -- NULL = ciclo en curso
  CONSTRAINT fk_uso_detalle FOREIGN KEY (id_detalle) REFERENCES detalle_ticket(id_detalle),
  CONSTRAINT fk_uso_maquina FOREIGN KEY (id_maquina) REFERENCES maquina(id_maquina),
  INDEX idx_uso_abierto (id_maquina, fin)
) ENGINE=InnoDB;

CREATE TABLE pago (
  id_pago   INT PRIMARY KEY AUTO_INCREMENT,
  id_ticket INT NOT NULL,
  monto     DECIMAL(10,2) NOT NULL CHECK (monto > 0),
  metodo    ENUM('EFECTIVO','TARJETA','TRANSFERENCIA') NOT NULL,
  fecha     DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT fk_pago_ticket FOREIGN KEY (id_ticket) REFERENCES ticket(id_ticket),
  INDEX idx_pago_fecha (fecha)
) ENGINE=InnoDB;

-- Vista: total de cada ticket (el total se calcula, nunca se guarda)
CREATE VIEW v_total_ticket AS
SELECT id_ticket,
       SUM(cantidad * precio_unitario) AS total
FROM detalle_ticket
GROUP BY id_ticket;

-- ---------------------------------------------------------------------
--  2. DATOS DE EJEMPLO  (las fechas son relativas a "ahora")
-- ---------------------------------------------------------------------

INSERT INTO empleado (id_empleado, nombre, puesto) VALUES
 (1, 'Alma Cruz',  'Encargada'),
 (2, 'Luis Pérez', 'Cajero');

INSERT INTO cliente (id_cliente, nombre, telefono, correo) VALUES
 (1, 'María López',      '9511234567', 'maria.lopez@correo.com'),
 (2, 'Carlos Ruiz',      '9517654321', NULL),
 (3, 'Ana Martínez',     '9512223344', 'ana.martinez@correo.com'),
 (4, 'Jorge Hernández',  '9515556677', NULL);

INSERT INTO servicio (id_servicio, nombre, categoria, tipo_cobro, precio) VALUES
 (1,  'Ciclo de lavado',        'AUTOSERVICIO', 'CICLO',  40.00),
 (2,  'Ciclo de secado',        'AUTOSERVICIO', 'CICLO',  30.00),
 (3,  'Promo lavado y secado',  'AUTOSERVICIO', 'CICLO',  60.00),
 (4,  'Lavado por kilo',        'ENCARGO',      'KG',     25.00),
 (5,  'Edredón individual',     'ENCARGO',      'PIEZA',  90.00),
 (6,  'Edredón matrimonial',    'ENCARGO',      'PIEZA', 120.00),
 (7,  'Traje 2 piezas',         'TINTORERIA',   'PIEZA', 150.00),
 (8,  'Vestido',                'TINTORERIA',   'PIEZA', 110.00),
 (9,  'Abrigo',                 'TINTORERIA',   'PIEZA', 130.00),
 (10, 'Camisa',                 'TINTORERIA',   'PIEZA',  45.00);

INSERT INTO producto (id_producto, nombre, precio, stock, stock_minimo) VALUES
 (1, 'Jabón líquido',       25.00, 28, 10),
 (2, 'Suavizante',          22.00,  4, 10),   -- stock bajo
 (3, 'Cloro',               18.00, 20,  8),
 (4, 'Bolsa de lavandería', 12.00, 47, 15),
 (5, 'Quitamanchas',        35.00,  6,  8);   -- stock bajo

INSERT INTO maquina (id_maquina, etiqueta, tipo, capacidad_kg, estado) VALUES
 (1, 'Lavadora 1', 'LAVADORA', 10, 'DISPONIBLE'),
 (2, 'Lavadora 2', 'LAVADORA', 10, 'EN_USO'),
 (3, 'Lavadora 3', 'LAVADORA', 18, 'DISPONIBLE'),
 (4, 'Secadora 1', 'SECADORA', 10, 'DISPONIBLE'),
 (5, 'Secadora 2', 'SECADORA', 18, 'MANTENIMIENTO');

INSERT INTO ticket (id_ticket, id_cliente, id_empleado, fecha, fecha_compromiso, estado) VALUES
 (1, 1,    1, NOW() - INTERVAL 2 DAY,    NOW() - INTERVAL 1 DAY,    'ENTREGADO'),  -- encargo ya entregado
 (2, 2,    2, NOW() - INTERVAL 1 DAY,    NOW() + INTERVAL 1 DAY,    'LISTO'),      -- tintorería con anticipo
 (3, 3,    1, NOW() - INTERVAL 3 HOUR,   NOW() + INTERVAL 2 DAY,    'EN_PROCESO'), -- edredón + kilos
 (4, NULL, 2, NOW() - INTERVAL 2 HOUR,   NULL,                      'ENTREGADO'),  -- autoservicio de mostrador
 (5, 4,    2, NOW() - INTERVAL 2 DAY,    NOW() - INTERVAL 3 HOUR,   'EN_PROCESO'), -- VENCIDO, sin pagos
 (6, 1,    1, NOW() - INTERVAL 30 MINUTE, NOW() + INTERVAL 3 DAY,   'RECIBIDO');   -- recién recibido

INSERT INTO detalle_ticket
 (id_detalle, id_ticket, id_servicio, id_producto, cantidad, precio_unitario, descripcion, notas_cuidado) VALUES
 (1,  1, 4,    NULL, 4.50, 25.00,  'Ropa mixta',               NULL),
 (2,  1, NULL, 1,    2.00, 25.00,  NULL,                       NULL),
 (3,  2, 7,    NULL, 1.00, 150.00, 'Traje gris',               'Mancha de café en solapa'),
 (4,  2, 10,   NULL, 3.00, 45.00,  'Camisas blancas',          NULL),
 (5,  3, 6,    NULL, 1.00, 120.00, 'Edredón matrimonial azul', NULL),
 (6,  3, 4,    NULL, 3.00, 25.00,  'Sábanas',                  NULL),
 (7,  4, 1,    NULL, 2.00, 40.00,  '2 ciclos de lavado',       NULL),
 (8,  4, 2,    NULL, 1.00, 30.00,  '1 ciclo de secado',        NULL),
 (9,  4, NULL, 2,    1.00, 22.00,  NULL,                       NULL),
 (10, 5, 9,    NULL, 1.00, 130.00, 'Abrigo negro',             'Tela delicada, revisar botones'),
 (11, 5, 8,    NULL, 1.00, 110.00, 'Vestido de fiesta',        'Mancha de vino en la falda'),
 (12, 6, 4,    NULL, 6.00, 25.00,  'Ropa de cama y toallas',   NULL),
 (13, 6, NULL, 4,    3.00, 12.00,  NULL,                       NULL);

INSERT INTO uso_maquina (id_uso, id_detalle, id_maquina, inicio, fin) VALUES
 (1, 7, 1, NOW() - INTERVAL 120 MINUTE, NOW() - INTERVAL 60 MINUTE),
 (2, 7, 2, NOW() - INTERVAL 90 MINUTE,  NULL),                          -- ciclo en curso
 (3, 8, 4, NOW() - INTERVAL 50 MINUTE,  NOW() - INTERVAL 20 MINUTE);

INSERT INTO pago (id_pago, id_ticket, monto, metodo, fecha) VALUES
 (1, 1, 162.50, 'EFECTIVO',      NOW() - INTERVAL 1 DAY),
 (2, 2, 100.00, 'TARJETA',       NOW() - INTERVAL 1 DAY),       -- anticipo
 (3, 3, 100.00, 'TRANSFERENCIA', NOW() - INTERVAL 10 MINUTE),   -- anticipo (hoy)
 (4, 4, 132.00, 'EFECTIVO',      NOW() - INTERVAL 5 MINUTE);    -- hoy
