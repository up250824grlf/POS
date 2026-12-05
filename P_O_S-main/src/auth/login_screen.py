"""
F-01: Formulario de Acceso al Turno y Autenticación por PIN de 4 Dígitos
CU-01 / RF01 — Sistema Integral POS "La Taquería Tradicional"
"""

import os
import sys
import subprocess
import hashlib
import customtkinter as ctk
from typing import Optional

# Asegurar importación de src/db.py tanto si se ejecuta directo como módulo
CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
SRC_DIR = os.path.dirname(CURRENT_DIR)
if SRC_DIR not in sys.path:
    sys.path.insert(0, SRC_DIR)

from db import (
    get_db_connection,
    ensure_schema_and_seed,
    get_turno_activo,
    registrar_auditoria,
    COLORS,
)

WINDOW_WIDTH = 1024
WINDOW_HEIGHT = 768

BG_COLOR = COLORS["bg_canvas"]
AMBER = COLORS["amber"]
RED = COLORS["red"]
PIN_INDICATOR_SIZE = 20
PIN_INDICATOR_SPACING = 24
NUMPAD_BTN_SIZE = 72
NUMPAD_BTN_SPACING = 16
INGRESAR_BTN_WIDTH = 300
INGRESAR_BTN_HEIGHT = 52
INGRESAR_CORNER_RADIUS = 12
LOCK_DURATION_SECONDS = 60
MAX_FAILED_ATTEMPTS = 3


class LoginScreen(ctk.CTk):
    """Pantalla F-01 — Autenticación por PIN de 4 dígitos (CU-01 / RF01)."""

    def __init__(self):
        super().__init__()
        ensure_schema_and_seed()

        self.geometry(f"{WINDOW_WIDTH}x{WINDOW_HEIGHT}")
        self.minsize(WINDOW_WIDTH, WINDOW_HEIGHT)
        self.maxsize(WINDOW_WIDTH, WINDOW_HEIGHT)
        self.title("La Taquería — F-01 Acceso al Turno")
        ctk.set_appearance_mode("dark")
        self.configure(fg_color=BG_COLOR)

        self._pin_digits: list[str] = []
        self._failed_attempts: int = 0
        self._locked: bool = False
        self._logged_in_user_id: Optional[int] = None
        self._logged_in_user_name: str = ""
        self._logged_in_user_rol: str = ""

        self._build_ui()
        self._center_window()

    def _build_ui(self) -> None:
        main_frame = ctk.CTkFrame(self, fg_color=BG_COLOR, corner_radius=0)
        main_frame.pack(expand=True, fill="both")
        main_frame.columnconfigure(0, weight=1)
        main_frame.rowconfigure(3, weight=1)

        try:
            title_font = ctk.CTkFont(family="Syne", size=28, weight="bold")
        except Exception:
            title_font = ctk.CTkFont(family="Segoe UI", size=28, weight="bold")

        ctk.CTkLabel(
            main_frame,
            text="La Taquería",
            font=title_font,
            text_color=AMBER,
        ).grid(row=0, column=0, pady=(44, 4))

        self.lbl_subtitle = ctk.CTkLabel(
            main_frame,
            text="Ingrese su PIN de 4 dígitos · 100% Offline LAN",
            font=("Segoe UI", 14),
            text_color="#A3A3A3",
        )
        self.lbl_subtitle.grid(row=1, column=0, pady=(0, 24))

        self._indicator_frame = ctk.CTkFrame(main_frame, fg_color=BG_COLOR)
        self._indicator_frame.grid(row=2, column=0, pady=(0, 28))
        self._indicator_circles: list[ctk.CTkLabel] = []
        for i in range(4):
            circ = ctk.CTkLabel(
                self._indicator_frame,
                width=PIN_INDICATOR_SIZE,
                height=PIN_INDICATOR_SIZE,
                corner_radius=PIN_INDICATOR_SIZE // 2,
                fg_color="#2A2A2A",
                text="",
            )
            circ.grid(row=0, column=i, padx=PIN_INDICATOR_SPACING // 2)
            self._indicator_circles.append(circ)

        self._numpad_frame = ctk.CTkFrame(main_frame, fg_color=BG_COLOR)
        self._numpad_frame.grid(row=3, column=0, pady=(12, 12))
        self._numpad_buttons: list[Optional[ctk.CTkButton]] = []
        self._build_numpad()

        self._btn_ingresar = ctk.CTkButton(
            main_frame,
            text="INGRESAR",
            font=("Consolas", 16, "bold"),
            width=INGRESAR_BTN_WIDTH,
            height=INGRESAR_BTN_HEIGHT,
            corner_radius=INGRESAR_CORNER_RADIUS,
            fg_color=AMBER,
            hover_color="#D97706",
            text_color="#121212",
            command=self._on_ingresar,
        )
        self._btn_ingresar.grid(row=4, column=0, pady=(12, 12))

        ctk.CTkLabel(
            main_frame,
            text="F-01 · CU-01/RF01 · La Taquería POS (PINs: Admin 0000 | Mesero 1234/1111 | Caja 2222 | Cocina 3333)",
            font=("Consolas", 11),
            text_color="#666666",
        ).grid(row=5, column=0, pady=(0, 14))

        # Soporte de teclado físico numérico
        self.bind("<Key>", self._on_keypress)

    def _on_keypress(self, event):
        if self._locked:
            return
        if event.char and event.char.isdigit():
            self._on_digit(event.char)
        elif event.keysym == "BackSpace":
            self._on_backspace()
        elif event.keysym in ("Return", "KP_Enter"):
            self._on_ingresar()

    def _build_numpad(self) -> None:
        layout = [
            ("1", 0, 0), ("2", 0, 1), ("3", 0, 2),
            ("4", 1, 0), ("5", 1, 1), ("6", 1, 2),
            ("7", 2, 0), ("8", 2, 1), ("9", 2, 2),
            ("⌫", 3, 0), ("0", 3, 1), (None, 3, 2),
        ]
        for label, r, c in layout:
            if label is None:
                self._numpad_buttons.append(None)
                continue
            btn = ctk.CTkButton(
                self._numpad_frame,
                text=label,
                font=("Consolas", 22, "bold"),
                width=NUMPAD_BTN_SIZE,
                height=NUMPAD_BTN_SIZE,
                corner_radius=NUMPAD_BTN_SIZE // 2,
                fg_color="#1E1E1E",
                hover_color="#2E2E2E",
                border_width=1,
                border_color="#3A3A3A",
                text_color="#E5E5E5",
                command=(lambda l=label: self._on_digit(l)) if label.isdigit() else self._on_backspace,            )
            btn.grid(row=r, column=c, padx=NUMPAD_BTN_SPACING // 2, pady=NUMPAD_BTN_SPACING // 2)
            self._numpad_buttons.append(btn)

    def _enable_numpad(self, enabled: bool) -> None:
        for btn in self._numpad_buttons:
            if btn is not None:
                btn.configure(state="normal" if enabled else "disabled")

    def _on_digit(self, digit: str) -> None:
        if self._locked or len(self._pin_digits) >= 4:
            return
        self._pin_digits.append(digit)
        self._update_indicators()

    def _on_backspace(self) -> None:
        if self._locked or not self._pin_digits:
            return
        self._pin_digits.pop()
        self._update_indicators()

    def _update_indicators(self) -> None:
        for i, circ in enumerate(self._indicator_circles):
            circ.configure(fg_color=AMBER if i < len(self._pin_digits) else "#2A2A2A")

    def _clear_indicators(self) -> None:
        self._pin_digits.clear()
        for circ in self._indicator_circles:
            circ.configure(fg_color="#2A2A2A")

    def _verify_pin(self, pin: str) -> Optional[dict]:
        conn = get_db_connection()
        if conn is None:
            return None

        pin_hash = hashlib.sha256(pin.encode()).hexdigest()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT u.id_usuario, u.nombre_completo, COALESCE(r.nombre_rol, 'Mesero')
                    FROM public.usuario u
                    LEFT JOIN public.rol r ON u.id_rol = r.id_rol
                    WHERE u.pin_seguridad = %s AND u.activo = TRUE
                    LIMIT 1
                    """,
                    (pin_hash,),
                )
                row = cur.fetchone()
                if not row:
                    return None
                return {"id_usuario": row[0], "nombre": row[1], "rol": row[2]}
        except Exception as e:
            print(f"[Login] Error al verificar PIN: {e}")
            return None
        finally:
            conn.close()

    def _on_ingresar(self) -> None:
        if self._locked:
            return
        if len(self._pin_digits) != 4:
            self._flash_error()
            return

        user = self._verify_pin("".join(self._pin_digits))
        if user is not None:
            self._logged_in_user_id = user["id_usuario"]
            self._logged_in_user_name = user["nombre"]
            self._logged_in_user_rol = user["rol"]
            registrar_auditoria(
                "INICIO_SESION",
                f"Acceso concedido a {user['nombre']} ({user['rol']}) mediante PIN SHA-256",
                id_usuario=user["id_usuario"],
                rol_usuario=user["rol"],
            )
            self._on_success()
        else:
            self._on_failure()

    def _on_success(self) -> None:
        self._clear_indicators()
        self.lbl_subtitle.configure(
            text=f"Bienvenido, {self._logged_in_user_name} ({self._logged_in_user_rol})",
            text_color=COLORS["green"],
        )
        self._btn_ingresar.configure(text="✓ ACCESO CONCEDIDO", fg_color="#22C55E")
        self._enable_numpad(False)
        self.after(900, self._abrir_mesa_mapa)

    def _abrir_mesa_mapa(self) -> None:
        user_id = self._logged_in_user_id or 2
        turno_id = get_turno_activo()
        self.destroy()
        try:
            ruta_mesa_mapa = os.path.join(SRC_DIR, "gui", "mesa_mapa.py")
            subprocess.Popen([sys.executable, ruta_mesa_mapa, str(user_id), str(turno_id)])
        except Exception as e:
            print(f"Error al iniciar mesa_mapa.py: {e}")

    def _on_failure(self) -> None:
        self._failed_attempts += 1
        self._flash_error()
        self._clear_indicators()
        if self._failed_attempts >= MAX_FAILED_ATTEMPTS:
            self._lock_system()

    def _flash_error(self) -> None:
        self._btn_ingresar.configure(fg_color=RED, hover_color=RED)
        for circ in self._indicator_circles:
            circ.configure(fg_color=RED)

        def restore():
            if not self._locked:
                self._btn_ingresar.configure(fg_color=AMBER, hover_color="#D97706")
                self._update_indicators()

        self.after(350, restore)
        self.after(700, lambda: self._btn_ingresar.configure(fg_color=RED, hover_color=RED))
        self.after(1050, restore)

    def _lock_system(self) -> None:
        self._locked = True
        self._enable_numpad(False)
        self._clear_indicators()
        registrar_auditoria("BLOQUEO_SEGURIDAD", "Bloqueo de terminal por 3 intentos fallidos de PIN (60s)")
        self._start_countdown(LOCK_DURATION_SECONDS)

    def _start_countdown(self, seconds: int) -> None:
        if seconds <= 0:
            self._unlock_system()
            return
        self._btn_ingresar.configure(text=f"BLOQUEADO ({seconds}s)", fg_color=RED, hover_color=RED)
        self._btn_ingresar.after(1000, self._start_countdown, seconds - 1)

    def _unlock_system(self) -> None:
        self._locked = False
        self._failed_attempts = 0
        self._btn_ingresar.configure(text="INGRESAR", fg_color=AMBER, hover_color="#D97706")
        self._enable_numpad(True)

    def _center_window(self) -> None:
        self.update_idletasks()
        x = (self.winfo_screenwidth() - WINDOW_WIDTH) // 2
        y = (self.winfo_screenheight() - WINDOW_HEIGHT) // 2
        self.geometry(f"+{x}+{y}")


def main() -> None:
    app = LoginScreen()
    app.mainloop()


if __name__ == "__main__":
    main()