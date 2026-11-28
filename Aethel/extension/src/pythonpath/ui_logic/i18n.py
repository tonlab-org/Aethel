# -*- coding: utf-8 -*-
"""
Multi-Language Localization (i18n) Engine for Project Aethel.
Provides dynamic locale detection via LibreOffice UNO or host OS environment,
with translation dictionaries for key UI labels and dialog elements.
"""

import os
from typing import Dict, Optional

# Supported locales: en, es, fr, de, it, pt, ru, ja, zh
I18N_STRINGS: Dict[str, Dict[str, str]] = {
    "en": {
        "submit": "Submit",
        "clear": "Clear",
        "clear_brain": "Clear Brain",
        "tools_on": "Tools: ON",
        "tools_off": "Tools: OFF",
        "accept": "Accept",
        "decline": "Decline",
        "selected_text": "Selected text",
        "entire_doc": "Entire doc",
        "smart_rag": "Smart RAG",
        "save_prompt": "Save Prompt",
        "active_models": "Active Model Inventory:",
        "dna_persona": "Aethel DNA Persona Blueprint:",
        "mic": "🎙 Mic",
        "license_title": "Aethel License Agreement",
        "license_summary": "Project Aethel: Local-First Multi-Modal AI Workspace. Licensed under MPL2.0 and LGPLv3. Free and open source for all users.",
        "engine_online": "Aethel Engine online.",
        "engine_offline": "Aethel Engine ready (offline mode).",
        "engine_starting": "Starting Aethel background daemon...",
        "prompt_saved": "Prompt template saved.",
        "cleared_memory": "Aethel DNA memory reset.",
        "stop_kill_model": "⏹ Stop / Kill Model",
    },
    "es": {
        "submit": "Enviar",
        "clear": "Limpiar",
        "clear_brain": "Limpiar Memoria",
        "tools_on": "Herramientas: SÍ",
        "tools_off": "Herramientas: NO",
        "accept": "Aceptar",
        "decline": "Rechazar",
        "selected_text": "Texto seleccionado",
        "entire_doc": "Doc completo",
        "smart_rag": "RAG Inteligente",
        "save_prompt": "Guardar prompt",
        "active_models": "Inventario de modelos activos:",
        "dna_persona": "Perfil de Persona ADN Aethel:",
        "mic": "🎙 Mic",
        "license_title": "Acuerdo de Licencia de Aethel",
        "license_summary": "Project Aethel: Espacio de trabajo AI local y multimodal. Licenciado bajo MPL2.0 y LGPLv3. Código abierto y gratuito.",
        "engine_online": "Motor Aethel en línea.",
        "engine_offline": "Motor Aethel listo (modo sin conexión).",
        "engine_starting": "Iniciando demonio en segundo plano de Aethel...",
        "prompt_saved": "Plantilla de prompt guardada.",
        "cleared_memory": "Memoria ADN de Aethel restablecida.",
        "stop_kill_model": "⏹ Detener / Matar Modelo",
    },
    "fr": {
        "stop_kill_model": "⏹ Arrêter le modèle",
        "submit": "Soumettre",
        "clear": "Effacer",
        "clear_brain": "Effacer Mémoire",
        "tools_on": "Outils : ACTIF",
        "tools_off": "Outils : INACTIF",
        "accept": "Accepter",
        "decline": "Refuser",
        "selected_text": "Texte sélectionné",
        "entire_doc": "Doc entier",
        "smart_rag": "RAG Intelligent",
        "save_prompt": "Enregistrer prompt",
        "active_models": "Modèles actifs :",
        "dna_persona": "Profil Persona ADN Aethel :",
        "mic": "🎙 Micro",
        "license_title": "Contrat de Licence Aethel",
        "license_summary": "Project Aethel : Espace IA multimodal local. Sous licence MPL2.0 et LGPLv3. Gratuit et open source.",
        "engine_online": "Moteur Aethel en ligne.",
        "engine_offline": "Moteur Aethel prêt (hors ligne).",
        "engine_starting": "Démarrage du démon d'arrière-plan Aethel...",
        "prompt_saved": "Modèle de prompt enregistré.",
        "cleared_memory": "Mémoire ADN Aethel réinitialisée.",
    },
    "de": {
        "stop_kill_model": "⏹ Modell anhalten / stoppen",
        "submit": "Absenden",
        "clear": "Löschen",
        "clear_brain": "Speicher löschen",
        "tools_on": "Werkzeuge: AN",
        "tools_off": "Werkzeuge: AUS",
        "accept": "Akzeptieren",
        "decline": "Ablehnen",
        "selected_text": "Ausgewählter Text",
        "entire_doc": "Ganzes Dok",
        "smart_rag": "Intelligentes RAG",
        "save_prompt": "Prompt speichern",
        "active_models": "Aktive Modelle:",
        "dna_persona": "Aethel DNA Persona Blueprint:",
        "mic": "🎙 Mikro",
        "license_title": "Aethel Lizenzvereinbarung",
        "license_summary": "Project Aethel: Lokaler multimodaler KI-Arbeitsbereich. Lizenziert unter MPL2.0 und LGPLv3. Kostenlos und quelloffen.",
        "engine_online": "Aethel Engine online.",
        "engine_offline": "Aethel Engine bereit (Offline-Modus).",
        "engine_starting": "Starte Aethel Hintergrunddienst...",
        "prompt_saved": "Prompt-Vorlage gespeichert.",
        "cleared_memory": "Aethel DNA-Speicher zurückgesetzt.",
    },
    "it": {
        "stop_kill_model": "⏹ Arresta modello",
        "submit": "Invia",
        "clear": "Cancella",
        "clear_brain": "Cancella Memoria",
        "tools_on": "Strumenti: ON",
        "tools_off": "Strumenti: OFF",
        "accept": "Accetta",
        "decline": "Rifiuta",
        "selected_text": "Testo selezionato",
        "entire_doc": "Intero doc",
        "smart_rag": "RAG Intelligente",
        "save_prompt": "Salva prompt",
        "active_models": "Inventario modelli attivi:",
        "dna_persona": "Profilo Persona DNA Aethel:",
        "mic": "🎙 Mic",
        "license_title": "Accordo di Licenza Aethel",
        "license_summary": "Project Aethel: Spazio di lavoro IA multimodale locale. Concesso in licenza con MPL2.0 e LGPLv3. Gratuito e open source.",
        "engine_online": "Motore Aethel online.",
        "engine_offline": "Motore Aethel pronto (modalità offline).",
        "engine_starting": "Avvio del demone in background Aethel...",
        "prompt_saved": "Modello di prompt salvato.",
        "cleared_memory": "Memoria DNA Aethel ripristinata.",
    },
    "pt": {
        "stop_kill_model": "⏹ Parar modelo",
        "submit": "Enviar",
        "clear": "Limpar",
        "clear_brain": "Limpar Memória",
        "tools_on": "Ferramentas: LIGADO",
        "tools_off": "Ferramentas: DESLIGADO",
        "accept": "Aceitar",
        "decline": "Recusar",
        "selected_text": "Texto selecionado",
        "entire_doc": "Doc inteiro",
        "smart_rag": "RAG Inteligente",
        "save_prompt": "Salvar prompt",
        "active_models": "Modelos ativos:",
        "dna_persona": "Perfil de Persona DNA Aethel:",
        "mic": "🎙 Mic",
        "license_title": "Contrato de Licença Aethel",
        "license_summary": "Project Aethel: Área de trabalho de IA multimodal local. Licenciado sob MPL2.0 e LGPLv3. Gratuito e de código aberto.",
        "engine_online": "Motor Aethel online.",
        "engine_offline": "Motor Aethel pronto (modo offline).",
        "engine_starting": "Iniciando daemon em segundo plano do Aethel...",
        "prompt_saved": "Modelo de prompt salvo.",
        "cleared_memory": "Memória DNA do Aethel reiniciada.",
    },
    "ru": {
        "stop_kill_model": "⏹ Остановить модель",
        "submit": "Отправить",
        "clear": "Очистить",
        "clear_brain": "Очистить память",
        "tools_on": "Инструменты: ВКЛ",
        "tools_off": "Инструменты: ВЫКЛ",
        "accept": "Принять",
        "decline": "Отклонить",
        "selected_text": "Выделенный текст",
        "entire_doc": "Весь документ",
        "smart_rag": "Умный RAG",
        "save_prompt": "Сохранить запрос",
        "active_models": "Активные модели:",
        "dna_persona": "Профиль персоны Aethel DNA:",
        "mic": "🎙 Микрофон",
        "license_title": "Лицензионное соглашение Aethel",
        "license_summary": "Project Aethel: Локальная мультимодальная рабочая среда ИИ. Лицензировано под MPL2.0 и LGPLv3. Бесплатно и с открытым исходным кодом.",
        "engine_online": "Движок Aethel в сети.",
        "engine_offline": "Движок Aethel готов (офлайн режим).",
        "engine_starting": "Запуск фонового демона Aethel...",
        "prompt_saved": "Шаблон запроса сохранен.",
        "cleared_memory": "Память Aethel DNA сброшена.",
    },
    "ja": {
        "stop_kill_model": "⏹ モデルを停止",
        "submit": "送信",
        "clear": "消去",
        "clear_brain": "メモリ消去",
        "tools_on": "ツール: オン",
        "tools_off": "ツール: オフ",
        "accept": "同意する",
        "decline": "拒否する",
        "selected_text": "選択テキスト",
        "entire_doc": "文書全体",
        "smart_rag": "スマートRAG",
        "save_prompt": "プロンプト保存",
        "active_models": "利用可能なモデル:",
        "dna_persona": "Aethel DNAペルソナ:",
        "mic": "🎙 マイク",
        "license_title": "Aethel 使用許諾契約",
        "license_summary": "Project Aethel: ローカルファーストのマルチモーダルAIワークスペース。MPL2.0およびLGPLv3ライセンス。オープンソースで完全無料。",
        "engine_online": "Aethel エンジン オンライン。",
        "engine_offline": "Aethel エンジン 準備完了 (オフライン)。",
        "engine_starting": "Aethel バックグラウンド デーモンを起動中...",
        "prompt_saved": "プロンプトを保存しました。",
        "cleared_memory": "Aethel DNA メモリをリセットしました。",
    },
    "zh": {
        "stop_kill_model": "⏹ 停止模型",
        "submit": "提交",
        "clear": "清除",
        "clear_brain": "清除记忆",
        "tools_on": "工具: 开启",
        "tools_off": "工具: 关闭",
        "accept": "接受",
        "decline": "拒绝",
        "selected_text": "选中文字",
        "entire_doc": "整个文档",
        "smart_rag": "智能 RAG",
        "save_prompt": "保存提示词",
        "active_models": "活动模型列表:",
        "dna_persona": "Aethel DNA 角色设定:",
        "mic": "🎙 麦克风",
        "license_title": "Aethel 许可协议",
        "license_summary": "Project Aethel: 本地优先多模态 AI 工作区。基于 MPL2.0 与 LGPLv3 许可开源分发，对所有用户免费。",
        "engine_online": "Aethel 引擎在线。",
        "engine_offline": "Aethel 引擎就绪 (离线模式)。",
        "engine_starting": "正在启动 Aethel 后台守护进程...",
        "prompt_saved": "提示词已保存。",
        "cleared_memory": "Aethel DNA 记忆已重置。",
    },
}


def detect_locale(ctx=None) -> str:
    """
    Detects the active host LibreOffice application locale or falls back to host system bindings.
    Returns the two-letter ISO 639-1 language code (e.g., 'en', 'es', 'de', 'fr', 'zh').
    """
    # 1. Inspect LibreOffice ConfigurationProvider for active user UI locale
    if ctx:
        try:
            sm = getattr(ctx, "ServiceManager", None)
            if sm:
                cp = sm.createInstanceWithContext("com.sun.star.configuration.ConfigurationProvider", ctx)
                if cp:
                    # Dynamically inspect PropertyValue
                    try:
                        from com.sun.star.beans import PropertyValue
                        prop = PropertyValue()
                        prop.Name = "nodepath"
                        prop.Value = "/org.openoffice.Setup/L10N"
                        ca = cp.createInstanceWithArguments("com.sun.star.configuration.ConfigurationAccess", (prop,))
                        for prop_name in ("ooLocale", "ooSetupSystemLocale"):
                            if ca and ca.hasByName(prop_name):
                                loc = str(ca.getPropertyValue(prop_name) or "").strip()
                                if loc:
                                    code = loc.replace("_", "-").split("-")[0].lower()
                                    if code in I18N_STRINGS:
                                        return code
                    except Exception:
                        pass
        except Exception:
            pass

    # 2. Inspect com.sun.star.util.theLocaleData singleton
    if ctx:
        try:
            locale_data = ctx.getValueByName("/singletons/com.sun.star.util.theLocaleData")
            if locale_data and hasattr(locale_data, "getLanguage"):
                lang = str(locale_data.getLanguage() or "").strip().lower()
                if lang and lang in I18N_STRINGS:
                    return lang
        except Exception:
            pass

    # 3. Inspect environment variables
    for env_var in ("LC_ALL", "LC_MESSAGES", "LANG", "LANGUAGE"):
        val = os.environ.get(env_var)
        if val:
            code = val.split(".")[0].replace("_", "-").split("-")[0].lower()
            if code in I18N_STRINGS:
                return code

    # 4. Standard Python locale module
    try:
        import locale
        for getter in (locale.getlocale, locale.getdefaultlocale):
            try:
                res = getter()
                if res and res[0]:
                    code = res[0].replace("_", "-").split("-")[0].lower()
                    if code in I18N_STRINGS:
                        return code
            except Exception:
                pass
    except Exception:
        pass

    # Default to English
    return "en"


def tr(key: str, lang: Optional[str] = None, ctx=None, **kwargs) -> str:
    """
    Translates the given UI key into the target language.
    If lang is omitted, auto-detects from ctx or environment.
    Falls back gracefully to English and then to the raw key.
    """
    if not lang:
        lang = detect_locale(ctx)
    lang = lang.lower()

    lang_dict = I18N_STRINGS.get(lang, I18N_STRINGS["en"])
    text = lang_dict.get(key)
    if text is None:
        text = I18N_STRINGS["en"].get(key, key)

    if kwargs:
        try:
            return text.format(**kwargs)
        except Exception:
            pass
    return text


__all__ = ["detect_locale", "tr", "I18N_STRINGS"]
