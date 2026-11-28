<p align="center">
  <img src="assets/aethel-logo.gif" width="160" alt="Project Aethel Animated Logo" />
</p>

<h1 align="center">Project Aethel</h1>

<p align="center">
  <strong>Espaço de trabalho de IA multimodal e local para LibreOffice Writer & Calc</strong>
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
  🌐 <a href="../README.md">English</a> | <a href="README.de.md">Deutsch</a> | <a href="README.fr.md">Français</a> | <a href="README.es.md">Español</a> | <a href="README.it.md">Italiano</a> | <strong>Português</strong> | <a href="README.ro.md">Română</a> | <a href="README.ru.md">Русский</a> | <a href="README.zh.md">简体中文</a> | <a href="README.ja.md">日本語</a>
</p>

<p align="center">
  <a href="#-hero-demo-videos">Vídeos de demonstração</a> &middot;
  <a href="#-visual-showcase">Demonstração visual</a> &middot;
  <a href="#-core-capabilities">Recursos principais</a> &middot;
  <a href="#-quick-start--installation">Início rápido</a> &middot;
  <a href="#-building-from-source--testing">Compilação e testes</a> &middot;
  <a href="#-privacy--open-source-license">Privacidade e licença</a>
</p>

---

<a id="-hero-demo-videos"></a>
## 📽️ Vídeos de demonstração

### 1. Clonador visual do Calc e fórmulas em tempo real

https://github.com/user-attachments/assets/643a6dca-3586-4eb2-a9d9-3477d6743df9

### 2. Motor autônomo de diagramação do Writer

https://github.com/user-attachments/assets/5dbae7ba-8689-4b9a-80f1-f183231b1046

### 3. Painel multimodal e fluxo de trabalho por voz

https://github.com/user-attachments/assets/533e1d12-76a4-4287-a08f-c5bbafe284ed

---

<a id="-visual-showcase"></a>
## 🖼️ Demonstração visual

### Motores locais duplos integrados

Alterne instantaneamente entre **llama.cpp** (`llama-server`) e **Ollama** diretamente pelo painel lateral, com detecção automática de conexão e indicadores de status em tempo real.

| llama.cpp / OpenAI Server | Ollama Local Daemon |
| :---: | :---: |
| ![Aethel Sidebar with llama.cpp](assets/sidebar-llamacpp.png) | ![Aethel Sidebar with Ollama](assets/sidebar-ollama.png) |
| *Inferência ativa via llama.cpp (`http://127.0.0.1:8080`)* | *Inferência ativa via Ollama (`http://127.0.0.1:11434`)* |

---

### Clonador visual do Calc e fórmulas em tempo real

Cole qualquer captura de tabela ou painel de dados no LibreOffice Calc. O Project Aethel converte a imagem em células nativas editáveis, cabeçalhos estilizados, linhas com cores alternadas e fórmulas de cálculo ativas (`=SUM`, `=AVERAGE`, proporções calculadas).

| Antes (Captura colada) | Depois (Planilha nativa editável) |
| :---: | :---: |
| ![Calc Before Clone](assets/calc-before-clone.png) | ![Calc After Clone](assets/calc-after-clone.png) |
| *Captura de tela colada diretamente no Calc* | *Geração autônoma de planilha com fórmulas em tempo real* |

---

### Clonador visual do Writer e geração de documentos

Cole a imagem de um relatório, cronograma ou memorando no LibreOffice Writer. O Aethel reconstrói o documento com títulos estilizados, caixas de destaque acolchoadas, tabelas estruturadas e tipografia harmoniosa.

| Antes (Captura colada) | Depois (Documento nativo editável) |
| :---: | :---: |
| ![Writer Before Clone](assets/writer-before-1-clone.png) | ![Writer After Clone](assets/writer-after-1-clone.png) |
| *Layout original colado no Writer* | *Documento nativo reconstruído com estilos de parágrafo* |

---

### Redimensionamento de imagens no Writer com proporções travadas

O motor de ação UNO autônomo do Aethel gerencia a geometria visual com precisão cirúrgica, redimensionando capturas e ilustrações enquanto preserva com rigor a proporção original.

| Imagem original | Redimensionada com proporções travadas |
| :---: | :---: |
| ![Writer Before Resize](assets/writer-before-2-resize-img.png) | ![Writer After Resize](assets/writer-after-2-resize-img.png) |
| *Imagem original antes do ajuste* | *Centralizada, com margem e redimensionada proporcionalmente* |

---

<a id="-core-capabilities"></a>
## ⚡ Recursos principais

### 👁️ Vision-to-Layout Cloner
- **Clonagem visual instantânea:** Cole capturas, faturas, matrizes ou relatórios no Writer ou Calc.
- **Suporte a visão local:** Compatibilidade nativa com modelos de visão locais (Qwen3.5, Qwen3-VL, Gemma 3/4, Llama 3.2 Vision) rodando via Ollama ou `llama-server` (com `--mmproj`).
- **Elementos nativos editáveis:** Cria tabelas, banners, blocos de chamada e planilhas reais em vez de imagens estáticas.

### 🤖 Motor de ação UNO autônomo
- **Integração profunda com a API do LibreOffice:** Conexão Universal Network Objects (UNO) para aplicar alterações determinísticas no documento.
- **Planilhas (Calc):** Preenchimento de intervalos, inserção de fórmulas (`=SUM()`, `=PRODUCT()`, buscas dinâmicas), largura de colunas automática, cores de cabeçalho e formatação contábil.
- **Editor de texto (Writer):** Faixas de título coloridas, tabelas estruturadas, listas com marcadores estilizados, formatação negrito/itálico, formas vetoriais, rodapés e margens de página.
- **Controle gráfico preciso:** Dimensionamento com trava de proporção e fluxo de texto.
- **Segurança operacional:** Histórico completo de Desfazer/Refazer, salvamento automático em `.docx` e `.xlsx`, além de exportação para PDF em um clique.

### 🔄 Motores locais duplos
- **Motor Ollama:** Detecção automática de modelos via `GET /api/tags` e respostas em streaming via `POST /api/chat`.
- **llama.cpp / OpenAI Server:** Conexão com `llama-server` de alta vazão ou APIs compatíveis com OpenAI (`GET /v1/models` e `POST /v1/chat/completions`).
- **Transição suave:** Detecta portas ativas automaticamente (`11434` vs `8080`) quando os serviços reiniciam.

### 🎭 6 Personas DNA especializadas
Parâmetros de amostragem e instruções de sistema refinados para produtividade corporativa:

| Persona | Foco principal | Temp. padrão | Casos de uso recomendados |
| :--- | :--- | :---: | :--- |
| **`Default Assistant`** | Equilibrado, versátil, neutro | `0.3` *(Tools: 0.2)* | Redação diária, formatação e tarefas do dia a dia. |
| **`Spreadsheet Architect`** | Rigoroso, estruturado em dados | `0.15` *(Tools: 0.15)* | Modelos financeiros no Calc, fórmulas e auditoria. |
| **`Technical Editor`** | Preciso, conciso, voz ativa | `0.2` *(Tools: 0.2)* | Manuais, especificações técnicas e revisão de texto. |
| **`Creative Copywriter`** | Expressivo, envolvente, narrativo | `0.7` *(Tools: 0.2)* | Discursos, textos publicitários e sínteses criativas. |
| **`Corporate Executive`** | Direto, orientado a metas e KPIs | `0.25` *(Tools: 0.2)* | Memorandos para diretoria e relatórios de progresso. |
| **`Legal Analyst`** | Linguagem formal, mitigação de riscos | `0.1` *(Tools: 0.1)* | Revisão contratual, conformidade jurídica e cláusulas. |

### 🛡️ Contexto inteligente e 100% Privacidade
- **Modos seletivos de contexto:**
  - `Selected`: Opera exclusivamente nas células ou parágrafos destacados.
  - `Entire Doc`: Analisa todo o arquivo para produzir resumos completos.
  - `Smart RAG`: Busca semântica rápida para livros contábeis e manuais extensos.
- **Controle de orçamento de tokens:** Ajuste dinâmico de `1k` até `32k` tokens com margem de geração protegida.
- **Memória isolada por documento:** Conversas mantidas em compartimentos isolados pelo UID do arquivo.
- **Interface nativa em 9 idiomas:** Suporte completo em português, inglês, alemão, francês, espanhol, italiano, romeno, russo e japonês com troca em tempo real.
- **Zero pegada na nuvem:** Serviço desenvolvido 100% sobre a biblioteca padrão do Python 3 (sem bibliotecas `pip`, sem binários de terceiros, sem telemetria).

---

<a id="-quick-start--installation"></a>
## 🚀 Início rápido e instalação

### Passo 1: Instalar a extensão (`Aethel.oxt`)

Baixe [`Aethel.oxt` (Download direto)](https://github.com/tonlab-dev/aethel/releases/latest/download/Aethel.oxt) ou veja todas as versões no [GitHub Releases](https://github.com/tonlab-dev/aethel/releases).

#### Opção A: Instalação gráfica (Todas as plataformas)
1. Abra o **LibreOffice Writer** ou **Calc**.
2. Vá em **Ferramentas** → **Gerenciador de extensões...** (ou pressione `Ctrl + Alt + E`).
3. Clique em **Adicionar...**, selecione `Aethel.oxt` e confirme a instalação.
4. Reinicie o LibreOffice.

#### Opção B: Instalação via linha de comando (`unopkg`)
- **Windows:**
  ```powershell
  & "C:\Program Files\LibreOffice\program\unopkg.com" add -f Aethel.oxt
  ```
- **Linux:**
  ```bash
  unopkg add -f Aethel.oxt
  ```

---

### Passo 2: Iniciar o servidor local de modelos

Certifique-se de que o executor de modelos esteja ativo localmente:

#### Com o Ollama:
```bash
# Executar modelo multimodal com suporte a visão
ollama run qwen3-vl:8b-instruct

# Ou iniciar o serviço em segundo plano
ollama serve
```

#### Com o llama.cpp (`llama-server`):
```bash
# Inferência com projetor multimodal
llama-server \
  -m models/qwen3-vl-8b-instruct.gguf \
  --mmproj models/qwen3-vl-8b-mmproj.gguf \
  --port 8080 \
  -ngl 99
```

---

### Passo 3: Abrir o Aethel no LibreOffice

1. No LibreOffice Writer ou Calc, abra a **barra lateral** à direita.
2. Clique no ícone do **Aethel**.
3. Selecione o modelo desejado no menu suspenso.
4. Mantenha **`Tools: ON`** habilitado para permitir que o Aethel crie fórmulas, tabelas e estilos.
5. Digite sua instrução ou cole uma imagem e clique em **Submit** (ou pressione `Enter`)!

---

<a id="-building-from-source--testing"></a>
## 🛠️ Compilação a partir do código-fonte e testes

### Empacotar a extensão `.oxt`
O Aethel não requer dependências externas. O pacote é gerado com Python 3 padrão:

```bash
# Validar manifestos XML e empacotar o Aethel.oxt
python Aethel/build_oxt.py
```
O pacote compilado será gerado em `Aethel.oxt` (e espelhado em `Aethel/dist/Aethel.oxt`).

### Executar baterias de teste
Valide o roteamento do daemon, a ponte do cliente e o motor de ações UNO:

```bash
# 1. Testes unitários do backend (daemon HTTP, provedores, RAG, limites de contexto)
python Aethel/backend/test_suite.py

# 2. Testes do motor de extensão e analisador de ações
python Aethel/test_extension.py
```

---

## 📖 Documentação e referências

- [Guia prático e biblioteca de prompts](../USER_GUIDE.md) — Instruções completas sobre modelos de prompt, formatação de banners, fórmulas do Calc e ditado por voz.
- [Plano de arquitetura do sistema](../Aethel/AETHEL.md) — Especificações de engenharia, integração com a ponte UNO e ciclo de vida dos processos.

---

<a id="-privacy--open-source-license"></a>
## 🔒 Privacidade e licença de código aberto

O Project Aethel foi concebido a partir de um princípio estrito de **segurança local**:
- **Zero conexões com a nuvem:** Seus documentos, comandos e dados de planilhas nunca saem da sua máquina ou rede local.
- **Zero telemetria:** Sem rastreadores, sem perfis de comportamento e sem coleta de métricas externas.
- **Licença:** Distribuído sob licença dupla [Mozilla Public License 2.0 (MPL-2.0)](https://www.mozilla.org/en-US/MPL/2.0/) e [GNU Lesser General Public License v3.0 (LGPLv3)](https://www.gnu.org/licenses/lgpl-3.0.html). Veja [LICENSE](../LICENSE).

Mantido com ❤️ por **[TONLab](https://tonlab.org)** / **[@tonlab-dev](https://github.com/tonlab-dev)**.
