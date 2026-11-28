<p align="center">
  <img src="assets/aethel-logo.gif" width="160" alt="Project Aethel Animated Logo" />
</p>

<h1 align="center">Project Aethel</h1>

<p align="center">
  <strong>Espacio de trabajo de IA multimodal y local para LibreOffice Writer & Calc</strong>
</p>

<p align="center">
  <a href="https://github.com/tonlab-dev/aethel"><img src="https://img.shields.io/badge/version-v2.0.0-blue.svg" alt="Version v2.0.0" /></a>
  <a href="../LICENSE"><img src="https://img.shields.io/badge/license-MPL--2.0%20%2F%20LGPLv3-green.svg" alt="License: MPL-2.0 / LGPLv3" /></a>
  <img src="https://img.shields.io/badge/python-3%20stdlib%20(zero%20pip%20deps)-brightgreen.svg" alt="Python 3 stdlib (Zero pip deps)" />
  <img src="https://img.shields.io/badge/libreoffice-Writer%20%26%20Calc-orange.svg" alt="LibreOffice Writer & Calc" />
  <img src="https://img.shields.io/badge/backends-Ollama%20%2B%20llama.cpp-purple.svg" alt="Ollama + llama.cpp" />
  <img src="https://img.shields.io/badge/platform-Windows%20%7C%20Linux-lightgrey.svg" alt="Windows & Linux" />
  <a href="https://tonlab.org"><img src="https://img.shields.io/badge/maintained%20by-TONLab-blueviolet.svg" alt="TONLab" /></a>
</p>

<p align="center">
  <a href="https://github.com/tonlab-dev/aethel/releases/latest/download/Aethel.oxt"><img src="https://img.shields.io/badge/Download-Aethel.oxt%20v2.0.0-00B4D8?style=for-the-badge&logo=libreoffice&logoColor=white" alt="Download Aethel.oxt v2.0.0" /></a>&nbsp;&nbsp;<a href="https://github.com/tonlab-dev/aethel/releases"><img src="https://img.shields.io/badge/All%20Releases-GitHub-181717?style=for-the-badge&logo=github&logoColor=white" alt="All Releases" /></a>
</p>

<p align="center">
  🌐 <a href="../README.md">English</a> | <a href="README.de.md">Deutsch</a> | <a href="README.fr.md">Français</a> | <strong>Español</strong> | <a href="README.it.md">Italiano</a> | <a href="README.pt.md">Português</a> | <a href="README.ro.md">Română</a> | <a href="README.ru.md">Русский</a> | <a href="README.zh.md">简体中文</a> | <a href="README.ja.md">日本語</a>
</p>

<p align="center">
  <a href="#-hero-demo-videos">Videos de demostración</a> &middot;
  <a href="#-visual-showcase">Muestra visual</a> &middot;
  <a href="#-core-capabilities">Capacidades clave</a> &middot;
  <a href="#-quick-start--installation">Inicio rápido</a> &middot;
  <a href="#-building-from-source--testing">Compilación y pruebas</a> &middot;
  <a href="#-privacy--open-source-license">Privacidad y licencia</a>
</p>

---

<a id="-hero-demo-videos"></a>
## 📽️ Videos de demostración

### 1. Clonador visual de Calc y fórmulas en vivo

https://github.com/user-attachments/assets/643a6dca-3586-4eb2-a9d9-3477d6743df9

### 2. Motor de maquetación autónomo de Writer

https://github.com/user-attachments/assets/5dbae7ba-8689-4b9a-80f1-f183231b1046

### 3. Barra lateral multimodal y flujo de trabajo por voz

https://github.com/user-attachments/assets/533e1d12-76a4-4287-a08f-c5bbafe284ed

---

<a id="-visual-showcase"></a>
## 🖼️ Muestra visual

### Doble motor local sin fricciones

Alterne al instante entre **llama.cpp** (`llama-server`) y **Ollama** desde la barra lateral con sondeo automático de puertos e indicadores de estado en tiempo real.

| llama.cpp / OpenAI Server | Ollama Local Daemon |
| :---: | :---: |
| ![Aethel Sidebar with llama.cpp](assets/sidebar-llamacpp.png) | ![Aethel Sidebar with Ollama](assets/sidebar-ollama.png) |
| *Inferencia activa mediante llama.cpp (`http://127.0.0.1:8080`)* | *Inferencia activa mediante Ollama (`http://127.0.0.1:11434`)* |

---

### Clonador visual de Calc y fórmulas en vivo

Pegue cualquier captura de tabla o panel de control en LibreOffice Calc. Project Aethel la convierte en celdas nativas editables, encabezados estilizados, filas de color alterno y fórmulas matemáticas funcionales (`=SUM`, `=AVERAGE`, porcentajes calculados).

| Antes (Captura pegada) | Después (Salida editable en LibreOffice) |
| :---: | :---: |
| ![Calc Before Clone](assets/calc-before-clone.png) | ![Calc After Clone](assets/calc-after-clone.png) |
| *Captura de pantalla pegada directamente en Calc* | *Generación autónoma de hoja nativa con fórmulas vivas* |

---

### Clonador visual de Writer y generación de documentos

Pegue una imagen de un informe, cronograma o memorándum en LibreOffice Writer. Aethel reconstruye el documento con títulos formateados, banners con relleno, tablas estructuradas y tipografía coherente.

| Antes (Captura pegada) | Después (Salida editable en LibreOffice) |
| :---: | :---: |
| ![Writer Before Clone](assets/writer-before-1-clone.png) | ![Writer After Clone](assets/writer-after-1-clone.png) |
| *Diseño visual original pegado en Writer* | *Documento nativo reconstruido con estilos aplicados* |

---

### Redimensionamiento en Writer con bloqueo de proporción

El motor de acciones UNO autónomo de Aethel gestiona la geometría gráfica con rigor, adaptando el tamaño de imágenes y figuras conservando siempre la relación de aspecto original.

| Imagen original | Escalada con proporción bloqueada |
| :---: | :---: |
| ![Writer Before Resize](assets/writer-before-2-resize-img.png) | ![Writer After Resize](assets/writer-after-2-resize-img.png) |
| *Imagen antes de ajustar dimensiones* | *Centrada, con márgenes y escalada proporcionalmente* |

---

<a id="-core-capabilities"></a>
## ⚡ Capacidades clave

### 👁️ Vision-to-Layout Cloner
- **Clonación óptica instantánea:** Pegue capturas, facturas, matrices o informes en Writer o Calc.
- **Compatibilidad con visión local:** Soporte nativo para modelos de visión locales (Qwen3.5, Qwen3-VL, Gemma 3/4, Llama 3.2 Vision) ejecutados con Ollama o `llama-server` (con `--mmproj`).
- **Elementos nativos reales:** Produce tablas, pancartas, recuadros y hojas de cálculo editables en lugar de imágenes estáticas.

### 🤖 Motor de acción UNO autónomo
- **Integración profunda con LibreOffice:** Conexión Universal Network Objects (UNO) para ejecutar modificaciones deterministas en los documentos.
- **Hojas de cálculo (Calc):** Inserción masiva de celdas, fórmulas automáticas (`=SUM()`, `=PRODUCT()`, búsquedas), ajuste de columnas, fondos de encabezado y formato de moneda o porcentaje.
- **Documentos de texto (Writer):** Pancartas de encabezado en color, tablas multicolumna, listas con viñetas estilizadas, formatos de texto, formas vectoriales, encabezados/pies y márgenes.
- **Control gráfico de precisión:** Ajuste dimensional con bloqueo de proporciones y control de flujo de texto.
- **Seguridad total:** Integración con Deshacer/Rehacer, guardado automático en `.docx` y `.xlsx`, y exportación a PDF en un clic.

### 🔄 Motores locales duales
- **Motor Ollama:** Descubrimiento automático con `GET /api/tags` y streaming de respuestas vía `POST /api/chat`.
- **llama.cpp / OpenAI Server:** Compatible con `llama-server` de alto rendimiento o APIs compatibles con OpenAI (`GET /v1/models` y `POST /v1/chat/completions`).
- **Conmutación sin cortes:** Detecta automáticamente puertos activos (`11434` vs `8080`) al reiniciar servicios.

### 🎭 6 Personas DNA especializadas
Temperaturas y pautas diseñadas para las necesidades habituales de oficina:

| Persona | Enfoque | Temp. por defecto | Tareas recomendadas |
| :--- | :--- | :---: | :--- |
| **`Default Assistant`** | Equilibrado, versátil, neutro | `0.3` *(Tools: 0.2)* | Redacción general, edición y formateo diario. |
| **`Spreadsheet Architect`** | Riguroso, analítico, estructurado | `0.15` *(Tools: 0.15)* | Modelos financieros en Calc, fórmulas y auditoría. |
| **`Technical Editor`** | Preciso, conciso, voz activa | `0.2` *(Tools: 0.2)* | Manuales, especificaciones y corrección técnica. |
| **`Creative Copywriter`** | Expresivo, narrativo, persuasivo | `0.7` *(Tools: 0.2)* | Discursos, textos publicitarios y síntesis creativas. |
| **`Corporate Executive`** | Directo, orientado a KPIs | `0.25` *(Tools: 0.2)* | Informes ejecutivos, memorandos y notas de gestión. |
| **`Legal Analyst`** | Redacción formal, análisis de riesgo | `0.1` *(Tools: 0.1)* | Contratos, cláusulas, cumplimiento y dictámenes. |

### 🛡️ Contexto inteligente y 100% Privacidad
- **Modos de contexto selectivo:**
  - `Selected`: Opera únicamente sobre el texto o celdas seleccionadas.
  - `Entire Doc`: Lee el documento completo para resúmenes globales.
  - `Smart RAG`: Búsqueda semántica ágil para manuales o libros de cálculo extensos.
- **Control de presupuesto de memoria:** Deslizador de `1k` a `32k` tokens con margen de respuesta garantizado.
- **Aislamiento de memoria:** El historial se aísla por identificador único de cada documento.
- **Interfaz en 9 idiomas:** Soporte nativo para español, inglés, alemán, francés, italiano, portugués, rumano, ruso y japonés con cambio instantáneo.
- **Cero dependencia en la nube:** Demonio desarrollado 100% con la biblioteca estándar de Python 3 (sin paquetes `pip`, sin ruedas externas, sin telemetría).

---

<a id="-quick-start--installation"></a>
## 🚀 Inicio rápido e instalación

### Paso 1: Instalar la extensión (`Aethel.oxt`)

Descargue [`Aethel.oxt` (Descarga directa)](https://github.com/tonlab-dev/aethel/releases/latest/download/Aethel.oxt) o consulte todas las versiones en [GitHub Releases](https://github.com/tonlab-dev/aethel/releases).

#### Opción A: Instalación gráfica (Todas las plataformas)
1. Abra **LibreOffice Writer** o **Calc**.
2. Vaya a **Herramientas** → **Gestor de extensiones...** (o `Ctrl + Alt + E`).
3. Haga clic en **Añadir...**, seleccione `Aethel.oxt` y confirme.
4. Reinicie LibreOffice.

#### Opción B: Instalación por línea de comandos (`unopkg`)
- **Windows:**
  ```powershell
  & "C:\Program Files\LibreOffice\program\unopkg.com" add -f Aethel.oxt
  ```
- **Linux:**
  ```bash
  unopkg add -f Aethel.oxt
  ```

---

### Paso 2: Iniciar su servidor local de modelos

Compruebe que su ejecutor local de modelos esté en marcha:

#### Con Ollama:
```bash
# Iniciar modelo de visión multimodal
ollama run qwen3-vl:8b-instruct

# O iniciar el servicio en segundo plano
ollama serve
```

#### Con llama.cpp (`llama-server`):
```bash
# Inferencia con proyector multimodal
llama-server \
  -m models/qwen3-vl-8b-instruct.gguf \
  --mmproj models/qwen3-vl-8b-mmproj.gguf \
  --port 8080 \
  -ngl 99
```

---

### Paso 3: Abrir Aethel en LibreOffice

1. En LibreOffice Writer o Calc, abra el panel lateral derecho (**Sidebar**).
2. Seleccione el icono de **Aethel**.
3. Elija su modelo activo en el menú desplegable.
4. Mantenga activado **`Tools: ON`** para que Aethel aplique fórmulas, cree tablas y dé formato al documento.
5. Escriba su instrucción o pegue una imagen y haga clic en **Submit** (o pulse `Enter`).

---

<a id="-building-from-source--testing"></a>
## 🛠️ Compilación desde el código fuente y pruebas

### Empaquetar la extensión `.oxt`
Aethel no requiere dependencias externas de Python. Empaquétela con Python 3 estándar:

```bash
# Validar archivos XML y generar Aethel.oxt
python Aethel/build_oxt.py
```
El archivo compilado se guardará en `Aethel.oxt` (y se replicará en `Aethel/dist/Aethel.oxt`).

### Ejecutar pruebas
Compruebe el demonio, el puente de cliente y el motor de acciones UNO:

```bash
# 1. Pruebas unitarias del backend (demonio HTTP, proveedores, RAG, presupuesto)
python Aethel/backend/test_suite.py

# 2. Pruebas del motor de extensión y analizador de acciones
python Aethel/test_extension.py
```

---

## 📖 Documentación y referencias

- [Guía de uso y repertorio de prompts](../USER_GUIDE.md) — Ejemplos detallados de instrucciones, pancartas, fórmulas en Calc y dictado por voz.
- [Diseño arquitectónico del sistema](../Aethel/AETHEL.md) — Especificaciones técnicas, puente UNO y sincronización de procesos.

---

<a id="-privacy--open-source-license"></a>
## 🔒 Privacidad y licencia de código abierto

Project Aethel se fundamenta en un principio estricto de **privacidad local**:
- **Cero dependencias en la nube:** Sus documentos, instrucciones y hojas de cálculo jamás abandonan su equipo o red privada.
- **Cero telemetría:** Sin seguimiento, sin perfiles de usuario y sin llamadas analíticas externas.
- **Licencia:** Doble licencia bajo [Mozilla Public License 2.0 (MPL-2.0)](https://www.mozilla.org/en-US/MPL/2.0/) y [GNU Lesser General Public License v3.0 (LGPLv3)](https://www.gnu.org/licenses/lgpl-3.0.html). Consulte [LICENSE](../LICENSE).

Mantenido con ❤️ por **[TONLab](https://tonlab.org)** / **[@tonlab-dev](https://github.com/tonlab-dev)**.
