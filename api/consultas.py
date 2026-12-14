"""
Las 10 consultas clave del proyecto.

Este archivo es la ÚNICA fuente de las consultas: la API (main.py) las ejecuta
y el archivo consultas.sql del proyecto se genera a partir de aquí.
Los parámetros se escriben como %s (consultas parametrizadas).
"""

CONSULTAS = {
    "corte-caja": {
        "titulo": "Corte de caja del día",
        "pregunta": "¿Cuánto se cobró hoy y con qué método de pago?",
        "conceptos": "GROUP BY, SUM, COUNT, filtro por rango de fechas",
        "sql": """
SELECT metodo,
       COUNT(*)   AS num_pagos,
       SUM(monto) AS total
FROM pago
WHERE fecha >= CURDATE()
  AND fecha <  CURDATE() + INTERVAL 1 DAY
GROUP BY metodo
ORDER BY total DESC
""",
    },
    "disponibilidad-maquinas": {
        "titulo": "Disponibilidad de maquinaria",
        "pregunta": "¿Cuántas lavadoras y secadoras hay en cada estado y cuáles son?",
        "conceptos": "GROUP BY con dos columnas, GROUP_CONCAT",
        "sql": """
SELECT m.tipo,
       m.estado,
       COUNT(*) AS cantidad,
       GROUP_CONCAT(m.etiqueta ORDER BY m.etiqueta SEPARATOR ', ') AS maquinas
FROM maquina m
GROUP BY m.tipo, m.estado
ORDER BY m.tipo, m.estado
""",
    },
    "pedidos-pendientes": {
        "titulo": "Pedidos pendientes de entrega",
        "pregunta": "¿Qué encargos y prendas de tintorería faltan por entregar y para cuándo?",
        "conceptos": "LEFT JOIN, COALESCE, IN, ORDER BY",
        "sql": """
SELECT t.id_ticket,
       COALESCE(c.nombre, 'Mostrador') AS cliente,
       c.telefono,
       t.estado,
       t.fecha_compromiso
FROM ticket t
LEFT JOIN cliente c ON c.id_cliente = t.id_cliente
WHERE t.estado IN ('RECIBIDO', 'EN_PROCESO', 'LISTO')
  AND t.fecha_compromiso IS NOT NULL
ORDER BY t.fecha_compromiso
""",
    },
    "pedidos-vencidos": {
        "titulo": "Pedidos vencidos",
        "pregunta": "¿Qué pedidos ya pasaron su fecha compromiso y cuántas horas de retraso llevan?",
        "conceptos": "TIMESTAMPDIFF, NOW(), comparación de fechas",
        "sql": """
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
ORDER BY horas_de_retraso DESC
""",
    },
    "stock-bajo": {
        "titulo": "Insumos con stock bajo",
        "pregunta": "¿Qué productos están en o por debajo de su stock mínimo y cuánto falta?",
        "conceptos": "comparación entre columnas, expresión calculada",
        "sql": """
SELECT id_producto,
       nombre,
       stock,
       stock_minimo,
       (stock_minimo - stock) AS faltante
FROM producto
WHERE activo = TRUE
  AND stock <= stock_minimo
ORDER BY faltante DESC
""",
    },
    "insumos-mas-vendidos": {
        "titulo": "Consumo de insumos (más vendidos)",
        "pregunta": "¿Qué insumos de mostrador se venden más y cuánto ingreso generan?",
        "conceptos": "JOIN de tres tablas, GROUP BY, SUM",
        "sql": """
SELECT p.nombre,
       SUM(d.cantidad)                     AS unidades_vendidas,
       SUM(d.cantidad * d.precio_unitario) AS ingreso
FROM detalle_ticket d
JOIN producto p ON p.id_producto = d.id_producto
JOIN ticket   t ON t.id_ticket   = d.id_ticket
WHERE t.estado <> 'CANCELADO'
GROUP BY p.id_producto, p.nombre
ORDER BY unidades_vendidas DESC
""",
    },
    "detalle-ticket": {
        "titulo": "Detalle de un ticket con su total",
        "pregunta": "¿Qué incluye un ticket, cuánto cuesta cada línea y cuál es el total?",
        "conceptos": "LEFT JOIN a dos catálogos, COALESCE, función de ventana SUM() OVER",
        "parametro": "id_ticket",
        "ejemplo": 3,
        "sql": """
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
WHERE d.id_ticket = %s
ORDER BY d.id_detalle
""",
    },
    "historial-cliente": {
        "titulo": "Historial de un cliente",
        "pregunta": "¿Qué ha pedido un cliente y cuánto fue cada vez?",
        "conceptos": "JOIN con una vista (v_total_ticket), ORDER BY fecha",
        "parametro": "id_cliente",
        "ejemplo": 1,
        "sql": """
SELECT t.id_ticket,
       t.fecha,
       t.estado,
       vt.total
FROM ticket t
JOIN v_total_ticket vt ON vt.id_ticket = t.id_ticket
WHERE t.id_cliente = %s
ORDER BY t.fecha DESC
""",
    },
    "ingresos-por-categoria": {
        "titulo": "Ingresos por categoría de servicio",
        "pregunta": "¿Cuánto dinero deja cada línea de negocio: autoservicio, encargo y tintorería?",
        "conceptos": "GROUP BY, HAVING, COUNT(DISTINCT), SUM",
        "sql": """
SELECT s.categoria,
       COUNT(DISTINCT d.id_ticket)         AS tickets,
       SUM(d.cantidad * d.precio_unitario) AS ingresos
FROM detalle_ticket d
JOIN servicio s ON s.id_servicio = d.id_servicio
JOIN ticket   t ON t.id_ticket   = d.id_ticket
WHERE t.estado <> 'CANCELADO'
GROUP BY s.categoria
HAVING SUM(d.cantidad * d.precio_unitario) > 0
ORDER BY ingresos DESC
""",
    },
    "saldos-pendientes": {
        "titulo": "Tickets con saldo pendiente",
        "pregunta": "¿Qué tickets todavía no están pagados por completo y cuánto se debe?",
        "conceptos": "subconsulta en FROM, vista, LEFT JOIN, COALESCE",
        "sql": """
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
ORDER BY saldo DESC
""",
    },
}
