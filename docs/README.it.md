<p align="center">
  <img src="assets/aethel-logo.gif" width="160" alt="Project Aethel Animated Logo" />
</p>

<h1 align="center">Project Aethel</h1>

<p align="center">
  <strong>Workspace IA multimodale locale per LibreOffice Writer & Calc</strong>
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
  🌐 <a href="../README.md">English</a> | <a href="README.de.md">Deutsch</a> | <a href="README.fr.md">Français</a> | <a href="README.es.md">Español</a> | <strong>Italiano</strong> | <a href="README.pt.md">Português</a> | <a href="README.ro.md">Română</a> | <a href="README.ru.md">Русский</a> | <a href="README.zh.md">简体中文</a> | <a href="README.ja.md">日本語</a>
</p>

<p align="center">
  <a href="#-hero-demo-videos">Video dimostrativi</a> &middot;
  <a href="#-visual-showcase">Vetrina visiva</a> &middot;
  <a href="#-core-capabilities">Funzionalità chiave</a> &middot;
  <a href="#-quick-start--installation">Avvio rapido</a> &middot;
  <a href="#-building-from-source--testing">Compilazione e test</a> &middot;
  <a href="#-privacy--open-source-license">Privacy e licenza</a>
</p>

---

<a id="-hero-demo-videos"></a>
## 📽️ Video dimostrativi

### 1. Clonatore visivo di Calc e formule in tempo reale

https://github.com/user-attachments/assets/643a6dca-3586-4eb2-a9d9-3477d6743df9

### 2. Motore di impaginazione autonomo di Writer

https://github.com/user-attachments/assets/5dbae7ba-8689-4b9a-80f1-f183231b1046

### 3. Barra laterale multimodale e flusso vocale

https://github.com/user-attachments/assets/533e1d12-76a4-4287-a08f-c5bbafe284ed

---

<a id="-visual-showcase"></a>
## 🖼️ Vetrina visiva

### Doppio motore locale continuo

Passa istantaneamente tra **llama.cpp** (`llama-server`) e **Ollama** direttamente dalla barra laterale, con rilevamento automatico della porta e indicatori di stato in tempo reale.

| llama.cpp / OpenAI Server | Ollama Local Daemon |
| :---: | :---: |
| ![Aethel Sidebar with llama.cpp](assets/sidebar-llamacpp.png) | ![Aethel Sidebar with Ollama](assets/sidebar-ollama.png) |
| *Inferenza attiva tramite llama.cpp (`http://127.0.0.1:8080`)* | *Inferenza attiva tramite Ollama (`http://127.0.0.1:11434`)* |

---

### Clonatore visivo di Calc e formule in tempo reale

Incolla qualsiasi screenshot di tabella o cruscotto in LibreOffice Calc. Project Aethel lo converte in celle native modificabili, intestazioni stilizzate, righe con colori alternati e formule matematiche funzionanti (`=SUM`, `=AVERAGE`, percentuali calcolate).

| Prima (Screenshot incollato) | Dopo (Output LibreOffice modificabile) |
| :---: | :---: |
| ![Calc Before Clone](assets/calc-before-clone.png) | ![Calc After Clone](assets/calc-after-clone.png) |
| *Screenshot originale incollato in Calc* | *Generazione autonoma della griglia nativa con formule dinamiche* |

---

### Clonatore visivo di Writer e generazione documenti

Incolla l'immagine di un report, cronoprogramma o promemoria in LibreOffice Writer. Aethel ricostruisce il documento con titoli formattati, banner con spaziatura, tabelle strutturate e tipografia curata.

| Prima (Screenshot incollato) | Dopo (Output LibreOffice modificabile) |
| :---: | :---: |
| ![Writer Before Clone](assets/writer-before-1-clone.png) | ![Writer After Clone](assets/writer-after-1-clone.png) |
| *Layout sorgente incollato in Writer* | *Documento nativo ricostruito con stili applicati* |

---

### Ridimensionamento immagini in Writer con blocco proporzioni

Il motore di azioni UNO autonomo di Aethel gestisce la geometria grafica con precisione, adattando le dimensioni di screenshot e grafici preservando rigorosamente le proporzioni d'aspetto.

| Immagine originale | Scalata con proporzioni bloccate |
| :---: | :---: |
| ![Writer Before Resize](assets/writer-before-2-resize-img.png) | ![Writer After Resize](assets/writer-after-2-resize-img.png) |
| *Immagine originale prima dell'adattamento* | *Centrata, con margini e scalata proporzionalmente* |

---

<a id="-core-capabilities"></a>
## ⚡ Funzionalità chiave

### 👁️ Vision-to-Layout Cloner
- **Clonazione ottica istantanea:** Incolla screenshot, fatture, matrici o relazioni in Writer o Calc.
- **Supporto visione locale:** Compatibilità nativa con modelli di visione locali (Qwen3.5, Qwen3-VL, Gemma 3/4, Llama 3.2 Vision) eseguiti tramite Ollama o `llama-server` (con `--mmproj`).
- **Elementi nativi modificabili:** Genera vere tabelle, banner, riquadri e fogli Calc invece di semplici immagini statiche.

### 🤖 Motore di azioni UNO autonomo
- **Integrazione profonda API LibreOffice:** Connessione Universal Network Objects (UNO) per eseguire modifiche deterministiche sui documenti.
- **Fogli di calcolo (Calc):** Popolamento di intervalli di celle, iniezione di formule (`=SUM()`, `=PRODUCT()`, ricerche dinamiche), ridimensionamento colonne, colori di intestazione e formattazione valuta/percentuale.
- **Elaborazione testi (Writer):** Banner colorati per titoli, tabelle a più colonne, elenchi puntati formattati, testo in grassetto/corsivo, forme vettoriali, intestazioni/piè di pagina e margini.
- **Controllo grafico millimetrico:** Ridimensionamento con blocco proporzionale e gestione del flusso di testo.
- **Sicurezza e controllo:** Integrazione con lo stack Annulla/Ripristina, salvataggio automatico in `.docx` e `.xlsx`, ed esportazione PDF in un clic.

### 🔄 Motori locali doppi
- **Motore Ollama:** Rilevamento automatico modelli con `GET /api/tags` ed esecuzione streaming con `POST /api/chat`.
- **llama.cpp / OpenAI Server:** Connessione a `llama-server` ad alte prestazioni o qualsiasi API compatibile con OpenAI (`GET /v1/models` e `POST /v1/chat/completions`).
- **Riconnessione fluida:** Rileva automaticamente le porte attive (`11434` vs `8080`) al riavvio dei demoni.

### 🎭 6 Persona DNA specializzati
Profili di temperatura e istruzioni di sistema calibrati per le esigenze d'ufficio:

| Persona | Focus principale | Temp. predefinita | Attività consigliate |
| :--- | :--- | :---: | :--- |
| **`Default Assistant`** | Equilibrato, versatile, neutrale | `0.3` *(Tools: 0.2)* | Redazione generale, formattazione e compiti quotidiani. |
| **`Spreadsheet Architect`** | Rigoroso, focalizzato su formule e dati | `0.15` *(Tools: 0.15)* | Modelli finanziari in Calc, formule dinamiche e revisioni. |
| **`Technical Editor`** | Preciso, sintetico, voce attiva | `0.2` *(Tools: 0.2)* | Specifiche, procedure, documentazione e correzione tecnica. |
| **`Creative Copywriter`** | Vivace, coinvolgente, narrativo | `0.7` *(Tools: 0.2)* | Discorsi, testi promozionali e sintesi creative. |
| **`Corporate Executive`** | Diretto, orientato a KPI e decisioni | `0.25` *(Tools: 0.2)* | Promemoria per il consiglio direttivo, note strategiche. |
| **`Legal Analyst`** | Registro formale, analisi dei rischi | `0.1` *(Tools: 0.1)* | Revisione clausole, conformità e analisi contrattuale. |

### 🛡️ Contesto intelligente e 100% Privacy
- **Modalità di contesto flessibili:**
  - `Selected`: Opera esclusivamente sul testo o sulle celle selezionate.
  - `Entire Doc`: Legge l'intero documento per produrre riassunti complessivi.
  - `Smart RAG`: Ricerca semantica rapida per file e tabelle estese.
- **Cursore di budget memoria:** Configurazione da `1k` a `32k` token con riserva di output protetta.
- **Memoria isolata per documento:** La cronologia conversazionale rimane rigorosamente separata per documento.
- **Interfaccia localizzata in 9 lingue:** Supporto nativo per italiano, inglese, tedesco, francese, spagnolo, portoghese, rumeno, russo e giapponese con cambio immediato.
- **Zero dipendenze cloud:** Demone realizzato al 100% con la libreria standard di Python 3 (nessun pacchetto `pip`, zero moduli esterni, zero telemetria).

---

<a id="-quick-start--installation"></a>
## 🚀 Avvio rapido e installazione

### Passo 1: Installare l'estensione (`Aethel.oxt`)

Scarica [`Aethel.oxt` (Download diretto)](https://github.com/tonlab-dev/aethel/releases/latest/download/Aethel.oxt) oppure visualizza tutte le release su [GitHub Releases](https://github.com/tonlab-dev/aethel/releases).

#### Opzione A: Installazione grafica (Tutte le piattaforme)
1. Apri **LibreOffice Writer** o **Calc**.
2. Vai su **Strumenti** → **Gestione estensioni...** (o premi `Ctrl + Alt + E`).
3. Fai clic su **Aggiungi...**, seleziona `Aethel.oxt` e conferma.
4. Riavvia LibreOffice.

#### Opzione B: Installazione da riga di comando (`unopkg`)
- **Windows:**
  ```powershell
  & "C:\Program Files\LibreOffice\program\unopkg.com" add -f Aethel.oxt
  ```
- **Linux:**
  ```bash
  unopkg add -f Aethel.oxt
  ```

---

### Passo 2: Avviare il server locale dei modelli

Verifica che il runtime locale del modello sia in esecuzione:

#### Con Ollama:
```bash
# Avvia un modello di visione multimodale
ollama run qwen3-vl:8b-instruct

# Oppure esegui il demone di background
ollama serve
```

#### Con llama.cpp (`llama-server`):
```bash
# Inferenza con proiettore multimodale
llama-server \
  -m models/qwen3-vl-8b-instruct.gguf \
  --mmproj models/qwen3-vl-8b-mmproj.gguf \
  --port 8080 \
  -ngl 99
```

---

### Passo 3: Aprire Aethel in LibreOffice

1. In LibreOffice Writer o Calc, apri la **barra laterale** destra.
2. Fai clic sull'icona **Aethel**.
3. Scegli il modello attivo dal menu a discesa.
4. Mantieni **`Tools: ON`** attivo per consentire ad Aethel di applicare formule, creare tabelle e formattare.
5. Inserisci la tua richiesta o incolla un'immagine e fai clic su **Submit** (o premi `Invio`)!

---

<a id="-building-from-source--testing"></a>
## 🛠️ Compilazione da sorgente e test

### Pacchettizzare l'estensione `.oxt`
Aethel non necessita di pacchetti esterni. Il pacchetto si compila con Python 3 standard:

```bash
# Convalida i descrittori XML e crea Aethel.oxt
python Aethel/build_oxt.py
```
Il file generato verrà salvato in `Aethel.oxt` (e sincronizzato in `Aethel/dist/Aethel.oxt`).

### Eseguire le suite di test
Verifica il routing del demone, il bridge del client e il motore di azioni UNO:

```bash
# 1. Test unitari del backend (demone HTTP, provider, RAG, budget)
python Aethel/backend/test_suite.py

# 2. Test del motore dell'estensione e dell'interprete delle azioni
python Aethel/test_extension.py
```

---

## 📖 Documentazione e riferimenti

- [Manuale operativo e prompt playbook](../USER_GUIDE.md) — Guida completa con esempi di prompt, stili dei banner, formule per Calc e dettatura vocale.
- [Specifiche architetturali del sistema](../Aethel/AETHEL.md) — Dettagli tecnici, architettura del bridge UNO e ciclo di vita dei processi.

---

<a id="-privacy--open-source-license"></a>
## 🔒 Privacy e licenza open source

Project Aethel è fondato su una rigorosa politica di **sicurezza locale**:
- **Nessuna dipendenza cloud:** Documenti, istruzioni e fogli di calcolo non lasciano mai il computer locale o la rete privata.
- **Zero telemetria:** Nessun tracciamento, nessuna profilazione utente, nessuna chiamata di diagnostica esterna.
- **Licenza:** Doppia licenza [Mozilla Public License 2.0 (MPL-2.0)](https://www.mozilla.org/en-US/MPL/2.0/) e [GNU Lesser General Public License v3.0 (LGPLv3)](https://www.gnu.org/licenses/lgpl-3.0.html). Consulta [LICENSE](../LICENSE).

Sviluppato e curato con ❤️ da **[TONLab](https://tonlab.org)** / **[@tonlab-dev](https://github.com/tonlab-dev)**.
