"""
Formulario F-02: Comanda Móvil — Registro de Pedido y Modificadores Obligatorios
CU-03 / RF03 — Sistema Integral POS «La Taquería Tradicional»
"""

import os
import sys
import customtkinter as ctk
from tkinter import messagebox
import psycopg2
from psycopg2.extras import RealDictCursor

CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
SRC_DIR = os.path.dirname(CURRENT_DIR)
if SRC_DIR not in sys.path:
    sys.path.insert(0, SRC_DIR)

from db import COLORS, get_db_connection, get_turno_activo, registrar_auditoria
from gui.modals import ModificadoresModal, PinAdminModal


class ComandaMovilFrame(ctk.CTkFrame):
    def __init__(self, master, mesa_id=None, db_mesa_id=None, user_info=None, **kwargs):
        super().__init__(master, fg_color=COLORS["bg_canvas"], **kwargs)
        self.mesa_nombre = mesa_id if mesa_id else "Mesa 1"
        self.db_mesa_id = db_mesa_id if db_mesa_id else 1
        self.user_info = user_info or {"id_usuario": 2, "nombre_completo": "Luis", "nombre_rol": "Mesero"}

        self.categoria_activa_id = None
        self.cat_buttons = {}
        self.mesas_map = {}
        self.orden_actual = []
        self.items_enviados = []

        self._build_ui()
        self._cargar_mesas_selector()
        self._cargar_categorias_bd()

    def _build_ui(self):
        # Cabecera con selector rápido de mesa
        header = ctk.CTkFrame(self, fg_color="transparent", height=54)
        header.pack(fill="x", padx=28, pady=(18, 8))

        self.lbl_titulo = ctk.CTkLabel(
            header,
            text=f"Comanda Móvil — {self.mesa_nombre}",
            font=("Segoe UI", 24, "bold"),
            text_color=COLORS["text_primary"],
        )
        self.lbl_titulo.pack(side="left")

        sel_frame = ctk.CTkFrame(header, fg_color=COLORS["bg_panel"], corner_radius=10)
        sel_frame.pack(side="right")
        ctk.CTkLabel(sel_frame, text="Ubicación activa:", font=("Segoe UI", 12, "bold"), text_color=COLORS["text_secondary"]).pack(side="left", padx=(12, 8), pady=8)
        self.combo_mesa = ctk.CTkComboBox(sel_frame, values=[self.mesa_nombre], state="readonly", width=160, height=34, command=self._on_cambiar_mesa)
        self.combo_mesa.pack(side="left", padx=(0, 12), pady=6)

        content = ctk.CTkFrame(self, fg_color="transparent")
        content.pack(fill="both", expand=True, padx=20, pady=8)

        # --- COLUMNA 1: Categorías + Acceso Rápido Bebidas (Feedback Prototipo 1) ---
        cat_frame = ctk.CTkFrame(content, fg_color=COLORS["bg_panel"], width=185, corner_radius=12)
        cat_frame.pack(side="left", fill="y", padx=(0, 14))
        cat_frame.pack_propagate(False)

        ctk.CTkLabel(cat_frame, text="Categorías", font=("Segoe UI", 15, "bold"), text_color=COLORS["amber"]).pack(pady=(16, 10))
        self.cat_list_container = ctk.CTkFrame(cat_frame, fg_color="transparent")
        self.cat_list_container.pack(fill="both", expand=True, padx=10)

        ctk.CTkButton(
            cat_frame,
            text="🥤 Acceso Bebidas",
            fg_color=COLORS["blue"],
            hover_color=COLORS["blue_dark"],
            height=48,
            corner_radius=8,
            font=("Segoe UI", 13, "bold"),
            command=lambda: self._filtrar_categoria(5),
        ).pack(side="bottom", fill="x", padx=10, pady=14)

        # --- COLUMNA 2: Catálogo de Platillos ---
        catalog_container = ctk.CTkFrame(content, fg_color="transparent")
        catalog_container.pack(side="left", fill="both", expand=True)

        ctk.CTkLabel(
            catalog_container,
            text="Seleccione Platillos (Toque para configurar modificadores)",
            font=("Segoe UI", 16, "bold"),
            text_color=COLORS["text_primary"],
        ).pack(anchor="w", pady=(0, 10))

        self.grid_productos = ctk.CTkScrollableFrame(catalog_container, fg_color="transparent")
        self.grid_productos.pack(fill="both", expand=True)

        # --- COLUMNA 3: Resumen de Cuenta y Envío a Cocina ---
        resumen_frame = ctk.CTkFrame(content, fg_color=COLORS["bg_panel"], width=360, corner_radius=12)
        resumen_frame.pack(side="right", fill="y", padx=(14, 0))
        resumen_frame.pack_propagate(False)

        ctk.CTkLabel(
            resumen_frame,
            text="Resumen de Comanda",
            font=("Segoe UI", 18, "bold"),
            text_color=COLORS["text_primary"],
        ).pack(anchor="w", padx=18, pady=(16, 6))

        self.lista_orden_frame = ctk.CTkScrollableFrame(resumen_frame, fg_color="transparent")
        self.lista_orden_frame.pack(fill="both", expand=True, padx=10, pady=6)

        footer_frame = ctk.CTkFrame(resumen_frame, fg_color="transparent")
        footer_frame.pack(fill="x", side="bottom", padx=18, pady=(6, 16))

        tot_row = ctk.CTkFrame(footer_frame, fg_color="transparent")
        tot_row.pack(fill="x", pady=(4, 10))
        ctk.CTkLabel(tot_row, text="Total Cuenta:", font=("Segoe UI", 14), text_color=COLORS["text_secondary"]).pack(side="left")
        self.lbl_total = ctk.CTkLabel(tot_row, text="$0.00 MXN", font=("Consolas", 19, "bold"), text_color=COLORS["amber"])
        self.lbl_total.pack(side="right")

        ctk.CTkButton(
            footer_frame,
            text="ENVIAR A COCINA (KDS)",
            fg_color=COLORS["amber"],
            hover_color=COLORS["amber_dark"],
            text_color="#121212",
            font=("Segoe UI", 15, "bold"),
            height=50,
            corner_radius=8,
            command=self._guardar_orden_en_bd,
        ).pack(fill="x", pady=(0, 8))

        ctk.CTkButton(
            footer_frame,
            text="SOLICITAR PRE-CUENTA",
            fg_color=COLORS["blue"],
            hover_color=COLORS["blue_dark"],
            text_color="#FFFFFF",
            font=("Segoe UI", 13, "bold"),
            height=42,
            corner_radius=8,
            command=self._solicitar_precuenta,
        ).pack(fill="x")

    def _cargar_mesas_selector(self):
        conn = get_db_connection()
        if not conn:
            return
        try:
            with conn.cursor() as cur:
                cur.execute("SELECT id_mesa, numero_mesa FROM public.mesa ORDER BY id_mesa")
                rows = cur.fetchall()
                self.mesas_map = {nom: mid for mid, nom in rows}
                if rows:
                    self.combo_mesa.configure(values=[r[1] for r in rows])
                    if self.mesa_nombre in self.mesas_map:
                        self.db_mesa_id = self.mesas_map[self.mesa_nombre]
                        self.combo_mesa.set(self.mesa_nombre)
                    else:
                        self.db_mesa_id, self.mesa_nombre = rows[0]
                        self.combo_mesa.set(self.mesa_nombre)
                        self.lbl_titulo.configure(text=f"Comanda Móvil — {self.mesa_nombre}")
        finally:
            conn.close()
        self._cargar_cuenta_abierta_mesa()

    def _on_cambiar_mesa(self, nombre_sel: str):
        if nombre_sel in self.mesas_map:
            self.mesa_nombre = nombre_sel
            self.db_mesa_id = self.mesas_map[nombre_sel]
            self.lbl_titulo.configure(text=f"Comanda Móvil — {self.mesa_nombre}")
            self.orden_actual.clear()
            self._cargar_cuenta_abierta_mesa()

    def _cargar_categorias_bd(self):
        conn = get_db_connection()
        if not conn:
            return
        for w in self.cat_list_container.winfo_children():
            w.destroy()
        self.cat_buttons.clear()

        try:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute("SELECT id_categoria, nombre_categoria FROM public.categoria ORDER BY id_categoria")
                cats = cur.fetchall()

            btn_all = ctk.CTkButton(
                self.cat_list_container,
                text="Todos",
                fg_color=COLORS["amber_dark"],
                hover_color=COLORS["amber"],
                corner_radius=8,
                height=44,
                font=("Segoe UI", 13, "bold"),
                anchor="w",
                command=lambda: self._filtrar_categoria(None),
            )
            btn_all.pack(fill="x", pady=4)
            self.cat_buttons[None] = btn_all

            for c in cats:
                cid = c["id_categoria"]
                btn = ctk.CTkButton(
                    self.cat_list_container,
                    text=c["nombre_categoria"],
                    fg_color="transparent",
                    hover_color=COLORS["amber"],
                    corner_radius=8,
                    height=44,
                    font=("Segoe UI", 13, "bold"),
                    anchor="w",
                    command=lambda x=cid: self._filtrar_categoria(x),
                )
                btn.pack(fill="x", pady=4)
                self.cat_buttons[cid] = btn
        finally:
            conn.close()

        self._filtrar_categoria(None)

    def _filtrar_categoria(self, id_categoria):
        self.categoria_activa_id = id_categoria
        for cid, btn in self.cat_buttons.items():
            btn.configure(fg_color=COLORS["amber_dark"] if cid == id_categoria else "transparent")
        self._cargar_productos_bd()

    def _cargar_productos_bd(self):
        conn = get_db_connection()
        if not conn:
            return
        for w in self.grid_productos.winfo_children():
            w.destroy()

        try:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                sql = """
                    SELECT
                        p.id_producto, p.id_categoria, p.id_estacion_kds,
                        p.nombre_producto, p.precio_venta, p.disponible,
                        COALESCE(MIN(i.stock_actual), 999) AS min_stock,
                        BOOL_OR(i.stock_actual <= i.stock_minimo) AS alerta_stock
                    FROM public.producto p
                    LEFT JOIN public.escandallo e ON p.id_producto = e.id_producto
                    LEFT JOIN public.insumo i ON e.id_insumo = i.id_insumo
                    WHERE p.disponible = TRUE
                """
                params = []
                if self.categoria_activa_id is not None:
                    sql += " AND p.id_categoria = %s"
                    params.append(self.categoria_activa_id)
                sql += " GROUP BY p.id_producto ORDER BY p.id_producto;"
                cur.execute(sql, params)
                productos = cur.fetchall()

            row, col = 0, 0
            for prod in productos:
                agotado = float(prod["min_stock"]) <= 0
                borde = COLORS["red"] if agotado else (COLORS["amber"] if prod["alerta_stock"] else COLORS["border"])

                card = ctk.CTkFrame(
                    self.grid_productos,
                    fg_color=COLORS["bg_card"],
                    corner_radius=12,
                    height=126,
                    border_width=2 if (agotado or prod["alerta_stock"]) else 1,
                    border_color=borde,
                )
                card.grid(row=row, column=col, padx=8, pady=8, sticky="nsew")
                card.pack_propagate(False)
                self.grid_productos.grid_columnconfigure(col, weight=1)

                ctk.CTkLabel(
                    card,
                    text=prod["nombre_producto"],
                    font=("Segoe UI", 14, "bold"),
                    text_color=COLORS["text_primary"],
                    wraplength=170,
                ).pack(anchor="nw", padx=12, pady=(10, 2))

                price_row = ctk.CTkFrame(card, fg_color="transparent")
                price_row.pack(fill="x", padx=12)
                ctk.CTkLabel(
                    price_row,
                    text=f"${float(prod['precio_venta']):.2f} MXN",
                    font=("Consolas", 13, "bold"),
                    text_color=COLORS["amber"],
                ).pack(side="left")

                if agotado:
                    ctk.CTkLabel(price_row, text="AGOTADO", font=("Segoe UI", 10, "bold"), text_color=COLORS["red"]).pack(side="right")
                elif prod["alerta_stock"]:
                    ctk.CTkLabel(price_row, text="STOCK BAJO", font=("Segoe UI", 10, "bold"), text_color=COLORS["amber"]).pack(side="right")

                btn_txt = "SIN EXISTENCIA" if agotado else "+ Agregar"
                ctk.CTkButton(
                    card,
                    text=btn_txt,
                    fg_color="#3A3A3C" if not agotado else "#262626",
                    hover_color=COLORS["amber"] if not agotado else "#262626",
                    state="disabled" if agotado else "normal",
                    height=32,
                    corner_radius=6,
                    font=("Segoe UI", 12, "bold"),
                    command=lambda p=prod: self._abrir_modal_modificadores(p),
                ).pack(side="bottom", fill="x", padx=12, pady=8)

                col += 1
                if col > 1:
                    col = 0
                    row += 1
        finally:
            conn.close()

    def _abrir_modal_modificadores(self, producto):
        ModificadoresModal(
            self,
            producto,
            on_confirm=lambda cant, mods: self._agregar_item_local(producto, cant, mods),
        )

    def _agregar_item_local(self, producto, cantidad: int, modificadores: str):
        self.orden_actual.append({
            "id_producto": producto["id_producto"],
            "id_estacion_kds": producto.get("id_estacion_kds") or 1,
            "nombre": producto["nombre_producto"],
            "precio": float(producto["precio_venta"]),
            "cantidad": cantidad,
            "modificadores": modificadores,
        })
        self._actualizar_resumen_visual()

    def _quitar_item_local(self, idx: int):
        if 0 <= idx < len(self.orden_actual):
            self.orden_actual.pop(idx)
            self._actualizar_resumen_visual()

    def _cargar_cuenta_abierta_mesa(self):
        self.items_enviados.clear()
        conn = get_db_connection()
        if not conn:
            self._actualizar_resumen_visual()
            return
        try:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute(
                    """
                    SELECT d.id_detalle_orden, d.id_orden, p.nombre_producto, d.cantidad,
                           d.precio_unitario, d.subtotal, d.notas_modificadores, d.estado_kds
                    FROM public.detalle_orden d
                    JOIN public.orden o ON d.id_orden = o.id_orden
                    JOIN public.producto p ON d.id_producto = p.id_producto
                    WHERE o.id_mesa = %s AND o.estado_orden = 'ABIERTA'
                      AND COALESCE(d.estado_kds, 'PENDIENTE') <> 'CANCELADO'
                    ORDER BY d.id_detalle_orden
                    """,
                    (self.db_mesa_id,),
                )
                self.items_enviados = [dict(r) for r in cur.fetchall()]
        finally:
            conn.close()
        self._actualizar_resumen_visual()

    def _cancelar_item_enviado(self, item_bd: dict):
        def ejecutar_cancelacion(admin_info: dict, motivo: str):
            conn = get_db_connection(autocommit=False)
            if not conn:
                return
            try:
                with conn.cursor() as cur:
                    cur.execute(
                        "UPDATE public.detalle_orden SET estado_kds = 'CANCELADO' WHERE id_detalle_orden = %s",
                        (item_bd["id_detalle_orden"],),
                    )
                    cur.execute(
                        """
                        UPDATE public.orden
                        SET total_orden = COALESCE((
                            SELECT SUM(subtotal) FROM public.detalle_orden
                            WHERE id_orden = %s AND COALESCE(estado_kds, 'PENDIENTE') <> 'CANCELADO'
                        ), 0)
                        WHERE id_orden = %s
                        """,
                        (item_bd["id_orden"], item_bd["id_orden"]),
                    )
                    registrar_auditoria(
                        "CANCELACION_AUTORIZADA_PIN",
                        f"Cancelado {item_bd['cantidad']}x {item_bd['nombre_producto']} en {self.mesa_nombre}. Motivo: {motivo}. Autorizó: {admin_info['nombre_completo']}",
                        id_usuario=admin_info["id_usuario"],
                        rol_usuario=admin_info["nombre_rol"],
                        cur=cur,
                    )
                conn.commit()
                messagebox.showinfo("Cancelación Autorizada", f"Ítem anulado y auditado por {admin_info['nombre_completo']}.")
                self._cargar_cuenta_abierta_mesa()
            except psycopg2.Error as e:
                conn.rollback()
                messagebox.showerror("Error", f"No se pudo cancelar el ítem: {e}")
            finally:
                conn.close()

        PinAdminModal(
            self,
            accion_titulo=f"Anular {item_bd['cantidad']}x {item_bd['nombre_producto']} ya enviado a cocina",
            require_motivo=True,
            on_authorized=ejecutar_cancelacion,
        )

    def _actualizar_resumen_visual(self):
        for w in self.lista_orden_frame.winfo_children():
            w.destroy()

        total_acumulado = 0.0

        # 1. Ítems ya enviados a cocina
        if self.items_enviados:
            ctk.CTkLabel(self.lista_orden_frame, text="EN COCINA / SERVIDO:", font=("Segoe UI", 11, "bold"), text_color=COLORS["green"]).pack(anchor="w", pady=(2, 4))
            for it in self.items_enviados:
                sub = float(it["subtotal"])
                total_acumulado += sub
                row = ctk.CTkFrame(self.lista_orden_frame, fg_color="#232326", corner_radius=8)
                row.pack(fill="x", pady=3)
                top = ctk.CTkFrame(row, fg_color="transparent")
                top.pack(fill="x", padx=8, pady=(6, 2))
                ctk.CTkLabel(top, text=f"{it['cantidad']}x {it['nombre_producto']}", font=("Segoe UI", 12, "bold"), text_color=COLORS["text_primary"]).pack(side="left")
                ctk.CTkButton(top, text="✕ PIN", width=48, height=22, fg_color=COLORS["red_dark"], font=("Segoe UI", 10, "bold"), command=lambda x=it: self._cancelar_item_enviado(x)).pack(side="right")
                ctk.CTkLabel(top, text=f"${sub:.2f}", font=("Consolas", 12, "bold"), text_color=COLORS["text_secondary"]).pack(side="right", padx=6)
                ctk.CTkLabel(row, text=f"  {it['notas_modificadores']} [{it['estado_kds']}]", font=("Segoe UI", 10), text_color=COLORS["text_muted"]).pack(anchor="w", padx=8, pady=(0, 6))

        # 2. Ítems nuevos por enviar
        if self.orden_actual:
            ctk.CTkLabel(self.lista_orden_frame, text="POR ENVIAR A COCINA:", font=("Segoe UI", 11, "bold"), text_color=COLORS["amber"]).pack(anchor="w", pady=(8, 4))
            for idx, item in enumerate(self.orden_actual):
                sub = item["precio"] * item["cantidad"]
                total_acumulado += sub
                row = ctk.CTkFrame(self.lista_orden_frame, fg_color=COLORS["bg_control"], corner_radius=8)
                row.pack(fill="x", pady=3)
                top = ctk.CTkFrame(row, fg_color="transparent")
                top.pack(fill="x", padx=8, pady=(6, 2))
                ctk.CTkLabel(top, text=f"{item['cantidad']}x {item['nombre']}", font=("Segoe UI", 12, "bold"), text_color=COLORS["text_primary"]).pack(side="left")
                ctk.CTkButton(top, text="Quitar", width=48, height=22, fg_color="#3F3F46", hover_color=COLORS["red"], font=("Segoe UI", 10), command=lambda i=idx: self._quitar_item_local(i)).pack(side="right")
                ctk.CTkLabel(top, text=f"${sub:.2f}", font=("Consolas", 12, "bold"), text_color=COLORS["amber"]).pack(side="right", padx=6)
                ctk.CTkLabel(row, text=f"  * {item['modificadores']}", font=("Segoe UI", 10), text_color=COLORS["text_secondary"]).pack(anchor="w", padx=8, pady=(0, 6))

        if not self.items_enviados and not self.orden_actual:
            ctk.CTkLabel(self.lista_orden_frame, text="Sin platillos capturados en esta mesa.", font=("Segoe UI", 12), text_color=COLORS["text_muted"]).pack(pady=30)

        self.lbl_total.configure(text=f"${total_acumulado:.2f} MXN")

    def _guardar_orden_en_bd(self):
        if not self.orden_actual:
            messagebox.showwarning("Advertencia", "Agregue al menos un platillo nuevo antes de enviar a cocina.")
            return

        conn = get_db_connection(autocommit=False)
        if not conn:
            messagebox.showerror("Error", "Sin conexión a la base de datos local.")
            return

        try:
            with conn.cursor() as cur:
                turno_id = get_turno_activo()
                mesero_id = self.user_info.get("id_usuario", 2)
                monto_nuevo = sum(i["precio"] * i["cantidad"] for i in self.orden_actual)

                # Reutilizar orden ABIERTA existente de la mesa si existe, o crear una nueva
                cur.execute(
                    "SELECT id_orden FROM public.orden WHERE id_mesa = %s AND estado_orden = 'ABIERTA' ORDER BY id_orden DESC LIMIT 1",
                    (self.db_mesa_id,),
                )
                row_ord = cur.fetchone()
                if row_ord:
                    id_orden = row_ord[0]
                    cur.execute("UPDATE public.orden SET total_orden = total_orden + %s WHERE id_orden = %s", (monto_nuevo, id_orden))
                else:
                    cur.execute(
                        """
                        INSERT INTO public.orden (id_mesa, id_usuario_mesero, id_turno, fecha_hora_creacion, total_orden, estado_orden)
                        VALUES (%s, %s, %s, NOW(), %s, 'ABIERTA')
                        RETURNING id_orden;
                        """,
                        (self.db_mesa_id, mesero_id, turno_id, monto_nuevo),
                    )
                    id_orden = cur.fetchone()[0]

                for item in self.orden_actual:
                    sub = item["precio"] * item["cantidad"]
                    cur.execute(
                        """
                        INSERT INTO public.detalle_orden
                            (id_orden, id_producto, id_estacion_kds, cantidad, precio_unitario, subtotal, notas_modificadores, estado_kds, fecha_creacion_item)
                        VALUES (%s, %s, %s, %s, %s, %s, %s, 'PENDIENTE', NOW());
                        """,
                        (id_orden, item["id_producto"], item["id_estacion_kds"], item["cantidad"], item["precio"], sub, item["modificadores"]),
                    )

                cur.execute("UPDATE public.mesa SET estado_mesa = 'OCUPADA' WHERE id_mesa = %s;", (self.db_mesa_id,))

            conn.commit()
            messagebox.showinfo("Enviado a Cocina", f"Comanda ruteada a estaciones KDS (Folio #{id_orden}).")
            self.orden_actual.clear()
            self._cargar_cuenta_abierta_mesa()
        except psycopg2.Error as e:
            conn.rollback()
            messagebox.showerror("Error Transaccional", f"No se pudo guardar la orden: {e}")
        finally:
            conn.close()

    def _solicitar_precuenta(self):
        if not self.items_enviados:
            messagebox.showwarning("Atención", "Esta mesa aún no tiene consumos enviados a cocina.")
            return
        conn = get_db_connection()
        if not conn:
            return
        try:
            with conn.cursor() as cur:
                cur.execute("UPDATE public.mesa SET estado_mesa = 'EN_CUENTA' WHERE id_mesa = %s;", (self.db_mesa_id,))
            messagebox.showinfo("Cuenta Solicitada", f"{self.mesa_nombre} marcada como CUENTA SOLICITADA (Ámbar) para cobro en Caja.")
        finally:
            conn.close()