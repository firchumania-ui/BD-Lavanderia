"""
API REST de la Lavandería, Tintorería y Autoservicio  (FastAPI + MySQL).

Documentación interactiva:  http://localhost:8000/docs
Página web de mostrador:    http://localhost:8000/
"""
from contextlib import contextmanager
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from typing import Literal, Optional

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from mysql.connector.errors import IntegrityError
from pydantic import BaseModel, Field

from consultas import CONSULTAS
from database import get_conn

app = FastAPI(
    title="API Lavandería, Tintorería y Autoservicio",
    description="CRUD de catálogos, registro de tickets con transacción y 10 consultas clave.",
    version="1.0.0",
)

BASE = Path(__file__).parent
app.mount("/static", StaticFiles(directory=BASE / "static"), name="static")

Dinero = Decimal  # los importes siempre son Decimal (nunca float) para no perder centavos


# =====================================================================
#  Utilidades de acceso a la base de datos
# =====================================================================
def ejecutar(sql, params=(), uno=False, escribir=False, conflicto=None):
    """Ejecuta UNA sentencia con parámetros (%s) y devuelve filas o (lastrowid, rowcount)."""
    conn = get_conn()
    try:
        cur = conn.cursor(dictionary=True)
        try:
            cur.execute(sql, params)
        except IntegrityError:
            if conflicto:
                raise HTTPException(409, conflicto)
            raise
        if escribir:
            conn.commit()
            return cur.lastrowid, cur.rowcount
        return cur.fetchone() if uno else cur.fetchall()
    finally:
        conn.close()


@contextmanager
def transaccion():
    """Varias sentencias como una sola unidad: o se guardan todas (commit) o ninguna (rollback)."""
    conn = get_conn()
    try:
        cur = conn.cursor(dictionary=True)
        yield cur
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def o_404(fila, mensaje):
    if not fila:
        raise HTTPException(404, mensaje)
    return fila


# =====================================================================
#  Página web y salud
# =====================================================================
@app.get("/", include_in_schema=False)
def inicio():
    return FileResponse(BASE / "static" / "index.html")


@app.get("/salud", tags=["Sistema"])
def salud():
    """Comprueba que la API puede hablar con la base de datos."""
    ejecutar("SELECT 1 AS ok", uno=True)
    return {"api": "ok", "base_de_datos": "ok"}


# =====================================================================
#  SERVICIOS  (catálogo de lavado, encargo y tintorería)
# =====================================================================
class ServicioIn(BaseModel):
    nombre: str = Field(min_length=1, max_length=100)
    categoria: Literal["AUTOSERVICIO", "ENCARGO", "TINTORERIA"]
    tipo_cobro: Literal["CICLO", "KG", "PIEZA"]
    precio: Dinero = Field(ge=0, max_digits=10, decimal_places=2)
    activo: bool = True


@app.post("/servicios", status_code=201, tags=["Servicios"])
def crear_servicio(s: ServicioIn):
    nuevo_id, _ = ejecutar(
        "INSERT INTO servicio (nombre, categoria, tipo_cobro, precio, activo) "
        "VALUES (%s, %s, %s, %s, %s)",
        (s.nombre, s.categoria, s.tipo_cobro, s.precio, s.activo),
        escribir=True,
    )
    return {"id_servicio": nuevo_id, **s.model_dump()}


@app.get("/servicios", tags=["Servicios"])
def listar_servicios(buscar: Optional[str] = None):
    """Con ?buscar=traje filtra por nombre al instante."""
    if buscar:
        return ejecutar(
            "SELECT * FROM servicio WHERE activo = TRUE AND nombre LIKE %s ORDER BY categoria, nombre",
            (f"%{buscar}%",),
        )
    return ejecutar("SELECT * FROM servicio WHERE activo = TRUE ORDER BY categoria, nombre")


@app.get("/servicios/{id_servicio}", tags=["Servicios"])
def obtener_servicio(id_servicio: int):
    return o_404(
        ejecutar("SELECT * FROM servicio WHERE id_servicio = %s", (id_servicio,), uno=True),
        "Servicio no encontrado",
    )


@app.put("/servicios/{id_servicio}", tags=["Servicios"])
def actualizar_servicio(id_servicio: int, s: ServicioIn):
    _, filas = ejecutar(
        "UPDATE servicio SET nombre=%s, categoria=%s, tipo_cobro=%s, precio=%s, activo=%s "
        "WHERE id_servicio=%s",
        (s.nombre, s.categoria, s.tipo_cobro, s.precio, s.activo, id_servicio),
        escribir=True,
    )
    o_404(filas, "Servicio no encontrado")
    return {"id_servicio": id_servicio, **s.model_dump()}


@app.delete("/servicios/{id_servicio}", tags=["Servicios"])
def desactivar_servicio(id_servicio: int):
    """Borrado lógico: el servicio deja de aparecer, pero los tickets viejos conservan su historial."""
    _, filas = ejecutar(
        "UPDATE servicio SET activo = FALSE WHERE id_servicio = %s", (id_servicio,), escribir=True
    )
    o_404(filas, "Servicio no encontrado")
    return {"mensaje": "Servicio desactivado"}


# =====================================================================
#  PRODUCTOS  (insumos de venta en mostrador)
# =====================================================================
class ProductoIn(BaseModel):
    nombre: str = Field(min_length=1, max_length=100)
    precio: Dinero = Field(ge=0, max_digits=10, decimal_places=2)
    stock: int = Field(default=0, ge=0)
    stock_minimo: int = Field(default=5, ge=0)
    activo: bool = True


@app.post("/productos", status_code=201, tags=["Productos"])
def crear_producto(p: ProductoIn):
    nuevo_id, _ = ejecutar(
        "INSERT INTO producto (nombre, precio, stock, stock_minimo, activo) VALUES (%s, %s, %s, %s, %s)",
        (p.nombre, p.precio, p.stock, p.stock_minimo, p.activo),
        escribir=True,
    )
    return {"id_producto": nuevo_id, **p.model_dump()}


@app.get("/productos", tags=["Productos"])
def listar_productos(buscar: Optional[str] = None):
    if buscar:
        return ejecutar(
            "SELECT * FROM producto WHERE activo = TRUE AND nombre LIKE %s ORDER BY nombre",
            (f"%{buscar}%",),
        )
    return ejecutar("SELECT * FROM producto WHERE activo = TRUE ORDER BY nombre")


@app.get("/productos/{id_producto}", tags=["Productos"])
def obtener_producto(id_producto: int):
    return o_404(
        ejecutar("SELECT * FROM producto WHERE id_producto = %s", (id_producto,), uno=True),
        "Producto no encontrado",
    )


@app.put("/productos/{id_producto}", tags=["Productos"])
def actualizar_producto(id_producto: int, p: ProductoIn):
    _, filas = ejecutar(
        "UPDATE producto SET nombre=%s, precio=%s, stock=%s, stock_minimo=%s, activo=%s "
        "WHERE id_producto=%s",
        (p.nombre, p.precio, p.stock, p.stock_minimo, p.activo, id_producto),
        escribir=True,
    )
    o_404(filas, "Producto no encontrado")
    return {"id_producto": id_producto, **p.model_dump()}


@app.delete("/productos/{id_producto}", tags=["Productos"])
def desactivar_producto(id_producto: int):
    _, filas = ejecutar(
        "UPDATE producto SET activo = FALSE WHERE id_producto = %s", (id_producto,), escribir=True
    )
    o_404(filas, "Producto no encontrado")
    return {"mensaje": "Producto desactivado"}


# =====================================================================
#  CLIENTES
# =====================================================================
class ClienteIn(BaseModel):
    nombre: str = Field(min_length=1, max_length=100)
    telefono: Optional[str] = Field(default=None, max_length=15)
    correo: Optional[str] = Field(default=None, max_length=100)


MSG_TEL = "Ya existe un cliente con ese teléfono"


@app.post("/clientes", status_code=201, tags=["Clientes"])
def crear_cliente(c: ClienteIn):
    nuevo_id, _ = ejecutar(
        "INSERT INTO cliente (nombre, telefono, correo) VALUES (%s, %s, %s)",
        (c.nombre, c.telefono, c.correo),
        escribir=True,
        conflicto=MSG_TEL,
    )
    return {"id_cliente": nuevo_id, **c.model_dump()}


@app.get("/clientes", tags=["Clientes"])
def listar_clientes(buscar: Optional[str] = None):
    """Con ?buscar= filtra por nombre o teléfono."""
    if buscar:
        patron = f"%{buscar}%"
        return ejecutar(
            "SELECT * FROM cliente WHERE activo = TRUE AND (nombre LIKE %s OR telefono LIKE %s) "
            "ORDER BY nombre",
            (patron, patron),
        )
    return ejecutar("SELECT * FROM cliente WHERE activo = TRUE ORDER BY nombre")


@app.get("/clientes/{id_cliente}", tags=["Clientes"])
def obtener_cliente(id_cliente: int):
    return o_404(
        ejecutar("SELECT * FROM cliente WHERE id_cliente = %s", (id_cliente,), uno=True),
        "Cliente no encontrado",
    )


@app.put("/clientes/{id_cliente}", tags=["Clientes"])
def actualizar_cliente(id_cliente: int, c: ClienteIn):
    _, filas = ejecutar(
        "UPDATE cliente SET nombre=%s, telefono=%s, correo=%s WHERE id_cliente=%s",
        (c.nombre, c.telefono, c.correo, id_cliente),
        escribir=True,
        conflicto=MSG_TEL,
    )
    o_404(filas, "Cliente no encontrado")
    return {"id_cliente": id_cliente, **c.model_dump()}


@app.delete("/clientes/{id_cliente}", tags=["Clientes"])
def desactivar_cliente(id_cliente: int):
    _, filas = ejecutar(
        "UPDATE cliente SET activo = FALSE WHERE id_cliente = %s", (id_cliente,), escribir=True
    )
    o_404(filas, "Cliente no encontrado")
    return {"mensaje": "Cliente desactivado"}


# =====================================================================
#  EMPLEADOS
# =====================================================================
class EmpleadoIn(BaseModel):
    nombre: str = Field(min_length=1, max_length=100)
    puesto: Optional[str] = Field(default=None, max_length=50)


@app.post("/empleados", status_code=201, tags=["Empleados"])
def crear_empleado(e: EmpleadoIn):
    nuevo_id, _ = ejecutar(
        "INSERT INTO empleado (nombre, puesto) VALUES (%s, %s)", (e.nombre, e.puesto), escribir=True
    )
    return {"id_empleado": nuevo_id, **e.model_dump()}


@app.get("/empleados", tags=["Empleados"])
def listar_empleados():
    return ejecutar("SELECT * FROM empleado WHERE activo = TRUE ORDER BY nombre")


@app.get("/empleados/{id_empleado}", tags=["Empleados"])
def obtener_empleado(id_empleado: int):
    return o_404(
        ejecutar("SELECT * FROM empleado WHERE id_empleado = %s", (id_empleado,), uno=True),
        "Empleado no encontrado",
    )


@app.put("/empleados/{id_empleado}", tags=["Empleados"])
def actualizar_empleado(id_empleado: int, e: EmpleadoIn):
    _, filas = ejecutar(
        "UPDATE empleado SET nombre=%s, puesto=%s WHERE id_empleado=%s",
        (e.nombre, e.puesto, id_empleado),
        escribir=True,
    )
    o_404(filas, "Empleado no encontrado")
    return {"id_empleado": id_empleado, **e.model_dump()}


@app.delete("/empleados/{id_empleado}", tags=["Empleados"])
def desactivar_empleado(id_empleado: int):
    _, filas = ejecutar(
        "UPDATE empleado SET activo = FALSE WHERE id_empleado = %s", (id_empleado,), escribir=True
    )
    o_404(filas, "Empleado no encontrado")
    return {"mensaje": "Empleado desactivado"}


# =====================================================================
#  MÁQUINAS  (lavadoras y secadoras)
# =====================================================================
class MaquinaIn(BaseModel):
    etiqueta: str = Field(min_length=1, max_length=30)
    tipo: Literal["LAVADORA", "SECADORA"]
    capacidad_kg: Optional[Decimal] = Field(default=None, gt=0, max_digits=5, decimal_places=2)
    estado: Literal["DISPONIBLE", "EN_USO", "MANTENIMIENTO"] = "DISPONIBLE"


MSG_ETIQUETA = "Ya existe una máquina con esa etiqueta"


@app.post("/maquinas", status_code=201, tags=["Máquinas"])
def crear_maquina(m: MaquinaIn):
    nuevo_id, _ = ejecutar(
        "INSERT INTO maquina (etiqueta, tipo, capacidad_kg, estado) VALUES (%s, %s, %s, %s)",
        (m.etiqueta, m.tipo, m.capacidad_kg, m.estado),
        escribir=True,
        conflicto=MSG_ETIQUETA,
    )
    return {"id_maquina": nuevo_id, **m.model_dump()}


@app.get("/maquinas", tags=["Máquinas"])
def listar_maquinas(estado: Optional[Literal["DISPONIBLE", "EN_USO", "MANTENIMIENTO"]] = None):
    if estado:
        return ejecutar("SELECT * FROM maquina WHERE estado = %s ORDER BY etiqueta", (estado,))
    return ejecutar("SELECT * FROM maquina ORDER BY etiqueta")


@app.get("/maquinas/{id_maquina}", tags=["Máquinas"])
def obtener_maquina(id_maquina: int):
    return o_404(
        ejecutar("SELECT * FROM maquina WHERE id_maquina = %s", (id_maquina,), uno=True),
        "Máquina no encontrada",
    )


@app.put("/maquinas/{id_maquina}", tags=["Máquinas"])
def actualizar_maquina(id_maquina: int, m: MaquinaIn):
    _, filas = ejecutar(
        "UPDATE maquina SET etiqueta=%s, tipo=%s, capacidad_kg=%s, estado=%s WHERE id_maquina=%s",
        (m.etiqueta, m.tipo, m.capacidad_kg, m.estado, id_maquina),
        escribir=True,
        conflicto=MSG_ETIQUETA,
    )
    o_404(filas, "Máquina no encontrada")
    return {"id_maquina": id_maquina, **m.model_dump()}


@app.delete("/maquinas/{id_maquina}", tags=["Máquinas"])
def eliminar_maquina(id_maquina: int):
    _, filas = ejecutar(
        "DELETE FROM maquina WHERE id_maquina = %s",
        (id_maquina,),
        escribir=True,
        conflicto="La máquina tiene usos registrados; cámbiale el estado a MANTENIMIENTO",
    )
    o_404(filas, "Máquina no encontrada")
    return {"mensaje": "Máquina eliminada"}


@app.post("/maquinas/{id_maquina}/liberar", tags=["Máquinas"])
def liberar_maquina(id_maquina: int):
    """Termina el ciclo en curso: cierra el uso (fin = ahora) y deja la máquina DISPONIBLE."""
    with transaccion() as cur:
        cur.execute("SELECT estado FROM maquina WHERE id_maquina = %s FOR UPDATE", (id_maquina,))
        m = o_404(cur.fetchone(), "Máquina no encontrada")
        if m["estado"] != "EN_USO":
            raise HTTPException(409, "La máquina no está en uso")
        cur.execute(
            "UPDATE uso_maquina SET fin = NOW() WHERE id_maquina = %s AND fin IS NULL", (id_maquina,)
        )
        cur.execute("UPDATE maquina SET estado = 'DISPONIBLE' WHERE id_maquina = %s", (id_maquina,))
        return {"mensaje": "Máquina liberada"}


# =====================================================================
#  TICKETS  (alta con transacción, pagos y cambio de estado)
# =====================================================================
class DetalleIn(BaseModel):
    id_servicio: Optional[int] = None
    id_producto: Optional[int] = None
    cantidad: Decimal = Field(gt=0, max_digits=8, decimal_places=2)  # kg, piezas, ciclos o unidades
    descripcion: Optional[str] = Field(default=None, max_length=150)
    notas_cuidado: Optional[str] = Field(default=None, max_length=255)
    id_maquina: Optional[int] = None  # solo para ciclos de autoservicio


class TicketIn(BaseModel):
    id_cliente: Optional[int] = None  # None = venta de mostrador
    id_empleado: int
    fecha_compromiso: Optional[datetime] = None
    detalles: list[DetalleIn] = Field(min_length=1)


class PagoIn(BaseModel):
    monto: Dinero = Field(gt=0, max_digits=10, decimal_places=2)
    metodo: Literal["EFECTIVO", "TARJETA", "TRANSFERENCIA"]


class EstadoIn(BaseModel):
    estado: Literal["RECIBIDO", "EN_PROCESO", "LISTO", "ENTREGADO", "CANCELADO"]


@app.post("/tickets", status_code=201, tags=["Tickets"])
def crear_ticket(t: TicketIn):
    """
    Crea el ticket, sus líneas, descuenta stock y asigna máquinas en UNA transacción.
    El precio nunca lo manda el cliente: se lee del catálogo y se congela en precio_unitario.
    """
    try:
        with transaccion() as cur:
            cur.execute(
                "INSERT INTO ticket (id_cliente, id_empleado, fecha_compromiso) VALUES (%s, %s, %s)",
                (t.id_cliente, t.id_empleado, t.fecha_compromiso),
            )
            id_ticket = cur.lastrowid
            total = Decimal("0")

            for d in t.detalles:
                if (d.id_servicio is None) == (d.id_producto is None):
                    raise HTTPException(400, "Cada línea debe tener id_servicio o id_producto, no ambos")
                if d.id_producto is not None and d.id_maquina is not None:
                    raise HTTPException(400, "Las máquinas solo se asignan a servicios de autoservicio")

                if d.id_servicio is not None:
                    cur.execute(
                        "SELECT precio FROM servicio WHERE id_servicio = %s AND activo = TRUE",
                        (d.id_servicio,),
                    )
                    fila = o_404(cur.fetchone(), f"Servicio {d.id_servicio} no encontrado")
                else:
                    cur.execute(
                        "SELECT nombre, precio, stock FROM producto "
                        "WHERE id_producto = %s AND activo = TRUE FOR UPDATE",
                        (d.id_producto,),
                    )
                    fila = o_404(cur.fetchone(), f"Producto {d.id_producto} no encontrado")
                    if d.cantidad != d.cantidad.to_integral_value():
                        raise HTTPException(400, "Los productos se venden por unidades enteras")
                    unidades = int(d.cantidad)
                    if fila["stock"] < unidades:
                        raise HTTPException(400, f"Stock insuficiente de {fila['nombre']}")
                    cur.execute(
                        "UPDATE producto SET stock = stock - %s WHERE id_producto = %s",
                        (unidades, d.id_producto),
                    )

                precio = fila["precio"]
                cur.execute(
                    "INSERT INTO detalle_ticket "
                    "(id_ticket, id_servicio, id_producto, cantidad, precio_unitario, descripcion, notas_cuidado) "
                    "VALUES (%s, %s, %s, %s, %s, %s, %s)",
                    (id_ticket, d.id_servicio, d.id_producto, d.cantidad, precio,
                     d.descripcion, d.notas_cuidado),
                )
                id_detalle = cur.lastrowid

                if d.id_maquina is not None:
                    cur.execute(
                        "SELECT estado FROM maquina WHERE id_maquina = %s FOR UPDATE", (d.id_maquina,)
                    )
                    m = o_404(cur.fetchone(), f"Máquina {d.id_maquina} no encontrada")
                    if m["estado"] != "DISPONIBLE":
                        raise HTTPException(409, f"La máquina {d.id_maquina} no está disponible")
                    cur.execute(
                        "INSERT INTO uso_maquina (id_detalle, id_maquina, inicio) VALUES (%s, %s, NOW())",
                        (id_detalle, d.id_maquina),
                    )
                    cur.execute(
                        "UPDATE maquina SET estado = 'EN_USO' WHERE id_maquina = %s", (d.id_maquina,)
                    )

                total += precio * d.cantidad

            return {"id_ticket": id_ticket, "total": total.quantize(Decimal("0.01"))}
    except IntegrityError:
        raise HTTPException(400, "El cliente, el empleado, el servicio o el producto no existe")


@app.get("/tickets", tags=["Tickets"])
def listar_tickets(estado: Optional[Literal["RECIBIDO", "EN_PROCESO", "LISTO", "ENTREGADO", "CANCELADO"]] = None):
    sql = (
        "SELECT t.id_ticket, COALESCE(c.nombre, 'Mostrador') AS cliente, t.fecha, "
        "       t.fecha_compromiso, t.estado, COALESCE(vt.total, 0) AS total "
        "FROM ticket t "
        "LEFT JOIN cliente c ON c.id_cliente = t.id_cliente "
        "LEFT JOIN v_total_ticket vt ON vt.id_ticket = t.id_ticket "
    )
    if estado:
        return ejecutar(sql + "WHERE t.estado = %s ORDER BY t.fecha DESC LIMIT 100", (estado,))
    return ejecutar(sql + "ORDER BY t.fecha DESC LIMIT 100")


@app.get("/tickets/{id_ticket}", tags=["Tickets"])
def obtener_ticket(id_ticket: int):
    cabecera = o_404(
        ejecutar(
            "SELECT t.id_ticket, t.id_cliente, COALESCE(c.nombre, 'Mostrador') AS cliente, "
            "       e.nombre AS atendio, t.fecha, t.fecha_compromiso, t.estado "
            "FROM ticket t "
            "JOIN empleado e ON e.id_empleado = t.id_empleado "
            "LEFT JOIN cliente c ON c.id_cliente = t.id_cliente "
            "WHERE t.id_ticket = %s",
            (id_ticket,),
            uno=True,
        ),
        "Ticket no encontrado",
    )
    cabecera["detalles"] = ejecutar(CONSULTAS["detalle-ticket"]["sql"], (id_ticket,))
    cabecera["pagos"] = ejecutar(
        "SELECT id_pago, monto, metodo, fecha FROM pago WHERE id_ticket = %s ORDER BY fecha", (id_ticket,)
    )
    return cabecera


@app.put("/tickets/{id_ticket}/estado", tags=["Tickets"])
def cambiar_estado(id_ticket: int, e: EstadoIn):
    _, filas = ejecutar(
        "UPDATE ticket SET estado = %s WHERE id_ticket = %s", (e.estado, id_ticket), escribir=True
    )
    o_404(filas, "Ticket no encontrado")
    return {"id_ticket": id_ticket, "estado": e.estado}


@app.post("/tickets/{id_ticket}/pagos", status_code=201, tags=["Tickets"])
def registrar_pago(id_ticket: int, p: PagoIn):
    """Registra un pago o anticipo. No permite cobrar más que el saldo pendiente."""
    with transaccion() as cur:
        # Bloquea el ticket: dos pagos simultáneos no pueden pasarse del saldo
        cur.execute("SELECT estado FROM ticket WHERE id_ticket = %s FOR UPDATE", (id_ticket,))
        t = o_404(cur.fetchone(), "Ticket no encontrado")
        if t["estado"] == "CANCELADO":
            raise HTTPException(400, "El ticket está cancelado")
        cur.execute(
            "SELECT COALESCE(SUM(cantidad * precio_unitario), 0) AS total "
            "FROM detalle_ticket WHERE id_ticket = %s", (id_ticket,),
        )
        total = cur.fetchone()["total"]
        cur.execute("SELECT COALESCE(SUM(monto), 0) AS pagado FROM pago WHERE id_ticket = %s", (id_ticket,))
        pagado = cur.fetchone()["pagado"]
        saldo = total - pagado
        if p.monto > saldo:
            raise HTTPException(400, f"El monto excede el saldo pendiente (${saldo})")
        cur.execute(
            "INSERT INTO pago (id_ticket, monto, metodo) VALUES (%s, %s, %s)",
            (id_ticket, p.monto, p.metodo),
        )
        return {"id_pago": cur.lastrowid, "id_ticket": id_ticket, "saldo_restante": saldo - p.monto}


# =====================================================================
#  LAS 10 CONSULTAS CLAVE  (el SQL vive en consultas.py)
# =====================================================================
@app.get("/consultas/corte-caja", tags=["Consultas"])
def q1_corte_caja():
    """1. Corte de caja del día."""
    return ejecutar(CONSULTAS["corte-caja"]["sql"])


@app.get("/consultas/disponibilidad-maquinas", tags=["Consultas"])
def q2_disponibilidad_maquinas():
    """2. Disponibilidad de maquinaria."""
    return ejecutar(CONSULTAS["disponibilidad-maquinas"]["sql"])


@app.get("/consultas/pedidos-pendientes", tags=["Consultas"])
def q3_pedidos_pendientes():
    """3. Pedidos pendientes de entrega."""
    return ejecutar(CONSULTAS["pedidos-pendientes"]["sql"])


@app.get("/consultas/pedidos-vencidos", tags=["Consultas"])
def q4_pedidos_vencidos():
    """4. Pedidos vencidos."""
    return ejecutar(CONSULTAS["pedidos-vencidos"]["sql"])


@app.get("/consultas/stock-bajo", tags=["Consultas"])
def q5_stock_bajo():
    """5. Insumos con stock bajo."""
    return ejecutar(CONSULTAS["stock-bajo"]["sql"])


@app.get("/consultas/insumos-mas-vendidos", tags=["Consultas"])
def q6_insumos_mas_vendidos():
    """6. Consumo de insumos (más vendidos)."""
    return ejecutar(CONSULTAS["insumos-mas-vendidos"]["sql"])


@app.get("/consultas/detalle-ticket/{id_ticket}", tags=["Consultas"])
def q7_detalle_ticket(id_ticket: int):
    """7. Detalle de un ticket con su total."""
    filas = ejecutar(CONSULTAS["detalle-ticket"]["sql"], (id_ticket,))
    return o_404(filas, "Ticket no encontrado")


@app.get("/consultas/historial-cliente/{id_cliente}", tags=["Consultas"])
def q8_historial_cliente(id_cliente: int):
    """8. Historial de un cliente."""
    return ejecutar(CONSULTAS["historial-cliente"]["sql"], (id_cliente,))


@app.get("/consultas/ingresos-por-categoria", tags=["Consultas"])
def q9_ingresos_por_categoria():
    """9. Ingresos por categoría de servicio."""
    return ejecutar(CONSULTAS["ingresos-por-categoria"]["sql"])


@app.get("/consultas/saldos-pendientes", tags=["Consultas"])
def q10_saldos_pendientes():
    """10. Tickets con saldo pendiente."""
    return ejecutar(CONSULTAS["saldos-pendientes"]["sql"])
