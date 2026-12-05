"""
Pantalla de Consulta C-02: Monitor KDS de Cocina y Registro de Mermas
CU-04 / RF04 y CU-12 / RF12 — Sistema Integral POS «La Taquería Tradicional»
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

from db import COLORS, get_db_connection, registrar_auditoria
from gui.modals import PinAdminModal


class RegistrarMermaModal(ctk.CTkToplevel):
    """Modal KDS de Declaración Operativa de Merma en 3 toques (CU-12 / RF12)."""

    CAUSAS = ["Carne quemada", "Caída al piso", "Grasa/hueso", "Descomposición"]

    def __init__(self, master, user_info: dict, on_saved=None):
        super().__init__(master)
        self.user_info = user_info
        self.on_saved = on_saved
        self.insumos_map = {}

        self.title("Declaración Rápida de Merma — CU-12")
        self.geometry("480x470")
        self.configure(fg_color=COLORS["bg_canvas"])
        self.transient(master)
        self.grab_set()

        self.var_causa = ctk.StringVar(value=self.CAUSAS[0])
        self._build_ui()
        self._cargar_insumos()
        self._center()

    def _center(self):
        self.update_idletasks()
        x = (self.winfo_screenwidth() - 480) // 2
        y = (self.winfo_screenheight() - 470) // 2
        self.geometry(f"+{x}+{y}")

    def _build_ui(self):
        ctk.CTkLabel(self, text="⚠️ Registrar Merma en Cocina", font=("Segoe UI", 20, "bold"), text_color=COLORS["red"]).pack(pady=(18, 4))
        ctk.CTkLabel(self, text="Mermas > 1.000 kg requieren PIN de Administrador (CU-12 A1)", font=("Segoe UI", 11), text_color=COLORS["text_secondary"]).pack(pady=(0, 14))

        ctk.CTkLabel(self, text="1. Insumo afectado:", font=("Segoe UI", 13, "bold"), text_color=COLORS["text_primary"]).pack(anchor="w", padx=28)
        self.combo_insumo = ctk.CTkComboBox(self, values=["Cargando..."], state="readonly", height=42)
        self.combo_insumo.pack(fill="x", padx=28, pady=(4, 12))

        ctk.CTkLabel(self, text="2. Cantidad desperdiciada (kg o pzas):", font=("Segoe UI", 13, "bold"), text_color=COLORS["text_primary"]).pack(anchor="w", padx=28)
        self.entry_cant = ctk.CTkEntry(self, placeholder_text="Ej. 0.350", font=("Consolas", 16, "bold"), height=42)
        self.entry_cant.pack(fill="x", padx=28, pady=(4, 12))

        ctk.CTkLabel(self, text="3. Motivo de merma:", font=("Segoe UI", 13, "bold"), text_color=COLORS["text_primary"]).pack(anchor="w", padx=28)
        causas_grid = ctk.CTkFrame(self, fg_color=COLORS["bg_panel"], corner_radius=10)
        causas_grid.pack(fill="x", padx=28, pady=(6, 16))
        for idx, c in enumerate(self.CAUSAS):
            ctk.CTkRadioButton(causas_grid, text=c, variable=self.var_causa, value=c, fg_color=COLORS["red"], font=("Segoe UI", 12)).grid(row=idx // 2, column=idx % 2, sticky="w", padx=14, pady=8)

        btns = ctk.CTkFrame(self, fg_color="transparent")
        btns.pack(fill="x", padx=28, pady=(0, 18))
        ctk.CTkButton(btns, text="Descartar", height=46, fg_color=COLORS["bg_control"], command=self.destroy).pack(side="left", fill="x", expand=True, padx=(0, 6))
        ctk.CTkButton(btns, text="CONFIRMAR MERMA", height=46, fg_color=COLORS["red"], hover_color=COLORS["red_dark"], font=("Segoe UI", 14, "bold"), command=self._guardar).pack(side="right", fill="x", expand=True, padx=(6, 0))

    def _cargar_insumos(self):
        conn = get_db_connection()
        if not conn:
            return
        try:
            with conn.cursor() as cur:
                cur.execute("SELECT id_insumo, nombre_insumo, unidad_medida FROM public.insumo ORDER BY id_insumo")
                rows = cur.fetchall()
                self.insumos_map = {f"{nom} ({uni})": (iid, nom, uni) for iid, nom, uni in rows}
                vals = list(self.insumos_map.keys())
                if vals:
                    self.combo_insumo.configure(values=vals)
                    self.combo_insumo.set(vals[0])
        finally:
            conn.close()

    def _guardar(self):
        sel = self.combo_insumo.get()
        if sel not in self.insumos_map:
            return
        try:
            cant = Decimal(self.entry_cant.get().strip())
            if cant <= 0:
                raise ValueError()
        except Exception:
            messagebox.showwarning("Cantidad inválida", "Ingrese una cantidad numérica mayor a 0 (ej. 0.350).")
            return

        id_insumo, nom_insumo, uni = self.insumos_map[sel]
        causa = self.var_causa.get()

        def persistir(id_autorizador=None, nombre_auth=""):
            conn = get_db_connection(autocommit=False)
            if not conn:
                return
            try:
                with conn.cursor() as cur:
                    cur.execute("UPDATE public.insumo SET stock_actual = stock_actual - %s WHERE id_insumo = %s", (cant, id_insumo))
                    cur.execute(
                        """
                        INSERT INTO public.registro_merma (id_insumo, id_usuario, id_autorizador, cantidad_merma, motivo, fecha_hora)
                        VALUES (%s, %s, %s, %s, %s, NOW())
                        """,
                        (id_insumo, self.user_info.get("id_usuario", 5), id_autorizador, cant, causa),
                    )
                    registrar_auditoria(
                        "REGISTRO_MERMA",
                        f"Merma de {cant} {uni} de {nom_insumo} ({causa}). Autorizador: {nombre_auth or 'No requerido'}",
                        id_usuario=self.user_info.get("id_usuario", 5),
                        rol_usuario=self.user_info.get("nombre_rol", "Cocina"),
                        cur=cur,
                    )
                conn.commit()
                messagebox.showinfo("Merma Registrada", f"Descontados {cant} {uni} de {nom_insumo} del inventario teórico.")
                if self.on_saved:
                    self.on_saved()
                self.destroy()
            except psycopg2.Error as e:
                conn.rollback()
                messagebox.showerror("Error", f"Error al registrar merma: {e}")
            finally:
                conn.close()

        # Flujo Alternativo A1 (CU-12): Merma > 1.0 kg exige PIN Administrador
        if uni == "kg" and cant > Decimal("1.000"):
            PinAdminModal(
                self,
                accion_titulo=f"Merma crítica de {cant} kg de {nom_insumo} (> 1.000 kg)",
                require_motivo=False,
                on_authorized=lambda admin, _: persistir(admin["id_usuario"], admin["nombre_completo"]),
            )
        else:
            persistir()


class KDSCocinaFrame(ctk.CTkFrame):
    """Pantalla C-02: Monitor KDS de Cocina por Estación (CU-04 / RF04)."""

    def __init__(self, master, user_info=None, **kwargs):
        super().__init__(master, fg_color=COLORS["bg_canvas"], **kwargs)
        self.user_info = user_info or {"id_usuario": 5, "nombre_completo": "Don Chema", "nombre_rol": "Cocina"}
        self.estacion_filtro = None
        self.est_buttons = {}

        self._build_ui()
        self._cargar_tickets_kds()
        self._poll_kds()

    def _build_ui(self):
        header = ctk.CTkFrame(self, fg_color="transparent", height=64)
        header.pack(fill="x", padx=28, pady=(18, 8))

        left = ctk.CTkFrame(header, fg_color="transparent")
        left.pack(side="left")
        ctk.CTkLabel(left, text="Monitor KDS Cocina — Ruteo en Tiempo Real", font=("Segoe UI", 24, "bold"), text_color=COLORS["text_primary"]).pack(anchor="w")
        ctk.CTkLabel(left, text="● Sincronía Trompo (2 min) / Plancha (7 min) · 100% Offline LAN", font=("Segoe UI", 12, "bold"), text_color=COLORS["green"]).pack(anchor="w")

        right = ctk.CTkFrame(header, fg_color="transparent")
        right.pack(side="right")

        self.lbl_contador = ctk.CTkLabel(right, text="0 ÓRDENES PENDIENTES", font=("Consolas", 14, "bold"), text_color=COLORS["amber"])
        self.lbl_contador.pack(side="left", padx=16)

        ctk.CTkButton(
            right,
            text="⚠️ REGISTRAR MERMA",
            fg_color="#3B1818",
            hover_color=COLORS["red"],
            border_width=2,
            border_color=COLORS["red"],
            text_color="#FCA5A5",
            font=("Segoe UI", 13, "bold"),
            height=46,
            corner_radius=10,
            command=self._abrir_merma,
        ).pack(side="left")

        # Filtros por Estación KDS
        bar = ctk.CTkFrame(self, fg_color="transparent")
        bar.pack(fill="x", padx=28, pady=(6, 10))
        for eid, label in [(None, "Todas las Estaciones"), (1, "🔥 Estación 1: Trompo (Pastor)"), (2, "🍳 Estación 2: Plancha"), (3, "🥤 Estación 3: Barra (Bebidas)")]:
            btn = ctk.CTkButton(
                bar,
                text=label,
                height=40,
                corner_radius=8,
                fg_color=COLORS["amber_dark"] if eid is None else COLORS["bg_panel"],
                hover_color=COLORS["amber"],
                font=("Segoe UI", 12, "bold"),
                command=lambda x=eid: self._set_estacion(x),
            )
            btn.pack(side="left", padx=(0, 10))
            self.est_buttons[eid] = btn

        self.cards_scroll = ctk.CTkScrollableFrame(self, fg_color="transparent")
        self.cards_scroll.pack(fill="both", expand=True, padx=20, pady=8)

    def _set_estacion(self, eid):
        self.estacion_filtro = eid
        for k, b in self.est_buttons.items():
            b.configure(fg_color=COLORS["amber_dark"] if k == eid else COLORS["bg_panel"])
        self._cargar_tickets_kds()

    def _abrir_merma(self):
        RegistrarMermaModal(self, self.user_info, on_saved=self._cargar_tickets_kds)

    def _cargar_tickets_kds(self):
        if not self.winfo_exists():
            return
        for w in self.cards_scroll.winfo_children():
            w.destroy()

        conn = get_db_connection()
        if not conn:
            return

        try:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                sql = """
                    SELECT
                        o.id_orden,
                        m.numero_mesa,
                        MIN(COALESCE(d.fecha_creacion_item, o.fecha_hora_creacion)) AS inicio_item,
                        ARRAY_AGG(d.id_detalle_orden ORDER BY d.id_detalle_orden) AS detalle_ids,
                        ARRAY_AGG(d.cantidad || 'x ' || p.nombre_producto || ' | ' || COALESCE(d.notas_modificadores,'') || ' [' || e.nombre_estacion || ']' ORDER BY d.id_detalle_orden) AS lineas,
                        ARRAY_AGG(DISTINCT d.estado_kds) AS estados,
                        COUNT(DISTINCT d.id_estacion_kds) AS num_estaciones
                    FROM public.detalle_orden d
                    JOIN public.orden o ON d.id_orden = o.id_orden
                    JOIN public.mesa m ON o.id_mesa = m.id_mesa
                    JOIN public.producto p ON d.id_producto = p.id_producto
                    JOIN public.estacion_kds e ON d.id_estacion_kds = e.id_estacion
                    WHERE o.estado_orden = 'ABIERTA'
                      AND COALESCE(d.estado_kds, 'PENDIENTE') IN ('PENDIENTE', 'PREPARANDO')
                """
                params = []
                if self.estacion_filtro is not None:
                    sql += " AND d.id_estacion_kds = %s"
                    params.append(self.estacion_filtro)
                sql += " GROUP BY o.id_orden, m.numero_mesa ORDER BY inicio_item ASC;"
                cur.execute(sql, params)
                tickets = cur.fetchall()

            self.lbl_contador.configure(text=f"{len(tickets)} ÓRDENES PENDIENTES")

            if not tickets:
                ctk.CTkLabel(self.cards_scroll, text="✓ Cocina al día — Sin comandas pendientes en esta estación.", font=("Segoe UI", 16), text_color=COLORS["green"]).pack(pady=60)
                return

            row, col = 0, 0
            for tk in tickets:
                mins = int((datetime.now() - tk["inicio_item"]).total_seconds() / 60) if tk["inicio_item"] else 0
                en_prep = "PREPARANDO" in tk["estados"]

                if mins >= 6:
                    borde, badge_txt, btn_txt, btn_col = COLORS["red"], "DEMORADO", "DESPACHAR YA", COLORS["red"]
                elif en_prep:
                    borde, badge_txt, btn_txt, btn_col = COLORS["amber"], "PREPARANDO", "ENTREGADO", COLORS["amber"]
                else:
                    borde, badge_txt, btn_txt, btn_col = COLORS["green"], "NUEVO", "PREPARAR", COLORS["green"]

                card = ctk.CTkFrame(self.cards_scroll, fg_color=COLORS["bg_card"], corner_radius=16, border_width=2, border_color=borde, height=300)
                card.grid(row=row, column=col, padx=12, pady=12, sticky="nsew")
                card.pack_propagate(False)
                self.cards_scroll.grid_columnconfigure(col, weight=1)

                top = ctk.CTkFrame(card, fg_color="transparent")
                top.pack(fill="x", padx=16, pady=(14, 6))
                ctk.CTkLabel(top, text=f"Folio #{tk['id_orden']} · {tk['numero_mesa']}", font=("Segoe UI", 16, "bold"), text_color=COLORS["text_primary"]).pack(side="left")

                badge = ctk.CTkFrame(top, fg_color=borde, corner_radius=6)
                badge.pack(side="right")
                ctk.CTkLabel(badge, text=badge_txt, font=("Segoe UI", 11, "bold"), text_color="#121212" if borde == COLORS["amber"] else "#FFFFFF").pack(padx=8, pady=2)

                sub_top = ctk.CTkFrame(card, fg_color="transparent")
                sub_top.pack(fill="x", padx=16, pady=(0, 8))
                ctk.CTkLabel(sub_top, text=f"⏱ Tiempo: {mins} min", font=("Consolas", 13, "bold"), text_color=borde).pack(side="left")

                # Plan de revisión Prototipo 3: Alerta visual "¡CORTAR YA!" al minuto 5 en órdenes mixtas
                if mins >= 5 and tk["num_estaciones"] > 1:
                    ctk.CTkLabel(sub_top, text="⚡ ¡CORTAR YA!", font=("Segoe UI", 14, "bold"), text_color=COLORS["amber"]).pack(side="right")

                items_box = ctk.CTkScrollableFrame(card, fg_color="#141416", corner_radius=8)
                items_box.pack(fill="both", expand=True, padx=14, pady=(0, 10))
                for ln in tk["lineas"]:
                    ctk.CTkLabel(items_box, text=f"• {ln}", font=("Segoe UI", 12, "bold"), text_color=COLORS["text_primary"], wraplength=290, justify="left").pack(anchor="w", padx=8, pady=3)

                siguiente_estado = "DESPACHADO" if (mins >= 6 or en_prep) else "PREPARANDO"
                ctk.CTkButton(
                    card,
                    text=btn_txt,
                    fg_color=btn_col,
                    text_color="#121212" if btn_col == COLORS["amber"] else "#FFFFFF",
                    font=("Segoe UI", 14, "bold"),
                    height=46,
                    corner_radius=10,
                    command=lambda ids=tk["detalle_ids"], est=siguiente_estado: self._avanzar_estado_kds(ids, est),
                ).pack(side="bottom", fill="x", padx=14, pady=(0, 14))

                col += 1
                if col > 2:
                    col = 0
                    row += 1
        finally:
            conn.close()

    def _avanzar_estado_kds(self, detalle_ids: list, nuevo_estado: str):
        conn = get_db_connection()
        if not conn:
            return
        try:
            with conn.cursor() as cur:
                cur.execute(
                    "UPDATE public.detalle_orden SET estado_kds = %s WHERE id_detalle_orden = ANY(%s)",
                    (nuevo_estado, detalle_ids),
                )
            self._cargar_tickets_kds()
        finally:
            conn.close()

    def _poll_kds(self):
        if self.winfo_exists():
            if self.winfo_ismapped():
                self._cargar_tickets_kds()
            self.after(5000, self._poll_kds)