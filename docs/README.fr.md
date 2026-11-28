<p align="center">
  <img src="assets/aethel-logo.gif" width="160" alt="Project Aethel Animated Logo" />
</p>

<h1 align="center">Project Aethel</h1>

<p align="center">
  <strong>Espace de travail IA multimodal local pour LibreOffice Writer & Calc</strong>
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
  🌐 <a href="../README.md">English</a> | <a href="README.de.md">Deutsch</a> | <strong>Français</strong> | <a href="README.es.md">Español</a> | <a href="README.it.md">Italiano</a> | <a href="README.pt.md">Português</a> | <a href="README.ro.md">Română</a> | <a href="README.ru.md">Русский</a> | <a href="README.zh.md">简体中文</a> | <a href="README.ja.md">日本語</a>
</p>

<p align="center">
  <a href="#-hero-demo-videos">Vidéos de démonstration</a> &middot;
  <a href="#-visual-showcase">Présentation visuelle</a> &middot;
  <a href="#-core-capabilities">Fonctionnalités clés</a> &middot;
  <a href="#-quick-start--installation">Démarrage rapide</a> &middot;
  <a href="#-building-from-source--testing">Compilation &amp; Tests</a> &middot;
  <a href="#-privacy--open-source-license">Confidentialité &amp; Licence</a>
</p>

---

<a id="-hero-demo-videos"></a>
## 📽️ Vidéos de démonstration

### 1. Cloner visuel Calc & Formules en direct

https://github.com/user-attachments/assets/643a6dca-3586-4eb2-a9d9-3477d6743df9

### 2. Moteur de mise en page autonome Writer

https://github.com/user-attachments/assets/5dbae7ba-8689-4b9a-80f1-f183231b1046

### 3. Volet multimodal & Flux de travail vocal

https://github.com/user-attachments/assets/533e1d12-76a4-4287-a08f-c5bbafe284ed

---

<a id="-visual-showcase"></a>
## 🖼️ Présentation visuelle

### Double moteur local fluide

Basculez sans friction entre **llama.cpp** (`llama-server`) et **Ollama** directement depuis la barre latérale, avec détection automatique des hôtes et indicateurs d'état en direct.

| llama.cpp / OpenAI Server | Ollama Local Daemon |
| :---: | :---: |
| ![Aethel Sidebar with llama.cpp](assets/sidebar-llamacpp.png) | ![Aethel Sidebar with Ollama](assets/sidebar-ollama.png) |
| *Inférence active via llama.cpp (`http://127.0.0.1:8080`)* | *Inférence active via Ollama (`http://127.0.0.1:11434`)* |

---

### Cloner visuel Calc & Formules en direct

Collez n'importe quelle capture d'écran de tableau ou de tableau de bord dans LibreOffice Calc. Project Aethel la transforme en cellules éditables natives, en-têtes stylisés, couleurs alternées et formules de calcul fonctionnelles (`=SUM`, `=AVERAGE`, ratios calculés).

| Avant (Capture collée) | Après (Résultat éditable dans LibreOffice) |
| :---: | :---: |
| ![Calc Before Clone](assets/calc-before-clone.png) | ![Calc After Clone](assets/calc-after-clone.png) |
| *Capture d'écran originale collée dans Calc* | *Génération autonome de tableau natif avec formules dynamiques* |

---

### Cloner visuel Writer & Création de documents

Collez l'image d'un rapport, d'un calendrier ou d'une note de service dans LibreOffice Writer. Aethel reconstruit le document avec en-têtes stylisés, bannières personnalisées, tableaux structurés et typographie homogène.

| Avant (Capture collée) | Après (Résultat éditable dans LibreOffice) |
| :---: | :---: |
| ![Writer Before Clone](assets/writer-before-1-clone.png) | ![Writer After Clone](assets/writer-after-1-clone.png) |
| *Mise en page source collée dans Writer* | *Document natif reconstruit avec feuilles de styles* |

---

### Redimensionnement d'images dans Writer avec verrouillage des proportions

Le moteur d'action UNO autonome d'Aethel gère la géométrie graphique de manière rigoureuse, ajustant la taille des captures et figures tout en verrouillant parfaitement leurs proportions.

| Image d'origine | Redimensionnée avec proportions verrouillées |
| :---: | :---: |
| ![Writer Before Resize](assets/writer-before-2-resize-img.png) | ![Writer After Resize](assets/writer-after-2-resize-img.png) |
| *Image initiale avant ajustement des dimensions* | *Centrée, margée et mise à l'échelle sans distorsion* |

---

<a id="-core-capabilities"></a>
## ⚡ Fonctionnalités clés

### 👁️ Vision-to-Layout Cloner
- **Clonage optique instantané :** Collez captures d'écran, factures, matrices ou rapports dans Writer ou Calc.
- **Prise en charge multimodale :** Compatibilité native avec les modèles de vision locaux (Qwen3.5, Qwen3-VL, Gemma 3/4, Llama 3.2 Vision) via Ollama ou `llama-server` (avec `--mmproj`).
- **Éléments natifs :** Génère de véritables tableaux, bannières, encadrés et feuilles Calc modifiables plutôt que de simples images statiques.

### 🤖 Moteur d'action UNO autonome
- **Intégration directe de l'API LibreOffice :** Passerelle Universal Network Objects (UNO) pour une exécution déterministe d'opérations bureautiques.
- **Tableur (Calc) :** Remplissage de plages multicellulaires, injection de formules (`=SUM()`, `=PRODUCT()`, recherches dynamiques), ajustement automatique des colonnes, arrière-plans d'en-tête et formatages monétaires/pourcentages.
- **Traitement de texte (Writer) :** Bannières de titres colorées, tableaux multicolonnes, listes à puces soignées, formatage gras/italique, formes vectorielles, en-têtes/pieds de page et marges.
- **Précision graphique :** Redimensionnement d'images avec verrouillage strict des proportions et gestion du flux de texte.
- **Sécurité & Contrôle :** Prise en charge complète de l'historique Annuler/Rétablir, enregistrement automatique en `.docx` et `.xlsx`, export PDF en un clic.

### 🔄 Double moteur local
- **Moteur Ollama :** Détection automatique des modèles par `GET /api/tags` et streaming via `POST /api/chat`.
- **llama.cpp / OpenAI Server :** Connexion à des serveurs `llama-server` à haut débit ou toute API compatible OpenAI (`GET /v1/models` et `POST /v1/chat/completions`).
- **Reconnexion sans friction :** Détecte automatiquement les ports actifs (`11434` vs `8080`) lors des redémarrages de serveurs.

### 🎭 6 Personas DNA spécialisés
Profils thermiques et instructions système calibrés pour les exigences de la bureautique moderne :

| Persona | Rôle principal | Température | Tâches recommandées |
| :--- | :--- | :---: | :--- |
| **`Default Assistant`** | Polyvalent, équilibré, neutre | `0.3` *(Tools: 0.2)* | Rédaction quotidienne, mise en forme et tâches courantes. |
| **`Spreadsheet Architect`** | Rigoureux, orienté formules et structure | `0.15` *(Tools: 0.15)* | Modèles financiers Calc, formules complexes et audits. |
| **`Technical Editor`** | Précis, concis, voix active | `0.2` *(Tools: 0.2)* | Spécifications, guides, manuels et relecture technique. |
| **`Creative Copywriter`** | Vivant, percutant, narratif | `0.7` *(Tools: 0.2)* | Discours, communications marketing et textes créatifs. |
| **`Corporate Executive`** | Décisif, orienté stratégie et indicateurs | `0.25` *(Tools: 0.2)* | Mémos de direction, rapports d'activité et synthèses. |
| **`Legal Analyst`** | Phrasé juridique, analyse des risques | `0.1` *(Tools: 0.1)* | Clauses contractuelles, conformité et examen minutieux. |

### 🛡️ Contexte intelligent & 100% Confidentialité
- **Modes de contexte ciblés :**
  - `Selected` : Travaille exclusivement sur les cellules ou paragraphes surlignés.
  - `Entire Doc` : Lit l'ensemble du document pour produire des synthèses globales.
  - `Smart RAG` : Recherche sémantique ciblée pour les documents volumineux.
  - **Curseur de budget mémoire :** Réglage dynamique de `1k` à `32k` jetons avec réserve de génération garantie.
- **Mémoire isolée par document :** L'historique reste compartimenté selon l'identifiant unique du document.
- **Interface en 9 langues :** Prise en charge native du français, anglais, allemand, espagnol, italien, portugais, roumain, russe et japonais avec changement instantané.
- **Zéro empreinte cloud :** Démon 100% Python 3 bibliothèque standard (zéro dépendance `pip`, zéro binaire externe, zéro télémétrie).

---

<a id="-quick-start--installation"></a>
## 🚀 Démarrage rapide & Installation

### Étape 1 : Installer l'extension (`Aethel.oxt`)

Téléchargez [`Aethel.oxt` (Téléchargement direct)](https://github.com/tonlab-org/aethel/releases/latest/download/Aethel.oxt) ou consultez toutes les versions sur [GitHub Releases](https://github.com/tonlab-org/aethel/releases).

#### Option A : Installation graphique (Toutes plateformes)
1. Ouvrez **LibreOffice Writer** ou **Calc**.
2. Allez dans **Outils** → **Gestionnaire des extensions...** (ou `Ctrl + Alt + E`).
3. Cliquez sur **Ajouter...**, sélectionnez `Aethel.oxt` et validez l'installation.
4. Redémarrez LibreOffice.

#### Option B : Ligne de commande (`unopkg`)
- **Windows :**
  ```powershell
  & "C:\Program Files\LibreOffice\program\unopkg.com" add -f Aethel.oxt
  ```
- **Linux :**
  ```bash
  unopkg add -f Aethel.oxt
  ```

---

### Étape 2 : Lancer le serveur local de modèles

Vérifiez que votre serveur de modèles local est actif :

#### Avec Ollama :
```bash
# Lancer un modèle de vision multimodal
ollama run qwen3-vl:8b-instruct

# Ou démarrer le démon en arrière-plan
ollama serve
```

#### Avec llama.cpp (`llama-server`) :
```bash
# Inférence avec projecteur multimodal
llama-server \
  -m models/qwen3-vl-8b-instruct.gguf \
  --mmproj models/qwen3-vl-8b-mmproj.gguf \
  --port 8080 \
  -ngl 99
```

---

### Étape 3 : Utiliser Aethel dans LibreOffice

1. Dans LibreOffice Writer ou Calc, ouvrez le volet latéral droit (**Sidebar**).
2. Cliquez sur l'icône **Aethel**.
3. Sélectionnez votre modèle actif dans la liste déroulante.
4. Laissez **`Tools: ON`** activé pour autoriser Aethel à créer tableaux, formules et mises en page.
5. Saisissez votre consigne ou collez une image, puis cliquez sur **Submit** (ou appuyez sur `Entrée`) !

---

<a id="-building-from-source--testing"></a>
## 🛠️ Compilation des sources & Tests

### Assembler l'extension `.oxt`
Aethel ne nécessite aucun paquet tiers. L'extension se compile avec Python 3 standard :

```bash
# Valider les descripteurs XML et compiler Aethel.oxt
python Aethel/build_oxt.py
```
Le fichier généré est enregistré dans `Aethel.oxt` (et dupliqué dans `Aethel/dist/Aethel.oxt`).

### Exécuter les suites de tests
Validez le routage du démon, la passerelle cliente et les actions UNO :

```bash
# 1. Tests unitaires du démon (HTTP, fournisseurs, RAG, budget contextuel)
python Aethel/backend/test_suite.py

# 2. Tests du moteur de l'extension et de l'analyseur d'actions
python Aethel/test_extension.py
```

---

## 📖 Documentation & Références

- [Guide de référence & Bibliothèque de prompts](../USER_GUIDE.md) — Exemples complets de consignes, bannières, formules Calc et dictée vocale.
- [Plan d'architecture du système](../Aethel/AETHEL.md) — Spécifications détaillées, passerelle UNO et cycle de vie des processus.

---

<a id="-privacy--open-source-license"></a>
## 🔒 Confidentialité & Licence Open Source

Project Aethel est conçu selon une exigence absolue de **sécurité locale** :
- **Zéro dépendance cloud :** Vos documents, consignes et feuilles de calcul ne quittent jamais votre machine ou votre réseau local privé.
- **Zéro télémétrie :** Aucun pistage, aucun profil utilisateur, aucune requête analytique vers l'extérieur.
- **Licence :** Sous double licence [Mozilla Public License 2.0 (MPL-2.0)](https://www.mozilla.org/en-US/MPL/2.0/) et [GNU Lesser General Public License v3.0 (LGPLv3)](https://www.gnu.org/licenses/lgpl-3.0.html). Consultez [LICENSE](../LICENSE) pour plus d'informations.

Maintenu avec ❤️ par **[TONLab](https://tonlab.org)** / **[@tonlab-dev](https://github.com/tonlab-dev)**.
