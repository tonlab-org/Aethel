<p align="center">
  <img src="assets/aethel-logo.gif" width="160" alt="Project Aethel Animated Logo" />
</p>

<h1 align="center">Project Aethel</h1>

<p align="center">
  <strong>Spațiu de lucru AI multimodal și local pentru LibreOffice Writer & Calc</strong>
</p>

<p align="center">
  <a href="https://github.com/tonlab-org/aethel"><img src="https://img.shields.io/badge/version-v2.0.0-blue.svg" alt="Version v2.0.0" /></a>
  <a href="../LICENSE"><img src="https://img.shields.io/badge/license-MPL--2.0%20%2F%20LGPLv3-green.svg" alt="License: MPL-2.0 / LGPLv3" /></a>
  <img src="https://img.shields.io/badge/python-3%20stdlib%20(zero%20pip%20deps)-brightgreen.svg" alt="Python 3 stdlib (Zero pip deps)" />
  <img src="https://img.shields.io/badge/libreoffice-Writer%20%26%20Calc-orange.svg" alt="LibreOffice Writer & Calc" />
  <img src="https://img.shields.io/badge/backends-Ollama%20%2B%20llama.cpp-purple.svg" alt="Ollama + llama.cpp" />
  <img src="https://img.shields.io/badge/platform-Windows%20%7C%20Linux-lightgrey.svg" alt="Windows & Linux" />
  <a href="https://tonlab.org"><img src="https://img.shields.io/badge/maintained%20by-TONLab-blueviolet.svg" alt="TONLab" /></a>
</p>

<p align="center">
  <a href="https://github.com/tonlab-org/aethel/releases/latest/download/Aethel.oxt"><img src="https://img.shields.io/badge/Download-Aethel.oxt%20v2.0.0-00B4D8?style=for-the-badge&logo=libreoffice&logoColor=white" alt="Download Aethel.oxt v2.0.0" /></a>&nbsp;&nbsp;<a href="https://github.com/tonlab-org/aethel/releases"><img src="https://img.shields.io/badge/All%20Releases-GitHub-181717?style=for-the-badge&logo=github&logoColor=white" alt="All Releases" /></a>
</p>

<p align="center">
  🌐 <a href="../README.md">English</a> | <a href="README.de.md">Deutsch</a> | <a href="README.fr.md">Français</a> | <a href="README.es.md">Español</a> | <a href="README.it.md">Italiano</a> | <a href="README.pt.md">Português</a> | <strong>Română</strong> | <a href="README.ru.md">Русский</a> | <a href="README.zh.md">简体中文</a> | <a href="README.ja.md">日本語</a>
</p>

<p align="center">
  <a href="#-hero-demo-videos">Videoclipuri demonstrative</a> &middot;
  <a href="#-visual-showcase">Prezentare vizuală</a> &middot;
  <a href="#-core-capabilities">Funcționalități cheie</a> &middot;
  <a href="#-quick-start--installation">Pornire rapidă</a> &middot;
  <a href="#-building-from-source--testing">Compilare și testare</a> &middot;
  <a href="#-privacy--open-source-license">Confidențialitate și licență</a>
</p>

---

<a id="-hero-demo-videos"></a>
## 📽️ Videoclipuri demonstrative

### 1. Clonare vizuală în Calc și formule dinamice

https://github.com/user-attachments/assets/643a6dca-3586-4eb2-a9d9-3477d6743df9

### 2. Motor autonom de machetare în Writer

https://github.com/user-attachments/assets/5dbae7ba-8689-4b9a-80f1-f183231b1046

### 3. Panou lateral multimodal și flux vocal

https://github.com/user-attachments/assets/533e1d12-76a4-4287-a08f-c5bbafe284ed

---

<a id="-visual-showcase"></a>
## 🖼️ Prezentare vizuală

### Motoare locale duale fără întreruperi

Comutați instantaneu între **llama.cpp** (`llama-server`) și **Ollama** direct din bara laterală, beneficiind de detectare automată a porturilor și indicatoare de stare în timp real.

| llama.cpp / OpenAI Server | Ollama Local Daemon |
| :---: | :---: |
| ![Aethel Sidebar with llama.cpp](assets/sidebar-llamacpp.png) | ![Aethel Sidebar with Ollama](assets/sidebar-ollama.png) |
| *Inferență activă via llama.cpp (`http://127.0.0.1:8080`)* | *Inferență activă via Ollama (`http://127.0.0.1:11434`)* |

---

### Clonare vizuală în Calc și formule dinamice

Inserați orice captură de ecran a unui tabel sau tablou de bord în LibreOffice Calc. Project Aethel o transformă în celule native editabile, antete stilizate, rânduri colorate alternativ și formule matematice reale (`=SUM`, `=AVERAGE`, ponderi calculate).

| Înainte (Captură inserată) | După (Rezultat editabil în LibreOffice) |
| :---: | :---: |
| ![Calc Before Clone](assets/calc-before-clone.png) | ![Calc After Clone](assets/calc-after-clone.png) |
| *Captură de ecran inserată în foaia Calc* | *Generare autonomă de tabel nativ cu formule dinamice* |

---

### Clonare vizuală în Writer și generare documente

Inserați imaginea unui raport, grafic de activități sau memoriu în LibreOffice Writer. Aethel reconstruiește documentul cu titluri formatate, benzi grafice personalizate, tabele structurate și tipografie armonioasă.

| Înainte (Captură inserată) | După (Rezultat editabil în LibreOffice) |
| :---: | :---: |
| ![Writer Before Clone](assets/writer-before-1-clone.png) | ![Writer After Clone](assets/writer-after-1-clone.png) |
| *Aspectul grafic inițial inserat în Writer* | *Document nativ reconstruit cu stiluri aplicate* |

---

### Redimensionare imagini în Writer cu blocare a proporțiilor

Motorul autonom de acțiuni UNO dezvoltat pentru Aethel gestionează geometria vizuală cu rigoare matematică, redimensionând figurile și capturile cu păstrarea strictă a proporțiilor originale.

| Imagine inițială | Redimensionată cu raport de aspect blocat |
| :---: | :---: |
| ![Writer Before Resize](assets/writer-before-2-resize-img.png) | ![Writer After Resize](assets/writer-after-2-resize-img.png) |
| *Imaginea înainte de ajustarea dimensiunilor* | *Centrată, aerisită și scalată impecabil* |

---

<a id="-core-capabilities"></a>
## ⚡ Funcționalități cheie

### 👁️ Vision-to-Layout Cloner
- **Clonare optică imediată:** Inserați capturi, facturi, matrici sau rapoarte în Writer sau Calc.
- **Suport extins pentru modele vizuale:** Compatibilitate nativă cu modele locale de viziune (Qwen3.5, Qwen3-VL, Gemma 3/4, Llama 3.2 Vision) rulate prin Ollama sau `llama-server` (cu `--mmproj`).
- **Structuri native editabile:** Creează tabele, benzi grafice, casete de text și foi Calc reale, nu imagini statice.

### 🤖 Motor de acțiuni UNO autonom
- **Integrare directă cu API-ul LibreOffice:** Punte Universal Network Objects (UNO) pentru modificări deterministe în fișiere.
- **Foi de calcul (Calc):** Populare celule pe intervale largi, inserare formule (`=SUM()`, `=PRODUCT()`, căutări dinamice), lățime automată a coloanelor, fundaluri de antet și formatare monetară/procentuală.
- **Procesare text (Writer):** Benzi colorate pentru titluri, tabele multicolumn, liste cu marcatori, formatare aldine/cursive, forme vectoriale, antete/subsoluri și margini de pagină.
- **Control grafic de precizie:** Scalare de imagini cu menținerea raportului de aspect și controlul încadrării textului.
- **Siguranță operațională:** Suport complet pentru Anulare/Refacere (Undo/Redo), salvare automată în formate `.docx` și `.xlsx`, export PDF direct.

### 🔄 Arhitectură duală pentru modele locale
- **Motor Ollama:** Descoperire automată a modelelor prin `GET /api/tags` și streaming prin `POST /api/chat`.
- **llama.cpp / OpenAI Server:** Conectare la `llama-server` de mare viteză sau la orice endpoint compatibil OpenAI (`GET /v1/models` și `POST /v1/chat/completions`).
- **Comutare inteligentă:** Detectează automat porturile active (`11434` vs `8080`) la repornirea serviciilor locale.

### 🎭 6 Personas DNA specializate
Profiluri termice și instrucțiuni de sistem calibrate pentru productivitate de birou:

| Persona | Rol principal | Temp. prestabilită | Cazuri recomandate |
| :--- | :--- | :---: | :--- |
| **`Default Assistant`** | Echilibrat, versatil, neutru | `0.3` *(Tools: 0.2)* | Redactare generală, formatare și activități zilnice. |
| **`Spreadsheet Architect`** | Riguros, structurat pe calcule | `0.15` *(Tools: 0.15)* | Modele financiare în Calc, formule complexe și audit. |
| **`Technical Editor`** | Precis, concis, formulare activă | `0.2` *(Tools: 0.2)* | Specificații, proceduri tehnice și corectură de text. |
| **`Creative Copywriter`** | Narativ, convingător, dinamic | `0.7` *(Tools: 0.2)* | Discursuri, campanii promoționale și rezumate atractive. |
| **`Corporate Executive`** | Direct, orientat spre KPI și decizie | `0.25` *(Tools: 0.2)* | Note de sinteză pentru conducere, memorii strategice. |
| **`Legal Analyst`** | Limbaj juridic, analiză de risc | `0.1` *(Tools: 0.1)* | Clauze contractuale, verificare de conformitate și riscuri. |

### 🛡️ Gestionare inteligentă a contextului și 100% Confidențialitate
- **Moduri selective de context:**
  - `Selected`: Interacționează doar cu selecția curentă de text sau celule.
  - `Entire Doc`: Parcurge întreg documentul pentru sinteze comprehensive.
  - `Smart RAG`: Căutare semantică rapidă în manuale sau registre ample.
- **Cursor de ajustare a bugetului de memorie:** Setare flexibilă între `1k` și `32k` tokeni, cu rezervă garantată pentru răspuns.
- **Memorie izolată per document:** Conversațiile sunt salvate separat pe baza identificatorului unic al fiecărui fișier.
- **Interfață localizată în 9 limbi:** Suport nativ pentru română, engleză, germană, franceză, spaniolă, italiană, portugheză, rusă și japoneză.
- **Fără conexiuni cloud:** Serviciu local scris exclusiv în biblioteca standard Python 3 (fără module `pip`, fără dependențe externe, fără telemetrie).

---

<a id="-quick-start--installation"></a>
## 🚀 Pornire rapidă și instalare

### Pasul 1: Instalarea extensiei (`Aethel.oxt`)

Descărcați [`Aethel.oxt` (Descărcare directă)](https://github.com/tonlab-org/aethel/releases/latest/download/Aethel.oxt) sau accesați toate versiunile pe [GitHub Releases](https://github.com/tonlab-org/aethel/releases).

#### Opțiunea A: Instalare grafică (Toate platformele)
1. Deschideți **LibreOffice Writer** sau **Calc**.
2. Mergeți la **Unelte** → **Gestionar extensii...** (sau apăsați `Ctrl + Alt + E`).
3. Faceți clic pe **Adăugare...**, alegeți `Aethel.oxt` și acceptați instalarea.
4. Reporniți LibreOffice.

#### Opțiunea B: Instalare prin linia de comandă (`unopkg`)
- **Windows:**
  ```powershell
  & "C:\Program Files\LibreOffice\program\unopkg.com" add -f Aethel.oxt
  ```
- **Linux:**
  ```bash
  unopkg add -f Aethel.oxt
  ```

---

### Pasul 2: Pornirea serverului local de modele

Asigurați-vă că serverul local este pornit:

#### Cu Ollama:
```bash
# Pornire model multimodal cu suport de viziune
ollama run qwen3-vl:8b-instruct

# Sau pornire serviciu în fundal
ollama serve
```

#### Cu llama.cpp (`llama-server`):
```bash
# Inferență multimodală cu proiector vizual
llama-server \
  -m models/qwen3-vl-8b-instruct.gguf \
  --mmproj models/qwen3-vl-8b-mmproj.gguf \
  --port 8080 \
  -ngl 99
```

---

### Pasul 3: Utilizarea Aethel în LibreOffice

1. În LibreOffice Writer sau Calc, deschideți panoul lateral din dreapta (**Sidebar**).
2. Faceți clic pe pictograma **Aethel**.
3. Selectați modelul dorit din meniul derulant.
4. Păstrați opțiunea **`Tools: ON`** activată pentru ca Aethel să poată genera tabele, formule și stiluri.
5. Introduceți cerința sau inserați o imagine și apăsați pe **Submit** (sau tasta `Enter`)!

---

<a id="-building-from-source--testing"></a>
## 🛠️ Compilare din sursă și testare

### Împachetarea extensiei `.oxt`
Aethel nu necesită biblioteci externe. Pachetul se generează cu Python 3 standard:

```bash
# Validare fișiere XML și compilare pachet Aethel.oxt
python Aethel/build_oxt.py
```
Pachetul final va fi salvat în `Aethel.oxt` (și sincronizat în `Aethel/dist/Aethel.oxt`).

### Rularea suitelor de teste
Verificați funcționarea daemonului, a punții client și a motorului de acțiuni UNO:

```bash
# 1. Teste unitare pentru backend (daemon HTTP, furnizori, RAG, bugete contextuale)
python Aethel/backend/test_suite.py

# 2. Teste pentru motorul extensiei și interpretul de acțiuni
python Aethel/test_extension.py
```

---

## 📖 Documentație și referințe

- [Ghid operațional și repertoriu de instrucțiuni](../USER_GUIDE.md) — Exemple practice de comenzi, formate de bannere, formule pentru Calc și dictare vocală.
- [Arhitectura tehnică a sistemului](../Aethel/AETHEL.md) — Specificații detaliate, mecanica punții UNO și sincronizarea proceselor.

---

<a id="-privacy--open-source-license"></a>
## 🔒 Confidențialitate și licență open source

Project Aethel este creat conform principiului de **securitate locală fără compromisuri**:
- **Zero dependențe cloud:** Documentele, instrucțiunile și registrele dumneavoastră nu părăsesc niciodată computerul local sau rețeaua internă.
- **Zero telemetrie:** Fără urmărire, fără generare de profiluri de utilizator și fără cereri către servicii externe de analiză.
- **Licență:** Licențiat dual conform [Mozilla Public License 2.0 (MPL-2.0)](https://www.mozilla.org/en-US/MPL/2.0/) și [GNU Lesser General Public License v3.0 (LGPLv3)](https://www.gnu.org/licenses/lgpl-3.0.html). Consultați [LICENSE](../LICENSE).

Dezvoltat și susținut cu ❤️ de **[TONLab](https://tonlab.org)** / **[@tonlab-dev](https://github.com/tonlab-dev)**.
