# Base de datos para la gestión de Lavandería, Tintorería y Autoservicio

**Proyecto de Base de Datos - Diciembre 2026**
Realizado por **Cruz Arellano Alma Fernanda**

Base de datos relacional en **MySQL 8**, desplegada en **contenedores Docker** y conectada mediante una **API REST (FastAPI)** con CRUD completo, una **página web de mostrador** y **10 consultas clave**.

---

## 1. ¿De qué trata el proyecto?

Centraliza la operación diaria de una lavandería que trabaja con tres modalidades:

1. **Autoservicio y venta de insumos:** uso y disponibilidad de lavadoras y secadoras, tarifa por ciclo y venta de jabón, suavizante, bolsas, cloro, etc. con control de stock.
2. **Lavado por encargo:** recepción de ropa por kilogramo o piezas especiales (edredones), costo calculado según el peso y fecha compromiso de entrega.
3. **Tintorería:** prendas delicadas (trajes, vestidos, abrigos) con tarifa por pieza, fecha de entrega y notas de cuidado o tratamiento de manchas.

### El problema que resuelve

El proyecto nace de mi experiencia trabajando en una lavandería con estas tres modalidades. El sistema que usaban tenía dos fallas: **buscar un servicio o prenda era lento y confuso**, y su **estructura rígida impedía dar de alta servicios, promociones o productos nuevos**.

Esta solución las ataca así:

| Problema original | Solución en este proyecto |
|---|---|
| Búsqueda lenta | Índices en `servicio(nombre)`, `cliente(nombre)` y `ticket(estado, fecha_compromiso)`, y un buscador instantáneo (`?buscar=`) en la API y en la web. |
| Estructura rígida | Un **catálogo único de servicios** (`servicio`) con `categoria` y `tipo_cobro`. Un lavado nuevo, una prenda de tintorería o una promoción es **un `INSERT`**, sin cambiar tablas ni código. |

---

## 2. Cómo ejecutarlo

**Requisito:** tener Docker Desktop (o Docker Engine con Compose) instalado.

```bash
docker compose up -d --build
```

| Qué | Dirección |
|---|---|
| Página web de mostrador | http://localhost:8000/ |
| Documentación interactiva de la API (Swagger) | http://localhost:8000/docs |
| Comprobación de salud | http://localhost:8000/salud |
| MySQL desde tu equipo (Workbench, DBeaver) | `localhost:3307`, usuario `lavuser`, contraseña `lav123`, base `lavanderia` |

La primera vez, MySQL ejecuta `init.sql`, que crea las tablas, la vista, los índices y carga **datos de ejemplo**. La API espera a que la base de datos esté lista (`healthcheck`) antes de arrancar.

**Comandos útiles**

```bash
docker compose logs -f api        # ver los mensajes de la API
docker compose down               # apagar (conserva los datos)
docker compose down -v            # apagar y BORRAR los datos (vuelve a cargar init.sql)

# entrar a MySQL y correr las consultas a mano
docker exec -it lavanderia_db mysql -ulavuser -plav123 lavanderia
```

> `init.sql` solo se ejecuta cuando el volumen de datos no existe. Si lo modificas, usa `docker compose down -v` y vuelve a levantar.

Las credenciales son de demostración. En un entorno real irían en variables de entorno o en un gestor de secretos.

---

## 3. Estructura del repositorio

```
proyecto-lavanderia/
├── docker-compose.yml      # servicios: db (MySQL 8) y api (FastAPI)
├── init.sql                # tablas, vista, índices y datos de ejemplo
├── consultas.sql           # las 10 consultas clave, listas para ejecutar
├── README.md
├── docs/
│   ├── modelo_er.png       # diagrama Entidad-Relación
│   └── modelo_er.svg
└── api/
    ├── Dockerfile
    ├── requirements.txt
    ├── database.py         # conexión a MySQL
    ├── consultas.py        # las 10 consultas (fuente única)
    ├── main.py             # endpoints: CRUD, tickets, pagos y consultas
    └── static/
        └── index.html      # página web de mostrador
```

---

## 4. Modelo Entidad-Relación

![Modelo E-R](docs/modelo_er.png)

```mermaid
erDiagram
    CLIENTE |o--o{ TICKET : realiza
    EMPLEADO ||--o{ TICKET : atiende
    TICKET ||--|{ DETALLE_TICKET : contiene
    SERVICIO |o--o{ DETALLE_TICKET : "se cobra en"
    PRODUCTO |o--o{ DETALLE_TICKET : "se vende en"
    DETALLE_TICKET ||--o{ USO_MAQUINA : genera
    MAQUINA ||--o{ USO_MAQUINA : registra
    TICKET ||--o{ PAGO : "se paga con"
```

### Cardinalidades

| Relación | Cardinalidad | Lectura |
|---|---|---|
| cliente - ticket | 0..1 a N | Un cliente puede tener muchos tickets. Un ticket tiene como máximo un cliente (puede ser venta de mostrador, sin cliente). |
| empleado - ticket | 1 a N | Cada ticket lo atiende exactamente un empleado. |
| ticket - detalle_ticket | 1 a 1..N | Un ticket tiene al menos una línea. |
| servicio - detalle_ticket | 0..1 a N | Una línea es de un servicio **o** de un producto, nunca de ambos. |
| producto - detalle_ticket | 0..1 a N | Igual que la anterior. |
| detalle_ticket - uso_maquina | 1 a N | Un ciclo de autoservicio puede usar varias máquinas. |
| maquina - uso_maquina | 1 a N | Una máquina acumula muchos usos a lo largo del tiempo. |
| ticket - pago | 1 a N | Un ticket puede pagarse en varios abonos (anticipos). |

`detalle_ticket` resuelve la relación **muchos a muchos** entre `ticket` y `servicio`/`producto`.

---

## 5. Modelo relacional

(PK = llave primaria, FK = llave foránea, UQ = única)

| Tabla | Columnas |
|---|---|
| `cliente` | **id_cliente** (PK), nombre, telefono (UQ), correo, activo |
| `empleado` | **id_empleado** (PK), nombre, puesto, activo |
| `servicio` | **id_servicio** (PK), nombre, categoria, tipo_cobro, precio, activo |
| `producto` | **id_producto** (PK), nombre, precio, stock, stock_minimo, activo |
| `maquina` | **id_maquina** (PK), etiqueta (UQ), tipo, capacidad_kg, estado |
| `ticket` | **id_ticket** (PK), id_cliente (FK, NULL), id_empleado (FK), fecha, fecha_compromiso, estado |
| `detalle_ticket` | **id_detalle** (PK), id_ticket (FK), id_servicio (FK, NULL), id_producto (FK, NULL), cantidad, precio_unitario, descripcion, notas_cuidado |
| `uso_maquina` | **id_uso** (PK), id_detalle (FK), id_maquina (FK), inicio, fin (NULL) |
| `pago` | **id_pago** (PK), id_ticket (FK), monto, metodo, fecha |
| vista `v_total_ticket` | id_ticket, total = SUM(cantidad x precio_unitario) |

---

## 6. Decisiones de diseño

- **Catálogo flexible.** Lavado por kilo, ciclo de autoservicio y prenda de tintorería son un mismo concepto: un servicio con un precio y una forma de cobrar (`CICLO`, `KG` o `PIEZA`). Agregar uno nuevo no requiere cambiar la estructura.
- **Normalización (3FN).** Cada dato vive en un solo lugar: el precio actual en el catálogo y el nombre del cliente solo en `cliente`. Las listas de valores fijos (estados, categorías) usan `ENUM`.
- **`precio_unitario` congelado en `detalle_ticket`.** Parece repetir el precio del catálogo, pero es intencional: si mañana sube la tarifa, los tickets antiguos no cambian.
- **El total no se guarda, se calcula.** Guardar `total` crearía una dependencia que podría quedar inconsistente. La vista `v_total_ticket` lo calcula siempre desde las líneas.
- **Servicio o producto, nunca ambos.** Lo garantiza un `CHECK` en la base de datos (`chk_servicio_o_producto`) y también la API.
- **Integridad referencial.** Llaves foráneas en todas las relaciones, `UNIQUE` en el teléfono del cliente y en la etiqueta de la máquina, y `CHECK` para precios, cantidades y montos.
- **Borrado lógico.** Clientes, servicios, productos y empleados tienen `activo`. Se "desactivan" en lugar de borrarse para no perder el historial de tickets.
- **Transacciones.** `POST /tickets` crea el ticket, sus líneas, descuenta stock y asigna máquinas en una sola transacción (ACID): si algo falla, se deshace todo (`rollback`). Se usa `SELECT ... FOR UPDATE` para que dos ventas simultáneas no vendan el mismo stock ni usen la misma máquina.
- **Seguridad básica.** Todas las consultas están parametrizadas (`%s`), lo que evita la inyección SQL. La web escribe con `textContent`, no con `innerHTML`.
- **Zona horaria.** El contenedor usa `-06:00` (hora de México) para que el "corte del día" coincida con el día local.

---

## 7. API REST (CRUD)

Documentación y pruebas en http://localhost:8000/docs.

| Recurso | Endpoints |
|---|---|
| Servicios | `POST /servicios`, `GET /servicios` (`?buscar=`), `GET/PUT/DELETE /servicios/{id}` |
| Productos | `POST /productos`, `GET /productos` (`?buscar=`), `GET/PUT/DELETE /productos/{id}` |
| Clientes | `POST /clientes`, `GET /clientes` (`?buscar=`), `GET/PUT/DELETE /clientes/{id}` |
| Empleados | `POST /empleados`, `GET /empleados`, `GET/PUT/DELETE /empleados/{id}` |
| Máquinas | `POST /maquinas`, `GET /maquinas` (`?estado=`), `GET/PUT/DELETE /maquinas/{id}`, `POST /maquinas/{id}/liberar` |
| Tickets | `POST /tickets`, `GET /tickets` (`?estado=`), `GET /tickets/{id}`, `PUT /tickets/{id}/estado`, `POST /tickets/{id}/pagos` |
| Consultas | `GET /consultas/...` (ver sección 8) |

`DELETE` desactiva (borrado lógico) en servicios, productos, clientes y empleados. En máquinas elimina de verdad y responde `409` si la máquina ya tiene usos registrados.

### Ejemplo: crear un ticket

```bash
curl -X POST http://localhost:8000/tickets \
  -H "Content-Type: application/json" \
  -d '{
    "id_cliente": 1,
    "id_empleado": 1,
    "fecha_compromiso": "2026-12-20T18:00:00",
    "detalles": [
      {"id_servicio": 4, "cantidad": 4.5, "descripcion": "Ropa mixta"},
      {"id_servicio": 7, "cantidad": 1, "descripcion": "Traje gris", "notas_cuidado": "Mancha de café en solapa"},
      {"id_producto": 1, "cantidad": 1}
    ]
  }'
```

Los precios los pone el servidor leyendo el catálogo. Para un ciclo de autoservicio se puede enviar `"id_maquina"` y la máquina pasa a `EN_USO`. Luego se libera con `POST /maquinas/{id}/liberar`.

### Ejemplo: registrar un anticipo

```bash
curl -X POST http://localhost:8000/tickets/2/pagos \
  -H "Content-Type: application/json" \
  -d '{"monto": 50, "metodo": "EFECTIVO"}'
```

La API rechaza cobrar más que el saldo pendiente.

---

## 8. Las 10 consultas clave

Están en [`consultas.sql`](consultas.sql) y también disponibles como endpoints.

| # | Consulta | ¿Qué responde? | Endpoint | Conceptos de SQL |
|---|---|---|---|---|
| 1 | **Corte de caja del día** | ¿Cuánto se cobró hoy y con qué método de pago? | `GET /consultas/corte-caja` | GROUP BY, SUM, COUNT, filtro por rango de fechas |
| 2 | **Disponibilidad de maquinaria** | ¿Cuántas lavadoras y secadoras hay en cada estado y cuáles son? | `GET /consultas/disponibilidad-maquinas` | GROUP BY con dos columnas, GROUP_CONCAT |
| 3 | **Pedidos pendientes de entrega** | ¿Qué encargos y prendas de tintorería faltan por entregar y para cuándo? | `GET /consultas/pedidos-pendientes` | LEFT JOIN, COALESCE, IN, ORDER BY |
| 4 | **Pedidos vencidos** | ¿Qué pedidos ya pasaron su fecha compromiso y cuántas horas de retraso llevan? | `GET /consultas/pedidos-vencidos` | TIMESTAMPDIFF, NOW(), comparación de fechas |
| 5 | **Insumos con stock bajo** | ¿Qué productos están en o por debajo de su stock mínimo y cuánto falta? | `GET /consultas/stock-bajo` | comparación entre columnas, expresión calculada |
| 6 | **Consumo de insumos (más vendidos)** | ¿Qué insumos de mostrador se venden más y cuánto ingreso generan? | `GET /consultas/insumos-mas-vendidos` | JOIN de tres tablas, GROUP BY, SUM |
| 7 | **Detalle de un ticket con su total** | ¿Qué incluye un ticket, cuánto cuesta cada línea y cuál es el total? | `GET /consultas/detalle-ticket/{id_ticket}` | LEFT JOIN a dos catálogos, COALESCE, función de ventana SUM() OVER |
| 8 | **Historial de un cliente** | ¿Qué ha pedido un cliente y cuánto fue cada vez? | `GET /consultas/historial-cliente/{id_cliente}` | JOIN con una vista (v_total_ticket), ORDER BY fecha |
| 9 | **Ingresos por categoría de servicio** | ¿Cuánto dinero deja cada línea de negocio: autoservicio, encargo y tintorería? | `GET /consultas/ingresos-por-categoria` | GROUP BY, HAVING, COUNT(DISTINCT), SUM |
| 10 | **Tickets con saldo pendiente** | ¿Qué tickets todavía no están pagados por completo y cuánto se debe? | `GET /consultas/saldos-pendientes` | subconsulta en FROM, vista, LEFT JOIN, COALESCE |

### Resultados esperados con los datos de ejemplo

| Consulta | Debe mostrar |
|---|---|
| 1. Corte de caja | Efectivo $132.00 (1 pago) y Transferencia $100.00 (1 pago), los cobros de hoy |
| 2. Maquinaria | Lavadora: 2 disponibles (Lavadora 1 y 3) y 1 en uso (Lavadora 2). Secadora: 1 disponible (Secadora 1) y 1 en mantenimiento (Secadora 2) |
| 3. Pendientes | Tickets 5, 2, 3 y 6, en ese orden de fecha compromiso |
| 4. Vencidos | Ticket 5 (Jorge Hernández), con unas 3 horas de retraso |
| 5. Stock bajo | Suavizante (faltante 6) y Quitamanchas (faltante 2) |
| 6. Insumos más vendidos | Bolsa de lavandería (3), Jabón líquido (2), Suavizante (1) |
| 7. Detalle del ticket 3 | Edredón matrimonial $120.00 y Lavado por kilo 3 x $25.00; total $195.00 |
| 8. Historial del cliente 1 | Ticket 6 ($186.00) y ticket 1 ($162.50) |
| 9. Ingresos por categoría | Tintorería $525.00, Encargo $457.50, Autoservicio $110.00 |
| 10. Saldos pendientes | Ticket 5 ($240.00), ticket 6 ($186.00), ticket 2 ($185.00), ticket 3 ($95.00) |

---

## 9. Guion sugerido para la demostración

1. `docker compose up -d --build` y abrir http://localhost:8000/.
2. **Buscador:** escribir "traje" o "edredón" y ver la respuesta instantánea.
3. **Flexibilidad:** agregar un servicio nuevo desde la web (por ejemplo "Cortina") y verlo aparecer sin tocar la estructura.
4. En `/docs`, crear un ticket con `POST /tickets` y ver cómo se calcula el total.
5. Probar un error a propósito (stock insuficiente o un pago mayor al saldo) y mostrar que la transacción no deja nada a medias.
6. Correr algunas consultas de `consultas.sql` y explicarlas.

---

## 10. Tecnologías

MySQL 8.0 (InnoDB) · Python 3.12 · FastAPI · mysql-connector-python · Docker y Docker Compose · HTML, CSS y JavaScript sin dependencias.
