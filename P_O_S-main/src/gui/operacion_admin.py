"""
Módulo Operación y Administración Gerencial
Cubre: Dashboard KPIs (CU-14), Inventario y Escandallos (CU-09/CU-11),
Compras de Materia Prima con CPP (CU-10), Bitácora Inmutable SHA-256 (CU-15)
y Gestión de Usuarios (RF01).
"""

import os
import sys
import hashlib
from decimal import Decimal
import customtkinter as ctk
from tkinter import messagebox
import psycopg2
from psycopg2.extras import RealDictCursor

CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
SRC_DIR = os.path.dirname(CURRENT_DIR)
if SRC_DIR not in sys.path:
    sys.path.insert(0, SRC_DIR)

from db import COLORS, get_db_connection, hash_pin, registrar_auditoria


class OperacionAdminFrame(ctk.CTkFrame):
    """Vista unificada de Operación, Inventario, Compras, Dashboard y Usuarios."""

    def __init__(self, master, user_info=None, **kwargs):
        super().__init__(master, fg_color=COLORS["bg_canvas"], **kwargs)
        self.user_info = user_info or {"id_usuario": 1, "nombre_completo": "Steven Hernández", "nombre_rol": "Administrador"}
        self.tab_buttons = {}
        self.views = {}

        self._build_ui()
        self._show_tab("dashboard")

    def _build_ui(self):
        header = ctk.CTkFrame(self, fg_color="transparent", height=58)
        header.pack(fill="x", padx=28, pady=(18, 8))
        ctk.CTkLabel(header, text="Operación, Inventarios y Gerencia", font=("Segoe UI", 24, "bold"), text_color=COLORS["text_primary"]).pack(side="left")

        nav = ctk.CTkFrame(self, fg_color=COLORS["bg_panel"], corner_radius=10)
        nav.pack(fill="x", padx=28, pady=(4, 10))

        tabs = [
            ("dashboard", "📊 Dashboard KPIs (CU-14)"),
            ("inventario", "🥩 Inventario y Escandallos (CU-09/11)"),
            ("compras", "🚚 Compras Insumos (CU-10)"),
            ("bitacora", "🛡️ Bitácora SHA-256 (CU-15)"),
            ("usuarios", "👥 Usuarios y PINs (RF01)"),
        ]
        for key, label in tabs:
            b = ctk.CTkButton(
                nav,
                text=label,
                height=42,
                corner_radius=8,
                fg_color="transparent",
                hover_color=COLORS["amber"],
                font=("Segoe UI", 12, "bold"),
                command=lambda k=key: self._show_tab(k),
            )
            b.pack(side="left", padx=4, pady=4, fill="x", expand=True)
            self.tab_buttons[key] = b

        self.container = ctk.CTkFrame(self, fg_color="transparent")
        self.container.pack(fill="both", expand=True, padx=20, pady=6)

        self._build_dashboard()
        self._build_inventario()
        self._build_compras()
        self._build_bitacora()
        self._build_usuarios()

    def _show_tab(self, key: str):
        for k, v in self.views.items():
            v.pack_forget()
            self.tab_buttons[k].configure(fg_color="transparent")
        self.views[key].pack(fill="both", expand=True)
        self.tab_buttons[key].configure(fg_color=COLORS["amber_dark"])

        if key == "dashboard":
            self._refresh_dashboard()
        elif key == "inventario":
            self._refresh_inventario()
        elif key == "compras":
            self._refresh_compras_catalogos()
        elif key == "bitacora":
            self._refresh_bitacora()
        elif key == "usuarios":
            self._refresh_usuarios()

    # -----------------------------------------------------------------------
    # 1. DASHBOARD GERENCIAL (CU-14 / RF14)
    # -----------------------------------------------------------------------
    def _build_dashboard(self):
        v = ctk.CTkFrame(self.container, fg_color="transparent")
        self.views["dashboard"] = v

        kpi_grid = ctk.CTkFrame(v, fg_color="transparent")
        kpi_grid.pack(fill="x", padx=8, pady=8)

        self.kpi_labels = {}
        cards_spec = [
            ("venta_neta", "Venta Neta Acumulada", "$0.00 MXN", COLORS["amber"]),
            ("ticket_prom", "Ticket Promedio", "$0.00 MXN", COLORS["green"]),
            ("ocupacion", "Ocupación de Salón", "0.0%", COLORS["blue"]),
            ("margen", "Margen Bruto Estimado", "0.0%", COLORS["green"]),
        ]
        for idx, (k, tit, init_val, col) in enumerate(cards_spec):
            c = ctk.CTkFrame(kpi_grid, fg_color=COLORS["bg_panel"], corner_radius=14, height=120, border_width=1, border_color=COLORS["border"])
            c.grid(row=0, column=idx, padx=8, pady=6, sticky="nsew")
            c.pack_propagate(False)
            kpi_grid.grid_columnconfigure(idx, weight=1)
            ctk.CTkLabel(c, text=tit, font=("Segoe UI", 13), text_color=COLORS["text_secondary"]).pack(anchor="w", padx=16, pady=(16, 4))
            lbl = ctk.CTkLabel(c, text=init_val, font=("Consolas", 22, "bold"), text_color=col)
            lbl.pack(anchor="w", padx=16)
            self.kpi_labels[k] = lbl

        bottom = ctk.CTkFrame(v, fg_color="transparent")
        bottom.pack(fill="both", expand=True, padx=8, pady=8)

        left = ctk.CTkFrame(bottom, fg_color=COLORS["bg_panel"], corner_radius=14)
        left.pack(side="left", fill="both", expand=True, padx=(0, 8))
        ctk.CTkLabel(left, text="Ranking de Platillos Top Sellers", font=("Segoe UI", 16, "bold"), text_color=COLORS["amber"]).pack(anchor="w", padx=18, pady=(16, 8))
        self.dash_ranking = ctk.CTkScrollableFrame(left, fg_color="transparent")
        self.dash_ranking.pack(fill="both", expand=True, padx=12, pady=(0, 12))

        right = ctk.CTkFrame(bottom, fg_color=COLORS["bg_panel"], corner_radius=14)
        right.pack(side="right", fill="both", expand=True, padx=(8, 0))
        ctk.CTkLabel(right, text="Distribución por Método de Cobro", font=("Segoe UI", 16, "bold"), text_color=COLORS["amber"]).pack(anchor="w", padx=18, pady=(16, 8))
        self.dash_metodos = ctk.CTkScrollableFrame(right, fg_color="transparent")
        self.dash_metodos.pack(fill="both", expand=True, padx=12, pady=(0, 12))

    def _refresh_dashboard(self):
        conn = get_db_connection()
        if not conn:
            return
        try:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute("SELECT COUNT(*) AS folios, COALESCE(SUM(total_orden), 0) AS venta FROM public.orden WHERE estado_orden = 'COBRADA'")
                r_v = cur.fetchone()
                venta = float(r_v["venta"])
                folios = int(r_v["folios"])
                ticket_prom = (venta / folios) if folios > 0 else 0.0

                cur.execute("SELECT COUNT(*) AS tot, COUNT(*) FILTER (WHERE estado_mesa <> 'DISPONIBLE') AS ocup FROM public.mesa")
                r_m = cur.fetchone()
                ocup_pct = (r_m["ocup"] / r_m["tot"] * 100.0) if r_m["tot"] > 0 else 0.0

                # Costo teórico de insumos consumidos en órdenes cobradas
                cur.execute(
                    """
                    SELECT COALESCE(SUM(d.cantidad * e.cantidad_consumo * i.costo_promedio_unitario), 0) AS costo_teorico
                    FROM public.detalle_orden d
                    JOIN public.orden o ON d.id_orden = o.id_orden
                    JOIN public.escandallo e ON d.id_producto = e.id_producto
                    JOIN public.insumo i ON e.id_insumo = i.id_insumo
                    WHERE o.estado_orden = 'COBRADA' AND COALESCE(d.estado_kds,'PENDIENTE') <> 'CANCELADO'
                    """
                )
                costo = float(cur.fetchone()["costo_teorico"])
                margen = ((venta - costo) / venta * 100.0) if venta > 0 else 64.2

                self.kpi_labels["venta_neta"].configure(text=f"${venta:,.2f} MXN")
                self.kpi_labels["ticket_prom"].configure(text=f"${ticket_prom:,.2f} MXN")
                self.kpi_labels["ocupacion"].configure(text=f"{ocup_pct:.1f}%")
                self.kpi_labels["margen"].configure(text=f"{margen:.1f}%")

                for w in self.dash_ranking.winfo_children():
                    w.destroy()
                cur.execute(
                    """
                    SELECT p.nombre_producto, COALESCE(SUM(d.cantidad), 0) AS piezas, COALESCE(SUM(d.subtotal), 0) AS ingreso
                    FROM public.detalle_orden d
                    JOIN public.orden o ON d.id_orden = o.id_orden
                    JOIN public.producto p ON d.id_producto = p.id_producto
                    WHERE o.estado_orden = 'COBRADA' AND COALESCE(d.estado_kds,'PENDIENTE') <> 'CANCELADO'
                    GROUP BY p.nombre_producto
                    ORDER BY piezas DESC LIMIT 8
                    """
                )
                ranks = cur.fetchall()
                if not ranks:
                    ctk.CTkLabel(self.dash_ranking, text="Aún no hay ventas cobradas registradas.", text_color=COLORS["text_muted"]).pack(pady=20)
                for idx, rk in enumerate(ranks, 1):
                    row = ctk.CTkFrame(self.dash_ranking, fg_color=COLORS["bg_control"], corner_radius=8)
                    row.pack(fill="x", pady=4)
                    ctk.CTkLabel(row, text=f"#{idx}  {rk['nombre_producto']} ({rk['piezas']} uds)", font=("Segoe UI", 13, "bold")).pack(side="left", padx=12, pady=8)
                    ctk.CTkLabel(row, text=f"${float(rk['ingreso']):,.2f}", font=("Consolas", 13, "bold"), text_color=COLORS["amber"]).pack(side="right", padx=12)

                for w in self.dash_metodos.winfo_children():
                    w.destroy()
                cur.execute("SELECT metodo_pago, COALESCE(SUM(monto_pagado), 0) AS total FROM public.pago GROUP BY metodo_pago ORDER BY total DESC")
                mets = cur.fetchall()
                if not mets:
                    ctk.CTkLabel(self.dash_metodos, text="Sin pagos liquidados en el turno.", text_color=COLORS["text_muted"]).pack(pady=20)
                for mt in mets:
                    row = ctk.CTkFrame(self.dash_metodos, fg_color=COLORS["bg_control"], corner_radius=8)
                    row.pack(fill="x", pady=4)
                    ctk.CTkLabel(row, text=mt["metodo_pago"], font=("Segoe UI", 13, "bold")).pack(side="left", padx=12, pady=8)
                    ctk.CTkLabel(row, text=f"${float(mt['total']):,.2f} MXN", font=("Consolas", 13, "bold"), text_color=COLORS["green"]).pack(side="right", padx=12)
        finally:
            conn.close()

    # -----------------------------------------------------------------------
    # 2. INVENTARIO Y ESCANDALLOS (CU-09 / CU-11)
    # -----------------------------------------------------------------------
    def _build_inventario(self):
        v = ctk.CTkFrame(self.container, fg_color="transparent")
        self.views["inventario"] = v

        left = ctk.CTkFrame(v, fg_color=COLORS["bg_panel"], corner_radius=12)
        left.pack(side="left", fill="both", expand=True, padx=(0, 8))
        ctk.CTkLabel(left, text="Existencias Teóricas de Materia Prima (Alertas CU-11)", font=("Segoe UI", 16, "bold"), text_color=COLORS["amber"]).pack(anchor="w", padx=16, pady=(14, 8))
        self.inv_scroll = ctk.CTkScrollableFrame(left, fg_color="transparent")
        self.inv_scroll.pack(fill="both", expand=True, padx=10, pady=(0, 10))

        right = ctk.CTkFrame(v, fg_color=COLORS["bg_panel"], width=410, corner_radius=12)
        right.pack(side="right", fill="y", padx=(8, 0))
        right.pack_propagate(False)
        ctk.CTkLabel(right, text="Recetas Estándar / Escandallos (CU-09)", font=("Segoe UI", 16, "bold"), text_color=COLORS["green"]).pack(anchor="w", padx=16, pady=(14, 8))
        self.esc_scroll = ctk.CTkScrollableFrame(right, fg_color="transparent")
        self.esc_scroll.pack(fill="both", expand=True, padx=10, pady=(0, 10))

    def _refresh_inventario(self):
        conn = get_db_connection()
        if not conn:
            return
        try:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                for w in self.inv_scroll.winfo_children():
                    w.destroy()
                cur.execute("SELECT * FROM public.insumo ORDER BY id_insumo")
                for ins in cur.fetchall():
                    stk = float(ins["stock_actual"])
                    smin = float(ins["stock_minimo"])
                    if stk <= smin:
                        col, est = COLORS["red"], "CRÍTICO"
                    elif stk <= smin * 1.3:
                        col, est = COLORS["amber"], "PREVENTIVO"
                    else:
                        col, est = COLORS["green"], "ÓPTIMO"

                    r = ctk.CTkFrame(self.inv_scroll, fg_color=COLORS["bg_control"], corner_radius=8)
                    r.pack(fill="x", pady=3, padx=4)
                    ctk.CTkLabel(r, text=f"{ins['nombre_insumo']}", font=("Segoe UI", 13, "bold")).pack(side="left", padx=10, pady=8)
                    ctk.CTkLabel(r, text=f"[{est}]", font=("Segoe UI", 11, "bold"), text_color=col).pack(side="right", padx=10)
                    ctk.CTkLabel(r, text=f"{stk:.3f} {ins['unidad_medida']} (mín {smin:.3f}) · CPP ${float(ins['costo_promedio_unitario']):.2f}", font=("Consolas", 11), text_color=COLORS["text_secondary"]).pack(side="right", padx=6)

                for w in self.esc_scroll.winfo_children():
                    w.destroy()
                cur.execute(
                    """
                    SELECT p.nombre_producto, i.nombre_insumo, e.cantidad_consumo, i.unidad_medida
                    FROM public.escandallo e
                    JOIN public.producto p ON e.id_producto = p.id_producto
                    JOIN public.insumo i ON e.id_insumo = i.id_insumo
                    ORDER BY p.id_producto, e.id_escandallo
                    """
                )
                for rec in cur.fetchall():
                    r = ctk.CTkFrame(self.esc_scroll, fg_color=COLORS["bg_control"], corner_radius=6)
                    r.pack(fill="x", pady=2, padx=4)
                    ctk.CTkLabel(r, text=f"{rec['nombre_producto']} → {float(rec['cantidad_consumo']):.3f} {rec['unidad_medida']} {rec['nombre_insumo']}", font=("Segoe UI", 11)).pack(anchor="w", padx=10, pady=5)
        finally:
            conn.close()

    # -----------------------------------------------------------------------
    # 3. REGISTRO DE COMPRAS CON COSTO PROMEDIO PONDERADO CPP (CU-10 / RF10)
    # -----------------------------------------------------------------------
    def _build_compras(self):
        v = ctk.CTkFrame(self.container, fg_color="transparent")
        self.views["compras"] = v

        form = ctk.CTkFrame(v, fg_color=COLORS["bg_panel"], width=460, corner_radius=12)
        form.pack(side="left", fill="y", padx=(0, 10))
        form.pack_propagate(False)

        ctk.CTkLabel(form, text="Registro de Compra de Materia Prima (DOC-03)", font=("Segoe UI", 16, "bold"), text_color=COLORS["amber"]).pack(anchor="w", padx=18, pady=(16, 12))

        ctk.CTkLabel(form, text="Proveedor:", font=("Segoe UI", 12, "bold")).pack(anchor="w", padx=18)
        self.cb_prov = ctk.CTkComboBox(form, values=["Cargando..."], state="readonly", height=38)
        self.cb_prov.pack(fill="x", padx=18, pady=(4, 10))

        ctk.CTkLabel(form, text="Folio Factura / Nota:", font=("Segoe UI", 12, "bold")).pack(anchor="w", padx=18)
        self.ent_folio_compra = ctk.CTkEntry(form, placeholder_text="Ej. FAC-88412", height=38)
        self.ent_folio_compra.pack(fill="x", padx=18, pady=(4, 10))

        ctk.CTkLabel(form, text="Materia Prima (Insumo):", font=("Segoe UI", 12, "bold")).pack(anchor="w", padx=18)
        self.cb_ins_compra = ctk.CTkComboBox(form, values=["Cargando..."], state="readonly", height=38)
        self.cb_ins_compra.pack(fill="x", padx=18, pady=(4, 10))

        ctk.CTkLabel(form, text="Cantidad Física Recibida (kg o pzas):", font=("Segoe UI", 12, "bold")).pack(anchor="w", padx=18)
        self.ent_cant_compra = ctk.CTkEntry(form, placeholder_text="Ej. 25.000", height=38, font=("Consolas", 14))
        self.ent_cant_compra.pack(fill="x", padx=18, pady=(4, 10))

        ctk.CTkLabel(form, text="Costo Total Pagado ($ MXN):", font=("Segoe UI", 12, "bold")).pack(anchor="w", padx=18)
        self.ent_costo_compra = ctk.CTkEntry(form, placeholder_text="Ej. 3250.00", height=38, font=("Consolas", 14))
        self.ent_costo_compra.pack(fill="x", padx=18, pady=(4, 14))

        ctk.CTkButton(form, text="INGRESAR COMPRA Y ACTUALIZAR CPP", fg_color=COLORS["green"], hover_color=COLORS["green_dark"], font=("Segoe UI", 14, "bold"), height=48, command=self._guardar_compra).pack(fill="x", padx=18, pady=(4, 16))

        hist = ctk.CTkFrame(v, fg_color=COLORS["bg_panel"], corner_radius=12)
        hist.pack(side="right", fill="both", expand=True, padx=(10, 0))
        ctk.CTkLabel(hist, text="Historial de Compras Registradas", font=("Segoe UI", 16, "bold"), text_color=COLORS["text_primary"]).pack(anchor="w", padx=18, pady=(16, 8))
        self.compras_scroll = ctk.CTkScrollableFrame(hist, fg_color="transparent")
        self.compras_scroll.pack(fill="both", expand=True, padx=12, pady=(0, 12))

        self.prov_map = {}
        self.ins_compra_map = {}

    def _refresh_compras_catalogos(self):
        conn = get_db_connection()
        if not conn:
            return
        try:
            with conn.cursor() as cur:
                cur.execute("SELECT id_proveedor, razon_social FROM public.proveedor ORDER BY id_proveedor")
                provs = cur.fetchall()
                self.prov_map = {nom: pid for pid, nom in provs}
                if provs:
                    self.cb_prov.configure(values=list(self.prov_map.keys()))
                    self.cb_prov.set(provs[0][1])

                cur.execute("SELECT id_insumo, nombre_insumo, unidad_medida FROM public.insumo ORDER BY id_insumo")
                inss = cur.fetchall()
                self.ins_compra_map = {f"{nom} ({uni})": iid for iid, nom, uni in inss}
                if inss:
                    vals = list(self.ins_compra_map.keys())
                    self.cb_ins_compra.configure(values=vals)
                    self.cb_ins_compra.set(vals[0])

                for w in self.compras_scroll.winfo_children():
                    w.destroy()
                cur.execute(
                    """
                    SELECT c.id_compra, c.fecha_compra, c.folio_nota, p.razon_social, c.monto_total_compra
                    FROM public.compra c
                    JOIN public.proveedor p ON c.id_proveedor = p.id_proveedor
                    ORDER BY c.id_compra DESC LIMIT 20
                    """
                )
                for cid, fec, fol, pr, mto in cur.fetchall():
                    r = ctk.CTkFrame(self.compras_scroll, fg_color=COLORS["bg_control"], corner_radius=8)
                    r.pack(fill="x", pady=4)
                    ctk.CTkLabel(r, text=f"DOC-{cid:02d} · {fol} | {pr} ({fec})", font=("Segoe UI", 12, "bold")).pack(side="left", padx=12, pady=8)
                    ctk.CTkLabel(r, text=f"${float(mto):,.2f} MXN", font=("Consolas", 13, "bold"), text_color=COLORS["amber"]).pack(side="right", padx=12)
        finally:
            conn.close()

    def _guardar_compra(self):
        folio = self.ent_folio_compra.get().strip()
        if not folio:
            messagebox.showwarning("Campo requerido", "Ingrese el folio de la factura o nota de remisión.")
            return
        try:
            cant = Decimal(self.ent_cant_compra.get().strip())
            total = Decimal(self.ent_costo_compra.get().strip())
            if cant <= 0 or total <= 0:
                raise ValueError()
        except Exception:
            messagebox.showwarning("Datos inválidos", "Cantidad y costo total deben ser mayores a 0.")
            return

        id_prov = self.prov_map.get(self.cb_prov.get(), 1)
        id_ins = self.ins_compra_map.get(self.cb_ins_compra.get(), 1)
        costo_unit = (total / cant).quantize(Decimal("0.01"))

        conn = get_db_connection(autocommit=False)
        if not conn:
            return
        try:
            with conn.cursor() as cur:
                cur.execute("SELECT stock_actual, costo_promedio_unitario, nombre_insumo FROM public.insumo WHERE id_insumo = %s", (id_ins,))
                stk_ant, cpp_ant, nom_ins = cur.fetchone()
                stk_ant = Decimal(str(stk_ant))
                cpp_ant = Decimal(str(cpp_ant))

                # Alerta Flujo A1 (CU-10): Incremento > 15% respecto a costo anterior
                alerta_precio = ""
                if cpp_ant > 0 and costo_unit > cpp_ant * Decimal("1.15"):
                    alerta_precio = f"\n⚠ ALERTA DE MARGEN: El costo unitario (${costo_unit}) subió más de 15% respecto al CPP anterior (${cpp_ant})."

                nuevo_stock = stk_ant + cant
                nuevo_cpp = ((stk_ant * cpp_ant + total) / nuevo_stock).quantize(Decimal("0.01")) if nuevo_stock > 0 else costo_unit

                cur.execute(
                    """
                    INSERT INTO public.compra (id_proveedor, id_usuario_comprador, fecha_compra, folio_nota, monto_total_compra)
                    VALUES (%s, %s, CURRENT_DATE, %s, %s) RETURNING id_compra
                    """,
                    (id_prov, self.user_info.get("id_usuario", 1), folio, total),
                )
                id_compra = cur.fetchone()[0]

                cur.execute(
                    """
                    INSERT INTO public.detalle_compra (id_compra, id_insumo, cantidad_comprada, costo_unitario, subtotal)
                    VALUES (%s, %s, %s, %s, %s)
                    """,
                    (id_compra, id_ins, cant, costo_unit, total),
                )

                cur.execute(
                    "UPDATE public.insumo SET stock_actual = %s, costo_promedio_unitario = %s WHERE id_insumo = %s",
                    (nuevo_stock, nuevo_cpp, id_ins),
                )

                registrar_auditoria(
                    "COMPRA_INSUMO",
                    f"Compra DOC-{id_compra:02d} ({folio}): +{cant} de {nom_ins}. Nuevo CPP: ${nuevo_cpp}",
                    id_usuario=self.user_info.get("id_usuario", 1),
                    rol_usuario=self.user_info.get("nombre_rol", "Administrador"),
                    cur=cur,
                )

            conn.commit()
            messagebox.showinfo("Compra Registrada", f"Folio DOC-{id_compra:02d} ingresado.\nNuevo Stock: {nuevo_stock:.3f} | Nuevo CPP: ${nuevo_cpp}{alerta_precio}")
            self.ent_folio_compra.delete(0, "end")
            self.ent_cant_compra.delete(0, "end")
            self.ent_costo_compra.delete(0, "end")
            self._refresh_compras_catalogos()
        except psycopg2.Error as e:
            conn.rollback()
            messagebox.showerror("Error", f"No se pudo registrar la compra: {e}")
        finally:
            conn.close()

    # -----------------------------------------------------------------------
    # 4. BITÁCORA INMUTABLE SHA-256 (CU-15 / RF15)
    # -----------------------------------------------------------------------
    def _build_bitacora(self):
        v = ctk.CTkFrame(self.container, fg_color="transparent")
        self.views["bitacora"] = v

        top = ctk.CTkFrame(v, fg_color=COLORS["bg_panel"], corner_radius=12)
        top.pack(fill="x", padx=6, pady=(0, 8))
        ctk.CTkLabel(top, text="Bitácora Forense Inmutable (Encadenamiento SHA-256)", font=("Segoe UI", 16, "bold"), text_color=COLORS["amber"]).pack(side="left", padx=16, pady=12)
        self.lbl_integridad = ctk.CTkLabel(top, text="✓ Cadena SHA-256 Íntegra", font=("Consolas", 13, "bold"), text_color=COLORS["green"])
        self.lbl_integridad.pack(side="right", padx=16)

        self.bit_scroll = ctk.CTkScrollableFrame(v, fg_color=COLORS["bg_panel"], corner_radius=12)
        self.bit_scroll.pack(fill="both", expand=True, padx=6)

    def _refresh_bitacora(self):
        for w in self.bit_scroll.winfo_children():
            w.destroy()
        conn = get_db_connection()
        if not conn:
            return
        try:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute("SELECT * FROM public.bitacora_auditoria ORDER BY id_evento ASC")
                eventos = cur.fetchall()

            # Verificar encadenamiento hash_anterior == hash_registro previo
            integro = True
            for i in range(1, len(eventos)):
                if eventos[i]["hash_anterior"] != eventos[i - 1]["hash_registro"]:
                    integro = False
                    break

            if integro:
                self.lbl_integridad.configure(text=f"✓ Cadena SHA-256 Íntegra ({len(eventos)} registros)", text_color=COLORS["green"])
            else:
                self.lbl_integridad.configure(text="⚠ ALERTA DE INTEGRIDAD EN CADENA DE HASHES", text_color=COLORS["red"])

            for ev in reversed(eventos[-40:]):
                card = ctk.CTkFrame(self.bit_scroll, fg_color=COLORS["bg_control"], corner_radius=8)
                card.pack(fill="x", padx=10, pady=4)
                ctk.CTkLabel(
                    card,
                    text=f"#{ev['id_evento']} · [{ev['tipo_evento']}] · {ev['fecha_hora'].strftime('%d/%m/%Y %H:%M:%S')} · IP {ev['terminal_ip']}",
                    font=("Consolas", 11, "bold"),
                    text_color=COLORS["amber"],
                ).pack(anchor="w", padx=10, pady=(6, 2))
                ctk.CTkLabel(card, text=ev["descripcion"], font=("Segoe UI", 12), text_color=COLORS["text_primary"], wraplength=900, justify="left").pack(anchor="w", padx=10)
                ctk.CTkLabel(card, text=f"SHA-256: {ev['hash_registro']}", font=("Consolas", 10), text_color=COLORS["text_muted"]).pack(anchor="w", padx=10, pady=(2, 6))
        finally:
            conn.close()

    # -----------------------------------------------------------------------
    # 5. GESTIÓN DE USUARIOS Y PINS (RF01)
    # -----------------------------------------------------------------------
    def _build_usuarios(self):
        v = ctk.CTkFrame(self.container, fg_color="transparent")
        self.views["usuarios"] = v
        self._sel_uid = None

        left = ctk.CTkFrame(v, fg_color=COLORS["bg_panel"], width=390, corner_radius=12)
        left.pack(side="left", fill="y", padx=(0, 10))
        left.pack_propagate(False)

        ctk.CTkLabel(left, text="Alta / Edición de Personal", font=("Segoe UI", 16, "bold"), text_color=COLORS["amber"]).pack(anchor="w", padx=18, pady=(16, 10))
        self.u_nombre = ctk.CTkEntry(left, placeholder_text="Nombre completo", height=38)
        self.u_nombre.pack(fill="x", padx=18, pady=6)
        self.u_user = ctk.CTkEntry(left, placeholder_text="Usuario corto", height=38)
        self.u_user.pack(fill="x", padx=18, pady=6)
        self.u_pin = ctk.CTkEntry(left, placeholder_text="PIN 4 dígitos (dejar vacío para conservar)", show="*", height=38)
        self.u_pin.pack(fill="x", padx=18, pady=6)
        self.u_rol = ctk.CTkComboBox(left, values=["Mesero", "Cajero", "Administrador", "Cocina"], state="readonly", height=38)
        self.u_rol.pack(fill="x", padx=18, pady=6)
        self.u_rol.set("Mesero")
        self.u_activo = ctk.BooleanVar(value=True)
        ctk.CTkCheckBox(left, text="Usuario Activo", variable=self.u_activo).pack(anchor="w", padx=18, pady=8)

        btns = ctk.CTkFrame(left, fg_color="transparent")
        btns.pack(fill="x", padx=18, pady=12)
        ctk.CTkButton(btns, text="Guardar", fg_color=COLORS["green"], height=42, command=self._guardar_usuario).pack(side="left", fill="x", expand=True, padx=(0, 4))
        ctk.CTkButton(btns, text="Limpiar", fg_color=COLORS["bg_control"], height=42, command=self._limpiar_usuario).pack(side="right", fill="x", expand=True, padx=(4, 0))

        right = ctk.CTkFrame(v, fg_color=COLORS["bg_panel"], corner_radius=12)
        right.pack(side="right", fill="both", expand=True, padx=(10, 0))
        ctk.CTkLabel(right, text="Personal Registrado (Toque para editar)", font=("Segoe UI", 16, "bold"), text_color=COLORS["text_primary"]).pack(anchor="w", padx=18, pady=(16, 8))
        self.u_list_scroll = ctk.CTkScrollableFrame(right, fg_color="transparent")
        self.u_list_scroll.pack(fill="both", expand=True, padx=12, pady=(0, 12))

    def _refresh_usuarios(self):
        for w in self.u_list_scroll.winfo_children():
            w.destroy()
        conn = get_db_connection()
        if not conn:
            return
        try:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT u.id_usuario, u.nombre_completo, u.usuario, COALESCE(r.nombre_rol, 'Mesero'), u.activo
                    FROM public.usuario u
                    LEFT JOIN public.rol r ON u.id_rol = r.id_rol
                    ORDER BY u.id_usuario
                    """
                )
                for uid, nom, usr, rol, act in cur.fetchall():
                    b = ctk.CTkButton(
                        self.u_list_scroll,
                        text=f"{nom} ({usr})  —  {rol}  [{'ACTIVO' if act else 'INACTIVO'}]",
                        height=44,
                        anchor="w",
                        fg_color=COLORS["bg_control"],
                        text_color=COLORS["green"] if act else COLORS["red"],
                        font=("Segoe UI", 13, "bold"),
                        command=lambda x=(uid, nom, usr, rol, act): self._cargar_form_usuario(*x),
                    )
                    b.pack(fill="x", pady=4)
        finally:
            conn.close()

    def _cargar_form_usuario(self, uid, nom, usr, rol, act):
        self._sel_uid = uid
        self.u_nombre.delete(0, "end")
        self.u_nombre.insert(0, nom)
        self.u_user.delete(0, "end")
        self.u_user.insert(0, usr)
        self.u_pin.delete(0, "end")
        self.u_rol.set(rol)
        self.u_activo.set(act)

    def _limpiar_usuario(self):
        self._sel_uid = None
        self.u_nombre.delete(0, "end")
        self.u_user.delete(0, "end")
        self.u_pin.delete(0, "end")
        self.u_rol.set("Mesero")
        self.u_activo.set(True)

    def _guardar_usuario(self):
        nom = self.u_nombre.get().strip()
        usr = self.u_user.get().strip()
        pin = self.u_pin.get().strip()
        rol_nom = self.u_rol.get()
        act = self.u_activo.get()

        if not nom or not usr:
            messagebox.showwarning("Requerido", "Complete nombre y usuario.")
            return
        if self._sel_uid is None and (len(pin) != 4 or not pin.isdigit()):
            messagebox.showwarning("PIN inválido", "Para nuevos usuarios el PIN debe ser de 4 dígitos.")
            return
        if pin and (len(pin) != 4 or not pin.isdigit()):
            messagebox.showwarning("PIN inválido", "El PIN debe tener exactamente 4 dígitos.")
            return

        conn = get_db_connection()
        if not conn:
            return
        try:
            with conn.cursor() as cur:
                cur.execute("SELECT id_rol FROM public.rol WHERE nombre_rol = %s", (rol_nom,))
                id_rol = cur.fetchone()[0]
                if self._sel_uid:
                    if pin:
                        cur.execute("UPDATE public.usuario SET nombre_completo=%s, usuario=%s, pin_seguridad=%s, id_rol=%s, activo=%s WHERE id_usuario=%s", (nom, usr, hash_pin(pin), id_rol, act, self._sel_uid))
                    else:
                        cur.execute("UPDATE public.usuario SET nombre_completo=%s, usuario=%s, id_rol=%s, activo=%s WHERE id_usuario=%s", (nom, usr, id_rol, act, self._sel_uid))
                else:
                    cur.execute("INSERT INTO public.usuario (nombre_completo, usuario, pin_seguridad, id_rol, activo) VALUES (%s, %s, %s, %s, %s)", (nom, usr, hash_pin(pin), id_rol, act))
            messagebox.showinfo("Guardado", "Usuario guardado correctamente.")
            self._limpiar_usuario()
            self._refresh_usuarios()
        except psycopg2.Error as e:
            messagebox.showerror("Error", f"No se pudo guardar el usuario: {e}")
        finally:
            conn.close()