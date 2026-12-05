"""
Formulario F-03: Terminal de Caja — Cobro Mixto, División de Cuenta, Ticket 80mm y Arqueo Ciego
CU-06, CU-07, CU-08 y CU-13 — Sistema Integral POS «La Taquería Tradicional»
"""

import os
import sys
from datetime import datetime
from decimal import Decimal
import customtkinter as ctk
from tkinter import messagebox
import psycopg2
from psycopg2.extras import RealDictCursor

CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
SRC_DIR = os.path.dirname(CURRENT_DIR)
if SRC_DIR not in sys.path:
    sys.path.insert(0, SRC_DIR)

from db import (
    COLORS,
    get_db_connection,
    get_turno_activo,
    descontar_inventario_por_escandallo,
    registrar_auditoria,
)
from gui.modals import DividirCuentaModal, TicketPOSModal


class CajaTerminalFrame(ctk.CTkFrame):
    """Terminal de Caja POS (CU-06, CU-07, CU-08 y CU-13)."""

    def __init__(self, master, user_info=None, **kwargs):
        super().__init__(master, fg_color=COLORS["bg_canvas"], **kwargs)
        self.user_info = user_info or {"id_usuario": 4, "nombre_completo": "Manuel O.", "nombre_rol": "Cajero"}

        self.cuentas_abiertas = []
        self.cuenta_sel = None
        self.items_cuenta = []
        self.pagos_parciales = []
        self.metodo_activo = "Efectivo"
        self.propina_monto = 0.0
        self.monto_objetivo_cobro = None

        self._build_ui()
        self._mostrar_subvista("cobro")

    def _build_ui(self):
        top = ctk.CTkFrame(self, fg_color="transparent", height=58)
        top.pack(fill="x", padx=28, pady=(18, 8))

        ctk.CTkLabel(top, text="Terminal de Caja POS — Facturación y Corte", font=("Segoe UI", 24, "bold"), text_color=COLORS["text_primary"]).pack(side="left")

        tabs = ctk.CTkFrame(top, fg_color=COLORS["bg_panel"], corner_radius=10)
        tabs.pack(side="right")
        self.btn_tab_cobro = ctk.CTkButton(tabs, text="💳 Cobro y Liquidación (CU-07)", height=40, fg_color=COLORS["amber_dark"], font=("Segoe UI", 12, "bold"), command=lambda: self._mostrar_subvista("cobro"))
        self.btn_tab_cobro.pack(side="left", padx=4, pady=4)
        self.btn_tab_arqueo = ctk.CTkButton(tabs, text="🔒 Arqueo Ciego Nocturno (CU-13)", height=40, fg_color="transparent", font=("Segoe UI", 12, "bold"), command=lambda: self._mostrar_subvista("arqueo"))
        self.btn_tab_arqueo.pack(side="left", padx=4, pady=4)

        self.body = ctk.CTkFrame(self, fg_color="transparent")
        self.body.pack(fill="both", expand=True, padx=20, pady=8)

        self._build_subvista_cobro()
        self._build_subvista_arqueo()

    def _mostrar_subvista(self, nombre: str):
        self.view_cobro.pack_forget()
        self.view_arqueo.pack_forget()
        if nombre == "cobro":
            self.btn_tab_cobro.configure(fg_color=COLORS["amber_dark"])
            self.btn_tab_arqueo.configure(fg_color="transparent")
            self.view_cobro.pack(fill="both", expand=True)
            self._cargar_cuentas_abiertas()
        else:
            self.btn_tab_cobro.configure(fg_color="transparent")
            self.btn_tab_arqueo.configure(fg_color=COLORS["amber_dark"])
            self.view_arqueo.pack(fill="both", expand=True)

    # -----------------------------------------------------------------------
    # SUBVISTA 1: COBRO MIXTO, DIVISIÓN Y TICKET 80MM (CU-06, CU-07, CU-08)
    # -----------------------------------------------------------------------
    def _build_subvista_cobro(self):
        self.view_cobro = ctk.CTkFrame(self.body, fg_color="transparent")

        # Columna 1: Mesas con cuenta activa
        col1 = ctk.CTkFrame(self.view_cobro, fg_color=COLORS["bg_panel"], width=230, corner_radius=12)
        col1.pack(side="left", fill="y", padx=(0, 12))
        col1.pack_propagate(False)
        ctk.CTkLabel(col1, text="Cuentas Activas", font=("Segoe UI", 16, "bold"), text_color=COLORS["amber"]).pack(pady=(16, 8))
        self.list_mesas_cobro = ctk.CTkScrollableFrame(col1, fg_color="transparent")
        self.list_mesas_cobro.pack(fill="both", expand=True, padx=8, pady=8)

        # Columna 2: Detalle Fiscal de la Cuenta
        col2 = ctk.CTkFrame(self.view_cobro, fg_color=COLORS["bg_panel"], corner_radius=12)
        col2.pack(side="left", fill="both", expand=True, padx=6)

        self.lbl_cuenta_header = ctk.CTkLabel(col2, text="Seleccione una cuenta para cobrar", font=("Segoe UI", 18, "bold"), text_color=COLORS["text_primary"])
        self.lbl_cuenta_header.pack(anchor="w", padx=18, pady=(16, 8))

        self.list_detalle_cobro = ctk.CTkScrollableFrame(col2, fg_color="#141416", corner_radius=10)
        self.list_detalle_cobro.pack(fill="both", expand=True, padx=16, pady=6)

        desglose = ctk.CTkFrame(col2, fg_color="transparent")
        desglose.pack(fill="x", padx=18, pady=(8, 16))

        self.lbl_sub = ctk.CTkLabel(desglose, text="Subtotal: $0.00 MXN", font=("Consolas", 14), text_color=COLORS["text_secondary"])
        self.lbl_sub.pack(anchor="e")
        self.lbl_iva = ctk.CTkLabel(desglose, text="IVA (16%): $0.00 MXN", font=("Consolas", 14), text_color=COLORS["text_secondary"])
        self.lbl_iva.pack(anchor="e")

        prop_row = ctk.CTkFrame(desglose, fg_color="transparent")
        prop_row.pack(fill="x", pady=4)
        ctk.CTkButton(prop_row, text="+ Propina 10%", width=120, height=30, fg_color=COLORS["bg_control"], command=self._toggle_propina).pack(side="left")
        self.lbl_prop = ctk.CTkLabel(prop_row, text="Propina (0%): $0.00 MXN", font=("Consolas", 14), text_color=COLORS["text_secondary"])
        self.lbl_prop.pack(side="right")

        self.lbl_total_cobro = ctk.CTkLabel(desglose, text="TOTAL: $0.00 MXN", font=("Consolas", 22, "bold"), text_color=COLORS["amber"])
        self.lbl_total_cobro.pack(anchor="e", pady=(6, 0))

        # Columna 3: Panel de Cobro Multiforma
        col3 = ctk.CTkFrame(self.view_cobro, fg_color=COLORS["bg_panel"], width=380, corner_radius=12)
        col3.pack(side="right", fill="y", padx=(12, 0))
        col3.pack_propagate(False)

        ctk.CTkLabel(col3, text="Método de Pago (Simple o Mixto)", font=("Segoe UI", 16, "bold"), text_color=COLORS["text_primary"]).pack(anchor="w", padx=18, pady=(16, 10))

        met_row = ctk.CTkFrame(col3, fg_color="transparent")
        met_row.pack(fill="x", padx=16)
        self.met_buttons = {}
        for met in ["Efectivo", "Tarjeta CLIP", "SPEI"]:
            b = ctk.CTkButton(
                met_row,
                text=met,
                height=44,
                corner_radius=8,
                fg_color=COLORS["amber_dark"] if met == "Efectivo" else COLORS["bg_control"],
                font=("Segoe UI", 12, "bold"),
                command=lambda m=met: self._sel_metodo(m),
            )
            b.pack(side="left", fill="x", expand=True, padx=3)
            self.met_buttons[met] = b

        # Botones rápidos de denominación + Monto Exacto (Plan de revisión Prototipo 3)
        den_row = ctk.CTkFrame(col3, fg_color="transparent")
        den_row.pack(fill="x", padx=16, pady=(12, 6))
        for val in [500, 200, 100, 50]:
            ctk.CTkButton(den_row, text=f"${val}", width=58, height=40, fg_color=COLORS["bg_control"], hover_color=COLORS["amber_dark"], font=("Consolas", 13, "bold"), command=lambda v=val: self._sumar_denominacion(v)).pack(side="left", padx=2)
        ctk.CTkButton(den_row, text="Exacto", height=40, fg_color=COLORS["green_dark"], hover_color=COLORS["green"], font=("Segoe UI", 12, "bold"), command=self._monto_exacto).pack(side="right", fill="x", expand=True, padx=(4, 0))

        inp_row = ctk.CTkFrame(col3, fg_color="transparent")
        inp_row.pack(fill="x", padx=16, pady=6)
        self.entry_monto_pago = ctk.CTkEntry(inp_row, placeholder_text="Monto a abonar ($)", font=("Consolas", 16, "bold"), height=44)
        self.entry_monto_pago.pack(side="left", fill="x", expand=True, padx=(0, 6))
        ctk.CTkButton(inp_row, text="+ Abonar", width=96, height=44, fg_color=COLORS["blue"], font=("Segoe UI", 13, "bold"), command=self._agregar_pago_parcial).pack(side="right")

        self.box_pagos = ctk.CTkScrollableFrame(col3, fg_color="#141416", height=95, corner_radius=8)
        self.box_pagos.pack(fill="x", padx=16, pady=6)

        self.lbl_saldo_restante = ctk.CTkLabel(col3, text="Saldo Restante: $0.00 MXN", font=("Consolas", 15, "bold"), text_color=COLORS["amber"])
        self.lbl_saldo_restante.pack(anchor="e", padx=18, pady=(4, 2))

        self.lbl_cambio = ctk.CTkLabel(col3, text="Cambio: $0.00 MXN", font=("Consolas", 20, "bold"), text_color=COLORS["green"])
        self.lbl_cambio.pack(anchor="e", padx=18, pady=(2, 10))

        ctk.CTkButton(
            col3,
            text="DIVIDIR CUENTA (CU-06)",
            fg_color=COLORS["bg_control"],
            hover_color=COLORS["blue"],
            height=42,
            corner_radius=8,
            font=("Segoe UI", 13, "bold"),
            command=self._abrir_dividir_cuenta,
        ).pack(fill="x", padx=16, pady=(0, 8))

        self.btn_finalizar = ctk.CTkButton(
            col3,
            text="FINALIZAR VENTA",
            fg_color=COLORS["amber"],
            hover_color=COLORS["amber_dark"],
            text_color="#121212",
            font=("Segoe UI", 16, "bold"),
            height=52,
            corner_radius=10,
            state="disabled",
            command=self._finalizar_venta,
        )
        self.btn_finalizar.pack(side="bottom", fill="x", padx=16, pady=(0, 16))

    def _cargar_cuentas_abiertas(self):
        for w in self.list_mesas_cobro.winfo_children():
            w.destroy()
        conn = get_db_connection()
        if not conn:
            return
        try:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute(
                    """
                    SELECT m.id_mesa, m.numero_mesa, m.estado_mesa,
                           o.id_orden, o.total_orden, u.nombre_completo AS mesero
                    FROM public.mesa m
                    JOIN public.orden o ON m.id_mesa = o.id_mesa AND o.estado_orden = 'ABIERTA'
                    LEFT JOIN public.usuario u ON o.id_usuario_mesero = u.id_usuario
                    ORDER BY m.id_mesa
                    """
                )
                self.cuentas_abiertas = [dict(r) for r in cur.fetchall()]

            if not self.cuentas_abiertas:
                ctk.CTkLabel(self.list_mesas_cobro, text="No hay mesas con saldo pendiente.", font=("Segoe UI", 12), text_color=COLORS["text_muted"], wraplength=190).pack(pady=30)
                self.cuenta_sel = None
                self.items_cuenta.clear()
                self._refrescar_panel_cuenta()
                return

            for c in self.cuentas_abiertas:
                tot_iva = float(c["total_orden"]) * 1.16
                b = ctk.CTkButton(
                    self.list_mesas_cobro,
                    text=f"{c['numero_mesa']} (Folio #{c['id_orden']})\n${tot_iva:.2f} MXN",
                    height=56,
                    corner_radius=10,
                    fg_color=COLORS["amber_dark"] if (self.cuenta_sel and self.cuenta_sel["id_orden"] == c["id_orden"]) else COLORS["bg_control"],
                    font=("Segoe UI", 13, "bold"),
                    command=lambda x=c: self._seleccionar_cuenta(x),
                )
                b.pack(fill="x", pady=4)

            if not self.cuenta_sel or not any(x["id_orden"] == self.cuenta_sel["id_orden"] for x in self.cuentas_abiertas):
                self._seleccionar_cuenta(self.cuentas_abiertas[0])
        finally:
            conn.close()

    def _seleccionar_cuenta(self, cuenta: dict):
        self.cuenta_sel = cuenta
        self.pagos_parciales.clear()
        self.propina_monto = 0.0
        self.monto_objetivo_cobro = None
        self.entry_monto_pago.delete(0, "end")

        conn = get_db_connection()
        if conn:
            try:
                with conn.cursor(cursor_factory=RealDictCursor) as cur:
                    cur.execute(
                        """
                        SELECT d.id_detalle_orden, p.nombre_producto, d.cantidad, d.precio_unitario, d.subtotal, d.notas_modificadores
                        FROM public.detalle_orden d
                        JOIN public.producto p ON d.id_producto = p.id_producto
                        WHERE d.id_orden = %s AND COALESCE(d.estado_kds, 'PENDIENTE') <> 'CANCELADO'
                        ORDER BY d.id_detalle_orden
                        """,
                        (cuenta["id_orden"],),
                    )
                    self.items_cuenta = [dict(r) for r in cur.fetchall()]
            finally:
                conn.close()
        self._refrescar_panel_cuenta()

    def _toggle_propina(self):
        if not self.cuenta_sel:
            return
        sub = sum(float(i["subtotal"]) for i in self.items_cuenta)
        self.propina_monto = round(sub * 0.10, 2) if self.propina_monto == 0 else 0.0
        self._refrescar_panel_cuenta()

    def _get_totales_actuales(self):
        sub = sum(float(i["subtotal"]) for i in self.items_cuenta)
        iva = round(sub * 0.16, 2)
        total = round(sub + iva + self.propina_monto, 2)
        if self.monto_objetivo_cobro is not None:
            total = self.monto_objetivo_cobro
        return sub, iva, total

    def _refrescar_panel_cuenta(self):
        for w in self.list_detalle_cobro.winfo_children():
            w.destroy()

        if not self.cuenta_sel:
            self.lbl_cuenta_header.configure(text="Seleccione una cuenta para cobrar")
            self.lbl_sub.configure(text="Subtotal: $0.00 MXN")
            self.lbl_iva.configure(text="IVA (16%): $0.00 MXN")
            self.lbl_prop.configure(text="Propina: $0.00 MXN")
            self.lbl_total_cobro.configure(text="TOTAL: $0.00 MXN")
            self.btn_finalizar.configure(state="disabled")
            return

        self.lbl_cuenta_header.configure(text=f"Cuenta {self.cuenta_sel['numero_mesa']} · Folio #{self.cuenta_sel['id_orden']} (Mesero: {self.cuenta_sel.get('mesero', 'Luis')})")
        for it in self.items_cuenta:
            r = ctk.CTkFrame(self.list_detalle_cobro, fg_color="transparent")
            r.pack(fill="x", padx=8, pady=3)
            ctk.CTkLabel(r, text=f"{it['cantidad']}x {it['nombre_producto']}", font=("Segoe UI", 13, "bold"), text_color=COLORS["text_primary"]).pack(side="left")
            ctk.CTkLabel(r, text=f"${float(it['subtotal']):.2f}", font=("Consolas", 13), text_color=COLORS["text_secondary"]).pack(side="right")

        sub, iva, total = self._get_totales_actuales()
        self.lbl_sub.configure(text=f"Subtotal: ${sub:.2f} MXN")
        self.lbl_iva.configure(text=f"IVA (16%): ${iva:.2f} MXN")
        self.lbl_prop.configure(text=f"Propina: ${self.propina_monto:.2f} MXN")
        self.lbl_total_cobro.configure(text=f"TOTAL: ${total:.2f} MXN")
        self._recalcular_pagos()

    def _sel_metodo(self, metodo: str):
        self.metodo_activo = metodo
        for m, b in self.met_buttons.items():
            b.configure(fg_color=COLORS["amber_dark"] if m == metodo else COLORS["bg_control"])

    def _sumar_denominacion(self, val: int):
        try:
            actual = float(self.entry_monto_pago.get().strip() or 0)
        except ValueError:
            actual = 0.0
        self.entry_monto_pago.delete(0, "end")
        self.entry_monto_pago.insert(0, f"{actual + val:.2f}")

    def _monto_exacto(self):
        _, _, total = self._get_totales_actuales()
        pagado = sum(p["monto"] for p in self.pagos_parciales)
        restante = max(0.0, round(total - pagado, 2))
        self.entry_monto_pago.delete(0, "end")
        self.entry_monto_pago.insert(0, f"{restante:.2f}")

    def _agregar_pago_parcial(self):
        if not self.cuenta_sel:
            return
        try:
            monto = round(float(self.entry_monto_pago.get().strip()), 2)
            if monto <= 0:
                raise ValueError()
        except ValueError:
            messagebox.showwarning("Monto inválido", "Ingrese un monto numérico mayor a $0.00.")
            return

        self.pagos_parciales.append({"metodo": self.metodo_activo, "monto": monto})
        self.entry_monto_pago.delete(0, "end")
        self._recalcular_pagos()

    def _recalcular_pagos(self):
        for w in self.box_pagos.winfo_children():
            w.destroy()

        _, _, total = self._get_totales_actuales()
        total_recibido = round(sum(p["monto"] for p in self.pagos_parciales), 2)
        restante = max(0.0, round(total - total_recibido, 2))
        cambio = max(0.0, round(total_recibido - total, 2))

        for idx, p in enumerate(self.pagos_parciales):
            row = ctk.CTkFrame(self.box_pagos, fg_color="transparent")
            row.pack(fill="x", padx=6, pady=2)
            ctk.CTkLabel(row, text=f"{p['metodo']}: ${p['monto']:.2f}", font=("Consolas", 12, "bold"), text_color=COLORS["text_primary"]).pack(side="left")
            ctk.CTkButton(row, text="✕", width=26, height=20, fg_color=COLORS["red_dark"], command=lambda i=idx: self._quitar_pago(i)).pack(side="right")

        self.lbl_saldo_restante.configure(text=f"Saldo Restante: ${restante:.2f} MXN")
        self.lbl_cambio.configure(text=f"Cambio: ${cambio:.2f} MXN")

        # Caso de Prueba CP-12: Bloquear FINALIZAR VENTA mientras exista saldo pendiente
        if self.cuenta_sel and total > 0 and restante <= 0.009:
            self.btn_finalizar.configure(state="normal")
        else:
            self.btn_finalizar.configure(state="disabled")

    def _quitar_pago(self, idx: int):
        if 0 <= idx < len(self.pagos_parciales):
            self.pagos_parciales.pop(idx)
            self._recalcular_pagos()

    def _abrir_dividir_cuenta(self):
        if not self.cuenta_sel:
            return
        _, _, total = self._get_totales_actuales()

        def aplicar_subcuenta(monto_sub: float, desc: str):
            self.monto_objetivo_cobro = monto_sub
            self.pagos_parciales.clear()
            self.lbl_cuenta_header.configure(text=f"{self.cuenta_sel['numero_mesa']} — {desc}")
            self._refrescar_panel_cuenta()

        DividirCuentaModal(self, self.cuenta_sel["numero_mesa"], total, self.items_cuenta, aplicar_subcuenta)

    def _finalizar_venta(self):
        if not self.cuenta_sel:
            return
        sub, iva, total = self._get_totales_actuales()
        total_recibido = round(sum(p["monto"] for p in self.pagos_parciales), 2)
        cambio = max(0.0, round(total_recibido - total, 2))
        hubo_efectivo = any(p["metodo"] == "Efectivo" for p in self.pagos_parciales)

        conn = get_db_connection(autocommit=False)
        if not conn:
            return

        try:
            with conn.cursor() as cur:
                turno_id = get_turno_activo()
                id_orden = self.cuenta_sel["id_orden"]

                # Registrar cada línea de pago en PAGO (soporta cobro mixto CLIP + Efectivo + SPEI)
                saldo_por_aplicar = total
                for p in self.pagos_parciales:
                    aplicado = min(saldo_por_aplicar, p["monto"])
                    cambio_linea = cambio if (p["metodo"] == "Efectivo" and p["monto"] > aplicado) else 0.0
                    cur.execute(
                        """
                        INSERT INTO public.pago (id_orden, id_turno, metodo_pago, monto_pagado, monto_recibido, cambio_devuelto, propina, fecha_hora_pago)
                        VALUES (%s, %s, %s, %s, %s, %s, %s, NOW())
                        """,
                        (id_orden, turno_id, p["metodo"], aplicado, p["monto"], cambio_linea, self.propina_monto),
                    )
                    saldo_por_aplicar = max(0.0, round(saldo_por_aplicar - aplicado, 2))

                # Cerrar ORDEN y liberar MESA
                cur.execute("UPDATE public.orden SET estado_orden = 'COBRADA', fecha_hora_cierre = NOW() WHERE id_orden = %s", (id_orden,))
                cur.execute("UPDATE public.mesa SET estado_mesa = 'DISPONIBLE' WHERE id_mesa = %s", (self.cuenta_sel["id_mesa"],))

                # Ejecutar descuento automático por ESCANDALLO (CU-09)
                alertas_stock = descontar_inventario_por_escandallo(cur, id_orden)

                if hubo_efectivo:
                    registrar_auditoria(
                        "APERTURA_GAVETA_VENTA",
                        f"Cobro Folio #{id_orden} (${total:.2f} MXN) con efectivo. Pulso RJ-11 enviado.",
                        id_usuario=self.user_info.get("id_usuario", 4),
                        rol_usuario=self.user_info.get("nombre_rol", "Cajero"),
                        cur=cur,
                    )

            conn.commit()

            ticket_info = {
                "folio": id_orden,
                "fecha": datetime.now().strftime("%d/%m/%Y %H:%M:%S"),
                "mesa": self.cuenta_sel["numero_mesa"],
                "mesero": self.cuenta_sel.get("mesero") or "Luis",
                "cajero": self.user_info.get("nombre_completo", "Manuel O."),
                "items": self.items_cuenta,
                "subtotal": sub,
                "iva": iva,
                "propina": self.propina_monto,
                "total": total,
                "metodos": " + ".join(f"{p['metodo']} (${p['monto']:.2f})" for p in self.pagos_parciales),
                "recibido": total_recibido,
                "cambio": cambio,
                "abrio_gaveta": hubo_efectivo,
            }
            TicketPOSModal(self, ticket_info)

            if alertas_stock:
                messagebox.showwarning("Alerta de Stock Mínimo (CU-11)", "Insumos por debajo del umbral mínimo:\n• " + "\n• ".join(alertas_stock))

            self.cuenta_sel = None
            self.pagos_parciales.clear()
            self._cargar_cuentas_abiertas()
        except psycopg2.Error as e:
            conn.rollback()
            messagebox.showerror("Error ACID", f"No se pudo completar la liquidación: {e}")
        finally:
            conn.close()

    # -----------------------------------------------------------------------
    # SUBVISTA 2: ARQUEO CIEGO Y CORTE NOCTURNO REPORTE Z (CU-13 / RF13)
    # -----------------------------------------------------------------------
    def _build_subvista_arqueo(self):
        self.view_arqueo = ctk.CTkFrame(self.body, fg_color="transparent")

        left = ctk.CTkFrame(self.view_arqueo, fg_color=COLORS["bg_panel"], corner_radius=12)
        left.pack(side="left", fill="both", expand=True, padx=(0, 12))

        ctk.CTkLabel(left, text="Plantilla de Captura Ciega de Efectivo y Vouchers (CU-13)", font=("Segoe UI", 17, "bold"), text_color=COLORS["amber"]).pack(anchor="w", padx=20, pady=(16, 4))
        ctk.CTkLabel(left, text="El teórico del sistema permanece oculto hasta confirmar el conteo físico.", font=("Segoe UI", 12), text_color=COLORS["text_secondary"]).pack(anchor="w", padx=20, pady=(0, 12))

        grid_den = ctk.CTkFrame(left, fg_color="transparent")
        grid_den.pack(fill="x", padx=20)

        self.den_entries = {}
        for idx, den in enumerate([500, 200, 100, 50, 20]):
            ctk.CTkLabel(grid_den, text=f"Billetes de ${den}:", font=("Segoe UI", 13, "bold")).grid(row=idx, column=0, sticky="w", pady=4)
            ent = ctk.CTkEntry(grid_den, placeholder_text="0", width=110, height=36, font=("Consolas", 14, "bold"))
            ent.grid(row=idx, column=1, padx=12, pady=4)
            self.den_entries[den] = ent

        ctk.CTkLabel(grid_den, text="Monedas / Morralla ($):", font=("Segoe UI", 13, "bold")).grid(row=5, column=0, sticky="w", pady=4)
        self.ent_monedas = ctk.CTkEntry(grid_den, placeholder_text="0.00", width=110, height=36, font=("Consolas", 14, "bold"))
        self.ent_monedas.grid(row=5, column=1, padx=12, pady=4)

        ctk.CTkLabel(grid_den, text="Total Vouchers CLIP ($):", font=("Segoe UI", 13, "bold")).grid(row=0, column=2, sticky="w", padx=(24, 0), pady=4)
        self.ent_clip = ctk.CTkEntry(grid_den, placeholder_text="0.00", width=130, height=36, font=("Consolas", 14, "bold"))
        self.ent_clip.grid(row=0, column=3, padx=10, pady=4)

        ctk.CTkLabel(grid_den, text="Transferencias SPEI ($):", font=("Segoe UI", 13, "bold")).grid(row=1, column=2, sticky="w", padx=(24, 0), pady=4)
        self.ent_spei = ctk.CTkEntry(grid_den, placeholder_text="0.00", width=130, height=36, font=("Consolas", 14, "bold"))
        self.ent_spei.grid(row=1, column=3, padx=10, pady=4)

        ctk.CTkLabel(grid_den, text="Retiros Caja Chica ($):", font=("Segoe UI", 13, "bold")).grid(row=2, column=2, sticky="w", padx=(24, 0), pady=4)
        self.ent_retiros = ctk.CTkEntry(grid_den, placeholder_text="0.00", width=130, height=36, font=("Consolas", 14, "bold"))
        self.ent_retiros.grid(row=2, column=3, padx=10, pady=4)

        ctk.CTkLabel(left, text="Nota aclaratoria (obligatoria si |Diferencia| > $100 MXN):", font=("Segoe UI", 12), text_color=COLORS["text_secondary"]).pack(anchor="w", padx=20, pady=(12, 4))
        self.ent_nota_arqueo = ctk.CTkEntry(left, placeholder_text="Observaciones del turno...", height=38)
        self.ent_nota_arqueo.pack(fill="x", padx=20, pady=(0, 14))

        ctk.CTkButton(
            left,
            text="CONFIRMAR DECLARACIÓN DE ARQUEO Y GENERAR REPORTE Z",
            fg_color=COLORS["amber"],
            hover_color=COLORS["amber_dark"],
            text_color="#121212",
            font=("Segoe UI", 14, "bold"),
            height=50,
            corner_radius=10,
            command=self._ejecutar_arqueo_ciego,
        ).pack(fill="x", padx=20, pady=(0, 18))

        # Panel Derecho: Reporte Z resultante
        right = ctk.CTkFrame(self.view_arqueo, fg_color=COLORS["bg_panel"], width=420, corner_radius=12)
        right.pack(side="right", fill="y", padx=(12, 0))
        right.pack_propagate(False)

        ctk.CTkLabel(right, text="Reporte Z de Corte Nocturno", font=("Segoe UI", 17, "bold"), text_color=COLORS["green"]).pack(anchor="w", padx=18, pady=(16, 8))
        self.txt_reporte_z = ctk.CTkTextbox(right, font=("Consolas", 12), fg_color="#0D0D0D", text_color="#E5E7EB")
        self.txt_reporte_z.pack(fill="both", expand=True, padx=16, pady=(0, 16))
        self.txt_reporte_z.insert("1.0", "Complete el conteo físico ciego y presione\n'CONFIRMAR DECLARACIÓN DE ARQUEO' para emitir el Reporte Z.")

    def _ejecutar_arqueo_ciego(self):
        conn = get_db_connection(autocommit=False)
        if not conn:
            return

        try:
            with conn.cursor() as cur:
                # Regla CU-13 Flujo A2: Bloquear si existen mesas aún abiertas
                cur.execute("SELECT COUNT(*) FROM public.mesa WHERE estado_mesa <> 'DISPONIBLE'")
                mesas_abiertas = cur.fetchone()[0]
                if mesas_abiertas > 0:
                    messagebox.showerror("Corte Bloqueado (CU-13 A2)", f"Existen {mesas_abiertas} mesa(s) aún abiertas. Liquide todas las cuentas antes de cerrar turno.")
                    return

                efectivo_contado = 0.0
                for den, ent in self.den_entries.items():
                    piezas = int(ent.get().strip() or 0)
                    efectivo_contado += den * piezas
                efectivo_contado += float(self.ent_monedas.get().strip() or 0)
                clip_decl = float(self.ent_clip.get().strip() or 0)
                spei_decl = float(self.ent_spei.get().strip() or 0)
                retiros = float(self.ent_retiros.get().strip() or 0)

                turno_id = get_turno_activo()
                cur.execute("SELECT monto_inicial FROM public.turno_caja WHERE id_turno = %s", (turno_id,))
                row_t = cur.fetchone()
                fondo_inicial = float(row_t[0]) if row_t else 1500.0

                cur.execute(
                    """
                    SELECT
                        COALESCE(SUM(CASE WHEN metodo_pago = 'Efectivo' THEN monto_pagado ELSE 0 END), 0),
                        COALESCE(SUM(CASE WHEN metodo_pago = 'Tarjeta CLIP' THEN monto_pagado ELSE 0 END), 0),
                        COALESCE(SUM(CASE WHEN metodo_pago = 'SPEI' THEN monto_pagado ELSE 0 END), 0)
                    FROM public.pago
                    WHERE id_turno = %s
                    """,
                    (turno_id,),
                )
                v_efec, v_clip, v_spei = [float(x) for x in cur.fetchone()]

                teorico_efectivo = round(fondo_inicial + v_efec - retiros, 2)
                diferencia = round(efectivo_contado - teorico_efectivo, 2)
                nota = self.ent_nota_arqueo.get().strip()

                # Regla CU-13 Flujo A1: Diferencia > $100 MXN exige nota aclaratoria
                if abs(diferencia) > 100.0 and not nota:
                    messagebox.showwarning("Nota Obligatoria (CU-13 A1)", f"La diferencia de arqueo (${diferencia:+.2f} MXN) supera los $100.00 MXN. Capture una nota aclaratoria.")
                    return

                cur.execute(
                    """
                    UPDATE public.turno_caja
                    SET fecha_cierre = NOW(),
                        monto_efectivo_declarado = %s,
                        monto_sistema_calculado = %s,
                        diferencia_arqueo = %s,
                        nota_aclaratoria = %s,
                        estado = 'cerrado'
                    WHERE id_turno = %s
                    """,
                    (efectivo_contado, teorico_efectivo, diferencia, nota or "Cuadrado sin novedades", turno_id),
                )

                # Abrir automáticamente el siguiente turno operativo
                cur.execute(
                    "INSERT INTO public.turno_caja (id_usuario, fecha_apertura, monto_inicial, estado) VALUES (%s, NOW(), 1500.00, 'abierto')",
                    (self.user_info.get("id_usuario", 4),),
                )

                registrar_auditoria(
                    "CORTE_ARQUEO_CIEGO",
                    f"Reporte Z Turno #{turno_id}: Declarado ${efectivo_contado:.2f} vs Teórico ${teorico_efectivo:.2f} (Dif: ${diferencia:+.2f})",
                    id_usuario=self.user_info.get("id_usuario", 4),
                    rol_usuario=self.user_info.get("nombre_rol", "Cajero"),
                    cur=cur,
                )

            conn.commit()

            dictamen = "CUADRADO" if abs(diferencia) < 0.01 else ("SOBRANTE" if diferencia > 0 else "FALTANTE")
            rep = "\n".join([
                "==========================================",
                f"      REPORTE Z — CORTE TURNO #{turno_id}",
                f"Fecha: {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}",
                f"Cajero: {self.user_info.get('nombre_completo', 'Manuel O.')}",
                "==========================================",
                f"Fondo Fijo Inicial:      ${fondo_inicial:>10.2f}",
                f"Ventas Efectivo Sistema: ${v_efec:>10.2f}",
                f"Retiros Caja Chica:     -${retiros:>10.2f}",
                "------------------------------------------",
                f"TEÓRICO EFECTIVO CAJA:    ${teorico_efectivo:>10.2f}",
                f"DECLARADO FÍSICO CIEGO:  ${efectivo_contado:>10.2f}",
                f"DIFERENCIA ARQUEO:       ${diferencia:>+10.2f} [{dictamen}]",
                "------------------------------------------",
                f"CLIP Sistema / Decl.:    ${v_clip:.2f} / ${clip_decl:.2f}",
                f"SPEI Sistema / Decl.:    ${v_spei:.2f} / ${spei_decl:.2f}",
                f"Nota: {nota or 'Sin observaciones'}",
                "==========================================",
            ])
            self.txt_reporte_z.delete("1.0", "end")
            self.txt_reporte_z.insert("1.0", rep)
            messagebox.showinfo("Corte Completado", f"Reporte Z generado ({dictamen}). Nuevo turno abierto.")
        except psycopg2.Error as e:
            conn.rollback()
            messagebox.showerror("Error", f"Error al cerrar turno: {e}")
        finally:
            conn.close()