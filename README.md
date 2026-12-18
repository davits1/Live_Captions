# 🩺 Live Captions (Loopback) - Subtítulos en Tiempo Real para Intérpretes y Contenido General

[🇬🇧 **Read this guide in English (README_EN.md)**](README_EN.md)

Aplicación de escritorio en Python de alto rendimiento que captura el audio de salida del sistema Windows (**WASAPI Loopback**), lo procesa localmente con **Silero VAD** y **faster-whisper** (`large-v3-turbo` en GPU RTX con precisión `float16` o CPU), y muestra los subtítulos con modos de vista intercambiables sin robar el foco del teclado mientras tomas notas o trabajas.

---

## ⚡ Instalación Rápida en 1 Clic (A prueba de errores)

1. **Instala Python 3.10 o 3.11** desde [python.org](https://www.python.org/downloads/release/python-3119/) (¡Muy importante marcar la casilla **`[X] Add python.exe to PATH`** al iniciar el instalador!).
2. Haz doble clic en el instalador automático: **[`install.bat`](file:///g:/Live_captions_project/install.bat)**.
3. Elige si tienes tarjeta gráfica NVIDIA (Opción 1) o procesador estándar/CPU (Opción 2) y ¡listo!

---

## ✨ Modos de Visualización Intercambiables

En el panel de **`⚙️ Ajustes`**, puedes alternar en cualquier momento entre dos modos de visualización:

1. 🌐 **Modo Dividido en 2 Columnas (Dual-Pane / Bilingüe)**:
   * **Columna Izquierda (🇺🇸 English / Doctor)**: En color Cyan (`#00E5FF`).
   * **Columna Derecha (🇪🇸 Español / Paciente)**: En color Amarillo Neón (`#FFE600`).
   * Enrutamiento automático de cada hablante a su respectiva columna.
2. 📺 **Modo Columna Única (Universal / General)**:
   * Cuadro único continuo para subtitular **cualquier video de YouTube, conferencias, podcasts, webinars, reuniones o películas**.
   * Todo el audio transcrito aparece en una sola columna limpia y fluida.

---

## 🚀 Formas de Ejecución

### 1. Modo Normal (Recomendado - Sin Consola Negra)
Haz doble clic en **[`start_captions.bat`](file:///g:/Live_captions_project/start_captions.bat)**.
Se abrirá únicamente la ventana flotante sobre tu pantalla.

### 2. Modo Depuración (Con Consola y Logs Activos)
Haz doble clic en **[`start_debug.bat`](file:///g:/Live_captions_project/start_debug.bat)** si deseas ver la telemetría en tiempo real o diagnosticar algún problema técnico.

---

## 🎛️ Controles en la Ventana Flotante

* **[▶ Iniciar] / [⏹ Detener]**: Activa o detiene la captura de audio y el procesamiento en GPU.
* **[⚙️ Ajustes]**: Abre el panel de configuración (cambiar entre Modo Dual-Pane y Modo Universal, fuentes, interlineado, colores, audio y prompt).
* **[A+] / [A-]**: Ajusta el tamaño de la letra al vuelo.
* **[📋 Copiar]**: Copia el texto al portapapeles (en modo Dual-Pane permite copiar solo EN, solo ES o el diálogo completo; en modo Universal copia todo).
* **[🗑️ Limpiar]**: Borra el historial de la pantalla.
* **[✕]**: Cierra la aplicación de forma segura liberando la memoria VRAM.
* **Arrastrar / Redimensionar**: Arrastra desde la barra superior o marco, y redimensiona desde la esquina inferior derecha.
