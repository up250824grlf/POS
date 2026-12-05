"""
Pantalla de Consulta C-01: Mapa Gráfico de Mesas — Salón Principal (CU-02 / RF02)
Contenedor Principal Integrado del Sistema POS «La Taquería Tradicional»
"""

import os
import sys
import subprocess
from datetime import datetime
import customtkinter as ctk
from tkinter import simpledialog
import psycopg2
from psycopg2.extras import RealDictCursor

CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
SRC_DIR = os.path.dirname(CURRENT_DIR)
if SRC_DIR not in sys.path:
    sys.path.insert(0, SRC_DIR)

from db import COLORS, get_db_connection, ensure_schema_and_seed, get_usuario_info, get_insumos_criticos
from gui.comanda_movil import ComandaMovilFrame
from gui.kds_cocina import KDSCocinaFrame
from gui.caja_terminal import CajaTerminalFrame
from gui.operacion_admin import OperacionAdminFrame

ctk.set_appearance_mode("Dark")
ctk.set_default_color_theme("dark-blue")

STATUS_MAP = {
    "DISPONIBLE": {"color": COLORS["green"], "label": "LIBRE"},
    "OCUPADA": {"color": COLORS["blue"], "label": "OCUPADA"},
    "EN_CUENTA": {"color": COLORS["amber"], "label": "CUENTA"},
    "demora": {"color": COLORS["red"], "label": "DEMORA > 15M"},
}


class MesaMapaApp(ctk.CTk):
    def __init__(self, user_id=None, turno_id=None):
        super().__init__()
        ensure_schema_and_seed()

        self.user_id = user_id or 2
        self.turno_id = turno_id or 1
        self.user_info = get_usuario_info(self.user_id)

        self.title("La Taquería POS — Sistema Integral Offline LAN")
        self.geometry("1280x800")
        self.minsize(1024, 768)
        self.configure(fg_color=COLORS["bg_canvas"])

        self.card_widgets = {}
        self.nav_buttons = {}
        self.active_views = {}

        self._build_layout()
        self._start_clock()
        self._start_refresh_loop()

        # Enrutamiento inicial según rol del usuario autenticado (CU-01 Paso 4)
        rol = self.user_info.get("nombre_rol", "Mesero").lower()
        if rol == "cocina":
            self.mostrar_kds()
        elif rol == "cajero":
            self.mostrar_caja()
        elif rol == "administrador":
            self.mostrar_operacion()
        else:
            self.mostrar_mapa()

    def _build_layout(self):
        sidebar = ctk.CTkFrame(self, fg_color=COLORS["bg_panel"], width=104, corner_radius=0)
        sidebar.pack(side="left", fill="y")
        sidebar.pack_propagate(False)

        ctk.CTkLabel(sidebar, text="🌮\nPOS", font=("Segoe UI", 22, "bold"), text_color=COLORS["amber"]).pack(pady=(18, 26))

        nav_items = [
            ("mesas", "🗺️\nMesas", self.mostrar_mapa),
            ("comanda", "📝\nComanda", lambda: self.mostrar_comanda(1, "Mesa 1")),
            ("kds", "🍳\nCocina", self.mostrar_kds),
            ("caja", "💰\nCaja", self.mostrar_caja),
            ("operacion", "⚙️\nOperación", self.mostrar_operacion),
        ]
        for key, text, cmd in nav_items:
            btn = ctk.CTkButton(
                sidebar,
                text=text,
                fg_color="transparent",
                hover_color=COLORS["amber"],
                corner_radius=10,
                width=84,
                height=62,
                font=("Segoe UI", 12, "bold"),
                command=cmd,
            )
            btn.pack(pady=7, padx=10)
            self.nav_buttons[key] = btn

        ctk.CTkButton(
            sidebar,
            text="🔒\nSalir",
            fg_color="transparent",
            hover_color=COLORS["red"],
            corner_radius=10,
            width=84,
            height=54,
            font=("Segoe UI", 11, "bold"),
            command=self._cerrar_sesion,
        ).pack(side="bottom", pady=14, padx=10)

        self.main_content = ctk.CTkFrame(self, fg_color=COLORS["bg_canvas"], corner_radius=0)
        self.main_content.pack(side="left", fill="both", expand=True)

        self._build_vista_mapa()

    def _set_nav_active(self, key: str):
        for k, b in self.nav_buttons.items():
            b.configure(fg_color=COLORS["amber_dark"] if k == key else "transparent")
        for view in self.active_views.values():
            view.pack_forget()

    def _build_vista_mapa(self):
        self.vista_mapa = ctk.CTkFrame(self.main_content, fg_color="transparent")
        self.active_views["mesas"] = self.vista_mapa

        header = ctk.CTkFrame(self.vista_mapa, fg_color=COLORS["bg_canvas"], height=70)
        header.pack(fill="x", padx=28, pady=(18, 0))

        titles_frame = ctk.CTkFrame(header, fg_color="transparent")
        titles_frame.pack(side="left")

        ctk.CTkLabel(
            titles_frame,
            text="Mapa de Mesas — Salón Principal",
            font=("Segoe UI", 24, "bold"),
            text_color=COLORS["text_primary"],
        ).pack(anchor="w")

        ctk.CTkLabel(
            titles_frame,
            text="● 100% Offline LAN | Servidor Local PostgreSQL",
            font=("Segoe UI", 12, "bold"),
            text_color=COLORS["green"],
        ).pack(anchor="w")

        user_frame = ctk.CTkFrame(header, fg_color="transparent")
        user_frame.pack(side="right")

        self.clock_lbl = ctk.CTkLabel(
            user_frame,
            text=datetime.now().strftime("%H:%M:%S"),
            font=("Consolas", 16, "bold"),
            text_color=COLORS["text_primary"],
        )
        self.clock_lbl.pack(side="left", padx=18)

        ctk.CTkLabel(
            user_frame,
            text=f"👤 {self.user_info['nombre_rol']}: {self.user_info['nombre_completo']}",
            font=("Segoe UI", 14, "bold"),
            text_color=COLORS["amber"],
        ).pack(side="left")

        # Banner de alertas de stock crítico (CU-11)
        self.banner_alerta = ctk.CTkLabel(
            self.vista_mapa,
            text="",
            font=("Segoe UI", 12, "bold"),
            text_color=COLORS["red"],
        )
        self.banner_alerta.pack(anchor="w", padx=28, pady=(6, 0))

        # Leyenda de Estados
        legend_frame = ctk.CTkFrame(self.vista_mapa, fg_color="transparent")
        legend_frame.pack(fill="x", padx=28, pady=(12, 8))

        for key, config in STATUS_MAP.items():
            item = ctk.CTkFrame(legend_frame, fg_color="transparent")
            item.pack(side="left", padx=(0, 20))
            ctk.CTkFrame(item, fg_color=config["color"], width=14, height=14, corner_radius=3).pack(side="left", padx=(0, 8))
            label_text = config["label"].capitalize() if key != "demora" else "Demora > 15 min"
            ctk.CTkLabel(item, text=label_text, font=("Segoe UI", 12), text_color=COLORS["text_primary"]).pack(side="left")

        self.grid_frame = ctk.CTkFrame(self.vista_mapa, fg_color="transparent")
        self.grid_frame.pack(fill="both", expand=True, padx=20, pady=8)

    # --- NAVEGACIÓN ENTRE MÓDULOS ---
    def mostrar_mapa(self):
        self._set_nav_active("mesas")
        self.vista_mapa.pack(fill="both", expand=True)
        self._fetch_and_render_mesas()

    def mostrar_comanda(self, db_mesa_id=1, nombre_mesa="Mesa 1"):
        self._set_nav_active("comanda")
        if "comanda" in self.active_views:
            self.active_views["comanda"].destroy()
        vista = ComandaMovilFrame(
            self.main_content,
            mesa_id=nombre_mesa,
            db_mesa_id=db_mesa_id,
            user_info=self.user_info,
        )
        self.active_views["comanda"] = vista
        vista.pack(fill="both", expand=True)

    def mostrar_kds(self):
        self._set_nav_active("kds")
        if "kds" in self.active_views:
            self.active_views["kds"].destroy()
        vista = KDSCocinaFrame(self.main_content, user_info=self.user_info)
        self.active_views["kds"] = vista
        vista.pack(fill="both", expand=True)

    def mostrar_caja(self):
        self._set_nav_active("caja")
        if "caja" in self.active_views:
            self.active_views["caja"].destroy()
        vista = CajaTerminalFrame(self.main_content, user_info=self.user_info)
        self.active_views["caja"] = vista
        vista.pack(fill="both", expand=True)

    def mostrar_operacion(self):
        self._set_nav_active("operacion")
        if "operacion" in self.active_views:
            self.active_views["operacion"].destroy()
        vista = OperacionAdminFrame(self.main_content, user_info=self.user_info)
        self.active_views["operacion"] = vista
        vista.pack(fill="both", expand=True)

    def _cerrar_sesion(self):
        self.destroy()
        ruta_login = os.path.join(SRC_DIR, "auth", "login_screen.py")
        subprocess.Popen([sys.executable, ruta_login])

    # --- RENDERIZADO DE MESAS ---
    def _fetch_and_render_mesas(self):
        if not self.vista_mapa.winfo_ismapped():
            return

        criticos = get_insumos_criticos()
        if criticos:
            resumen = ", ".join(f"{c['nombre_insumo']} ({float(c['stock_actual']):.2f} {c['unidad_medida']})" for c in criticos[:3])
            self.banner_alerta.configure(text=f"⚠ ALERTA DE STOCK MÍNIMO (CU-11): {resumen}")
        else:
            self.banner_alerta.configure(text="")

        for widget in self.grid_frame.winfo_children():
            widget.destroy()
        self.card_widgets.clear()

        conn = get_db_connection()
        if not conn:
            self._render_error("No se pudo conectar a la base de datos local.")
            return

        try:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute(
                    """
                    SELECT
                        m.id_mesa,
                        m.numero_mesa,
                        m.estado_mesa,
                        m.capacidad_comensales,
                        COALESCE(SUM(o.total_orden), 0) AS saldo,
                        MIN(o.fecha_hora_creacion) AS tiempo_inicio
                    FROM public.mesa m
                    LEFT JOIN public.orden o ON m.id_mesa = o.id_mesa AND o.estado_orden = 'ABIERTA'
                    GROUP BY m.id_mesa
                    ORDER BY m.id_mesa;
                    """
                )
                mesas_bd = cur.fetchall()

            row, col = 0, 0
            for mesa in mesas_bd:
                tiempo_min = 0
                estado = mesa["estado_mesa"]

                if mesa["tiempo_inicio"] and estado != "DISPONIBLE":
                    delta = datetime.now() - mesa["tiempo_inicio"]
                    tiempo_min = int(delta.total_seconds() / 60)
                    if tiempo_min > 15 and estado != "EN_CUENTA":
                        estado = "demora"

                loc = {
                    "id": mesa["id_mesa"],
                    "nombre": mesa["numero_mesa"],
                    "tipo": "llevar" if "Llevar" in mesa["numero_mesa"] else "mesa",
                    "estado": estado,
                    "estado_raw": mesa["estado_mesa"],
                    "comensales": mesa["capacidad_comensales"],
                    "tiempo_min": tiempo_min,
                    "saldo": float(mesa["saldo"]),
                }

                card = self._create_location_card(self.grid_frame, loc)
                card.grid(row=row, column=col, padx=14, pady=14, sticky="nsew")
                self.grid_frame.grid_columnconfigure(col, weight=1)
                col += 1
                if col > 2:
                    col = 0
                    row += 1
        except psycopg2.Error as e:
            self._render_error(f"Error SQL: {e}")
        finally:
            conn.close()

    def _render_error(self, message):
        ctk.CTkLabel(self.grid_frame, text=message, font=("Segoe UI", 16), text_color=COLORS["red"]).pack(expand=True)

    def _create_location_card(self, master, loc: dict) -> ctk.CTkFrame:
        config = STATUS_MAP.get(loc["estado"], STATUS_MAP["DISPONIBLE"])
        borde_color = config["color"]

        card_frame = ctk.CTkFrame(
            master,
            corner_radius=16,
            border_width=2,
            border_color=borde_color,
            fg_color=COLORS["bg_card"],
            height=175,
        )
        card_frame.pack_propagate(False)

        top_row = ctk.CTkFrame(card_frame, fg_color="transparent")
        top_row.pack(fill="x", padx=20, pady=(16, 10))

        nombre_lbl = ctk.CTkLabel(top_row, text=loc["nombre"], font=("Segoe UI", 19, "bold"), text_color=COLORS["text_primary"])
        nombre_lbl.pack(side="left")

        badge_frame = ctk.CTkFrame(top_row, fg_color=borde_color, corner_radius=6, height=24)
        badge_frame.pack(side="right", padx=(10, 0))
        badge_frame.pack_propagate(False)

        badge_lbl = ctk.CTkLabel(
            badge_frame,
            text=config["label"],
            font=("Segoe UI", 11, "bold"),
            text_color="#121212" if borde_color == COLORS["amber"] else "#FFFFFF",
        )
        badge_lbl.pack(expand=True, padx=8, pady=2)

        info_frame = ctk.CTkFrame(card_frame, fg_color="transparent")
        info_frame.pack(fill="x", padx=20)

        comensales_txt = "Pedido para llevar" if loc["tipo"] == "llevar" else f"Capacidad: {loc['comensales']} Pers."
        comensales_lbl = ctk.CTkLabel(info_frame, text=comensales_txt, font=("Segoe UI", 13), text_color=COLORS["text_secondary"])
        comensales_lbl.pack(anchor="w")

        tiempo_lbl = ctk.CTkLabel(info_frame, text=f"Tiempo activo: {loc['tiempo_min']} min", font=("Segoe UI", 13), text_color=COLORS["text_secondary"])
        if loc["estado_raw"] != "DISPONIBLE":
            tiempo_lbl.pack(anchor="w")

        saldo_lbl = ctk.CTkLabel(card_frame, text=f"${loc['saldo']:.2f} MXN", font=("Consolas", 22, "bold"), text_color=COLORS["text_primary"])
        saldo_lbl.pack(anchor="w", side="bottom", padx=20, pady=(0, 16))

        widgets_to_bind = [card_frame, top_row, nombre_lbl, badge_frame, badge_lbl, info_frame, comensales_lbl, tiempo_lbl, saldo_lbl]
        for w in widgets_to_bind:
            w.bind("<Enter>", lambda e, cf=card_frame: cf.configure(fg_color="#2A2A2E"))
            w.bind("<Leave>", lambda e, cf=card_frame: cf.configure(fg_color=COLORS["bg_card"]))
            w.bind("<Button-1>", lambda e, l=loc: self.on_mesa_click(l))

        return card_frame

    def on_mesa_click(self, loc: dict):
        # Flujo Alternativo A1 (CU-02): Si la mesa está libre, solicitar número de comensales
        if loc["estado_raw"] == "DISPONIBLE" and loc["tipo"] == "mesa":
            simpledialog.askinteger(
                "Apertura de Mesa (CU-02)",
                f"Ingrese el número de comensales para {loc['nombre']}:",
                parent=self,
                minvalue=1,
                maxvalue=loc["comensales"],
                initialvalue=2,
            )
        self.mostrar_comanda(db_mesa_id=loc["id"], nombre_mesa=loc["nombre"])

    def _start_clock(self):
        def _tick():
            if self.winfo_exists():
                self.clock_lbl.configure(text=datetime.now().strftime("%H:%M:%S"))
                self.clock_lbl.after(1000, _tick)
        self.clock_lbl.after(1000, _tick)

    def _start_refresh_loop(self):
        def _poll():
            if self.winfo_exists():
                self._fetch_and_render_mesas()
                self.after(5000, _poll)
        self.after(5000, _poll)


if __name__ == "__main__":
    uid_arg = int(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1].isdigit() else None
    tid_arg = int(sys.argv[2]) if len(sys.argv) > 2 and sys.argv[2].isdigit() else None
    app = MesaMapaApp(user_id=uid_arg, turno_id=tid_arg)
    app.mainloop()