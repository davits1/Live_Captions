# 🩺 Live Captions (Loopback) — Subtítulos en Tiempo Real para Intérpretes y Contenido General

[![Windows 10/11](https://img.shields.io/badge/OS-Windows%2010%20%7C%2011-0078D6?logo=windows)](https://microsoft.com)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%20%7C%203.11-3776AB?logo=python)](https://python.org)
[![PyTorch CUDA](https://img.shields.io/badge/PyTorch-CUDA%2012.1%20%7C%20CPU-EE4C2C?logo=pytorch)](https://pytorch.org)
[![faster-whisper](https://img.shields.io/badge/AI-faster--whisper-blue)](https://github.com/SYSTRAN/faster-whisper)

[🇬🇧 **Read this guide in English (README_EN.md)**](README_EN.md)

Aplicación de escritorio en Python de alto rendimiento para Windows que captura el audio de salida del sistema (**WASAPI Loopback**), lo procesa **100% de forma local** con **Silero VAD** y **faster-whisper** (`large-v3-turbo` en GPU RTX con precisión `float16` o CPU), y muestra los subtítulos en una ventana flotante minimalista que **no roba el foco del teclado** mientras interpretas, escribes o tomas notas.

---

## 🌟 Características Principales

* 🔒 **100% Offline y Privado (HIPAA-friendly)**: El audio y el texto nunca salen de tu equipo. Sin APIs en la nube ni suscripciones.
* 🔀 **Dos Modos de Uso con Perfiles Independientes (`🩺 Interpretación` vs `🎬 Videos`)**:
  * Al abrir la app aparece un **selector de modo antes de cargar el modelo en GPU** (con atajos **`[1]`** Interpretación, **`[2]`** Videos, **`Enter`** para el predeterminado y **`Esc`** para salir).
  * Cada modo guarda **por separado** tamaño y posición de ventana, disposición de columnas, idiomas, tarea de Whisper, activación del prompt médico, tema visual, fuente, opacidad y configuración del panel de notas.
  * Puedes **cambiar de modo en caliente** desde la barra superior sin cerrar la app ni recargar Whisper en VRAM.
  * Ideal para trabajar en inglés/español y luego ver videos en japonés en YouTube o Twitch sin sobrescribir tu configuración de trabajo.
* 🌐 **Vistas Intercambiables (2 Columnas o Columna Única)**:
  * **Dividido en 2 Columnas (Dual-Pane / Bilingüe)**: Enrutamiento automático por idioma entre dos columnas con **par de idiomas configurable** (15 idiomas de acceso rápido en los selectores, por defecto EN/ES para Doctor y Paciente; compatible con los 99+ idiomas de Whisper).
  * **Columna Única (Universal)**: Flujo continuo limpio para YouTube, Twitch, conferencias, webinars, podcasts o películas.
  * **Auto-scroll inteligente**: Si subes para releer texto anterior, la vista mantiene tu posición y muestra el botón flotante **`⬇ Ir al final`** para retomar el seguimiento en vivo.
* 📝 **Panel Minimalista de Notas Rápidas (Solo en RAM / HIPAA)**:
  * Ventana compañera de **texto plano sin distracciones**: sin barra de título ni barra de herramientas, solo una fina franja superior (`⋯`) para arrastrar.
  * **3 modos de ubicación**: **Acoplada a la izquierda** (por defecto), **Acoplada a la derecha** o **Ventana flotante independiente**.
  * En modo acoplado iguala automáticamente la altura del panel principal, **al arrastrar cualquiera de las dos ventanas se mueven juntas**, y puedes redimensionar su ancho desde el borde exterior.
  * En modo flotante se mueve y redimensiona libremente con su agarre inferior derecho y recuerda su propia posición/tamaño.
  * **Privacidad total**: Las notas viven **exclusivamente en memoria RAM** y se borran al cerrar la aplicación (nunca se guardan en disco). Además, limpiar los subtítulos con `🗑️ Limpiar` **no borra tus notas**.
  * Zoom rápido con **`Ctrl + rueda del mouse`** (`9–36 pt`) y menú contextual de **clic derecho** para cambiar posición, limpiar u ocultar.
* 🌍 **Traducción Contextual Offline Bajo Demanda (`🌐 Trad.`)**:
  * Integrada con **Argos Translate** y **carga bajo demanda**: consume **0 MB** extra de RAM/VRAM hasta que decides activarla.
  * Acumulador por turnos de habla (borrador en vivo que se consolida al cerrar el turno), tamaño de fuente independiente y botones para copiar traducciones por separado.
  * Descarga paquetes de idioma directamente desde **Ajustes** o mediante [`setup_translator.py`](setup_translator.py).
  * Compatible también con la tarea nativa **`translate`** de Whisper (traduce audio de cualquier idioma directamente a inglés).
* 🎨 **6 Temas Visuales + Modo 100% Opaco**:
  * **Cyberpunk Neón**, **Windows 98 Clásico**, **Matrix Hacker**, **Midnight Navy**, **Dracula Synthwave** y **Papel / Alto Contraste**.
  * El panel de notas adopta automáticamente el tema y la opacidad activos.
  * Interruptor **`⬛ Opaco`** para fondo 100% sólido cuando hay texto o video brillante detrás.
* 🩺 **Prompt Médico Especializado Activado por Perfil**:
  * Glosario clínico configurable (términos y medicamentos) que puedes **activar o desactivar por modo sin borrarlo** (por ejemplo, activo en *Interpretación* y desactivado en *Videos*).
* ⌨️ **Sin Robo de Foco y Copiado Fiable**:
  * La ventana de subtítulos no te quita el cursor de tu EHR, CRM, Word o navegador.
  * Copiado mediante Win32 Clipboard (compatible con todos los procesos de Windows) y cierre limpio que libera inmediatamente la memoria VRAM.

---

## 🖥️ Requisitos del Sistema

* **Sistema Operativo**: Windows 10 o Windows 11 (64-bit).
* **Hardware**:
  * **Recomendado**: GPU NVIDIA GeForce (RTX 3060, RTX 2060 o superior con 6 GB+ VRAM) para transcripción ultrarrápida y casi nula latencia.
  * **Mínimo (modo CPU)**: Cualquier procesador moderno Intel Core i5/i7 o AMD Ryzen. *(Consejo: usa el modelo `small` o `base` en Ajustes para mejor fluidez en CPU).*

---

## 🛠️ Instalación Paso a Paso

### Paso 1: Instalar Python

Si ya tienes Python **3.10** o **3.11**, puedes pasar directo al Paso 2.

1. Descarga Python desde [python.org](https://www.python.org/downloads/release/python-3119/) (**Windows installer 64-bit**).
2. Ejecuta el instalador.
3. ⚠️ **PASO CRÍTICO**: En la primera pantalla marca la casilla:
   ```text
   [X] Add python.exe to PATH
   ```
4. Haz clic en **Install Now** y espera a que termine.

### Paso 2: Instalar Dependencias con 1 Clic

1. Haz doble clic en **[`install.bat`](install.bat)**.
2. Elige tu hardware:
   * **`[1]` NVIDIA Graphics Card (RTX / GTX)** — Recomendado (GPU rápida con CUDA).
   * **`[2]` Standard CPU / Intel / AMD** — Modo CPU.
3. Espera hasta ver **`[SUCCESS]`** y cierra la ventana.

> **Instalación manual por CLI (usuarios avanzados)**:
> ```bash
> # Con GPU NVIDIA (CUDA 12.1):
> pip install torch torchaudio --index-url https://download.pytorch.org/whl/cu121
> pip install -r requirements.txt
>
> # Solo CPU:
> pip install torch torchaudio
> pip install -r requirements.txt
> ```

### Paso 3 (Opcional): Paquetes de Traducción Offline

Si quieres usar el panel de **Traducción Contextual (`🌐 Trad.`)**, instala los paquetes de **Argos Translate** desde **`⚙️ Ajustes` → `🎧 Audio y Motor`** o ejecutando [`setup_translator.py`](setup_translator.py):

```bash
# Paquetes por defecto EN <-> ES:
python setup_translator.py

# Idiomas adicionales (ejemplo: japonés y francés):
python setup_translator.py ja fr
```

---

## 🚀 Formas de Ejecución y Opciones CLI

### 1. Modo Normal (Recomendado — Sin Consola)
Haz doble clic en **[`start_captions.bat`](start_captions.bat)**.
Primero se abrirá el selector de modo (**Interpretación** / **Videos**) y luego la ventana flotante sin consola detrás.

### 2. Modo Depuración (Con Consola y Logs Activos)
Haz doble clic en **[`start_debug.bat`](start_debug.bat)** para ver telemetría en tiempo real, idioma detectado, latencia y posibles errores de audio.

### 3. Argumentos de Línea de Comandos (`main.py`)
Puedes lanzar la app directamente con flags (útil para crear accesos directos o archivos `.bat` personalizados):

```bash
# Abrir directo en modo Interpretación (salta el selector inicial)
python main.py --mode interpretation   # alias: work

# Abrir directo en modo Videos (salta el selector inicial)
python main.py --mode videos           # alias: media

# Activar logs detallados en consola
python main.py --debug

# Listar dispositivos de audio Loopback disponibles y salir
python main.py --list_devices
```

> ⏳ **Aviso de primer uso**: La primera vez que inicia el motor, Whisper descargará el modelo (`large-v3-turbo`, ~1.6 GB) automáticamente una sola vez. Los siguientes inicios serán inmediatos.

---

## 🎧 Configurar el Audio (Zoom, Teams, Meet, YouTube, Twitch)

La app captura **WASAPI Loopback** (todo el sonido que sale por tus altavoces o auriculares en Windows).

1. Ponte tus auriculares y entra a tu llamada (Zoom, Teams, Google Meet) o abre un video/stream (YouTube, Twitch).
2. Asegúrate de que la **salida de audio** de la app/navegador coincida con el dispositivo seleccionado en Windows (ej. *Logi USB Headset*).
3. Inicia Live Captions y elige tu modo (**Interpretación** o **Videos**).
4. En cuanto alguien hable, los subtítulos aparecerán en tiempo real.

---

## 🎛️ Guía de Controles en la Ventana Flotante

| Control | Acción |
| :--- | :--- |
| **Selector de Modo (`🩺 Interpretación ▾` / `🎬 Videos ▾`)** | Cambia de perfil al instante **sin reiniciar Whisper**. |
| **`▶ Iniciar` / `⏹ Detener`** | Inicia o pausa la captura de audio y la transcripción. |
| **`A-` / `A+`** | Reduce o aumenta el tamaño de los subtítulos originales al vuelo. |
| **`📝` (Notas)** | **Clic izquierdo**: muestra/oculta el panel de notas rápidas. **Clic derecho**: acoplar izquierda, acoplar derecha o modo flotante. |
| **`🌐 Trad.`** | Activa/desactiva la traducción contextual offline (carga bajo demanda y libera RAM al desactivar). |
| **`⬛ Opaco`** | Alterna entre fondo 100% sólido (sin transparencia) y modo translúcido. |
| **`Tema`** | Menú rápido para cambiar entre los 6 temas visuales. |
| **`⚙️ Ajustes`** | Abre el panel de configuración completo (aplica al modo activo). |
| **`📋 Copiar EN` / `ES` / `Diálogo`** | Copia solo la columna izquierda, solo la derecha o todo el diálogo ordenado (en columna única muestra **`Copiar Todo`**). |
| **`🗑️ Limpiar`** | Borra el historial de subtítulos (y traducciones) sin afectar tus notas. |
| **`✕`** | Cierra la app, limpia las notas en RAM y libera la VRAM de la GPU. |
| **Mover / Redimensionar** | Arrastra desde la barra superior (o la franja `⋯` de las notas) y redimensiona desde la esquina inferior derecha (o el borde exterior de las notas acopladas). |

---

## ⚙️ Panel de Ajustes (`⚙️ Ajustes`)

El diálogo muestra qué modo estás editando y se organiza en **4 pestañas**:

1. **🔤 Vista y Texto**: Modo de 2 columnas (con selector de idiomas izquierdo/derecho) o columna única, fuente, tamaño de subtítulos y de traducción por separado, interlineado, colores y vista previa en tiempo real.
2. **🎨 Apariencia**: Selector de tema visual, modo 100% opaco, nivel de transparencia y configuración del **Panel de Notas Rápidas** (mostrar/ocultar en este modo, posición acoplada o flotante y tamaño de fuente).
3. **🎧 Audio y Motor**: Perfiles rápidos, dispositivo Loopback, modelo Whisper (`large-v3-turbo`, `medium`, `small`, `base`), idioma de entrada (automático o fijo), tarea (`transcribe` o `translate`), activación y edición del **prompt médico**, idioma destino y descarga de paquetes de Argos Translate.
4. **📋 Registros**: Visor de logs en tiempo real para diagnóstico.

* **`↩️ Restaurar Predeterminados`** restablece **únicamente el modo activo**, manteniendo intacto tu otro perfil guardado.

---

## ❓ Preguntas Frecuentes y Solución de Problemas

### P1: "Windows dice que 'python' no se reconoce como un comando"
No se marcó `Add python.exe to PATH` durante la instalación. Vuelve a ejecutar el instalador de Python, elige **Modify** y activa la opción de PATH.

### P2: "Está en 'Escuchando', pero no transcribe nada"
1. Confirma que realmente se está reproduciendo audio por tus auriculares/altavoces.
2. Abre **`⚙️ Ajustes` → `🎧 Audio y Motor`** y selecciona tu dispositivo de salida exacto (también puedes listarlos con `python main.py --list_devices`).
3. Si el volumen de la otra persona es muy bajo, súbelo en Zoom/Teams/navegador para que Silero VAD detecte la voz.

### P3: "Va lento o usa mucha CPU"
Si no tienes GPU NVIDIA, cambia el modelo de `large-v3-turbo` a `small` o `base` y el dispositivo a `cpu` en **`⚙️ Ajustes`**.

### P4: "¿Cómo configuro videos en japonés u otros idiomas sin dañar mi perfil de trabajo?"
Al abrir la app elige **`🎬 Videos` (`[2]`)**. Ese perfil mantiene desactivado el prompt médico y guarda su propia posición, tamaño, idioma (ej. japonés o automático) y tema. Tu perfil **`🩺 Interpretación`** queda completamente intacto.

### P5: "¿Dónde se guardan mis notas?"
**En ningún archivo.** Las notas permanecen exclusivamente en memoria RAM por seguridad y cumplimiento HIPAA, y se descartan al cerrar la app.

---

## 📄 Licencia y Créditos

Construido con [faster-whisper](https://github.com/SYSTRAN/faster-whisper), [Silero VAD](https://github.com/snakers4/silero-vad), [SoundCard](https://github.com/bastibe/SoundCard), [Argos Translate](https://github.com/argosopentech/argostranslate) y [PyQt6](https://www.riverbankcomputing.com/software/pyqt/).
Diseñado para intérpretes médicos y de conferencias, y para cualquier persona que necesite subtítulos locales en tiempo real.
