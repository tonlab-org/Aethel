<p align="center">
  <img src="assets/aethel-logo.gif" width="160" alt="Project Aethel Animated Logo" />
</p>

<h1 align="center">Project Aethel</h1>

<p align="center">
  <strong>Локальное мультимодальное ИИ-пространство для LibreOffice Writer и Calc</strong>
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
  🌐 <a href="../README.md">English</a> | <a href="README.de.md">Deutsch</a> | <a href="README.fr.md">Français</a> | <a href="README.es.md">Español</a> | <a href="README.it.md">Italiano</a> | <a href="README.pt.md">Português</a> | <a href="README.ro.md">Română</a> | <strong>Русский</strong> | <a href="README.zh.md">简体中文</a> | <a href="README.ja.md">日本語</a>
</p>

<p align="center">
  <a href="#-hero-demo-videos">Демо-видео</a> &middot;
  <a href="#-visual-showcase">Визуальный обзор</a> &middot;
  <a href="#-core-capabilities">Ключевые возможности</a> &middot;
  <a href="#-quick-start--installation">Быстрый старт</a> &middot;
  <a href="#-building-from-source--testing">Сборка и тесты</a> &middot;
  <a href="#-privacy--open-source-license">Конфиденциальность и лицензия</a>
</p>

---

<a id="-hero-demo-videos"></a>
## 📽️ Демо-видео

### 1. Визуальное клонирование в Calc и живые формулы

https://github.com/user-attachments/assets/643a6dca-3586-4eb2-a9d9-3477d6743df9

### 2. Автономный движок верстки в Writer

https://github.com/user-attachments/assets/5dbae7ba-8689-4b9a-80f1-f183231b1046

### 3. Мультимодальная боковая панель и голосовое управление

https://github.com/user-attachments/assets/533e1d12-76a4-4287-a08f-c5bbafe284ed

---

<a id="-visual-showcase"></a>
## 🖼️ Визуальный обзор

### Бесшовное переключение локальных бэкендов

Мгновенно переключайтесь между **llama.cpp** (`llama-server`) и **Ollama** прямо из боковой панели с автоматическим определением портов и индикатором статуса в реальном времени.

| llama.cpp / OpenAI Server | Ollama Local Daemon |
| :---: | :---: |
| ![Aethel Sidebar with llama.cpp](assets/sidebar-llamacpp.png) | ![Aethel Sidebar with Ollama](assets/sidebar-ollama.png) |
| *Активный инференс через llama.cpp (`http://127.0.0.1:8080`)* | *Активный инференс через Ollama (`http://127.0.0.1:11434`)* |

---

### Визуальное клонирование в Calc и живые формулы

Вставьте любое изображение таблицы или снимок дашборда в LibreOffice Calc. Project Aethel преобразует его в нативные редактируемые ячейки таблицы, оформленные заголовки, чередующиеся цвета строк и рабочие математические формулы (`=SUM`, `=AVERAGE`, расчетные доли).

| До (Вставленный скриншот) | После (Редактируемый результат в LibreOffice) |
| :---: | :---: |
| ![Calc Before Clone](assets/calc-before-clone.png) | ![Calc After Clone](assets/calc-after-clone.png) |
| *Скриншот таблицы, вставленный в Calc* | *Автономная генерация нативной таблицы с рабочими формулами* |

---

### Визуальное клонирование в Writer и генерация документов

Вставьте изображение отчета, графика или служебной записки в LibreOffice Writer. Aethel воссоздает документ с оформленными заголовками, плашками, форматированными таблицами и сбалансированной типографикой.

| До (Вставленный скриншот) | После (Редактируемый результат в LibreOffice) |
| :---: | :---: |
| ![Writer Before Clone](assets/writer-before-1-clone.png) | ![Writer After Clone](assets/writer-after-1-clone.png) |
| *Исходный макет, вставленный в Writer* | *Нативный документ, воссозданный со стилями оформления* |

---

### Масштабирование изображений в Writer с фиксацией пропорций

Автономный движок действий UNO точно управляет геометрией графики, масштабируя вставленные иллюстрации и снимки экранов со строгим сохранением пропорций.

| Исходное изображение | Масштабирование с фиксацией пропорций |
| :---: | :---: |
| ![Writer Before Resize](assets/writer-before-2-resize-img.png) | ![Writer After Resize](assets/writer-after-2-resize-img.png) |
| *Изображение до изменения размеров* | *Выровнено по центру с сохранением пропорций* |

---

<a id="-core-capabilities"></a>
## ⚡ Ключевые возможности

### 👁️ Vision-to-Layout Cloner
- **Мгновенное оптическое клонирование:** Вставляйте скриншоты, счета, матрицы или отчеты в Writer или Calc.
- **Поддержка локальных vision-моделей:** Нативная работа с локальными мультимодальными моделями (Qwen3.5, Qwen3-VL, Gemma 3/4, Llama 3.2 Vision) через Ollama или `llama-server` (с флагом `--mmproj`).
- **Нативные элементы документов:** Создает реальные редактируемые таблицы, плашки, выносные блоки и листы Calc, а не статичные картинки.

### 🤖 Автономный движок действий UNO
- **Прямая интеграция с API LibreOffice:** Мост Universal Network Objects (UNO) для детерминированного выполнения правок в документах.
- **Электронные таблицы (Calc):** Заполнение диапазонов ячеек, вставка формул (`=SUM()`, `=PRODUCT()`, динамический поиск), автоподбор ширины столбцов, цветные заголовки и денежные/процентные форматы.
- **Текстовые документы (Writer):** Цветные плашки-баннеры, многоколоночные таблицы, маркированные списки, стили текста, векторные фигуры, колонтитулы и параметры страницы.
- **Точное управление графикой:** Пропорциональное масштабирование картинок с фиксацией сторон и настройкой обтекания текстом.
- **Надежность и контроль:** Полная интеграция со стеком Отмена/Повтор (Undo/Redo), автосохранение в `.docx` и `.xlsx`, экспорт в PDF в один клик.

### 🔄 Двойной локальный бэкенд
- **Движок Ollama:** Автоопределение моделей через `GET /api/tags` и потоковая генерация через `POST /api/chat`.
- **llama.cpp / OpenAI Server:** Подключение к высокопроизводительному `llama-server` или любому OpenAI-совместимому серверу (`GET /v1/models` и `POST /v1/chat/completions`).
- **Автоматическое переподключение:** Мгновенно распознает активные порты (`11434` или `8080`) при перезапуске серверов.

### 🎭 6 специализированных DNA-персон
Калиброванные профили температуры и системные инструкции для типичных офисных задач:

| Персона | Специализация | Базовая темп. | Рекомендуемые сценарии |
| :--- | :--- | :---: | :--- |
| **`Default Assistant`** | Сбалансированный, универсальный | `0.3` *(Tools: 0.2)* | Повседневное составление текстов и форматирование. |
| **`Spreadsheet Architect`** | Точный, математический, структурный | `0.15` *(Tools: 0.15)* | Финансовые модели Calc, формулы и аудит данных. |
| **`Technical Editor`** | Лаконичный, строгий, активный залог | `0.2` *(Tools: 0.2)* | Спецификации, регламенты, инструкции и вычитка. |
| **`Creative Copywriter`** | Образный, убедительный, нарративный | `0.7` *(Tools: 0.2)* | Речи, презентации, маркетинговые и творческие тексты. |
| **`Corporate Executive`** | Деловой, лаконичный, фокус на KPI | `0.25` *(Tools: 0.2)* | Справки для руководства, стратегические меморандумы. |
| **`Legal Analyst`** | Строгий юридический язык, анализ рисков | `0.1` *(Tools: 0.1)* | Анализ договоров, соответствие нормам и оценка рисков. |

### 🛡️ Умный контекст и 100% Конфиденциальность
- **Выборочные режимы контекста:**
  - `Selected`: Работает строго с выделенным фрагментом текста или ячейками.
  - `Entire Doc`: Считывает весь документ для подготовки глобальных сводок.
  - `Smart RAG`: Быстрый семантический поиск по ключевым фрагментам в больших файлах.
- **Ползунок лимита контекста:** Настройка от `1k` до `32k` токенов с резервированием запаса под ответ.
- **Изолированная память по документам:** История диалогов хранится строго изолированно по идентификатору файла.
- **Интерфейс на 9 языках:** Нативная локализация на русском, английском, немецком, французском, испанском, итальянском, португальском, румынском и японском языках.
- **Полное отсутствие облака:** Демон написан на 100% стандартной библиотеке Python 3 (без `pip`-пакетов, без внешних модулей, без телеметрии).

---

<a id="-quick-start--installation"></a>
## 🚀 Быстрый старт и установка

### Шаг 1: Установка расширения (`Aethel.oxt`)

Скачайте [`Aethel.oxt` (Прямая ссылка)](https://github.com/tonlab-org/aethel/releases/latest/download/Aethel.oxt) или выберите версию на странице [GitHub Releases](https://github.com/tonlab-org/aethel/releases).

#### Вариант A: Графическая установка (Все платформы)
1. Откройте **LibreOffice Writer** или **Calc**.
2. Перейдите в меню **Сервис** → **Управление расширениями...** (или нажмите `Ctrl + Alt + E`).
3. Нажмите **Добавить...**, выберите файл `Aethel.oxt` и подтвердите установку.
4. Перезапустите LibreOffice.

#### Вариант B: Установка через командную строку (`unopkg`)
- **Windows:**
  ```powershell
  & "C:\Program Files\LibreOffice\program\unopkg.com" add -f Aethel.oxt
  ```
- **Linux:**
  ```bash
  unopkg add -f Aethel.oxt
  ```

---

### Шаг 2: Запуск локального сервера моделей

Убедитесь, что ваш локальный сервер инференса запущен:

#### С помощью Ollama:
```bash
# Запуск мультимодальной vision-модели
ollama run qwen3-vl:8b-instruct

# Или запуск службы в фоновом режиме
ollama serve
```

#### С помощью llama.cpp (`llama-server`):
```bash
# Инференс с поддержкой мультимодального проектора
llama-server \
  -m models/qwen3-vl-8b-instruct.gguf \
  --mmproj models/qwen3-vl-8b-mmproj.gguf \
  --port 8080 \
  -ngl 99
```

---

### Шаг 3: Запуск Aethel в LibreOffice

1. В LibreOffice Writer или Calc откройте правую **боковую панель** (Sidebar).
2. Нажмите на вкладку с иконкой **Aethel**.
3. Выберите нужную модель в выпадающем списке.
4. Убедитесь, что переключатель **`Tools: ON`** включен, чтобы Aethel мог выполнять формулы, верстку и стили.
5. Введите запрос или вставьте изображение и нажмите **Submit** (или клавишу `Enter`)!

---

<a id="-building-from-source--testing"></a>
## 🛠️ Сборка из исходного кода и тестирование

### Упаковка расширения `.oxt`
Aethel не требует сторонних пакетов Python. Сборка выполняется стандартным интерпретатором Python 3:

```bash
# Валидация XML-дескрипторов и сборка Aethel.oxt
python Aethel/build_oxt.py
```
Собранный пакет сохраняется как `Aethel.oxt` (и дублируется в `Aethel/dist/Aethel.oxt`).

### Запуск тестов
Проверьте работу демона, клиентского моста и движка действий UNO:

```bash
# 1. Модульные тесты ядра бэкенда (HTTP-демон, провайдеры, RAG, контекст)
python Aethel/backend/test_suite.py

# 2. Тесты движка расширения и парсера команд
python Aethel/test_extension.py
```

---

## 📖 Документация и справочные материалы

- [Руководство пользователя и каталог промптов](../USER_GUIDE.md) — Подробные примеры команд, стилей баннеров, формул Calc и голосового ввода.
- [Архитектурный чертеж системы](../Aethel/AETHEL.md) — Инженерные спецификации, принципы моста UNO и синхронизация процессов.

---

<a id="-privacy--open-source-license"></a>
## 🔒 Конфиденциальность и открытая лицензия

Project Aethel создан с приоритетом **абсолютной локальной безопасности**:
- **Никаких облачных зависимостей:** Ваши документы, тексты запросов и таблицы никогда не покидают компьютер или локальную сеть.
- **Ноль телеметрии:** Никакой слежки, сбора профилей или передачи аналитики сторонним сервисам.
- **Лицензия:** Двойное лицензирование под [Mozilla Public License 2.0 (MPL-2.0)](https://www.mozilla.org/en-US/MPL/2.0/) и [GNU Lesser General Public License v3.0 (LGPLv3)](https://www.gnu.org/licenses/lgpl-3.0.html). Подробнее в файле [LICENSE](../LICENSE).

Разработано с ❤️ командой **[TONLab](https://tonlab.org)** / **[@tonlab-dev](https://github.com/tonlab-dev)**.
