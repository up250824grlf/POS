"""
Capa de Acceso a Datos, Reglas de Negocio ACID y Tokens de Diseño UI/UX
Sistema Integral POS-KDS y Control de Inventarios — «La Taquería Tradicional»
"""

import hashlib
import socket
from datetime import datetime
from decimal import Decimal
from typing import Optional, Dict, List, Any

import psycopg2
from psycopg2.extras import RealDictCursor

DB_CONFIG = {
    "host": "localhost",
    "port": 5432,
    "dbname": "pos_la_taqueria",
    "user": "postgres",
    "password": "17122025",
}

COLORS = {
    "bg_canvas": "#121212",
    "bg_panel": "#1C1C1E",
    "bg_card": "#1C1C1E",
    "bg_control": "#2C2C2E",
    "border": "#3A3A3C",
    "green": "#10B981",
    "green_dark": "#059669",
    "blue": "#3B82F6",
    "blue_dark": "#2563EB",
    "amber": "#F59E0B",
    "amber_dark": "#B45309",
    "red": "#EF4444",
    "red_dark": "#DC2626",
    "text_primary": "#F3F4F6",
    "text_secondary": "#A1A1AA",
    "text_muted": "#71717A",
}


def get_db_connection(autocommit: bool = True):
    try:
        conn = psycopg2.connect(**DB_CONFIG)
        conn.set_session(autocommit=autocommit)
        return conn
    except psycopg2.Error as e:
        print(f"[DB] Error al conectar a PostgreSQL: {e}")
        return None


def hash_pin(pin: str) -> str:
    return hashlib.sha256(pin.strip().encode("utf-8")).hexdigest()


def get_local_ip() -> str:
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "192.168.10.20"


def ensure_schema_and_seed() -> bool:
    """Completa de forma idempotente tablas, columnas y datos iniciales del Entregable 12."""
    conn = get_db_connection(autocommit=True)
    if conn is None:
        return False

    try:
        with conn.cursor() as cur:
            cur.execute("""
                CREATE TABLE IF NOT EXISTS public.rol (
                    id_rol SERIAL PRIMARY KEY,
                    nombre_rol VARCHAR(30),
                    descripcion VARCHAR(150)
                );
                CREATE TABLE IF NOT EXISTS public.usuario (
                    id_usuario SERIAL PRIMARY KEY,
                    id_rol INT REFERENCES public.rol(id_rol),
                    nombre_completo VARCHAR(100),
                    usuario VARCHAR(30),
                    contrasena_hash VARCHAR(255),
                    pin_seguridad VARCHAR(255),
                    activo BOOLEAN DEFAULT TRUE
                );
                CREATE TABLE IF NOT EXISTS public.turno_caja (
                    id_turno SERIAL PRIMARY KEY,
                    id_usuario INT REFERENCES public.usuario(id_usuario),
                    fecha_apertura TIMESTAMP DEFAULT NOW(),
                    fecha_cierre TIMESTAMP,
                    monto_inicial DECIMAL(10,2) DEFAULT 0,
                    monto_efectivo_declarado DECIMAL(10,2),
                    monto_sistema_calculado DECIMAL(10,2),
                    diferencia_arqueo DECIMAL(10,2),
                    estado VARCHAR(20) DEFAULT 'abierto'
                );
                CREATE TABLE IF NOT EXISTS public.mesa (
                    id_mesa SERIAL PRIMARY KEY,
                    numero_mesa VARCHAR(20),
                    capacidad_comensales INT DEFAULT 4,
                    estado_mesa VARCHAR(20) DEFAULT 'DISPONIBLE'
                );
                CREATE TABLE IF NOT EXISTS public.categoria (
                    id_categoria SERIAL PRIMARY KEY,
                    nombre_categoria VARCHAR(50),
                    descripcion VARCHAR(150)
                );
                CREATE TABLE IF NOT EXISTS public.estacion_kds (
                    id_estacion SERIAL PRIMARY KEY,
                    nombre_estacion VARCHAR(50),
                    ip_dispositivo VARCHAR(15)
                );
                CREATE TABLE IF NOT EXISTS public.producto (
                    id_producto SERIAL PRIMARY KEY,
                    id_categoria INT REFERENCES public.categoria(id_categoria),
                    nombre_producto VARCHAR(80),
                    descripcion VARCHAR(200),
                    precio_venta DECIMAL(8,2),
                    disponible BOOLEAN DEFAULT TRUE
                );
                CREATE TABLE IF NOT EXISTS public.orden (
                    id_orden SERIAL PRIMARY KEY,
                    id_mesa INT REFERENCES public.mesa(id_mesa),
                    id_usuario_mesero INT REFERENCES public.usuario(id_usuario),
                    id_turno INT REFERENCES public.turno_caja(id_turno),
                    fecha_hora_creacion TIMESTAMP DEFAULT NOW(),
                    fecha_hora_cierre TIMESTAMP,
                    total_orden DECIMAL(10,2) DEFAULT 0,
                    estado_orden VARCHAR(20) DEFAULT 'ABIERTA'
                );
                CREATE TABLE IF NOT EXISTS public.detalle_orden (
                    id_detalle_orden SERIAL PRIMARY KEY,
                    id_orden INT REFERENCES public.orden(id_orden) ON DELETE CASCADE,
                    id_producto INT REFERENCES public.producto(id_producto),
                    id_estacion_kds INT REFERENCES public.estacion_kds(id_estacion),
                    cantidad INT,
                    precio_unitario DECIMAL(8,2),
                    subtotal DECIMAL(10,2),
                    notas_modificadores VARCHAR(150),
                    estado_kds VARCHAR(20) DEFAULT 'PENDIENTE'
                );
                CREATE TABLE IF NOT EXISTS public.pago (
                    id_pago SERIAL PRIMARY KEY,
                    id_orden INT REFERENCES public.orden(id_orden),
                    id_turno INT REFERENCES public.turno_caja(id_turno),
                    metodo_pago VARCHAR(30),
                    monto_pagado DECIMAL(10,2),
                    monto_recibido DECIMAL(10,2),
                    cambio_devuelto DECIMAL(10,2) DEFAULT 0,
                    fecha_hora_pago TIMESTAMP DEFAULT NOW()
                );
                CREATE TABLE IF NOT EXISTS public.insumo (
                    id_insumo SERIAL PRIMARY KEY,
                    nombre_insumo VARCHAR(80),
                    unidad_medida VARCHAR(15),
                    stock_actual DECIMAL(10,3) DEFAULT 0,
                    stock_minimo DECIMAL(10,3) DEFAULT 0,
                    costo_promedio_unitario DECIMAL(10,2) DEFAULT 0
                );
                CREATE TABLE IF NOT EXISTS public.escandallo (
                    id_escandallo SERIAL PRIMARY KEY,
                    id_producto INT REFERENCES public.producto(id_producto) ON DELETE CASCADE,
                    id_insumo INT REFERENCES public.insumo(id_insumo) ON DELETE RESTRICT,
                    cantidad_consumo DECIMAL(10,3)
                );
                CREATE TABLE IF NOT EXISTS public.proveedor (
                    id_proveedor SERIAL PRIMARY KEY,
                    razon_social VARCHAR(100),
                    contacto_nombre VARCHAR(80),
                    telefono VARCHAR(20),
                    direccion VARCHAR(150)
                );
                CREATE TABLE IF NOT EXISTS public.compra (
                    id_compra SERIAL PRIMARY KEY,
                    id_proveedor INT REFERENCES public.proveedor(id_proveedor),
                    id_usuario_comprador INT REFERENCES public.usuario(id_usuario),
                    fecha_compra DATE DEFAULT CURRENT_DATE,
                    folio_nota VARCHAR(40),
                    monto_total_compra DECIMAL(10,2)
                );
                CREATE TABLE IF NOT EXISTS public.detalle_compra (
                    id_detalle_compra SERIAL PRIMARY KEY,
                    id_compra INT REFERENCES public.compra(id_compra) ON DELETE CASCADE,
                    id_insumo INT REFERENCES public.insumo(id_insumo) ON DELETE RESTRICT,
                    cantidad_comprada DECIMAL(10,3),
                    costo_unitario DECIMAL(10,2),
                    subtotal DECIMAL(10,2)
                );
                CREATE TABLE IF NOT EXISTS public.registro_merma (
                    id_merma SERIAL PRIMARY KEY,
                    id_insumo INT REFERENCES public.insumo(id_insumo),
                    id_usuario INT REFERENCES public.usuario(id_usuario),
                    id_autorizador INT,
                    cantidad_merma DECIMAL(10,3),
                    motivo VARCHAR(100),
                    fecha_hora TIMESTAMP DEFAULT NOW()
                );
                CREATE TABLE IF NOT EXISTS public.bitacora_auditoria (
                    id_evento SERIAL PRIMARY KEY,
                    fecha_hora TIMESTAMP DEFAULT NOW(),
                    id_usuario INT,
                    rol_usuario VARCHAR(30),
                    terminal_ip VARCHAR(45),
                    tipo_evento VARCHAR(50),
                    descripcion TEXT,
                    hash_anterior VARCHAR(64),
                    hash_registro VARCHAR(64)
                );
            """)

            cur.execute("ALTER TABLE public.producto ADD COLUMN IF NOT EXISTS id_estacion_kds INT DEFAULT 1;")
            cur.execute("ALTER TABLE public.detalle_orden ADD COLUMN IF NOT EXISTS fecha_creacion_item TIMESTAMP DEFAULT NOW();")
            cur.execute("ALTER TABLE public.pago ADD COLUMN IF NOT EXISTS propina DECIMAL(10,2) DEFAULT 0.00;")
            cur.execute("ALTER TABLE public.turno_caja ADD COLUMN IF NOT EXISTS nota_aclaratoria VARCHAR(255);")

            for rid, rname, rdesc in [
                (1, "Mesero", "Encargado de atender al cliente y captura de comandas móviles"),
                (2, "Cajero", "Administra apertura/cierre de turno, cobro mixto, tickets y arqueo ciego"),
                (3, "Administrador", "Dueño / Gerente: catálogo, escandallos, compras, dashboard y PIN maestro"),
                (4, "Cocina", "Taquero / Cocinero: operación de pantallas KDS y registro de mermas"),
            ]:
                cur.execute("SELECT 1 FROM public.rol WHERE id_rol = %s OR nombre_rol = %s", (rid, rname))
                if not cur.fetchone():
                    cur.execute("INSERT INTO public.rol (id_rol, nombre_rol, descripcion) VALUES (%s, %s, %s)", (rid, rname, rdesc))
            cur.execute("SELECT setval('public.rol_id_rol_seq', GREATEST((SELECT COALESCE(MAX(id_rol),1) FROM public.rol), 4), true);")

            for uid, rid, nom, usr, phash, act in [
                (1, 3, "Steven Hernández", "steven", hash_pin("0000"), True),
                (2, 1, "Luis", "LF", hash_pin("1234"), True),
                (3, 1, "Juan P.", "juanp", hash_pin("1111"), True),
                (4, 2, "Manuel O.", "manuelo", hash_pin("2222"), True),
                (5, 4, "Don Chema", "chema", hash_pin("3333"), True),
                (6, 4, "Toño", "tono", hash_pin("4444"), True),
            ]:
                cur.execute("SELECT 1 FROM public.usuario WHERE id_usuario = %s OR usuario = %s", (uid, usr))
                if not cur.fetchone():
                    cur.execute(
                        "INSERT INTO public.usuario (id_usuario, id_rol, nombre_completo, usuario, pin_seguridad, activo) VALUES (%s, %s, %s, %s, %s, %s)",
                        (uid, rid, nom, usr, phash, act),
                    )
            cur.execute("SELECT setval('public.usuario_id_usuario_seq', GREATEST((SELECT COALESCE(MAX(id_usuario),1) FROM public.usuario), 6), true);")

            cur.execute("SELECT id_turno FROM public.turno_caja WHERE LOWER(estado) = 'abierto' LIMIT 1")
            if not cur.fetchone():
                cur.execute("INSERT INTO public.turno_caja (id_usuario, fecha_apertura, monto_inicial, estado) VALUES (4, NOW(), 1500.00, 'abierto')")

            cur.execute("UPDATE public.mesa SET numero_mesa = 'Mesa 1' WHERE id_mesa = 1 AND numero_mesa = '1';")
            for mid, mnom, mcap, mest in [
                (1, "Mesa 1", 4, "DISPONIBLE"),
                (2, "Mesa 2", 4, "DISPONIBLE"),
                (3, "Mesa 3", 4, "DISPONIBLE"),
                (4, "Mesa 4", 6, "DISPONIBLE"),
                (5, "Barra", 4, "DISPONIBLE"),
                (6, "Para Llevar", 1, "DISPONIBLE"),
            ]:
                cur.execute("SELECT 1 FROM public.mesa WHERE id_mesa = %s", (mid,))
                if not cur.fetchone():
                    cur.execute("INSERT INTO public.mesa (id_mesa, numero_mesa, capacidad_comensales, estado_mesa) VALUES (%s, %s, %s, %s)", (mid, mnom, mcap, mest))
            cur.execute("SELECT setval('public.mesa_id_mesa_seq', GREATEST((SELECT COALESCE(MAX(id_mesa),1) FROM public.mesa), 6), true);")

            for cid, cnom, cdesc in [
                (1, "Pastor", "Tacos y cortes tradicionales del trompo al pastor"),
                (2, "Bistec", "Tacos y órdenes de bistec de res a la plancha"),
                (3, "Suadero", "Tacos tradicionales de suadero y vísceras"),
                (4, "Especialidades", "Gringas, volcanes, tortas y quesadillas"),
                (5, "Bebidas", "Refrescos de vidrio y bebidas frías"),
            ]:
                cur.execute("SELECT 1 FROM public.categoria WHERE id_categoria = %s", (cid,))
                if not cur.fetchone():
                    cur.execute("INSERT INTO public.categoria (id_categoria, nombre_categoria, descripcion) VALUES (%s, %s, %s)", (cid, cnom, cdesc))
            cur.execute("SELECT setval('public.categoria_id_categoria_seq', GREATEST((SELECT COALESCE(MAX(id_categoria),1) FROM public.categoria), 5), true);")

            for eid, enom, eip in [
                (1, "Trompo (Pastor)", "192.168.10.31"),
                (2, "Plancha", "192.168.10.32"),
                (3, "Barra (Bebidas)", "192.168.10.33"),
            ]:
                cur.execute("SELECT 1 FROM public.estacion_kds WHERE id_estacion = %s", (eid,))
                if not cur.fetchone():
                    cur.execute("INSERT INTO public.estacion_kds (id_estacion, nombre_estacion, ip_dispositivo) VALUES (%s, %s, %s)", (eid, enom, eip))
            cur.execute("SELECT setval('public.estacion_kds_id_estacion_seq', GREATEST((SELECT COALESCE(MAX(id_estacion),1) FROM public.estacion_kds), 3), true);")

            cur.execute("UPDATE public.producto SET id_categoria = 3, id_estacion_kds = 2 WHERE id_producto = 1 AND id_categoria IS NULL;")
            for pid, cid, eid, pnom, pdesc, pprec, pdisp in [
                (1, 3, 2, "Tacos de tripas", "Tacos ricos de tripa dorada a la plancha", 20.00, True),
                (2, 1, 1, "Taco al Pastor", "Taco tradicional de carne al pastor en tortilla taquera", 18.00, True),
                (3, 1, 1, "Taco Pastor doble tortilla", "Taco al pastor con copia de tortilla taquera", 20.00, True),
                (4, 4, 1, "Gringa Pastor", "Tortilla de harina con queso Oaxaca fundido y carne al pastor", 45.00, True),
                (5, 4, 1, "Volcán Pastor", "Tostada dorada con queso fundido y carne al pastor", 32.00, True),
                (6, 4, 1, "Torta Pastor", "Telera artesanal con carne al pastor, queso, aguacate y verdura", 55.00, True),
                (7, 4, 2, "Quesadilla Pastor", "Tortilla de harina grande con queso fundido y pastor", 42.00, True),
                (8, 4, 2, "Quesadilla Especial", "Quesadilla grande con doble queso y carne a elección", 55.00, True),
                (9, 2, 2, "Taco de Bistec", "Taco de bistec de res picado a la plancha", 25.00, True),
                (10, 3, 2, "Taco de Suadero", "Taco tradicional de suadero suave a la plancha", 18.00, True),
                (11, 5, 3, "Refresco Vidrio", "Refresco embotellado de vidrio 355 ml bien frío", 25.00, True),
                (12, 5, 3, "Coca Cola Vidrio", "Coca-Cola presentación vidrio 355 ml", 30.00, True),
            ]:
                cur.execute("SELECT 1 FROM public.producto WHERE id_producto = %s", (pid,))
                if not cur.fetchone():
                    cur.execute(
                        "INSERT INTO public.producto (id_producto, id_categoria, id_estacion_kds, nombre_producto, descripcion, precio_venta, disponible) VALUES (%s, %s, %s, %s, %s, %s, %s)",
                        (pid, cid, eid, pnom, pdesc, pprec, pdisp),
                    )
            cur.execute("SELECT setval('public.producto_id_producto_seq', GREATEST((SELECT COALESCE(MAX(id_producto),1) FROM public.producto), 12), true);")

            for iid, inom, iuni, istk, imin, icost in [
                (1, "Carne al Pastor Marinada", "kg", 25.000, 5.000, 128.40),
                (2, "Bistec de Res", "kg", 15.000, 3.000, 165.00),
                (3, "Suadero de Res", "kg", 12.000, 3.000, 145.00),
                (4, "Tripa de Res", "kg", 8.000, 2.000, 135.00),
                (5, "Tortilla Taquera", "pza", 800.000, 150.000, 0.85),
                (6, "Tortilla de Harina", "pza", 150.000, 30.000, 2.50),
                (7, "Queso Oaxaca", "kg", 8.000, 2.000, 140.00),
                (8, "Cebolla y Cilantro Picado", "kg", 6.000, 2.000, 28.00),
                (9, "Piña Fresca", "kg", 5.000, 1.500, 25.00),
                (10, "Pan Telera", "pza", 40.000, 10.000, 4.50),
                (11, "Refresco Vidrio 355ml", "pza", 96.000, 12.000, 11.50),
                (12, "Coca Cola Vidrio 355ml", "pza", 72.000, 12.000, 13.00),
            ]:
                cur.execute("SELECT 1 FROM public.insumo WHERE id_insumo = %s", (iid,))
                if not cur.fetchone():
                    cur.execute(
                        "INSERT INTO public.insumo (id_insumo, nombre_insumo, unidad_medida, stock_actual, stock_minimo, costo_promedio_unitario) VALUES (%s, %s, %s, %s, %s, %s)",
                        (iid, inom, iuni, istk, imin, icost),
                    )
            cur.execute("SELECT setval('public.insumo_id_insumo_seq', GREATEST((SELECT COALESCE(MAX(id_insumo),1) FROM public.insumo), 12), true);")

            cur.execute("SELECT COUNT(*) FROM public.escandallo")
            if cur.fetchone()[0] == 0:
                cur.executemany(
                    "INSERT INTO public.escandallo (id_producto, id_insumo, cantidad_consumo) VALUES (%s, %s, %s)",
                    [
                        (1, 4, 0.045), (1, 5, 1.000), (1, 8, 0.010),
                        (2, 1, 0.045), (2, 5, 1.000), (2, 8, 0.010), (2, 9, 0.008),
                        (3, 1, 0.045), (3, 5, 2.000), (3, 8, 0.010), (3, 9, 0.008),
                        (4, 1, 0.090), (4, 6, 2.000), (4, 7, 0.060), (4, 9, 0.015),
                        (5, 1, 0.070), (5, 5, 1.000), (5, 7, 0.045),
                        (6, 1, 0.110), (6, 10, 1.000), (6, 7, 0.040), (6, 8, 0.015),
                        (7, 1, 0.080), (7, 6, 1.000), (7, 7, 0.060),
                        (8, 2, 0.090), (8, 6, 1.000), (8, 7, 0.080),
                        (9, 2, 0.045), (9, 5, 1.000), (9, 8, 0.010),
                        (10, 3, 0.045), (10, 5, 1.000), (10, 8, 0.010),
                        (11, 11, 1.000),
                        (12, 12, 1.000),
                    ],
                )

            for prid, prnom, prcon, prtel, prdir in [
                (1, "Carnicería San Marcos S.A.", "Ing. Héctor Vargas", "449-912-3456", "Av. Convención Norte #412, Aguascalientes, Ags."),
                (2, "Tortillería El Sol", "Sra. Martha Delgado", "449-987-6543", "Calle Libertad #118, Zona Centro, Aguascalientes, Ags."),
                (3, "Distribuidora de Bebidas del Centro", "Lic. Carlos Méndez", "449-555-0192", "Blvd. a Zacatecas Km 4.5, Aguascalientes, Ags."),
            ]:
                cur.execute("SELECT 1 FROM public.proveedor WHERE id_proveedor = %s", (prid,))
                if not cur.fetchone():
                    cur.execute(
                        "INSERT INTO public.proveedor (id_proveedor, razon_social, contacto_nombre, telefono, direccion) VALUES (%s, %s, %s, %s, %s)",
                        (prid, prnom, prcon, prtel, prdir),
                    )
            cur.execute("SELECT setval('public.proveedor_id_proveedor_seq', GREATEST((SELECT COALESCE(MAX(id_proveedor),1) FROM public.proveedor), 3), true);")

            cur.execute("SELECT COUNT(*) FROM public.bitacora_auditoria")
            if cur.fetchone()[0] == 0:
                prev = "0" * 64
                h = hashlib.sha256(f"{prev}|INICIALIZACION_SISTEMA|pos_la_taqueria".encode()).hexdigest()
                cur.execute(
                    """
                    INSERT INTO public.bitacora_auditoria (id_usuario, rol_usuario, terminal_ip, tipo_evento, descripcion, hash_anterior, hash_registro)
                    VALUES (1, 'Administrador', %s, 'INICIALIZACION_SISTEMA', 'Inicialización automática de BD local LAN pos_la_taqueria', %s, %s)
                    """,
                    (get_local_ip(), prev, h),
                )
        return True
    except psycopg2.Error as e:
        print(f"[DB] Error en ensure_schema_and_seed: {e}")
        return False
    finally:
        conn.close()


def registrar_auditoria(tipo_evento: str, descripcion: str, id_usuario: Optional[int] = None, rol_usuario: str = "Sistema", cur=None) -> Optional[str]:
    own_conn = None
    if cur is None:
        own_conn = get_db_connection(autocommit=True)
        if own_conn is None:
            return None
        cur = own_conn.cursor()

    try:
        cur.execute("SELECT hash_registro FROM public.bitacora_auditoria ORDER BY id_evento DESC LIMIT 1")
        row = cur.fetchone()
        hash_anterior = row[0] if row else ("0" * 64)
        ip = get_local_ip()
        ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")
        payload = f"{hash_anterior}|{ts}|{id_usuario}|{rol_usuario}|{ip}|{tipo_evento}|{descripcion}"
        hash_registro = hashlib.sha256(payload.encode("utf-8")).hexdigest()

        cur.execute(
            """
            INSERT INTO public.bitacora_auditoria
                (fecha_hora, id_usuario, rol_usuario, terminal_ip, tipo_evento, descripcion, hash_anterior, hash_registro)
            VALUES (NOW(), %s, %s, %s, %s, %s, %s, %s)
            """,
            (id_usuario, rol_usuario, ip, tipo_evento, descripcion, hash_anterior, hash_registro),
        )
        return hash_registro
    except psycopg2.Error as e:
        print(f"[Auditoría] Error: {e}")
        return None
    finally:
        if own_conn:
            own_conn.close()


def verificar_pin_administrador(pin: str) -> Optional[Dict[str, Any]]:
    if not pin or len(pin) != 4 or not pin.isdigit():
        return None
    conn = get_db_connection()
    if not conn:
        return None
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(
                """
                SELECT u.id_usuario, u.nombre_completo, u.usuario, r.nombre_rol
                FROM public.usuario u
                JOIN public.rol r ON u.id_rol = r.id_rol
                WHERE u.pin_seguridad = %s AND u.activo = TRUE AND LOWER(r.nombre_rol) = 'administrador'
                LIMIT 1
                """,
                (hash_pin(pin),),
            )
            row = cur.fetchone()
            return dict(row) if row else None
    finally:
        conn.close()


def get_usuario_info(user_id: Optional[int]) -> Dict[str, Any]:
    default_user = {"id_usuario": 2, "nombre_completo": "Luis", "usuario": "LF", "nombre_rol": "Mesero"}
    if not user_id:
        return default_user
    conn = get_db_connection()
    if not conn:
        return default_user
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(
                """
                SELECT u.id_usuario, u.nombre_completo, u.usuario, COALESCE(r.nombre_rol, 'Mesero') AS nombre_rol
                FROM public.usuario u
                LEFT JOIN public.rol r ON u.id_rol = r.id_rol
                WHERE u.id_usuario = %s
                """,
                (user_id,),
            )
            row = cur.fetchone()
            return dict(row) if row else default_user
    finally:
        conn.close()


def get_turno_activo() -> int:
    conn = get_db_connection()
    if not conn:
        return 1
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT id_turno FROM public.turno_caja WHERE LOWER(estado) = 'abierto' ORDER BY id_turno DESC LIMIT 1")
            row = cur.fetchone()
            if row:
                return row[0]
            cur.execute("INSERT INTO public.turno_caja (id_usuario, fecha_apertura, monto_inicial, estado) VALUES (4, NOW(), 1500.00, 'abierto') RETURNING id_turno")
            return cur.fetchone()[0]
    finally:
        conn.close()


def descontar_inventario_por_escandallo(cur, id_orden: int) -> List[str]:
    """Descuenta materias primas según ESCANDALLO + regla de Copia de Tortilla (CU-09)."""
    cur.execute(
        """
        SELECT d.id_producto, d.cantidad, COALESCE(d.notas_modificadores, '') AS notas
        FROM public.detalle_orden d
        WHERE d.id_orden = %s AND COALESCE(d.estado_kds, 'PENDIENTE') <> 'CANCELADO'
        """,
        (id_orden,),
    )
    items = cur.fetchall()
    for id_prod, cant, notas in items:
        cur.execute("SELECT id_insumo, cantidad_consumo FROM public.escandallo WHERE id_producto = %s", (id_prod,))
        for id_insumo, consumo_unit in cur.fetchall():
            descuento = Decimal(str(consumo_unit)) * Decimal(str(cant))
            cur.execute("UPDATE public.insumo SET stock_actual = stock_actual - %s WHERE id_insumo = %s", (descuento, id_insumo))
        if "copia tortilla" in notas.lower() or "doble tortilla" in notas.lower():
            cur.execute("UPDATE public.insumo SET stock_actual = stock_actual - %s WHERE id_insumo = 5", (Decimal(str(cant)),))

    cur.execute("SELECT nombre_insumo, stock_actual, stock_minimo, unidad_medida FROM public.insumo WHERE stock_actual <= stock_minimo ORDER BY stock_actual ASC")
    return [f"{n}: {float(s):.3f} {u} (mín {float(m):.3f})" for n, s, m, u in cur.fetchall()]


def get_insumos_criticos() -> List[Dict[str, Any]]:
    conn = get_db_connection()
    if not conn:
        return []
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute("SELECT id_insumo, nombre_insumo, unidad_medida, stock_actual, stock_minimo FROM public.insumo WHERE stock_actual <= stock_minimo ORDER BY stock_actual ASC")
            return [dict(r) for r in cur.fetchall()]
    finally:
        conn.close()