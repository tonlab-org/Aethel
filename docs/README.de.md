<p align="center">
  <img src="assets/aethel-logo.gif" width="160" alt="Project Aethel Animated Logo" />
</p>

<h1 align="center">Project Aethel</h1>

<p align="center">
  <strong>Lokaler multimodaler KI-Arbeitsbereich für LibreOffice Writer & Calc</strong>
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
  🌐 <a href="../README.md">English</a> | <strong>Deutsch</strong> | <a href="README.fr.md">Français</a> | <a href="README.es.md">Español</a> | <a href="README.it.md">Italiano</a> | <a href="README.pt.md">Português</a> | <a href="README.ro.md">Română</a> | <a href="README.ru.md">Русский</a> | <a href="README.zh.md">简体中文</a> | <a href="README.ja.md">日本語</a>
</p>

<p align="center">
  <a href="#-hero-demo-videos">Demo-Videos</a> &middot;
  <a href="#-visual-showcase">Visuelle Übersicht</a> &middot;
  <a href="#-core-capabilities">Kernfunktionen</a> &middot;
  <a href="#-quick-start--installation">Schnellstart</a> &middot;
  <a href="#-building-from-source--testing">Build &amp; Test</a> &middot;
  <a href="#-privacy--open-source-license">Datenschutz &amp; Lizenz</a>
</p>

---

<a id="-hero-demo-videos"></a>
## 📽️ Hero Demo-Videos

### 1. Calc Vision Cloner & Live-Formeln

https://github.com/user-attachments/assets/643a6dca-3586-4eb2-a9d9-3477d6743df9

### 2. Writer Autonome Layout-Engine

https://github.com/user-attachments/assets/5dbae7ba-8689-4b9a-80f1-f183231b1046

### 3. Multimodale Seitenleiste & Sprachsteuerung

https://github.com/user-attachments/assets/533e1d12-76a4-4287-a08f-c5bbafe284ed

---

<a id="-visual-showcase"></a>
## 🖼️ Visuelle Übersicht

### Nahtlose duale lokale Backends

Wechseln Sie direkt aus der Seitenleiste reibungslos zwischen **llama.cpp** (`llama-server`) und **Ollama**, inklusive automatischer Host-Erkennung und Echtzeit-Statusanzeigen.

| llama.cpp / OpenAI Server | Ollama Local Daemon |
| :---: | :---: |
| ![Aethel Sidebar with llama.cpp](assets/sidebar-llamacpp.png) | ![Aethel Sidebar with Ollama](assets/sidebar-ollama.png) |
| *Aktive Inferenz via llama.cpp (`http://127.0.0.1:8080`)* | *Aktive Inferenz via Ollama (`http://127.0.0.1:11434`)* |

---

### Calc Vision-zu-Layout Cloner & Live-Formeln

Fügen Sie ein beliebiges Tabellenbild oder einen Dashboard-Screenshot in LibreOffice Calc ein. Project Aethel wandelt dies in native bearbeitbare Tabellenzellen, formatierte Kopfzeilen, abwechselnde Zeilenfarben und funktionierende mathematische Formeln um (`=SUM`, `=AVERAGE`, berechnete Verhältnisse).

| Vorher (Eingefügter Screenshot) | Nachher (Bearbeitbare LibreOffice-Ausgabe) |
| :---: | :---: |
| ![Calc Before Clone](assets/calc-before-clone.png) | ![Calc After Clone](assets/calc-after-clone.png) |
| *In Calc eingefügter Ausgangs-Screenshot* | *Autonome native Tabellengenerierung mit Live-Formeln* |

---

### Writer Vision-zu-Layout & Dokumentengenerierung

Fügen Sie das Bild eines Berichts, Zeitplans oder Memos in LibreOffice Writer ein. Aethel rekonstruiert das Dokument mit formatierten Überschriften, Banner-Boxen, strukturierten Tabellen und abgestimmter Typografie.

| Vorher (Eingefügter Screenshot) | Nachher (Bearbeitbare LibreOffice-Ausgabe) |
| :---: | :---: |
| ![Writer Before Clone](assets/writer-before-1-clone.png) | ![Writer After Clone](assets/writer-after-1-clone.png) |
| *In Writer eingefügtes Ausgangslayout* | *Rekonstruiertes natives Dokumentenlayout mit Stilvorlagen* |

---

### Writer Bildgrößenanpassung mit festem Seitenverhältnis

Die autonome UNO Action Engine von Aethel steuert Grafikgeometrien präzise und skaliert eingebettete Screenshots und Abbildungen unter strikter Beibehaltung der Proportionen.

| Ursprüngliches Bild | Skaliert mit Seitenverhältnis-Sperre |
| :---: | :---: |
| ![Writer Before Resize](assets/writer-before-2-resize-img.png) | ![Writer After Resize](assets/writer-after-2-resize-img.png) |
| *Originalbild vor der Größenanpassung* | *Eingerückt, zentriert und proportional skaliert* |

---

<a id="-core-capabilities"></a>
## ⚡ Kernfunktionen

### 👁️ Vision-to-Layout Cloner
- **Sofortiges optisches Klonen:** Fügen Sie Screenshots, Rechnungen, Matrizen oder Berichtslayouts direkt in Writer oder Calc ein.
- **Multimodale Vision-Unterstützung:** Native Unterstützung lokaler Vision-Modelle (Qwen3.5, Qwen3-VL, Gemma 3/4, Llama 3.2 Vision) über Ollama oder `llama-server` (mit `--mmproj`).
- **Echte Dokumentelemente:** Erstellt voll bearbeitbare LibreOffice Writer-Tabellen, Banner, Hinweisboxen und Calc-Tabellenblätter statt statischer Bilder.

### 🤖 Autonome UNO Action Engine
- **Direkte LibreOffice API-Integration:** Tiefe Universal Network Objects (UNO)-Bridge zur deterministischen Ausführung von Dokumentaktionen.
- **Tabellenkalkulation (Calc):** Zellenbefüllung ganzer Bereiche, Formelinjektion (`=SUM()`, `=PRODUCT()`, dynamische Verweise), automatische Spaltenbreiten, Kopfzeilen-Hintergründe sowie Währungs- und Prozentformatierungen.
- **Textverarbeitung (Writer):** Farbige Titelbanner, mehrspaltige Tabellen, formatierte Aufzählungslisten, Inline-Fett-/Kursivdruck, Vektorformen, Kopf-/Fußzeilen und Seiteneinstellungen.
- **Präzisionsgrafik:** Skalierung eingebetteter Bilder mit strikter Seitenverhältnis-Sperre und Textflusssteuerung.
- **Sicherheit & Kontrolle:** Volle Undo/Redo-Stack-Integration, automatisches Speichern in `.docx` und `.xlsx` sowie 1-Klick-PDF-Export.

### 🔄 Duale lokale Backends
- **Ollama Engine:** Automatische Modellerkennung via `GET /api/tags` und Streaming-Ausführung via `POST /api/chat`.
- **llama.cpp / OpenAI Server:** Anbindung an leistungsstarke `llama-server` oder OpenAI-kompatible APIs (`GET /v1/models` und `POST /v1/chat/completions`).
- **Nahtlose Umschaltung:** Erkennt aktive Ports (`11434` vs `8080`) automatisch neu, wenn Server neu gestartet werden.

### 🎭 6 spezialisierte DNA-Personas
Maßgeschneiderte Temperaturprofile und Systemanweisungen für den Büroalltag:

| Persona | Schwerpunkt | Standard-Temp | Empfohlene Aufgaben |
| :--- | :--- | :---: | :--- |
| **`Default Assistant`** | Ausgewogen, vielseitig, anwendungsneutral | `0.3` *(Tools: 0.2)* | Tägliche Entwürfe, Formatierungen und allgemeine Aufgaben. |
| **`Spreadsheet Architect`** | Präzise, formelbasiert, strukturell | `0.15` *(Tools: 0.15)* | Calc Finanzmodelle, dynamische Formeln und Prüfberichte. |
| **`Technical Editor`** | Prägnant, eindeutig, Aktivform | `0.2` *(Tools: 0.2)* | Spezifikationen, Verfahren, Handbücher und Korrektorat. |
| **`Creative Copywriter`** | Bildhaft, packend, narrativ | `0.7` *(Tools: 0.2)* | Vorträge, Marketingtexte und überzeugende Zusammenfassungen. |
| **`Corporate Executive`** | Strategisch, entscheidungs- und KPI-orientiert | `0.25` *(Tools: 0.2)* | Vorstandsbriefings, Strategiepapiere und Management-Memos. |
| **`Legal Analyst`** | Juristische Diktion, Risikofokus | `0.1` *(Tools: 0.1)* | Vertragsklauseln, Compliance-Prüfungen und Risikoanalysen. |

### 🛡️ Smarter Kontext & 100% Datenschutz
- **Selektive Kontext-Modi:**
  - `Selected`: Interagiert strikt mit markierten Zellen oder Absätzen.
  - `Entire Doc`: Analysiert das gesamte Dokument für umfassende Zusammenfassungen.
  - `Smart RAG`: Schnelle stichwortbasierte semantische Extraktion für große Dateien.
- **Dynamischer Context-Budget-Schieberegler:** Speichereinstellung von `1k` bis `32k` Token mit intelligenter Headroom-Sicherung.
- **Dokumentenisolierter Speicher:** Chat-Verläufe bleiben strikt nach Dokument-UID getrennt.
- **9 lokalisierte UI-Sprachen:** Native Benutzeroberfläche auf Deutsch, Englisch, Französisch, Spanisch, Italienisch, Portugiesisch, Rumänisch, Russisch und Japanisch mit Sofortumschaltung.
- **Kein Cloud-Fußabdruck:** 100% reine Python 3 Standardbibliothek (keine `pip`-Abhängigkeiten, keine externen Wheels, null Telemetrie).

---

<a id="-quick-start--installation"></a>
## 🚀 Schnellstart & Installation

### Schritt 1: Extension (`Aethel.oxt`) installieren

Laden Sie [`Aethel.oxt` (Direktdownload)](https://github.com/tonlab-dev/aethel/releases/latest/download/Aethel.oxt) herunter oder durchsuchen Sie alle Versionen auf [GitHub Releases](https://github.com/tonlab-dev/aethel/releases).

#### Option A: Grafische Installation (Alle Plattformen)
1. Öffnen Sie **LibreOffice Writer** oder **Calc**.
2. Navigieren Sie zu **Extras** → **Extension Manager...** (oder `Strg + Alt + E`).
3. Klicken Sie auf **Hinzufügen...**, wählen Sie `Aethel.oxt` aus und bestätigen Sie die Installation.
4. Starten Sie LibreOffice neu.

#### Option B: Befehlszeilen-Installation (`unopkg`)
- **Windows:**
  ```powershell
  & "C:\Program Files\LibreOffice\program\unopkg.com" add -f Aethel.oxt
  ```
- **Linux:**
  ```bash
  unopkg add -f Aethel.oxt
  ```

---

### Schritt 2: Lokalen Modell-Server starten

Stellen Sie sicher, dass Ihr lokaler Modell-Server läuft:

#### Mit Ollama:
```bash
# Multimodales Vision-Modell starten
ollama run qwen3-vl:8b-instruct

# Oder Ollama-Hintergrunddienst starten
ollama serve
```

#### Mit llama.cpp (`llama-server`):
```bash
# Vision-fähige Inferenz mit multimodalem Projektor
llama-server \
  -m models/qwen3-vl-8b-instruct.gguf \
  --mmproj models/qwen3-vl-8b-mmproj.gguf \
  --port 8080 \
  -ngl 99
```

---

### Schritt 3: Aethel in LibreOffice öffnen

1. Öffnen Sie in LibreOffice Writer oder Calc die rechte **Seitenleiste**.
2. Klicken Sie auf das **Aethel**-Deck-Symbol.
3. Wählen Sie Ihr aktives Modell aus dem Dropdown-Menü.
4. Lassen Sie **`Tools: ON`** aktiviert, damit Aethel Formeln, Tabellen und Stile ausführen kann.
5. Geben Sie Ihre Anweisung ein oder fügen Sie ein Bild ein und klicken Sie auf **Submit** (oder `Eingabetaste`)!

---

<a id="-building-from-source--testing"></a>
## 🛠️ Build aus dem Quellcode & Tests

### `.oxt`-Erweiterung paketieren
Aethel benötigt keinerlei externe Python-Bibliotheken. Das Paket wird mit Standard-Python 3 gebaut:

```bash
# XML-Validierung durchführen und Aethel.oxt erstellen
python Aethel/build_oxt.py
```
Die erstellte Datei wird nach `Aethel.oxt` ausgegeben (und nach `Aethel/dist/Aethel.oxt` gespiegelt).

### Test-Suiten ausführen
Überprüfen Sie Daemon-Routing, Client-Bridge und UNO Action Engine:

```bash
# 1. Core-Backend-Unit-Tests (HTTP-Daemon, Provider, RAG, Budgeting)
python Aethel/backend/test_suite.py

# 2. Extension-Engine & Action-Parser-Testsuite
python Aethel/test_extension.py
```

---

## 📖 Dokumentation & Referenzen

- [User Prompt Playbook & Kurzanleitung](../USER_GUIDE.md) — Umfassender Leitfaden zu Prompt-Vorlagen, Banner-Designs, Calc-Formeln und Sprachdiktat.
- [Projekt-Architektur-Blueprint](../Aethel/AETHEL.md) — Technische Spezifikation, UNO-Bridge-Mechanik und Prozess-Synchronisation.

---

<a id="-privacy--open-source-license"></a>
## 🔒 Datenschutz & Open-Source-Lizenz

Project Aethel folgt einem strikten **Local-First**-Sicherheitsprinzip:
- **Null Cloud-Abhängigkeiten:** Dokumente, Prompts und Tabellen verlassen niemals Ihren lokalen Computer oder Ihr eigenes Netzwerk.
- **Null Telemetrie:** Kein Tracking, keine Profilerstellung und keine externen Analyseaufrufe.
- **Lizenz:** Dual lizenziert unter der [Mozilla Public License 2.0 (MPL-2.0)](https://www.mozilla.org/en-US/MPL/2.0/) und der [GNU Lesser General Public License v3.0 (LGPLv3)](https://www.gnu.org/licenses/lgpl-3.0.html). Details siehe [LICENSE](../LICENSE).

Betreut mit ❤️ von **[TONLab](https://tonlab.org)** / **[@tonlab-dev](https://github.com/tonlab-dev)**.
