"""
Modales Táctiles Especializados — Sistema POS «La Taquería Tradicional»
Cubre: Modificadores Obligatorios (CU-03 / CP-05), Autorización PIN Admin (CU-05),
División de Cuenta (CU-06) y Ticket Térmico POS 80mm (CU-08).
"""

import hashlib
from datetime import datetime
from typing import Optional, Dict, List, Any, Callable
import customtkinter as ctk
from tkinter import messagebox, filedialog

try:
    from src.db import COLORS, verificar_pin_administrador, registrar_auditoria
except ImportError:
    from db import COLORS, verificar_pin_administrador, registrar_auditoria


class ModificadoresModal(ctk.CTkToplevel):
    """Modal de Modificadores Obligatorios (CU-03 / Caso de Prueba CP-05)."""

    OPCIONES_VERDURA = [
        "Con todo (Cebolla y Cilantro)",
        "Sin cebolla",
        "Sin cilantro",
        "Sin verdura (Solo carne)",
    ]
    OPCIONES_EXTRA = [
        "Copia tortilla (Doble)",
        "Salsa aparte",
        "Piña aparte",
        "Término dorado",
    ]
    OPCIONES_BEBIDA = [
        "Bien fría (Estándar)",
        "Al tiempo",
        "Con vaso y hielo",
    ]

    def __init__(self, master, producto: Dict[str, Any], on_confirm: Callable[[int, str], None]):
        super().__init__(master)
        self.producto = producto
        self.on_confirm = on_confirm
        self.es_bebida = (producto.get("id_categoria") == 5) or ("refresco" in producto["nombre_producto"].lower()) or ("coca" in producto["nombre_producto"].lower())

        self.title(f"Especificaciones — {producto['nombre_producto']}")
        self.geometry("520x560")
        self.configure(fg_color=COLORS["bg_canvas"])
        self.transient(master)
        self.grab_set()

        self.cantidad = 1
        self.var_obligatorio = ctk.StringVar(value="")
        self.vars_extras: Dict[str, ctk.BooleanVar] = {}

        self._build_ui()
        self._center()

    def _center(self):
        self.update_idletasks()
        x = (self.winfo_screenwidth() - 520) // 2
        y = (self.winfo_screenheight() - 560) // 2
        self.geometry(f"+{x}+{y}")

    def _build_ui(self):
        ctk.CTkLabel(
            self,
            text=self.producto["nombre_producto"],
            font=("Segoe UI", 22, "bold"),
            text_color=COLORS["amber"],
        ).pack(pady=(20, 4))

        ctk.CTkLabel(
            self,
            text=f"${float(self.producto['precio_venta']):.2f} MXN c/u",
            font=("Consolas", 15, "bold"),
            text_color=COLORS["text_secondary"],
        ).pack(pady=(0, 14))

        # Selector táctil de cantidad
        qty_frame = ctk.CTkFrame(self, fg_color=COLORS["bg_panel"], corner_radius=12)
        qty_frame.pack(fill="x", padx=24, pady=(0, 14))
        ctk.CTkLabel(qty_frame, text="Cantidad:", font=("Segoe UI", 14, "bold"), text_color=COLORS["text_primary"]).pack(side="left", padx=16, pady=12)

        ctk.CTkButton(qty_frame, text="−", width=48, height=48, fg_color=COLORS["bg_control"], hover_color=COLORS["red"], font=("Segoe UI", 20, "bold"), command=lambda: self._chg_qty(-1)).pack(side="right", padx=(6, 16), pady=8)
        self.lbl_qty = ctk.CTkLabel(qty_frame, text="1", font=("Consolas", 20, "bold"), text_color=COLORS["amber"], width=44)
        self.lbl_qty.pack(side="right", padx=6)
        ctk.CTkButton(qty_frame, text="+", width=48, height=48, fg_color=COLORS["bg_control"], hover_color=COLORS["green"], font=("Segoe UI", 20, "bold"), command=lambda: self._chg_qty(1)).pack(side="right", padx=6, pady=8)

        # Contenedor obligatorio (se resalta en naranja en CP-05 si se omite)
        self.oblig_box = ctk.CTkFrame(self, fg_color=COLORS["bg_panel"], corner_radius=12, border_width=2, border_color=COLORS["border"])
        self.oblig_box.pack(fill="x", padx=24, pady=(0, 12))

        titulo_oblig = "Seleccione presentación (Obligatorio):" if self.es_bebida else "Preferencia de Verdura y Salsa (Obligatorio):"
        self.lbl_oblig_title = ctk.CTkLabel(self.oblig_box, text=titulo_oblig, font=("Segoe UI", 13, "bold"), text_color=COLORS["text_primary"])
        self.lbl_oblig_title.pack(anchor="w", padx=14, pady=(10, 6))

        opciones = self.OPCIONES_BEBIDA if self.es_bebida else self.OPCIONES_VERDURA
        for op in opciones:
            ctk.CTkRadioButton(
                self.oblig_box,
                text=op,
                variable=self.var_obligatorio,
                value=op,
                font=("Segoe UI", 13),
                fg_color=COLORS["amber"],
                hover_color=COLORS["amber_dark"],
            ).pack(anchor="w", padx=18, pady=4)

        self.lbl_alerta = ctk.CTkLabel(self.oblig_box, text="", font=("Segoe UI", 12, "bold"), text_color=COLORS["amber"])
        self.lbl_alerta.pack(anchor="w", padx=14, pady=(2, 8))

        # Extras opcionales (Copia tortilla impacta escandallo CU-09)
        if not self.es_bebida:
            ext_box = ctk.CTkFrame(self, fg_color=COLORS["bg_panel"], corner_radius=12)
            ext_box.pack(fill="x", padx=24, pady=(0, 12))
            ctk.CTkLabel(ext_box, text="Modificadores Adicionales:", font=("Segoe UI", 13, "bold"), text_color=COLORS["text_secondary"]).pack(anchor="w", padx=14, pady=(10, 4))
            grid_ext = ctk.CTkFrame(ext_box, fg_color="transparent")
            grid_ext.pack(fill="x", padx=14, pady=(0, 10))
            for idx, ex in enumerate(self.OPCIONES_EXTRA):
                v = ctk.BooleanVar(value=False)
                self.vars_extras[ex] = v
                ctk.CTkCheckBox(grid_ext, text=ex, variable=v, font=("Segoe UI", 12), fg_color=COLORS["amber"]).grid(row=idx // 2, column=idx % 2, sticky="w", padx=6, pady=4)

        # Nota libre
        self.entry_nota = ctk.CTkEntry(self, placeholder_text="Nota especial opcional (ej. salsa verde aparte)...", height=38, fg_color=COLORS["bg_control"], border_color=COLORS["border"])
        self.entry_nota.pack(fill="x", padx=24, pady=(0, 14))

        # Botones
        btns = ctk.CTkFrame(self, fg_color="transparent")
        btns.pack(fill="x", padx=24, pady=(0, 16))
        ctk.CTkButton(btns, text="Cancelar", height=48, fg_color=COLORS["bg_control"], hover_color=COLORS["red"], command=self.destroy).pack(side="left", fill="x", expand=True, padx=(0, 6))
        ctk.CTkButton(btns, text="CONFIRMAR PLATILLO", height=48, fg_color=COLORS["amber"], hover_color=COLORS["amber_dark"], text_color="#121212", font=("Segoe UI", 14, "bold"), command=self._confirmar).pack(side="right", fill="x", expand=True, padx=(6, 0))

    def _chg_qty(self, delta: int):
        self.cantidad = max(1, self.cantidad + delta)
        self.lbl_qty.configure(text=str(self.cantidad))

    def _confirmar(self):
        # Caso de Prueba CP-05: Bloqueo por omisión de modificador obligatorio
        seleccion = self.var_obligatorio.get().strip()
        if not seleccion:
            self.oblig_box.configure(border_color=COLORS["amber"])
            self.lbl_alerta.configure(text="⚠ Seleccione preferencia de verdura y salsa antes de continuar")
            self.bell()
            return

        partes = [seleccion]
        for ex, var in self.vars_extras.items():
            if var.get():
                partes.append(ex)
        nota = self.entry_nota.get().strip()
        if nota:
            partes.append(nota)

        self.on_confirm(self.cantidad, " · ".join(partes))
        self.destroy()


class PinAdminModal(ctk.CTkToplevel):
    """Modal de Autorización por PIN Maestro de Administrador (CU-05 / RF05)."""

    MOTIVOS = [
        "Error de captura",
        "Comensal se retiró",
        "Platillo en mal estado",
        "Demora excesiva",
    ]

    def __init__(self, master, accion_titulo: str, require_motivo: bool = True, on_authorized: Callable[[Dict[str, Any], str], None] = None):
        super().__init__(master)
        self.accion_titulo = accion_titulo
        self.require_motivo = require_motivo
        self.on_authorized = on_authorized

        self.title("Autorización de Administrador — CU-05")
        self.geometry("430x420")
        self.configure(fg_color=COLORS["bg_canvas"])
        self.transient(master)
        self.grab_set()

        self._build_ui()
        self._center()

    def _center(self):
        self.update_idletasks()
        x = (self.winfo_screenwidth() - 430) // 2
        y = (self.winfo_screenheight() - 420) // 2
        self.geometry(f"+{x}+{y}")

    def _build_ui(self):
        ctk.CTkLabel(self, text="🔒 Autorización Requerida", font=("Segoe UI", 20, "bold"), text_color=COLORS["red"]).pack(pady=(22, 6))
        ctk.CTkLabel(self, text=self.accion_titulo, font=("Segoe UI", 13), text_color=COLORS["text_secondary"], wraplength=370).pack(pady=(0, 16))

        if self.require_motivo:
            ctk.CTkLabel(self, text="Motivo obligatorio:", font=("Segoe UI", 12, "bold"), text_color=COLORS["text_primary"]).pack(anchor="w", padx=30)
            self.combo_motivo = ctk.CTkComboBox(self, values=self.MOTIVOS, state="readonly", height=40)
            self.combo_motivo.pack(fill="x", padx=30, pady=(4, 14))
            self.combo_motivo.set(self.MOTIVOS[0])

        ctk.CTkLabel(self, text="PIN Maestro de Administrador (4 dígitos):", font=("Segoe UI", 12, "bold"), text_color=COLORS["text_primary"]).pack(anchor="w", padx=30)
        self.entry_pin = ctk.CTkEntry(self, placeholder_text="••••", show="*", font=("Consolas", 22, "bold"), justify="center", height=48)
        self.entry_pin.pack(fill="x", padx=30, pady=(6, 8))
        self.entry_pin.focus_set()

        self.lbl_err = ctk.CTkLabel(self, text="", font=("Segoe UI", 12, "bold"), text_color=COLORS["red"])
        self.lbl_err.pack(pady=(0, 12))

        btns = ctk.CTkFrame(self, fg_color="transparent")
        btns.pack(fill="x", padx=30, pady=(4, 20))
        ctk.CTkButton(btns, text="Cancelar", height=46, fg_color=COLORS["bg_control"], command=self.destroy).pack(side="left", fill="x", expand=True, padx=(0, 6))
        ctk.CTkButton(btns, text="AUTORIZAR", height=46, fg_color=COLORS["amber"], hover_color=COLORS["amber_dark"], text_color="#121212", font=("Segoe UI", 14, "bold"), command=self._validar).pack(side="right", fill="x", expand=True, padx=(6, 0))

    def _validar(self):
        pin = self.entry_pin.get().strip()
        admin = verificar_pin_administrador(pin)
        if not admin:
            self.lbl_err.configure(text="PIN incorrecto o sin privilegios de Administrador.")
            self.entry_pin.delete(0, "end")
            return
        motivo = self.combo_motivo.get() if self.require_motivo else "Autorizado"
        if self.on_authorized:
            self.on_authorized(admin, motivo)
        self.destroy()


class DividirCuentaModal(ctk.CTkToplevel):
    """Modal para División de Cuentas por partes iguales o por platillos (CU-06 / RF06)."""

    def __init__(self, master, mesa_nombre: str, total_cuenta: float, items: List[Dict[str, Any]], on_cobrar_subcuenta: Callable[[float, str], None]):
        super().__init__(master)
        self.mesa_nombre = mesa_nombre
        self.total_cuenta = total_cuenta
        self.items = items
        self.on_cobrar_subcuenta = on_cobrar_subcuenta

        self.title(f"Dividir Cuenta — {mesa_nombre}")
        self.geometry("540x520")
        self.configure(fg_color=COLORS["bg_canvas"])
        self.transient(master)
        self.grab_set()

        self.num_personas = 2
        self.check_vars: List[tuple] = []
        self._build_ui()
        self._center()

    def _center(self):
        self.update_idletasks()
        x = (self.winfo_screenwidth() - 540) // 2
        y = (self.winfo_screenheight() - 520) // 2
        self.geometry(f"+{x}+{y}")

    def _build_ui(self):
        ctk.CTkLabel(self, text=f"División de Cuenta — {self.mesa_nombre}", font=("Segoe UI", 20, "bold"), text_color=COLORS["amber"]).pack(pady=(18, 4))
        ctk.CTkLabel(self, text=f"Total Global con IVA: ${self.total_cuenta:.2f} MXN", font=("Consolas", 15, "bold"), text_color=COLORS["text_primary"]).pack(pady=(0, 12))

        # Opción 1: División equitativa
        eq_frame = ctk.CTkFrame(self, fg_color=COLORS["bg_panel"], corner_radius=12)
        eq_frame.pack(fill="x", padx=24, pady=(0, 12))
        ctk.CTkLabel(eq_frame, text="1. División en Partes Iguales (Flujo A1):", font=("Segoe UI", 13, "bold"), text_color=COLORS["text_primary"]).pack(anchor="w", padx=14, pady=(10, 6))

        row_eq = ctk.CTkFrame(eq_frame, fg_color="transparent")
        row_eq.pack(fill="x", padx=14, pady=(0, 12))
        ctk.CTkButton(row_eq, text="−", width=42, height=40, fg_color=COLORS["bg_control"], command=lambda: self._chg_pers(-1)).pack(side="left")
        self.lbl_pers = ctk.CTkLabel(row_eq, text="2 personas", font=("Segoe UI", 14, "bold"), width=105)
        self.lbl_pers.pack(side="left", padx=8)
        ctk.CTkButton(row_eq, text="+", width=42, height=40, fg_color=COLORS["bg_control"], command=lambda: self._chg_pers(1)).pack(side="left")

        self.lbl_monto_eq = ctk.CTkLabel(row_eq, text=f"${self.total_cuenta / 2:.2f} c/u", font=("Consolas", 16, "bold"), text_color=COLORS["green"])
        self.lbl_monto_eq.pack(side="right", padx=8)

        ctk.CTkButton(eq_frame, text="Cargar 1 Parte Equitativa a Cobro", height=40, fg_color=COLORS["blue"], command=self._aplicar_equitativo).pack(fill="x", padx=14, pady=(0, 12))

        # Opción 2: Selección de platillos para Subcuenta 1
        it_frame = ctk.CTkFrame(self, fg_color=COLORS["bg_panel"], corner_radius=12)
        it_frame.pack(fill="both", expand=True, padx=24, pady=(0, 12))
        ctk.CTkLabel(it_frame, text="2. Seleccionar Ítems para Subcuenta Independiente:", font=("Segoe UI", 13, "bold"), text_color=COLORS["text_primary"]).pack(anchor="w", padx=14, pady=(10, 4))

        scroll = ctk.CTkScrollableFrame(it_frame, fg_color="transparent", height=130)
        scroll.pack(fill="both", expand=True, padx=10, pady=4)
        for it in self.items:
            v = ctk.BooleanVar(value=False)
            monto_con_iva = float(it["subtotal"]) * 1.16
            self.check_vars.append((v, monto_con_iva, it["nombre_producto"]))
            ctk.CTkCheckBox(
                scroll,
                text=f"{it['cantidad']}x {it['nombre_producto']} — ${monto_con_iva:.2f} (c/IVA)",
                variable=v,
                command=self._recalc_items,
            ).pack(anchor="w", pady=3)

        self.lbl_sub_items = ctk.CTkLabel(it_frame, text="Subcuenta seleccionada: $0.00 MXN", font=("Consolas", 14, "bold"), text_color=COLORS["amber"])
        self.lbl_sub_items.pack(anchor="e", padx=14, pady=(4, 8))

        ctk.CTkButton(it_frame, text="Cargar Subcuenta Seleccionada a Cobro", height=42, fg_color=COLORS["amber"], text_color="#121212", font=("Segoe UI", 13, "bold"), command=self._aplicar_items).pack(fill="x", padx=14, pady=(0, 12))

    def _chg_pers(self, delta: int):
        self.num_personas = max(2, min(12, self.num_personas + delta))
        self.lbl_pers.configure(text=f"{self.num_personas} personas")
        self.lbl_monto_eq.configure(text=f"${self.total_cuenta / self.num_personas:.2f} c/u")

    def _recalc_items(self):
        tot = sum(m for v, m, _ in self.check_vars if v.get())
        self.lbl_sub_items.configure(text=f"Subcuenta seleccionada: ${tot:.2f} MXN")

    def _aplicar_equitativo(self):
        monto = round(self.total_cuenta / self.num_personas, 2)
        self.on_cobrar_subcuenta(monto, f"División 1/{self.num_personas} partes")
        self.destroy()

    def _aplicar_items(self):
        tot = round(sum(m for v, m, _ in self.check_vars if v.get()), 2)
        if tot <= 0:
            messagebox.showwarning("Atención", "Seleccione al menos un platillo para la subcuenta.")
            return
        self.on_cobrar_subcuenta(tot, "Subcuenta por platillos seleccionados")
        self.destroy()


class TicketPOSModal(ctk.CTkToplevel):
    """Visor de Ticket Térmico POS 80mm con QR SHA-256 y Pulso RJ-11 (CU-08 / RF08)."""

    def __init__(self, master, ticket_data: Dict[str, Any]):
        super().__init__(master)
        self.ticket_data = ticket_data
        self.title(f"Ticket Térmico POS 80mm — Folio #{ticket_data['folio']}")
        self.geometry("460x640")
        self.configure(fg_color=COLORS["bg_canvas"])
        self.transient(master)
        self.grab_set()

        self.ticket_text = self._render_ticket_text()
        self._build_ui()
        self._center()

    def _center(self):
        self.update_idletasks()
        x = (self.winfo_screenwidth() - 460) // 2
        y = (self.winfo_screenheight() - 640) // 2
        self.geometry(f"+{x}+{y}")

    def _render_ticket_text(self) -> str:
        d = self.ticket_data
        firma = hashlib.sha256(f"{d['folio']}|{d['total']:.2f}|{d['fecha']}".encode()).hexdigest()[:24].upper()
        lines = [
            "==========================================",
            "         LA TAQUERÍA TRADICIONAL          ",
            "    Zona Norte, Aguascalientes, Ags.      ",
            "        RFC: TTR260101AGS · 100% LAN      ",
            "==========================================",
            f"FOLIO INTERNO: #{d['folio']}",
            f"FECHA/HORA:    {d['fecha']}",
            f"UBICACIÓN:     {d['mesa']}",
            f"MESERO:        {d['mesero']}",
            f"CAJERO:        {d['cajero']}",
            "------------------------------------------",
            "CANT  DESCRIPCIÓN                IMPORTE  ",
            "------------------------------------------",
        ]
        for it in d["items"]:
            nom = it["nombre_producto"][:22].ljust(22)
            lines.append(f"{str(it['cantidad']).rjust(3)}x  {nom} ${float(it['subtotal']):>8.2f}")
        lines.extend([
            "------------------------------------------",
            f"SUBTOTAL:                      ${d['subtotal']:>9.2f}",
            f"IVA (16%):                     ${d['iva']:>9.2f}",
            f"PROPINA VOLUNTARIA:            ${d['propina']:>9.2f}",
            f"TOTAL LIQUIDADO:               ${d['total']:>9.2f}",
            "------------------------------------------",
            f"MÉTODO(S): {d['metodos']}",
            f"RECIBIDO:                      ${d['recibido']:>9.2f}",
            f"CAMBIO ENTREGADO:              ${d['cambio']:>9.2f}",
            "==========================================",
            f"GAVETA RJ-11: {'PULSO 24V ENVIADO [ABIERTA]' if d['abrio_gaveta'] else 'NO APLICA (SIN EFECTIVO)'}",
            f"QR SHA-256:   {firma}",
            "     ¡GRACIAS POR SU PREFERENCIA!         ",
            "==========================================",
        ])
        return "\n".join(lines)

    def _build_ui(self):
        gaveta_txt = "🔓 Pulso ESC/POS RJ-11 (24V) enviado a gaveta" if self.ticket_data["abrio_gaveta"] else "💳 Pago electrónico — Gaveta cerrada"
        gaveta_col = COLORS["green"] if self.ticket_data["abrio_gaveta"] else COLORS["blue"]

        ctk.CTkLabel(self, text="Comprobante Térmico ESC/POS (80 mm)", font=("Segoe UI", 18, "bold"), text_color=COLORS["amber"]).pack(pady=(16, 4))
        ctk.CTkLabel(self, text=gaveta_txt, font=("Segoe UI", 12, "bold"), text_color=gaveta_col).pack(pady=(0, 10))

        textbox = ctk.CTkTextbox(self, font=("Consolas", 12), fg_color="#0D0D0D", text_color="#E5E7EB", corner_radius=10, border_width=1, border_color=COLORS["border"])
        textbox.pack(fill="both", expand=True, padx=20, pady=(0, 12))
        textbox.insert("1.0", self.ticket_text)
        textbox.configure(state="disabled")

        btns = ctk.CTkFrame(self, fg_color="transparent")
        btns.pack(fill="x", padx=20, pady=(0, 16))
        ctk.CTkButton(btns, text="💾 Guardar Ticket (.txt)", height=44, fg_color=COLORS["bg_control"], hover_color=COLORS["blue"], command=self._exportar).pack(side="left", fill="x", expand=True, padx=(0, 6))
        ctk.CTkButton(btns, text="CERRAR", height=44, fg_color=COLORS["amber"], text_color="#121212", font=("Segoe UI", 14, "bold"), command=self.destroy).pack(side="right", fill="x", expand=True, padx=(6, 0))

    def _exportar(self):
        path = filedialog.asksaveasfilename(
            defaultextension=".txt",
            initialfile=f"Ticket_Folio_{self.ticket_data['folio']}.txt",
            filetypes=[("Archivo de texto", "*.txt")],
        )
        if path:
            with open(path, "w", encoding="utf-8") as fp:
                fp.write(self.ticket_text)
            messagebox.showinfo("Exportado", f"Ticket guardado en:\n{path}")