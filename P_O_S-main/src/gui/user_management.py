"""
Gestión de Usuarios - Módulo para administrar usuarios del sistema POS
Permite crear, leer, actualizar y eliminar usuarios de la base de datos.
"""

import hashlib
import customtkinter as ctk
from tkinter import messagebox
from typing import Optional

import psycopg2
from psycopg2 import sql, extras

# ──────────────────────────────────────────────
# Configuración de conexión a PostgreSQL
# ──────────────────────────────────────────────
DB_CONFIG = {
    "host": "localhost",
    "port": 5432,
    "dbname": "pos_la_taqueria",
    "user": "postgres",
    "password": "17122025",  # Sincronizado con login_screen.py
}


def get_db_connection():
    """Establece y retorna la conexión a PostgreSQL."""
    try:
        conn = psycopg2.connect(**DB_CONFIG)
        conn.set_session(autocommit=True)
        return conn
    except psycopg2.Error as e:
        print(f"Error al conectar a PostgreSQL: {e}")
        return None


# ──────────────────────────────────────────────
# Constantes de diseño
# ──────────────────────────────────────────────
WINDOW_WIDTH = 1024
WINDOW_HEIGHT = 768
BG_COLOR = "#121212"
AMBER = "#F59E0B"
RED = "#EF4444"
GREEN = "#22C55E"
PRIMARY_FRAME_COLOR = "#1E1E1E"


class UserManagementScreen(ctk.CTk):
    """Pantalla de gestión de usuarios."""

    def __init__(self):
        super().__init__()

        # Configuración global
        self.geometry(f"{WINDOW_WIDTH}x{WINDOW_HEIGHT}")
        self.minsize(WINDOW_WIDTH, WINDOW_HEIGHT)
        self.title("La Taquería - Gestión de Usuarios")
        ctk.set_appearance_mode("dark")
        self.configure(fg_color=BG_COLOR)

        self._selected_user_id: Optional[int] = None
        
        # Construir la interfaz
        self._build_ui()

    def _build_ui(self) -> None:
        """Construye la interfaz de usuario."""
        # Panel principal
        main_frame = ctk.CTkFrame(self, fg_color=BG_COLOR)
        main_frame.pack(fill="both", expand=True, padx=20, pady=20)

        # Título
        try:
            title_font = ctk.CTkFont(family="Syne", size=24, weight="bold")
        except Exception:
            title_font = ctk.CTkFont(family="Segoe UI", size=24, weight="bold")

        lbl_title = ctk.CTkLabel(
            main_frame,
            text="Gestión de Usuarios",
            font=title_font,
            text_color=AMBER,
        )
        lbl_title.pack(pady=(0, 20))

        # Frame dividido: izquierda (formulario), derecha (lista)
        content_frame = ctk.CTkFrame(main_frame, fg_color=BG_COLOR)
        content_frame.pack(fill="both", expand=True)
        content_frame.columnconfigure(0, weight=1)
        content_frame.columnconfigure(1, weight=1)

        # Panel izquierdo - Formulario
        form_frame = ctk.CTkFrame(content_frame, fg_color=PRIMARY_FRAME_COLOR, corner_radius=10)
        form_frame.grid(row=0, column=0, sticky="nsew", padx=(0, 5), pady=10)

        self._build_form(form_frame)

        # Panel derecho - Lista de usuarios
        list_frame = ctk.CTkFrame(content_frame, fg_color=PRIMARY_FRAME_COLOR, corner_radius=10)
        list_frame.grid(row=0, column=1, sticky="nsew", padx=(5, 0), pady=10)

        self._build_user_list(list_frame)

    def _build_form(self, parent) -> None:
        """Construye el formulario de usuario."""
        # Nombre completo
        ctk.CTkLabel(parent, text="Nombre Completo:", font=("Segoe UI", 12)).pack(
            anchor="w", padx=15, pady=(5, 0)
        )
        self.entry_nombre = ctk.CTkEntry(parent, placeholder_text="Nombre completo")
        self.entry_nombre.pack(fill="x", padx=15, pady=(0, 5))

        # Usuario
        ctk.CTkLabel(parent, text="Usuario:", font=("Segoe UI", 12)).pack(
            anchor="w", padx=15, pady=(5, 0)
        )
        self.entry_usuario = ctk.CTkEntry(parent, placeholder_text="Nombre de usuario")
        self.entry_usuario.pack(fill="x", padx=15, pady=(0, 5))

        # PIN de seguridad
        ctk.CTkLabel(parent, text="PIN de Seguridad (4 dígitos):", font=("Segoe UI", 12)).pack(
            anchor="w", padx=15, pady=(5, 0)
        )
        self.entry_pin = ctk.CTkEntry(parent, placeholder_text="****", show="*")
        self.entry_pin.pack(fill="x", padx=15, pady=(0, 5))

        # Rol
        ctk.CTkLabel(parent, text="Rol:", font=("Segoe UI", 12)).pack(
            anchor="w", padx=15, pady=(5, 0)
        )
        self.combo_rol = ctk.CTkComboBox(
            parent,
            values=["Mesero", "Cajero", "Administrador", "Cocina"],
            state="readonly",
        )
        self.combo_rol.pack(fill="x", padx=15, pady=(0, 5))
        self.after(100, lambda: self.combo_rol.set("Mesero"))

        # Estado activo
        ctk.CTkLabel(parent, text="Estado:", font=("Segoe UI", 12)).pack(
            anchor="w", padx=15, pady=(5, 0)
        )
        self.var_activo = ctk.BooleanVar(value=True)
        self.check_activo = ctk.CTkCheckBox(parent, text="Activo", variable=self.var_activo)
        self.check_activo.pack(anchor="w", padx=15, pady=(0, 15))

        # Botones
        btn_frame = ctk.CTkFrame(parent, fg_color=PRIMARY_FRAME_COLOR)
        btn_frame.pack(fill="x", padx=15, pady=(10, 15))

        self.btn_guardar = ctk.CTkButton(
            btn_frame,
            text="Guardar Usuario",
            fg_color=GREEN,
            hover_color="#16A34A",
            command=self._guardar_usuario,
        )
        self.btn_guardar.pack(side="left", fill="x", expand=True, padx=(0, 5))

        self.btn_cancelar = ctk.CTkButton(
            btn_frame,
            text="Cancelar",
            fg_color=RED,
            hover_color="#DC2626",
            command=self._limpiar_formulario,
        )
        self.btn_cancelar.pack(side="right", fill="x", expand=True, padx=(5, 0))

    def _build_user_list(self, parent) -> None:
        """Construye la lista de usuarios."""
        # Header
        header_frame = ctk.CTkFrame(parent, fg_color=AMBER)
        header_frame.pack(fill="x", padx=10, pady=(10, 5))

        ctk.CTkLabel(
            header_frame,
            text="Usuarios Registrados",
            font=("Segoe UI", 14, "bold"),
            text_color=BG_COLOR,
        ).pack(expand=True, pady=5)

        # Botones de acción
        action_frame = ctk.CTkFrame(parent, fg_color=PRIMARY_FRAME_COLOR)
        action_frame.pack(fill="x", padx=10, pady=(5, 10))

        ctk.CTkButton(
            action_frame,
            text="🔄 Actualizar",
            fg_color=AMBER,
            hover_color="#D97706",
            command=self._cargar_usuarios,
            width=120,
        ).pack(side="left", padx=(0, 5))

        ctk.CTkButton(
            action_frame,
            text="✏️ Editar",
            fg_color="#3B82F6",
            hover_color="#2563EB",
            command=self._editar_usuario,
            width=120,
        ).pack(side="left", padx=5)

        ctk.CTkButton(
            action_frame,
            text="🗑️ Eliminar",
            fg_color=RED,
            hover_color="#DC2626",
            command=self._eliminar_usuario,
            width=120,
        ).pack(side="right", padx=(5, 0))

        # Lista con scrollbar - CORREGIDO A CTkCanvas y CTkScrollbar
        list_canvas_frame = ctk.CTkFrame(parent, fg_color=BG_COLOR)
        list_canvas_frame.pack(fill="both", expand=True, padx=10, pady=(0, 10))

        self.user_list_canvas = ctk.CTkCanvas(
            list_canvas_frame, 
            bg=BG_COLOR, 
            highlightthickness=0
        )
        self.user_list_scrollbar = ctk.CTkScrollbar(
            list_canvas_frame, 
            orientation="vertical",
            command=self.user_list_canvas.yview
        )
        
        self.user_list_frame = ctk.CTkFrame(
            self.user_list_canvas, 
            fg_color=BG_COLOR
        )
        
        self.user_list_canvas.configure(
            yscrollcommand=self.user_list_scrollbar.set
        )
        
        self.user_list_scrollbar.pack(side="right", fill="y")
        self.user_list_canvas.pack(side="left", fill="both", expand=True)
        
        self.user_list_canvas.create_window(
            (0, 0), 
            window=self.user_list_frame, 
            anchor="nw"
        )
        
        # Configurar el scroll correctamente
        self.user_list_frame.bind(
            "<Configure>",
            lambda e: self.user_list_canvas.configure(
                scrollregion=self.user_list_canvas.bbox("all")
            )
        )
        
        # Soporte para scroll con rueda del mouse
        def _on_mousewheel(event):
            self.user_list_canvas.yview_scroll(int(-1*(event.delta/120)), "units")
        
        self.user_list_canvas.bind_all("<MouseWheel>", _on_mousewheel)

        # Cargar usuarios después de que la UI esté lista
        self.after(200, self._cargar_usuarios)

    def _cargar_usuarios(self) -> None:
        """Carga la lista de usuarios desde la base de datos."""
        for widget in self.user_list_frame.winfo_children():
            widget.destroy()

        conn = get_db_connection()
        if conn is None:
            messagebox.showerror("Error", "No se pudo conectar a la base de datos")
            return

        try:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT u.id_usuario, u.nombre_completo, u.usuario, 
                           r.nombre_rol, u.activo
                    FROM USUARIO u
                    LEFT JOIN ROL r ON u.id_rol = r.id_rol
                    ORDER BY u.nombre_completo
                    """
                )
                usuarios = cur.fetchall()

            if not usuarios:
                ctk.CTkLabel(
                    self.user_list_frame,
                    text="No hay usuarios registrados",
                    font=("Segoe UI", 12),
                    text_color="#A3A3A3",
                ).pack(expand=True, pady=20)
                return

            for idx, (id_user, nombre, user, rol, activo) in enumerate(usuarios):
                color = GREEN if activo else RED
                user_row = ctk.CTkFrame(
                    self.user_list_frame,
                    fg_color=PRIMARY_FRAME_COLOR,
                    corner_radius=5,
                )
                user_row.pack(fill="x", pady=2, padx=5)

                ctk.CTkLabel(
                    user_row,
                    text=f"{nombre} ({user})",
                    font=("Segoe UI", 12),
                    text_color="#E5E5E5",
                ).pack(side="left", padx=10, pady=8)

                ctk.CTkLabel(
                    user_row,
                    text=rol or "Sin rol",
                    font=("Segoe UI", 10),
                    text_color=color,
                ).pack(side="right", padx=10, pady=8)

                user_row.bind(
                    "<Button-1>",
                    lambda e, uid=id_user: self._seleccionar_usuario(uid),
                )
                user_row.configure(fg_color=PRIMARY_FRAME_COLOR)
                user_row.bind(
                    "<Enter>",
                    lambda e: e.widget.configure(fg_color="#2A2A2A"),
                )
                user_row.bind(
                    "<Leave>",
                    lambda e: e.widget.configure(fg_color=PRIMARY_FRAME_COLOR),
                )

        except psycopg2.Error as e:
            messagebox.showerror("Error", f"Error al cargar usuarios: {e}")
        finally:
            conn.close()

    def _seleccionar_usuario(self, user_id: int) -> None:
        """Selecciona un usuario para editar."""
        self._selected_user_id = user_id
        conn = get_db_connection()
        if conn is None:
            return

        try:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT u.nombre_completo, u.usuario, r.nombre_rol, u.activo
                    FROM USUARIO u
                    LEFT JOIN ROL r ON u.id_rol = r.id_rol
                    WHERE u.id_usuario = %s
                    """,
                    (user_id,),
                )
                result = cur.fetchone()

                if result:
                    nombre, user, rol, activo = result
                    self.entry_nombre.delete(0, "end")
                    self.entry_nombre.insert(0, nombre)
                    self.entry_usuario.delete(0, "end")
                    self.entry_usuario.insert(0, user)
                    self.combo_rol.set(rol if rol else "Mesero")
                    self.var_activo.set(activo)
                    self.entry_pin.delete(0, "end")
                    self.entry_pin.insert(0, "****")
                    self.entry_pin.configure(state="normal")

        except psycopg2.Error as e:
            messagebox.showerror("Error", f"Error al cargar usuario: {e}")
        finally:
            conn.close()

    def _guardar_usuario(self) -> None:
        """Guarda o actualiza un usuario en la base de datos."""
        nombre = self.entry_nombre.get().strip()
        usuario = self.entry_usuario.get().strip()
        pin = self.entry_pin.get().strip()
        rol_nombre = self.combo_rol.get()
        activo = self.var_activo.get()

        if not nombre or not usuario:
            messagebox.showwarning("Campo requerido", "Complete nombre y usuario")
            return

        if self._selected_user_id is None and not pin:
            messagebox.showwarning("Campo requerido", "El PIN es obligatorio para nuevos usuarios")
            return

        if pin and pin != "****":
            if len(pin) != 4 or not pin.isdigit():
                messagebox.showwarning("PIN inválido", "El PIN debe tener exactamente 4 dígitos")
                return

        conn = get_db_connection()
        if conn is None:
            messagebox.showerror("Error", "No se pudo conectar a la base de datos")
            return

        try:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT id_rol FROM ROL WHERE nombre_rol = %s",
                    (rol_nombre,),
                )
                rol_result = cur.fetchone()
                if rol_result is None:
                    messagebox.showerror("Error", f"Rol '{rol_nombre}' no encontrado")
                    return
                id_rol = rol_result[0]

                if self._selected_user_id:
                    pin_actual = pin if (pin and pin != "****") else None
                    
                    if pin_actual:
                        pin_hash = hashlib.sha256(pin_actual.encode()).hexdigest()
                        cur.execute(
                            """
                            UPDATE USUARIO 
                            SET nombre_completo = %s, 
                                usuario = %s, 
                                pin_seguridad = %s,
                                id_rol = %s,
                                activo = %s
                            WHERE id_usuario = %s
                            """,
                            (nombre, usuario, pin_hash, id_rol, activo, self._selected_user_id),
                        )
                    else:
                        cur.execute(
                            """
                            UPDATE USUARIO 
                            SET nombre_completo = %s, 
                                usuario = %s, 
                                id_rol = %s,
                                activo = %s
                            WHERE id_usuario = %s
                            """,
                            (nombre, usuario, id_rol, activo, self._selected_user_id),
                        )
                    messagebox.showinfo("Éxito", "Usuario actualizado correctamente")
                else:
                    pin_hash = hashlib.sha256(pin.encode()).hexdigest()
                    cur.execute(
                        """
                        INSERT INTO USUARIO (nombre_completo, usuario, pin_seguridad, id_rol, activo)
                        VALUES (%s, %s, %s, %s, %s)
                        """,
                        (nombre, usuario, pin_hash, id_rol, activo),
                    )
                    messagebox.showinfo("Éxito", "Usuario creado correctamente")
        except psycopg2.Error as e:
            messagebox.showerror("Error", f"Error al guardar usuario: {e}")
        finally:
            conn.close()
            self._limpiar_formulario()
            self._cargar_usuarios()        
            
    def _limpiar_formulario(self) -> None:
        """Limpia los campos del formulario y resetea la selección."""
        self._selected_user_id = None
        self.entry_nombre.delete(0, "end")
        self.entry_usuario.delete(0, "end")
        self.entry_pin.configure(state="normal")
        self.entry_pin.delete(0, "end")
        self.combo_rol.set("Mesero")
        self.var_activo.set(True)

    def _editar_usuario(self) -> None:
        """Verifica que se haya seleccionado un usuario de la lista."""
        if not self._selected_user_id:
            messagebox.showwarning("Atención", "Seleccione un usuario de la lista haciendo clic sobre él para editar.")
        else:
            messagebox.showinfo("Modo Edición", "Los datos están cargados. Modifíquelos y presione 'Guardar Usuario'.")

    def _eliminar_usuario(self) -> None:
        """Elimina el usuario seleccionado de la base de datos."""
        if not self._selected_user_id:
            messagebox.showwarning("Atención", "Seleccione un usuario para eliminar.")
            return

        confirm = messagebox.askyesno("Confirmar", "¿Está seguro de que desea eliminar este usuario de la base de datos?")
        if not confirm:
            return

        conn = get_db_connection()
        if conn is None:
            return
            
        try:
            with conn.cursor() as cur:
                cur.execute("DELETE FROM USUARIO WHERE id_usuario = %s", (self._selected_user_id,))
            messagebox.showinfo("Éxito", "Usuario eliminado correctamente.")
        except psycopg2.Error as e:
            messagebox.showerror("Error", f"Error al eliminar usuario (puede deberse a restricciones de llaves foráneas): {e}")
        finally:
            conn.close()
            self._limpiar_formulario()
            self._cargar_usuarios()


# ──────────────────────────────────────────────
# Ejecución principal de la aplicación
# ──────────────────────────────────────────────
if __name__ == "__main__":
    app = UserManagementScreen()
    app.mainloop()