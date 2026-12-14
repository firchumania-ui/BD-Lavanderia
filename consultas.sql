-- =====================================================================
--  LAS 10 CONSULTAS CLAVE  -  Lavandería, Tintorería y Autoservicio
--  Para ejecutarlas:
--    docker exec -it lavanderia_db mysql -ulavuser -plav123 lavanderia
--    (o abre este archivo en MySQL Workbench conectado a localhost:3307)
--  Este archivo se genera a partir de api/consultas.py (misma fuente que usa la API).
-- =====================================================================
USE lavanderia;

-- ---------------------------------------------------------------------
-- Consulta 1: Corte de caja del día
-- Responde: ¿Cuánto se cobró hoy y con qué método de pago?
-- Conceptos: GROUP BY, SUM, COUNT, filtro por rango de fechas
-- API: GET /consultas/corte-caja
-- ---------------------------------------------------------------------
SELECT metodo,
       COUNT(*)   AS num_pagos,
       SUM(monto) AS total
FROM pago
WHERE fecha >= CURDATE()
  AND fecha <  CURDATE() + INTERVAL 1 DAY
GROUP BY metodo
ORDER BY total DESC;

-- ---------------------------------------------------------------------
-- Consulta 2: Disponibilidad de maquinaria
-- Responde: ¿Cuántas lavadoras y secadoras hay en cada estado y cuáles son?
-- Conceptos: GROUP BY con dos columnas, GROUP_CONCAT
-- API: GET /consultas/disponibilidad-maquinas
-- ---------------------------------------------------------------------
SELECT m.tipo,
       m.estado,
       COUNT(*) AS cantidad,
       GROUP_CONCAT(m.etiqueta ORDER BY m.etiqueta SEPARATOR ', ') AS maquinas
FROM maquina m
GROUP BY m.tipo, m.estado
ORDER BY m.tipo, m.estado;

-- ---------------------------------------------------------------------
-- Consulta 3: Pedidos pendientes de entrega
-- Responde: ¿Qué encargos y prendas de tintorería faltan por entregar y para cuándo?
-- Conceptos: LEFT JOIN, COALESCE, IN, ORDER BY
-- API: GET /consultas/pedidos-pendientes
-- ---------------------------------------------------------------------
SELECT t.id_ticket,
       COALESCE(c.nombre, 'Mostrador') AS cliente,
       c.telefono,
       t.estado,
       t.fecha_compromiso
FROM ticket t
LEFT JOIN cliente c ON c.id_cliente = t.id_cliente
WHERE t.estado IN ('RECIBIDO', 'EN_PROCESO', 'LISTO')
  AND t.fecha_compromiso IS NOT NULL
ORDER BY t.fecha_compromiso;

-- ---------------------------------------------------------------------
-- Consulta 4: Pedidos vencidos
-- Responde: ¿Qué pedidos ya pasaron su fecha compromiso y cuántas horas de retraso llevan?
-- Conceptos: TIMESTAMPDIFF, NOW(), comparación de fechas
-- API: GET /consultas/pedidos-vencidos
-- ---------------------------------------------------------------------
SELECT t.id_ticket,
       COALESCE(c.nombre, 'Mostrador') AS cliente,
       c.telefono,
       t.estado,
       t.fecha_compromiso,
       TIMESTAMPDIFF(HOUR, t.fecha_compromiso, NOW()) AS horas_de_retraso
FROM ticket t
LEFT JOIN cliente c ON c.id_cliente = t.id_cliente
WHERE t.estado IN ('RECIBIDO', 'EN_PROCESO', 'LISTO')
  AND t.fecha_compromiso < NOW()
ORDER BY horas_de_retraso DESC;

-- ---------------------------------------------------------------------
-- Consulta 5: Insumos con stock bajo
-- Responde: ¿Qué productos están en o por debajo de su stock mínimo y cuánto falta?
-- Conceptos: comparación entre columnas, expresión calculada
-- API: GET /consultas/stock-bajo
-- ---------------------------------------------------------------------
SELECT id_producto,
       nombre,
       stock,
       stock_minimo,
       (stock_minimo - stock) AS faltante
FROM producto
WHERE activo = TRUE
  AND stock <= stock_minimo
ORDER BY faltante DESC;

-- ---------------------------------------------------------------------
-- Consulta 6: Consumo de insumos (más vendidos)
-- Responde: ¿Qué insumos de mostrador se venden más y cuánto ingreso generan?
-- Conceptos: JOIN de tres tablas, GROUP BY, SUM
-- API: GET /consultas/insumos-mas-vendidos
-- ---------------------------------------------------------------------
SELECT p.nombre,
       SUM(d.cantidad)                     AS unidades_vendidas,
       SUM(d.cantidad * d.precio_unitario) AS ingreso
FROM detalle_ticket d
JOIN producto p ON p.id_producto = d.id_producto
JOIN ticket   t ON t.id_ticket   = d.id_ticket
WHERE t.estado <> 'CANCELADO'
GROUP BY p.id_producto, p.nombre
ORDER BY unidades_vendidas DESC;

-- ---------------------------------------------------------------------
-- Consulta 7: Detalle de un ticket con su total
-- Responde: ¿Qué incluye un ticket, cuánto cuesta cada línea y cuál es el total?
-- Conceptos: LEFT JOIN a dos catálogos, COALESCE, función de ventana SUM() OVER
-- Parámetro: id_ticket (aquí se usa el ejemplo 3)
-- API: GET /consultas/detalle-ticket/{id_ticket}
-- ---------------------------------------------------------------------
SELECT d.id_detalle,
       COALESCE(s.nombre, p.nombre)  AS concepto,
       d.descripcion,
       d.cantidad,
       d.precio_unitario,
       d.cantidad * d.precio_unitario AS subtotal,
       SUM(d.cantidad * d.precio_unitario) OVER (PARTITION BY d.id_ticket) AS total_ticket
FROM detalle_ticket d
LEFT JOIN servicio s ON s.id_servicio = d.id_servicio
LEFT JOIN producto p ON p.id_producto = d.id_producto
WHERE d.id_ticket = 3
ORDER BY d.id_detalle;

-- ---------------------------------------------------------------------
-- Consulta 8: Historial de un cliente
-- Responde: ¿Qué ha pedido un cliente y cuánto fue cada vez?
-- Conceptos: JOIN con una vista (v_total_ticket), ORDER BY fecha
-- Parámetro: id_cliente (aquí se usa el ejemplo 1)
-- API: GET /consultas/historial-cliente/{id_cliente}
-- ---------------------------------------------------------------------
SELECT t.id_ticket,
       t.fecha,
       t.estado,
       vt.total
FROM ticket t
JOIN v_total_ticket vt ON vt.id_ticket = t.id_ticket
WHERE t.id_cliente = 1
ORDER BY t.fecha DESC;

-- ---------------------------------------------------------------------
-- Consulta 9: Ingresos por categoría de servicio
-- Responde: ¿Cuánto dinero deja cada línea de negocio: autoservicio, encargo y tintorería?
-- Conceptos: GROUP BY, HAVING, COUNT(DISTINCT), SUM
-- API: GET /consultas/ingresos-por-categoria
-- ---------------------------------------------------------------------
SELECT s.categoria,
       COUNT(DISTINCT d.id_ticket)         AS tickets,
       SUM(d.cantidad * d.precio_unitario) AS ingresos
FROM detalle_ticket d
JOIN servicio s ON s.id_servicio = d.id_servicio
JOIN ticket   t ON t.id_ticket   = d.id_ticket
WHERE t.estado <> 'CANCELADO'
GROUP BY s.categoria
HAVING SUM(d.cantidad * d.precio_unitario) > 0
ORDER BY ingresos DESC;

-- ---------------------------------------------------------------------
-- Consulta 10: Tickets con saldo pendiente
-- Responde: ¿Qué tickets todavía no están pagados por completo y cuánto se debe?
-- Conceptos: subconsulta en FROM, vista, LEFT JOIN, COALESCE
-- API: GET /consultas/saldos-pendientes
-- ---------------------------------------------------------------------
SELECT t.id_ticket,
       COALESCE(c.nombre, 'Mostrador')   AS cliente,
       vt.total,
       COALESCE(pg.pagado, 0)            AS pagado,
       vt.total - COALESCE(pg.pagado, 0) AS saldo
FROM ticket t
JOIN v_total_ticket vt ON vt.id_ticket = t.id_ticket
LEFT JOIN (SELECT id_ticket, SUM(monto) AS pagado
           FROM pago
           GROUP BY id_ticket) pg ON pg.id_ticket = t.id_ticket
LEFT JOIN cliente c ON c.id_cliente = t.id_cliente
WHERE t.estado <> 'CANCELADO'
  AND vt.total - COALESCE(pg.pagado, 0) > 0
ORDER BY saldo DESC;
