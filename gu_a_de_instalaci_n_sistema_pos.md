# Guía de Instalación Paso a Paso: Sistema Integral POS — «La Taquería Tradicional»

Esta guía detalla cómo instalar, configurar y ejecutar desde cero el **Sistema Integral de Punto de Venta (POS), Comandas KDS y Control de Inventario** en una computadora con sistema operativo Windows.

---

## 📋 Requisitos Previos

Antes de comenzar, descarga e instala los siguientes programas en la computadora destino:

1. **Python (Versión 3.11 a 3.14):**
   * Descárgalo desde [python.org](https://www.python.org/downloads/).
   * ⚠️ **MUY IMPORTANTE:** En la primera ventana del instalador, marca la casilla **"Add Python to PATH"** antes de hacer clic en *Install Now*.

2. **PostgreSQL (Servidor de Base de Datos + pgAdmin 4):**
   * Descarga el instalador oficial para Windows desde [postgresql.org/download/windows](https://www.postgresql.org/download/windows/) (el sistema fue desarrollado sobre PostgreSQL 18, pero funciona con PostgreSQL 14 o superior).
   * Durante la instalación, cuando te pida configurar la contraseña del superusuario **`postgres`**, ingresa exactamente:
     ```text
     17122025
     ```
     *(Nota: Esta es la contraseña preconfigurada en el código del sistema. Si usas otra, deberás cambiarla en el Paso 3).*
   * Mantén el puerto por defecto: **`5432`**.
   * Asegúrate de dejar marcada la instalación de **pgAdmin 4** y las **Command Line Tools**.

---

## 📂 Paso 1: Preparar los Archivos del Proyecto

1. Ubica el archivo comprimido `P_O_S-main.zip`.
2. Haz clic derecho sobre él y selecciona **"Extraer todo..."**.
3. Guarda la carpeta extraída en una ruta sencilla, por ejemplo: `C:\P_O_S-main` o en el Escritorio.

---

## 🗄️ Paso 2: Crear y Restaurar la Base de Datos en PostgreSQL

El proyecto incluye el respaldo `Base/POS.sql` (generado en formato `pg_dump` / custom de PostgreSQL) y además cuenta con un script automático de inicialización (`ensure_schema_and_seed`) que completa tablas y datos semilla al arrancar.

### Usando pgAdmin 4 (Interfaz Gráfica):

1. Abre **pgAdmin 4** desde el menú Inicio de Windows.
2. En el panel izquierdo (*Object Explorer*), expande **Servers** > **PostgreSQL** e ingresa la contraseña (`17122025`).
3. Haz clic derecho sobre **Databases** > **Create** > **Database...**.
4. En el campo **Database**, escribe exactamente:
   ```text
   pos_la_taqueria
   ```
5. Haz clic en **Save**.

### (Opcional) Restaurar el archivo `Base/POS.sql`:
*Si deseas cargar el respaldo exacto antes de abrir el programa:*
1. Haz clic derecho sobre la base de datos recién creada **`pos_la_taqueria`** y selecciona **Restore...**.
2. En **Filename**, busca y selecciona el archivo `Base/POS.sql` dentro de la carpeta del proyecto.
3. Haz clic en el botón **Restore**.
*(Nota: Si omites la restauración manual, no te preocupes: al ejecutar el sistema por primera vez, el módulo `db.py` creará automáticamente todas las tablas, roles, platillos, insumos y usuarios iniciales en `pos_la_taqueria`).*

---

## ⚙️ Paso 3: Verificar las Credenciales de Conexión en el Código

Si en el paso de instalación de PostgreSQL utilizaste la contraseña `17122025` y el puerto `5432`, **puedes saltar este paso**. 

Si utilizaste una contraseña o puerto diferente, actualiza los datos en estos dos archivos dentro de `src/`:
* `src/db.py`
* `src/gui/user_management.py`

Busca el bloque `DB_CONFIG` al inicio de ambos archivos y ajusta los valores:

```python
DB_CONFIG = {
    "host": "localhost",
    "port": 5432,
    "dbname": "pos_la_taqueria",
    "user": "postgres",
    "password": "17122025",  # Cambia esto si pusiste otra contraseña en PostgreSQL
}
```

---

## 📦 Paso 4: Instalar las Librerías de Python

El sistema utiliza **CustomTkinter** para la interfaz táctil oscura y **Psycopg2** para conectarse a PostgreSQL.

1. Abre la carpeta principal del proyecto (`P_O_S-main`).
2. Haz clic en la barra de direcciones superior de la ventana del explorador, escribe `cmd` y presiona **Enter** para abrir la terminal en esa ruta.
3. Ejecuta el siguiente comando para instalar las dependencias necesarias:

```bash
pip install customtkinter psycopg2-binary pillow
```

Espera a que finalice la descarga e instalación de los paquetes.

---

## 🚀 Paso 5: Ejecutar el Sistema POS

1. En la misma ventana de comandos (`cmd`), entra a la carpeta `src` ejecutando:
   ```bash
   cd src
   ```
2. Inicia la pantalla principal de acceso al turno ejecutando:
   ```bash
   python auth/login_screen.py
   ```

Se abrirá la ventana **«La Taquería — F-01 Acceso al Turno»**.

---

## 🔑 Credenciales de Acceso Iniciales (PIN de 4 Dígitos)

El sistema viene precargado con los siguientes perfiles operativos para realizar pruebas o comenzar a operar:

| Rol | Usuario | Nombre | PIN de Acceso |
| :--- | :--- | :--- | :---: |
| **Administrador** *(PIN Maestro)* | `steven` | Steven Hernández | **`0000`** |
| **Cajero** | `manuelo` | Manuel O. | **`2222`** |
| **Mesero** | `LF` | Luis | **`1234`** |
| **Mesero** | `juanp` | Juan P. | **`1111`** |
| **Cocina (KDS)** | `chema` | Don Chema | **`3333`** |
| **Cocina (KDS)** | `tono` | Toño | **`4444`** |

---

## 🛠️ Solución de Problemas Comunes

* **Error: `[DB] Error al conectar a PostgreSQL: FATAL: password authentication failed...`**
  * *Solución:* La contraseña de tu instalación de PostgreSQL no coincide con `17122025`. Edita el diccionario `DB_CONFIG` en `src/db.py` y `src/gui/user_management.py` con tu contraseña real.

* **Error: `[DB] Error al conectar a PostgreSQL: FATAL: database "pos_la_taqueria" does not exist`**
  * *Solución:* Abre **pgAdmin 4** y asegúrate de haber creado la base de datos con el nombre exacto `pos_la_taqueria` (todo en minúsculas y con guiones bajos).

* **Error: `ModuleNotFoundError: No module named 'customtkinter'` o `'psycopg2'`**
  * *Solución:* Ejecuta nuevamente en la consola: `pip install customtkinter psycopg2-binary`.

* **Error: `'python' no se reconoce como un comando interno o externo`**
  * *Solución:* Reinstala Python asegurándote de marcar la casilla **"Add Python to PATH"** al inicio del instalador.