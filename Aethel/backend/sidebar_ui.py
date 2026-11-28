# -*- coding: utf-8 -*-
#!/usr/bin/env python

"""
Modern Commercial AI Sidebar Panel for Project Aethel.
Refactored Architecture:
- HEADER: Polished title row with icon_16.png and bold 'AETHEL' branding.
- TOP SECTION (75-80% height): Scrollable conversation & output stream container
  displaying streaming responses, system diagnostics, and interactive action logs.
- BOTTOM SECTION (20-25% height): Compact, multi-line user prompt input box.
- CONTROLS DECK: Compact Submit button, Tools ON/OFF toggle switch, dynamic Model
  selector dropdown, Speech-to-Text Mic button, and contextual scope options.
"""

import uno
import unohelper
import sys
import os
import math
import time
import threading
import re
from pathlib import Path
from typing import Optional, Tuple
from com.sun.star.awt import XActionListener
from com.sun.star.awt import XWindowListener
from com.sun.star.task import XJobExecutor
try:
    from com.sun.star.awt import XFocusListener
except Exception:
    XFocusListener = object
try:
    from com.sun.star.awt import XKeyListener
except Exception:
    XKeyListener = object
try:
    from com.sun.star.awt import XMouseListener
except Exception:
    XMouseListener = object
try:
    from com.sun.star.awt import XAdjustmentListener
except Exception:
    XAdjustmentListener = object
try:
    from com.sun.star.awt import XTextListener
except Exception:
    XTextListener = object
from ui_logic.settings import Settings

try:
    from ui_logic.i18n import detect_locale, tr
except Exception:
    try:
        from i18n import detect_locale, tr
    except Exception:
        def detect_locale(ctx=None):
            return "en"
        def tr(k, *args, **kwargs):
            return k


def resolve_icon_url(icon_name: str = "icon_16.png") -> str:
    """Resolves the icon URL within the extension namespace or filesystem fallback."""
    pkg_url = f"vnd.sun.star.extension://org.openoffice.aethel/image/{icon_name}"
    current_dir = Path(__file__).resolve().parent
    for candidate in [
        current_dir.parent.parent.parent / "image" / icon_name,
        current_dir.parent.parent / "image" / icon_name,
        current_dir.parent / "image" / icon_name,
    ]:
        if candidate.is_file():
            try:
                import uno
                return uno.systemPathToFileUrl(str(candidate))
            except Exception:
                return str(candidate.as_uri())
    return pkg_url


class SidebarUI(unohelper.Base, XActionListener, XWindowListener, XJobExecutor, XFocusListener, XKeyListener, XMouseListener, XAdjustmentListener, XTextListener):

    PLACEHOLDER_TEXT = "Ask me anything..."

    def __init__(
        self, ctx=uno.getComponentContext(), dialog=None, settings: Settings = None
    ):
        self.LocalContext = ctx
        self.dlg = dialog
        self.settings = settings
        self.lang = detect_locale(self.LocalContext)
        self.ServiceManager = self.LocalContext.ServiceManager
        self.Toolkit = self.ServiceManager.createInstanceWithContext(
            "com.sun.star.awt.ExtToolkit", self.LocalContext
        )
        self._prompt_has_focus = False
        self._last_dialog_size = None
        self._is_resizing = False

        # -----------------------------------------------------------
        #               Create dialog container and model
        # -----------------------------------------------------------
        self.DialogContainer = self.dlg
        self.DialogModel = self.ServiceManager.createInstance(
            "com.sun.star.awt.UnoControlDialogModel"
        )
        self.DialogContainer.setModel(self.DialogModel)
        self.DialogModel.Name = "LlmDialog"
        self.DialogModel.PositionX = "204"
        self.DialogModel.PositionY = "117"
        self.DialogModel.Width = 160
        self.DialogModel.Height = 308
        self.DialogModel.Closeable = True
        self.DialogModel.Moveable = True

        pad = 6
        usable_w = 148

        # ===========================================================
        # 1. ROW 1 — HEADER (Y = 4, H = 14): icon + status bar + clear button
        # ===========================================================
        self.HeaderIcon = self.DialogModel.createInstance(
            "com.sun.star.awt.UnoControlImageControlModel"
        )
        self.HeaderIcon.Name = "HeaderIcon"
        self.HeaderIcon.PositionX = pad
        self.HeaderIcon.PositionY = 4
        self.HeaderIcon.Width = 14
        self.HeaderIcon.Height = 14
        self.HeaderIcon.ImageURL = resolve_icon_url("icon_32.png")
        self.HeaderIcon.ScaleImage = True
        self.HeaderIcon.Border = 0
        self.DialogModel.insertByName("HeaderIcon", self.HeaderIcon)

        # Redundant 'HeaderTitle' ("AETHEL") removed to eliminate triple branding
        self.HeaderTitle = None

        # Horizontal Status Bar Widget (Vertically Centered with Icon, White at idle)
        self.StatusBar = self.DialogModel.createInstance(
            "com.sun.star.awt.UnoControlProgressBarModel"
        )
        self.StatusBar.Name = "StatusBar"
        self.StatusBar.PositionX = 24
        self.StatusBar.PositionY = 9
        self.StatusBar.Width = 82
        self.StatusBar.Height = 3
        self.StatusBar.Border = 0
        self.StatusBar.ProgressValueMin = 0
        self.StatusBar.ProgressValueMax = 100
        self.StatusBar.ProgressValue = 0
        self.DialogModel.insertByName("StatusBar", self.StatusBar)
        # Compatibility alias
        self.NeonStatusBar = self.StatusBar
        self._neon_active = False

        self.ClearBrainBtn = self.DialogModel.createInstance(
            "com.sun.star.awt.UnoControlButtonModel"
        )
        self.ClearBrainBtn.Name = "ClearBrainBtn"
        self.ClearBrainBtn.PositionX = pad + 104
        self.ClearBrainBtn.PositionY = 4
        self.ClearBrainBtn.Width = 44
        self.ClearBrainBtn.Height = 14
        self.ClearBrainBtn.Label = tr("clear", self.lang) or "Clear"
        self.DialogModel.insertByName("ClearBrainBtn", self.ClearBrainBtn)
        if hasattr(self.DialogContainer, "getControl"):
            ctrl = self.DialogContainer.getControl("ClearBrainBtn")
            if ctrl:
                ctrl.addActionListener(self)
                ctrl.setActionCommand("ClearBrain_OnClick")
        self.ClearMemoryBtn = self.ClearBrainBtn

        # ===========================================================
        # 2. ROW 2 — CHAT STREAM (Y = 22, H = 122)
        # ===========================================================
        self.ChatStream = self.DialogModel.createInstance(
            "com.sun.star.awt.UnoControlEditModel"
        )
        self.ChatStream.Name = "ChatStream"
        self.ChatStream.TabIndex = 0
        self.ChatStream.PositionX = pad
        self.ChatStream.PositionY = 22
        self.ChatStream.Width = usable_w
        self.ChatStream.Height = 122
        self.ChatStream.MultiLine = True
        self.ChatStream.ReadOnly = True
        self.ChatStream.AutoVScroll = True
        self.ChatStream.VerticalAlign = "TOP"
        self.ChatStream.Text = (
            "✦ Project Aethel: Local-First Multi-Modal AI Workspace\n"
            "Ready to assist with documents, data synthesis, and UNO actions.\n\n"
        )
        self.DialogModel.insertByName("ChatStream", self.ChatStream)
        # Compatibility aliases
        self.ResponseStream = self.ChatStream

        # ===========================================================
        # 3. ROW 3 — PROMPT INPUT (Y = 148, H = 36)
        # ===========================================================
        self.Prompt = self.DialogModel.createInstance(
            "com.sun.star.awt.UnoControlEditModel"
        )
        self.Prompt.Name = "Prompt"
        self.Prompt.TabIndex = 1
        self.Prompt.PositionX = pad
        self.Prompt.PositionY = 148
        self.Prompt.Width = usable_w
        self.Prompt.Height = 36
        self.Prompt.MultiLine = True
        self.Prompt.VerticalAlign = "TOP"
        self.Prompt.AutoVScroll = True
        self.Prompt.ReadOnly = False
        self.Prompt.Enabled = True
        default_prompt = (self.settings.savedPrompt if self.settings else "") or ""
        self.Prompt.Text = default_prompt
        if hasattr(self.Prompt, "HelpText"):
            self.Prompt.HelpText = self.PLACEHOLDER_TEXT
        if hasattr(self.Prompt, "TextColor"):
            self.Prompt.TextColor = 0xFFFFFF
        self.DialogModel.insertByName("Prompt", self.Prompt)
        self.PromptInput = self.Prompt
        if hasattr(self.DialogContainer, "getControl"):
            prompt_ctrl = self.DialogContainer.getControl("Prompt")
            if prompt_ctrl:
                if hasattr(prompt_ctrl, "setEditable"):
                    prompt_ctrl.setEditable(True)
                if hasattr(prompt_ctrl, "addFocusListener"):
                    prompt_ctrl.addFocusListener(self)
                if hasattr(prompt_ctrl, "addKeyListener"):
                    prompt_ctrl.addKeyListener(self)

        # ===========================================================
        # 4. ROW 4 — CONTEXT TOKEN COUNTER + MAX CONTEXT SLIDER (Y = 187, H = 11)
        # ===========================================================
        self.max_context_tokens = 4096
        self.max_context_k = 4
        slider_w = 48
        lbl_w = usable_w - slider_w - 4
        self.ContextTokenLabel = self.DialogModel.createInstance(
            "com.sun.star.awt.UnoControlFixedTextModel"
        )
        self.ContextTokenLabel.Name = "ContextTokenLabel"
        self.ContextTokenLabel.PositionX = pad
        self.ContextTokenLabel.PositionY = 187
        self.ContextTokenLabel.Width = lbl_w
        self.ContextTokenLabel.Height = 11
        self.ContextTokenLabel.Label = "Max Context: 4k tokens"
        if hasattr(self.ContextTokenLabel, "NoLabel"):
            self.ContextTokenLabel.NoLabel = True
        if hasattr(self.ContextTokenLabel, "TextColor"):
            self.ContextTokenLabel.TextColor = 0x94A3B8
        if hasattr(self.ContextTokenLabel, "FontHeight"):
            self.ContextTokenLabel.FontHeight = 8.0
        self.DialogModel.insertByName("ContextTokenLabel", self.ContextTokenLabel)

        self.ContextSlider = self.DialogModel.createInstance(
            "com.sun.star.awt.UnoControlScrollBarModel"
        )
        self.ContextSlider.Name = "ContextSlider"
        self.ContextSlider.PositionX = pad + usable_w - slider_w
        self.ContextSlider.PositionY = 187
        self.ContextSlider.Width = slider_w
        self.ContextSlider.Height = 11
        self.ContextSlider.Orientation = 0  # 0 = Horizontal
        self.ContextSlider.LiveScroll = True
        self.ContextSlider.ScrollValueMin = 1
        self.ContextSlider.ScrollValueMax = 32
        self.ContextSlider.ScrollValue = 4
        self.ContextSlider.LineIncrement = 1
        self.ContextSlider.BlockIncrement = 4
        self.ContextSlider.VisibleSize = 1
        self.DialogModel.insertByName("ContextSlider", self.ContextSlider)
        # Compatibility alias
        self.ContextTokenBar = self.ContextSlider

        if hasattr(self.DialogContainer, "getControl"):
            slider_ctrl = self.DialogContainer.getControl("ContextSlider")
            if slider_ctrl and hasattr(slider_ctrl, "addAdjustmentListener"):
                slider_ctrl.addAdjustmentListener(self)

        # ===========================================================
        # 5. ROW 5 — MODEL ROW (Y = 201, H = 14)
        # ===========================================================
        self.ModelCombo = self.DialogModel.createInstance(
            "com.sun.star.awt.UnoControlComboBoxModel"
        )
        self.ModelCombo.Name = "ModelCombo"
        self.ModelCombo.TabIndex = 2
        self.ModelCombo.PositionX = pad
        self.ModelCombo.PositionY = 201
        self.ModelCombo.Width = 90
        self.ModelCombo.Height = 14
        self.ModelCombo.Dropdown = True
        _FALLBACK_MODELS = ("No models found",)
        self.ModelCombo.StringItemList = _FALLBACK_MODELS
        self.ModelCombo.Text = _FALLBACK_MODELS[0]
        self.DialogModel.insertByName("ModelCombo", self.ModelCombo)
        self.ModelSelect = self.ModelCombo

        self.MicBtn = self.DialogModel.createInstance(
            "com.sun.star.awt.UnoControlButtonModel"
        )
        self.MicBtn.Name = "MicBtn"
        self.MicBtn.TabIndex = 3
        self.MicBtn.PositionX = pad + 93
        self.MicBtn.PositionY = 201
        self.MicBtn.Width = 30
        self.MicBtn.Height = 14
        self.MicBtn.Label = "🎤 Mic"
        self.DialogModel.insertByName("MicBtn", self.MicBtn)
        if hasattr(self.DialogContainer, "getControl"):
            ctrl = self.DialogContainer.getControl("MicBtn")
            if ctrl:
                ctrl.addActionListener(self)
                ctrl.setActionCommand("Mic_OnClick")

        self.EndpointToggleBtn = self.DialogModel.createInstance(
            "com.sun.star.awt.UnoControlButtonModel"
        )
        self.EndpointToggleBtn.Name = "EndpointToggleBtn"
        self.EndpointToggleBtn.TabIndex = 4
        self.EndpointToggleBtn.PositionX = pad + 125
        self.EndpointToggleBtn.PositionY = 201
        self.EndpointToggleBtn.Width = 23
        self.EndpointToggleBtn.Height = 14
        self.EndpointToggleBtn.Label = "✓ ⚙"
        if hasattr(self.EndpointToggleBtn, "HelpText"):
            self.EndpointToggleBtn.HelpText = "Toggle Ollama host/endpoint configuration drawer"
        if hasattr(self.EndpointToggleBtn, "TextColor"):
            self.EndpointToggleBtn.TextColor = 0x94A3B8
        self.DialogModel.insertByName("EndpointToggleBtn", self.EndpointToggleBtn)
        if hasattr(self.DialogContainer, "getControl"):
            ep_ctrl = self.DialogContainer.getControl("EndpointToggleBtn")
            if ep_ctrl:
                ep_ctrl.addActionListener(self)
                ep_ctrl.setActionCommand("ToggleEndpoint_OnClick")
        self.OllamaStatus = self.EndpointToggleBtn

        # Collapsible Drawer (OllamaUrlInput): Collapsed by default
        self.drawer_expanded = False
        url_row_y = 218

        self.OllamaUrlInput = self.DialogModel.createInstance(
            "com.sun.star.awt.UnoControlEditModel"
        )
        self.OllamaUrlInput.Name = "OllamaUrlInput"
        self.OllamaUrlInput.TabIndex = 5
        self.OllamaUrlInput.PositionX = pad
        self.OllamaUrlInput.PositionY = url_row_y
        self.OllamaUrlInput.Width = usable_w
        self.OllamaUrlInput.Height = 14
        self.OllamaUrlInput.MultiLine = False
        self.OllamaUrlInput.VerticalAlign = 1
        self.OllamaUrlInput.ReadOnly = False
        self.OllamaUrlInput.Enabled = True
        saved_ollama = getattr(self.settings, "ollamaUrl", "http://localhost:11434") if self.settings else "http://localhost:11434"
        self.OllamaUrlInput.Text = saved_ollama or "http://localhost:11434"
        if hasattr(self.OllamaUrlInput, "HelpText"):
            self.OllamaUrlInput.HelpText = "Ollama Server Endpoint (e.g. http://localhost:11434)"
        if hasattr(self.OllamaUrlInput, "TextColor"):
            self.OllamaUrlInput.TextColor = 0xFFFFFF
        self.DialogModel.insertByName("OllamaUrlInput", self.OllamaUrlInput)
        self.OllamaInput = self.OllamaUrlInput

        if hasattr(self.DialogContainer, "getControl"):
            url_ctrl = self.DialogContainer.getControl("OllamaUrlInput")
            if url_ctrl:
                if hasattr(url_ctrl, "setEditable"):
                    url_ctrl.setEditable(True)
                if hasattr(url_ctrl, "addFocusListener"):
                    url_ctrl.addFocusListener(self)
                if hasattr(url_ctrl, "addKeyListener"):
                    url_ctrl.addKeyListener(self)
                if hasattr(url_ctrl, "addTextListener"):
                    url_ctrl.addTextListener(self)
                if hasattr(url_ctrl, "setVisible"):
                    url_ctrl.setVisible(False)

        # ===========================================================
        # 6. ROW 6 — TOOLS TOGGLE & SUBMIT (Y = 219 + shift, H = 14)
        # ===========================================================
        half_w = (usable_w - 4) // 2

        self.ToolsToggle = self.DialogModel.createInstance(
            "com.sun.star.awt.UnoControlButtonModel"
        )
        self.ToolsToggle.Name = "ToolsToggle"
        self.ToolsToggle.TabIndex = 6
        self.ToolsToggle.PositionX = pad
        self.ToolsToggle.PositionY = 219
        self.ToolsToggle.Width = half_w
        self.ToolsToggle.Height = 14
        self.ToolsToggle.Label = "● Tools: OFF"
        self.DialogModel.insertByName("ToolsToggle", self.ToolsToggle)
        if hasattr(self.DialogContainer, "getControl"):
            ctrl = self.DialogContainer.getControl("ToolsToggle")
            if ctrl:
                ctrl.addActionListener(self)
                ctrl.setActionCommand("ToolsToggle_OnClick")

        self.Submit = self.DialogModel.createInstance(
            "com.sun.star.awt.UnoControlButtonModel"
        )
        self.Submit.Name = "Submit"
        self.Submit.TabIndex = 7
        self.Submit.PositionX = pad + half_w + 4
        self.Submit.PositionY = 219
        self.Submit.Width = half_w
        self.Submit.Height = 14
        self.Submit.Label = "Submit"
        self.Submit.DefaultButton = False
        self.DialogModel.insertByName("Submit", self.Submit)
        if hasattr(self.DialogContainer, "getControl"):
            ctrl = self.DialogContainer.getControl("Submit")
            if ctrl:
                ctrl.addActionListener(self)
                ctrl.setActionCommand("Submit_OnClick")

        # ===========================================================
        # 7. ROW 7 — 3-COLUMN SCOPE PILL BAR (Y = 237 + shift, H = 14)
        # ===========================================================
        third_w = (usable_w - 4) // 3

        self.SelectedTextOption = self.DialogModel.createInstance(
            "com.sun.star.awt.UnoControlButtonModel"
        )
        self.SelectedTextOption.Name = "SelectedTextOption"
        self.SelectedTextOption.TabIndex = 8
        self.SelectedTextOption.PositionX = pad
        self.SelectedTextOption.PositionY = 237
        self.SelectedTextOption.Width = third_w
        self.SelectedTextOption.Height = 14
        self.SelectedTextOption.Label = "Selected"
        self.SelectedTextOption.State = False
        self.DialogModel.insertByName("SelectedTextOption", self.SelectedTextOption)
        if hasattr(self.DialogContainer, "getControl"):
            ctrl = self.DialogContainer.getControl("SelectedTextOption")
            if ctrl:
                ctrl.addActionListener(self)
                ctrl.setActionCommand("SelectedText_OnClick")

        self.EntireDocumentOption = self.DialogModel.createInstance(
            "com.sun.star.awt.UnoControlButtonModel"
        )
        self.EntireDocumentOption.Name = "EntireDocumentOption"
        self.EntireDocumentOption.TabIndex = 9
        self.EntireDocumentOption.PositionX = pad + third_w + 2
        self.EntireDocumentOption.PositionY = 237
        self.EntireDocumentOption.Width = third_w
        self.EntireDocumentOption.Height = 14
        self.EntireDocumentOption.Label = "● Entire Doc"
        self.EntireDocumentOption.State = True
        self.DialogModel.insertByName("EntireDocumentOption", self.EntireDocumentOption)
        if hasattr(self.DialogContainer, "getControl"):
            ctrl = self.DialogContainer.getControl("EntireDocumentOption")
            if ctrl:
                ctrl.addActionListener(self)
                ctrl.setActionCommand("EntireDoc_OnClick")

        # Unified Pill Bar: SmartRagCheckbox (UnoControlCheckBoxModel compatibility)
        self.SmartRagCheckbox = self.DialogModel.createInstance(
            "com.sun.star.awt.UnoControlButtonModel"
        )
        self.SmartRagCheckbox.Name = "SmartRagCheckbox"
        self.SmartRagCheckbox.TabIndex = 10
        self.SmartRagCheckbox.PositionX = pad + (third_w + 2) * 2
        self.SmartRagCheckbox.PositionY = 237
        self.SmartRagCheckbox.Width = usable_w - (third_w + 2) * 2
        self.SmartRagCheckbox.Height = 14
        self.SmartRagCheckbox.Label = "Smart RAG"
        self.SmartRagCheckbox.State = 0
        self.DialogModel.insertByName("SmartRagCheckbox", self.SmartRagCheckbox)
        if hasattr(self.DialogContainer, "getControl"):
            ctrl = self.DialogContainer.getControl("SmartRagCheckbox")
            if ctrl:
                ctrl.addActionListener(self)
                ctrl.setActionCommand("SmartRag_OnClick")
        self.SmartRagOption = self.SmartRagCheckbox

        # ===========================================================
        # 8. ROW 8 — FULL-WIDTH PERSONA DROPDOWN (Y = 255 + shift, H = 14)
        # ===========================================================
        self.DnaCombo = self.DialogModel.createInstance(
            "com.sun.star.awt.UnoControlComboBoxModel"
        )
        self.DnaCombo.Name = "DnaCombo"
        self.DnaCombo.TabIndex = 11
        self.DnaCombo.PositionX = pad
        self.DnaCombo.PositionY = 255
        self.DnaCombo.Width = usable_w
        self.DnaCombo.Height = 14
        self.DnaCombo.Dropdown = True
        persona_blueprints = (
            "Default Assistant",
            "Spreadsheet Architect",
            "Technical Editor",
            "Creative Copywriter",
            "Corporate Executive",
            "Legal Analyst"
        )
        self.DnaCombo.StringItemList = persona_blueprints
        saved_persona = getattr(self.settings, "savedPersona", persona_blueprints[0])
        self.DnaCombo.Text = saved_persona if saved_persona in persona_blueprints else persona_blueprints[0]
        self.DialogModel.insertByName("DnaCombo", self.DnaCombo)
        self.PersonaSelect = self.DnaCombo

        # ===========================================================
        # 9. ROW 9 — STOP / KILL MODEL & SAVE PROMPT (Y = 273 + shift, H = 14)
        # ===========================================================
        self.StopBtn = self.DialogModel.createInstance(
            "com.sun.star.awt.UnoControlButtonModel"
        )
        self.StopBtn.Name = "StopBtn"
        self.StopBtn.TabIndex = 12
        self.StopBtn.PositionX = pad
        self.StopBtn.PositionY = 273
        self.StopBtn.Width = half_w
        self.StopBtn.Height = 14
        self.StopBtn.Label = "⏹ Stop / Kill Model"
        self.DialogModel.insertByName("StopBtn", self.StopBtn)
        if hasattr(self.DialogContainer, "getControl"):
            ctrl = self.DialogContainer.getControl("StopBtn")
            if ctrl:
                ctrl.addActionListener(self)
                ctrl.setActionCommand("Stop_OnClick")
        self.KillModelBtn = self.StopBtn

        self.SavePrompt = self.DialogModel.createInstance(
            "com.sun.star.awt.UnoControlButtonModel"
        )
        self.SavePrompt.Name = "SavePrompt"
        self.SavePrompt.TabIndex = 13
        self.SavePrompt.PositionX = pad + half_w + 4
        self.SavePrompt.PositionY = 273
        self.SavePrompt.Width = half_w
        self.SavePrompt.Height = 14
        self.SavePrompt.Label = "Save Prompt"
        self.DialogModel.insertByName("SavePrompt", self.SavePrompt)
        if hasattr(self.DialogContainer, "getControl"):
            ctrl = self.DialogContainer.getControl("SavePrompt")
            if ctrl:
                ctrl.addActionListener(self)
                ctrl.setActionCommand("SavePrompt_OnClick")

        # ===========================================================
        # 10. ROW 10 — FOOTER STATUS LINE (Y = 291 + shift, H = 12)
        # ===========================================================
        self.StatusText = self.DialogModel.createInstance(
            "com.sun.star.awt.UnoControlFixedTextModel"
        )
        self.StatusText.Name = "StatusText"
        self.StatusText.PositionX = pad
        self.StatusText.PositionY = 291
        self.StatusText.Width = usable_w
        self.StatusText.Height = 12
        self.StatusText.Label = tr("engine_online", self.lang)
        self.DialogModel.insertByName("StatusText", self.StatusText)

        # Initialize live context counter
        try:
            self.update_token_counter()
        except Exception:
            pass

        # Asynchronously ping & auto-detect Ollama on sidebar startup
        try:
            threading.Thread(
                target=self._ping_and_refresh_worker,
                args=(self.OllamaUrlInput.Text,),
                daemon=True
            ).start()
        except Exception:
            pass

        # Window listener
        if hasattr(self.DialogContainer, "addWindowListener"):
            self.DialogContainer.addWindowListener(self)


    # -----------------------------------------------------------
    # Neon / Rainbow Status Bar Controller
    # -----------------------------------------------------------
    def start_neon_pulse(self):
        """Activates smooth neon/rainbow pulse animation on the horizontal status bar."""
        if getattr(self, "_neon_active", False):
            return
        self._neon_active = True
        threading.Thread(target=self._animate_neon_pulse, daemon=True).start()

    def stop_neon_pulse(self):
        """Restores horizontal neon status bar to subtle idle accent state."""
        self._neon_active = False
        self._reset_neon_idle()

    def set_neon_state(self, active: bool):
        """Sets the active/idle state of the neon status bar."""
        if active:
            self.start_neon_pulse()
        else:
            self.stop_neon_pulse()

    def _reset_neon_idle(self):
        """Resets the status bar to its subtle idle accent line state (crisp white line in dark mode)."""
        try:
            bar = getattr(self, "StatusBar", None) or getattr(self, "NeonStatusBar", None)
            if bar and hasattr(bar, "ProgressValue"):
                bar.ProgressValue = 0
            if hasattr(self, "DialogContainer") and self.DialogContainer and hasattr(self.DialogContainer, "getControl"):
                ctrl = self.DialogContainer.getControl("StatusBar")
                if not ctrl:
                    ctrl = self.DialogContainer.getControl("NeonStatusBar")
                if ctrl and hasattr(ctrl, "setValue"):
                    ctrl.setValue(0)
        except Exception:
            pass

    def _animate_neon_pulse(self):
        """Smooth animation loop for background thinking / execution using native OS theme."""
        step = 0
        while getattr(self, "_neon_active", False):
            try:
                val = int(50 + 45 * math.sin(step * 0.35))
                bar = getattr(self, "StatusBar", None) or getattr(self, "NeonStatusBar", None)
                if bar and hasattr(bar, "ProgressValue"):
                    bar.ProgressValue = val
                if hasattr(self, "DialogContainer") and self.DialogContainer and hasattr(self.DialogContainer, "getControl"):
                    ctrl = self.DialogContainer.getControl("StatusBar")
                    if not ctrl:
                        ctrl = self.DialogContainer.getControl("NeonStatusBar")
                    if ctrl and hasattr(ctrl, "setValue"):
                        ctrl.setValue(val)
            except Exception:
                pass
            step += 1
            # Fast responsive polling check to immediately freeze on static frame
            for _ in range(8):
                if not getattr(self, "_neon_active", False):
                    break
                time.sleep(0.01)

        self._reset_neon_idle()

    # -----------------------------------------------------------
    # Mouse events (Passive stubs - no focus fighting)
    # -----------------------------------------------------------
    def mousePressed(self, oMouseEvent):
        pass

    def mouseReleased(self, oMouseEvent):
        pass

    def mouseEntered(self, oMouseEvent):
        pass

    def mouseExited(self, oMouseEvent):
        pass

    # -----------------------------------------------------------
    # Focus events
    # -----------------------------------------------------------
    def focusGained(self, oFocusEvent):
        try:
            self._prompt_has_focus = True
        except Exception:
            pass

    def focusLost(self, oFocusEvent):
        try:
            self._prompt_has_focus = False
            source = getattr(oFocusEvent, "Source", None)
            source_model = getattr(source, "Model", None) or (source.getModel() if hasattr(source, "getModel") else None)
            source_name = getattr(source_model, "Name", "") if source_model else (getattr(source, "name", "") or "")

            if source_name == "OllamaUrlInput" or source == getattr(self, "OllamaUrlInput", None):
                if source and hasattr(source, "getText"):
                    new_url = source.getText().strip()
                    self.ping_and_refresh_ollama(new_url)
        except Exception:
            pass

    # -----------------------------------------------------------
    # Key events (Enter to submit without Shift)
    # -----------------------------------------------------------
    def keyPressed(self, oKeyEvent):
        try:
            # RETURN key code is 1280 in UNO (com.sun.star.awt.Key.RETURN)
            # Shift modifier mask is 1 (com.sun.star.awt.KeyModifier.SHIFT)
            key_code = getattr(oKeyEvent, "KeyCode", None)
            key_char = getattr(oKeyEvent, "KeyChar", "")
            is_return = (key_code == 1280) or (key_char in ("\r", "\n"))
            is_shift = bool(getattr(oKeyEvent, "Modifiers", 0) & 1)

            source = getattr(oKeyEvent, "Source", None)
            source_model = getattr(source, "Model", None) or (source.getModel() if hasattr(source, "getModel") else None)
            source_name = getattr(source_model, "Name", "") if source_model else (getattr(source, "name", "") or "")

            # Enter pressed on OllamaUrlInput triggers live ping & refresh
            if source_name == "OllamaUrlInput" or source == getattr(self, "OllamaUrlInput", None):
                if is_return:
                    if hasattr(self, "_url_debounce_timer") and self._url_debounce_timer:
                        try:
                            self._url_debounce_timer.cancel()
                        except Exception:
                            pass
                    if source and hasattr(source, "getText"):
                        self.ping_and_refresh_ollama(source.getText().strip())
                return

            # If PLACEHOLDER_TEXT is somehow present (e.g. from legacy or test mock), strip it cleanly
            if hasattr(self, "DialogContainer") and self.DialogContainer and hasattr(self.DialogContainer, "getControl"):
                ctrl = self.DialogContainer.getControl("Prompt")
                if ctrl and hasattr(ctrl, "getText"):
                    current_txt = ctrl.getText()
                    if self.PLACEHOLDER_TEXT in current_txt and not is_return:
                        new_txt = current_txt.replace(self.PLACEHOLDER_TEXT, "")
                        ctrl.setText(new_txt)
                        try:
                            from com.sun.star.awt import Selection
                            sel = Selection(len(new_txt), len(new_txt))
                        except Exception:
                            try:
                                import uno
                                sel = uno.createUnoStruct("com.sun.star.awt.Selection")
                                sel.Min = len(new_txt)
                                sel.Max = len(new_txt)
                            except Exception:
                                sel = None
                        if sel is not None and hasattr(ctrl, "setSelection"):
                            try:
                                ctrl.setSelection(sel)
                            except Exception:
                                pass

            # Enter key triggers submission
            if is_return and not is_shift:
                if hasattr(self, "Submit_OnClick"):
                    self.Submit_OnClick()
        except Exception as ex:
            print(f"[Aethel KeyListener] Notice: {ex}")

    def keyReleased(self, oKeyEvent):
        try:
            source = getattr(oKeyEvent, "Source", None)
            source_model = getattr(source, "Model", None) or (source.getModel() if hasattr(source, "getModel") else None)
            source_name = getattr(source_model, "Name", "") if source_model else (getattr(source, "name", "") or "")

            if source_name == "OllamaUrlInput" or source == getattr(self, "OllamaUrlInput", None):
                return

            if hasattr(self, "DialogContainer") and self.DialogContainer and hasattr(self.DialogContainer, "getControl"):
                ctrl = self.DialogContainer.getControl("Prompt")
                if ctrl and hasattr(ctrl, "getText"):
                    txt = ctrl.getText()
                    # Smart text trigger: if input text contains "press enter", trigger submit automatically
                    if "press enter" in txt.lower():
                        cleaned = re.sub(r"(?i)\bpress\s+enter\b", "", txt).strip()
                        ctrl.setText(cleaned)
                        if hasattr(self, "Submit_OnClick"):
                            self.Submit_OnClick()

            self.update_token_counter()
        except Exception:
            pass

    # -----------------------------------------------------------
    # Text events (Debounced auto-detection on URL paste/edit)
    # -----------------------------------------------------------
    def textChanged(self, aTextEvent):
        try:
            source = getattr(aTextEvent, "Source", None)
            source_model = getattr(source, "Model", None) or (source.getModel() if hasattr(source, "getModel") else None)
            source_name = getattr(source_model, "Name", "") if source_model else (getattr(source, "name", "") or "")

            if source_name == "OllamaUrlInput" or source == getattr(self, "OllamaUrlInput", None):
                raw_url = ""
                if source and hasattr(source, "getText"):
                    raw_url = source.getText().strip()
                elif hasattr(self, "OllamaUrlInput") and hasattr(self.OllamaUrlInput, "Text"):
                    raw_url = str(self.OllamaUrlInput.Text or "").strip()

                if raw_url and re.match(r"^https?://[a-zA-Z0-9\.\-_]+(?::\d+)?(?:/.*)?$", raw_url, re.IGNORECASE):
                    if hasattr(self, "_url_debounce_timer") and self._url_debounce_timer:
                        try:
                            self._url_debounce_timer.cancel()
                        except Exception:
                            pass
                    self._url_debounce_timer = threading.Timer(0.6, self._on_url_debounced, args=[raw_url])
                    self._url_debounce_timer.daemon = True
                    self._url_debounce_timer.start()
        except Exception as ex:
            print(f"[Aethel TextListener] Notice: {ex}")

    def _on_url_debounced(self, valid_url: str):
        try:
            active = getattr(self.client_bridge, "ollama_url", "")
            if valid_url.rstrip("/") != active.rstrip("/"):
                print(f"[Aethel URL Auto-Detect] Valid URL pasted/typed: {valid_url}")
                self.ping_and_refresh_ollama(valid_url)
        except Exception as ex:
            print(f"[Aethel URL Auto-Detect] Error: {ex}")

    def disposing(self, oEvent):
        """Clean shutdown handler for UNO listener interfaces."""
        self.stop_neon_pulse()

    def adjustmentValueChanged(self, aEvent):
        """UNO XAdjustmentListener callback when user drags or clicks the ContextSlider."""
        try:
            val = getattr(aEvent, "Value", None)
            if val is None and hasattr(self, "ContextSlider"):
                val = getattr(self.ContextSlider, "ScrollValue", 4)
            if val is not None:
                self.on_context_slider_change(int(val))
        except Exception:
            pass

    def on_context_slider_change(self, val: int):
        """Updates internal max_context_tokens budget and refreshes live label."""
        val = max(1, min(32, int(val)))
        self.max_context_k = val
        self.max_context_tokens = val * 1024
        label_text = f"Max Context: {val}k tokens"
        if hasattr(self, "ContextTokenLabel") and self.ContextTokenLabel:
            self.ContextTokenLabel.Label = label_text
        dlg_view = getattr(self, "dialog", None) or getattr(self, "DialogContainer", None)
        if dlg_view and hasattr(dlg_view, "getControl"):
            lbl_ctrl = dlg_view.getControl("ContextTokenLabel")
            if lbl_ctrl and hasattr(lbl_ctrl, "setText"):
                lbl_ctrl.setText(label_text)

    def _lock_chat_stream_readonly(self):
        """
        Locks the ChatStream peer control back to read-only once after streaming completes
        and ensures the viewport is anchored at the bottom.
        """
        def _do_lock():
            try:
                dlg = getattr(self, "dialog", None) or getattr(self, "DialogContainer", None)
                ctrl = None
                if dlg and hasattr(dlg, "getControl"):
                    try:
                        ctrl = dlg.getControl("ChatStream")
                    except Exception:
                        ctrl = None
                if ctrl:
                    if hasattr(ctrl, "setEditable"):
                        try:
                            ctrl.setEditable(False)
                        except Exception:
                            pass
                    live_text = ctrl.getText() if hasattr(ctrl, "getText") else ""
                    live_str = live_text or ""
                    end_pos = len(live_str) + live_str.count("\n") + 1024
                    self._scroll_chat_stream_to_end(end_pos)
            except Exception:
                pass

        try:
            import uno
            if hasattr(uno, "invoke"):
                uno.invoke(_do_lock, "__call__", ())
            else:
                _do_lock()
        except Exception:
            _do_lock()

    def append_chunk_to_chat_stream(self, chunk: str):
        """
        Appends streaming token delta directly to ChatStream without resetting scroll viewport.
        Keeps ctrl.setEditable(True) during streaming to eliminate the Line 0 viewport strobe flash.
        ChatStream is locked back to ReadOnly at the end of the response via _lock_chat_stream_readonly().
        """
        if not hasattr(self, "ChatStream") or not self.ChatStream or not chunk:
            return

        def _do_append():
            nonlocal chunk
            dlg = getattr(self, "dialog", None) or getattr(self, "DialogContainer", None)
            ctrl = None
            if dlg and hasattr(dlg, "getControl"):
                try:
                    ctrl = dlg.getControl("ChatStream")
                except Exception:
                    ctrl = None

            cur_text = ""
            if ctrl and hasattr(ctrl, "getText"):
                try:
                    cur_text = ctrl.getText() or ""
                except Exception:
                    cur_text = ""
            if not cur_text and hasattr(self, "ChatStream"):
                cur_text = getattr(self.ChatStream, "Text", "") or ""

            # Guarantee double newline before [AETHEL] so it never glues onto user message
            if "[AETHEL]" in chunk:
                if cur_text and not cur_text.endswith("\n\n"):
                    if cur_text.endswith("\n"):
                        chunk = "\n" + chunk
                    else:
                        chunk = "\n\n" + chunk

            if ctrl and hasattr(ctrl, "insertText"):
                try:
                    if hasattr(ctrl, "isEditable"):
                        if not ctrl.isEditable() and hasattr(ctrl, "setEditable"):
                            try:
                                ctrl.setEditable(True)
                            except Exception:
                                pass
                    elif hasattr(ctrl, "setEditable"):
                        try:
                            ctrl.setEditable(True)
                        except Exception:
                            pass

                    # Accurate end position accounting for Windows \r\n byte expansion and clamping
                    live_text = ctrl.getText() if hasattr(ctrl, "getText") else cur_text
                    live_str = live_text or ""
                    end_pos = len(live_str) + live_str.count("\n") + 1024

                    sel = None
                    try:
                        from com.sun.star.awt import Selection
                        sel = Selection(end_pos, end_pos)
                    except Exception:
                        try:
                            import uno
                            sel = uno.createUnoStruct("com.sun.star.awt.Selection")
                            sel.Min = end_pos
                            sel.Max = end_pos
                        except Exception:
                            pass

                    if sel is not None:
                        ctrl.insertText(sel, chunk)
                        self._scroll_chat_stream_to_end(end_pos)
                        # In-place append succeeded without resetting scroll viewport!
                        # Do NOT touch self.ChatStream.Text or ctrl.setText()!
                        return
                except Exception:
                    pass

            # Fallback path if insertText is completely unsupported
            try:
                new_text = cur_text + chunk
                self.ChatStream.Text = new_text
                if ctrl and hasattr(ctrl, "setText"):
                    ctrl.setText(new_text)
                self._scroll_chat_stream_to_end(len(new_text))
            except Exception:
                pass

        try:
            import uno
            if hasattr(uno, "invoke"):
                uno.invoke(_do_append, "__call__", ())
            else:
                _do_append()
        except Exception:
            _do_append()

    # -----------------------------------------------------------
    # Clean Prompt Content Helper (Strict Placeholder Segregation)
    # -----------------------------------------------------------
    def get_clean_prompt(self) -> str:
        """Extracts user prompt strictly without placeholder text or voice triggers."""
        if not hasattr(self, "DialogContainer") or not self.DialogContainer:
            return ""
        if not hasattr(self.DialogContainer, "getControl"):
            return ""
        ctrl = self.DialogContainer.getControl("Prompt")
        if not ctrl or not hasattr(ctrl, "getText"):
            return ""
        txt = ctrl.getText()
        if txt.strip() == self.PLACEHOLDER_TEXT:
            return ""
        cleaned = txt.replace(self.PLACEHOLDER_TEXT, "").strip()
        cleaned = re.sub(r"(?i)\bpress\s+enter\b", "", cleaned).strip()
        return cleaned

    def Stop_OnClick(self):
        """Emergency Stop / Kill Model: Aborts network requests, freezes animation, resets UI."""
        self.stop_neon_pulse()
        if hasattr(self, "_cancel_event"):
            self._cancel_event.set()
        if hasattr(self, "client_bridge") and hasattr(self.client_bridge, "abort_active_request"):
            self.client_bridge.abort_active_request()
        try:
            if hasattr(self, "Submit"):
                self.Submit.Enabled = True
        except Exception:
            pass
        if hasattr(self, "append_to_chat_stream"):
            self.append_to_chat_stream("SYSTEM", "⏹ Model execution stopped / aborted by user.")
        self.set_status_text("Execution stopped by user.")

    def SavePrompt_OnClick(self):
        """Persists prompt content from the input box and updates footer status."""
        try:
            prompt = self.get_clean_prompt()
            if not prompt and hasattr(self, "DialogContainer") and self.DialogContainer and hasattr(self.DialogContainer, "getControl"):
                p_ctrl = self.DialogContainer.getControl("Prompt")
                if p_ctrl and hasattr(p_ctrl, "getText"):
                    t = p_ctrl.getText().strip()
                    if t != getattr(self, "PLACEHOLDER_TEXT", "Ask me anything..."):
                        prompt = t
            if hasattr(self, "settings") and self.settings and hasattr(self.settings, "savePrompt"):
                self.settings.savePrompt(prompt)
            self.set_status_text("Prompt saved.")
        except Exception as e:
            print(f"[Aethel SavePrompt] Notice: {e}")

    # -----------------------------------------------------------
    # Action events
    # -----------------------------------------------------------
    def actionPerformed(self, oActionEvent):
        cmd = oActionEvent.ActionCommand
        if cmd == "Submit_OnClick":
            self.Submit_OnClick()
        elif cmd == "SavePrompt_OnClick":
            self.SavePrompt_OnClick()
        elif cmd == "ToolsToggle_OnClick":
            if hasattr(self, "ToolsToggle_OnClick"):
                self.ToolsToggle_OnClick()
        elif cmd == "Mic_OnClick":
            if hasattr(self, "Mic_OnClick"):
                self.Mic_OnClick()
        elif cmd == "ClearBrain_OnClick":
            if hasattr(self, "ClearBrain_OnClick"):
                self.ClearBrain_OnClick()
        elif cmd in ("Stop_OnClick", "KillModel_OnClick"):
            if hasattr(self, "Stop_OnClick"):
                self.Stop_OnClick()
        elif cmd == "ToggleEndpoint_OnClick":
            self.toggle_endpoint_drawer()
        elif cmd == "SelectedText_OnClick":
            self.SelectedText_OnClick()
        elif cmd == "EntireDoc_OnClick":
            self.EntireDoc_OnClick()
        elif cmd == "SmartRag_OnClick":
            self.SmartRag_OnClick()

    # -----------------------------------------------------------
    # Collapsible Endpoint Drawer & Dynamic Height Controller
    # -----------------------------------------------------------
    def toggle_endpoint_drawer(self):
        """Toggles visibility of the Ollama URL input drawer and dynamically shifts lower controls."""
        self.drawer_expanded = not getattr(self, "drawer_expanded", False)
        self.update_drawer_layout()

    def set_status_text(self, msg: str):
        """Thread-safe assignment of status strictly to the footer StatusText control, NEVER inside ChatStream."""
        try:
            if hasattr(self, "StatusText") and self.StatusText is not None:
                if hasattr(self.StatusText, "Label"):
                    self.StatusText.Label = msg
                if hasattr(self.StatusText, "setPropertyValue"):
                    try:
                        self.StatusText.setPropertyValue("Label", msg)
                    except Exception:
                        pass
            dlg_view = getattr(self, "dialog", None) or getattr(self, "DialogContainer", None)
            if dlg_view and hasattr(dlg_view, "getControl"):
                c = dlg_view.getControl("StatusText")
                if c:
                    if hasattr(c, "setText"):
                        c.setText(msg)
                    elif hasattr(c, "setLabel"):
                        c.setLabel(msg)
        except Exception as ex:
            print(f"[Aethel Status] Notice: {ex}")

    def _scroll_chat_stream_to_end(self, text_len: int = -1):
        """Auto-scrolls the ChatStream peer control to the bottom."""
        try:
            dlg_view = getattr(self, "dialog", None) or getattr(self, "DialogContainer", None)
            if dlg_view and hasattr(dlg_view, "getControl"):
                ctrl = dlg_view.getControl("ChatStream")
                if ctrl:
                    if text_len is None or text_len < 0:
                        t = ctrl.getText() if hasattr(ctrl, "getText") else ""
                        t_str = t or ""
                        text_len = len(t_str) + t_str.count("\n") + 1024
                    sel = None
                    try:
                        from com.sun.star.awt import Selection
                        sel = Selection(text_len, text_len)
                    except Exception:
                        try:
                            sel = uno.createUnoStruct("com.sun.star.awt.Selection")
                            sel.Min = text_len
                            sel.Max = text_len
                        except Exception:
                            sel = None
                    if sel is not None and hasattr(ctrl, "setSelection"):
                        try:
                            ctrl.setSelection(sel)
                        except Exception:
                            pass
        except Exception:
            pass

    def append_to_chat_stream(self, sender: str, message: str):
        """
        Appends formatted conversational turns and inline interactive action logs
        directly into the top scrollable ChatStream container and auto-scrolls to the bottom.
        100% instant (0 delay) for [YOU] inputs, [SYSTEM] action logs, and tool completions.
        Prefers in-place insertText(setEditable=True) when control is live to prevent scroll flashing.
        """
        if not hasattr(self, "ChatStream") or not self.ChatStream:
            return
        clean_msg = message.strip()
        if not clean_msg:
            return

        def _do_append():
            dlg = getattr(self, "dialog", None) or getattr(self, "DialogContainer", None)
            ctrl = None
            if dlg and hasattr(dlg, "getControl"):
                try:
                    ctrl = dlg.getControl("ChatStream")
                except Exception:
                    ctrl = None

            cur_text = ""
            if ctrl and hasattr(ctrl, "getText"):
                try:
                    cur_text = ctrl.getText() or ""
                except Exception:
                    cur_text = ""
            if not cur_text and hasattr(self, "ChatStream"):
                cur_text = getattr(self.ChatStream, "Text", "") or ""

            prefix = ""
            if cur_text and not cur_text.endswith("\n\n"):
                prefix = "\n" if cur_text.endswith("\n") else "\n\n"
            entry = f"{prefix}[{sender}]\n{clean_msg}\n\n"

            if ctrl and hasattr(ctrl, "insertText"):
                was_editable = False
                try:
                    if hasattr(ctrl, "setEditable"):
                        try:
                            ctrl.setEditable(True)
                            was_editable = True
                        except Exception:
                            pass

                    live_text = ctrl.getText() if hasattr(ctrl, "getText") else cur_text
                    live_str = live_text or ""
                    end_pos = len(live_str) + live_str.count("\n") + 1024

                    sel = None
                    try:
                        from com.sun.star.awt import Selection
                        sel = Selection(end_pos, end_pos)
                    except Exception:
                        try:
                            import uno
                            sel = uno.createUnoStruct("com.sun.star.awt.Selection")
                            sel.Min = end_pos
                            sel.Max = end_pos
                        except Exception:
                            pass

                    if sel is not None:
                        ctrl.insertText(sel, entry)
                        # In unit test mock environments, keep disconnected MockModel in sync
                        if hasattr(self, "ChatStream") and hasattr(self.ChatStream, "Text"):
                            if "mock" in type(self.ChatStream).__name__.lower():
                                self.ChatStream.Text = cur_text + entry
                        self._scroll_chat_stream_to_end(end_pos)
                        return
                except Exception:
                    pass
                finally:
                    if was_editable and hasattr(ctrl, "setEditable"):
                        try:
                            ctrl.setEditable(False)
                        except Exception:
                            pass

            # Fallback path if insertText is unavailable
            try:
                new_text = cur_text + entry
                try:
                    self.ChatStream.setPropertyValue("Text", new_text)
                except Exception:
                    if hasattr(self.ChatStream, "Text"):
                        self.ChatStream.Text = new_text

                if ctrl and hasattr(ctrl, "setText"):
                    try:
                        ctrl.setText(new_text)
                    except Exception:
                        pass

                self._scroll_chat_stream_to_end(len(new_text))
            except Exception as ex:
                print(f"[Aethel ChatStream] Notice: {ex}")

        try:
            import uno
            if hasattr(uno, "invoke"):
                uno.invoke(_do_append, "__call__", ())
            else:
                _do_append()
        except Exception:
            _do_append()

    def stream_append_to_chat(self, sender: str, text: str):
        """
        Appends conversational replies to ChatStream with a smooth, responsive
        live typing effect (1 word / ~5-7 chars every 0.09s) using incremental
        ctrl.insertText(Selection(end, end), chunk) to eliminate scroll-jumping/flashing.
        Skips typewriter delay in headless or unit test environments, or when Tools: ON is active.
        Aborts immediately if user clicks the Stop button (_cancel_event is set).
        """
        if not hasattr(self, "ChatStream") or not self.ChatStream:
            return

        raw_text = (text or "").strip()
        if not raw_text:
            return

        header = f"[{sender}]\n"

        # Locate live VCL dialog control for ChatStream
        dlg = getattr(self, "dialog", None) or getattr(self, "DialogContainer", None)
        ctrl = None
        if dlg and hasattr(dlg, "getControl"):
            try:
                ctrl = dlg.getControl("ChatStream")
            except Exception:
                ctrl = None

        # Determine current text
        curr = ""
        if hasattr(self, "ChatStream") and self.ChatStream:
            curr = getattr(self.ChatStream, "Text", "") or ""
        if not curr and ctrl and hasattr(ctrl, "getText"):
            try:
                curr = ctrl.getText() or ""
            except Exception:
                pass
        base_text = curr + header

        # Helper to create Selection struct
        def _make_selection(pos: int):
            try:
                from com.sun.star.awt import Selection
                return Selection(pos, pos)
            except Exception:
                try:
                    sel = uno.createUnoStruct("com.sun.star.awt.Selection")
                    sel.Min = pos
                    sel.Max = pos
                    return sel
                except Exception:
                    return None

        # Check if live control supports incremental insertText
        has_insert_text = bool(ctrl and hasattr(ctrl, "insertText"))
        cur_len = len(curr)

        # Detect whether to skip delay:
        # Typewriter ONLY runs when sender is AETHEL, Tools: OFF is active,
        # and the message is conversational (not a tool execution announcement).
        # [YOU], [SYSTEM], and Tools: ON actions must always be 100% instant (0 delay).
        is_tool_announcement = False
        lower_txt = raw_text.lower()
        if (
            "applying document update" in lower_txt
            or "executing requested document" in lower_txt
            or "executing action" in lower_txt
            or "action skipped" in lower_txt
            or (len(raw_text.split()) < 12 and any(k in lower_txt for k in ("action", "tool", "document update", "table", "layout")))
        ):
            is_tool_announcement = True

        tools_on = bool(getattr(self, "tools_enabled", False))

        is_conversational_aethel = (
            sender == "AETHEL"
            and not is_tool_announcement
        )

        skip_delay = False
        if not is_conversational_aethel:
            skip_delay = True
        elif getattr(self, "_disable_typewriter_delay", False):
            skip_delay = True
        elif os.environ.get("AETHEL_HEADLESS") == "1" or "unittest" in sys.modules or "test" in sys.argv[0].lower():
            skip_delay = True
        elif dlg and hasattr(dlg, "getPeer"):
            try:
                peer = dlg.getPeer()
                if peer is None:
                    skip_delay = True
            except Exception:
                skip_delay = True
        else:
            skip_delay = True

        if skip_delay:
            full_entry = base_text + raw_text + "\n\n"
            try:
                self.ChatStream.setPropertyValue("Text", full_entry)
            except Exception:
                if hasattr(self.ChatStream, "Text"):
                    self.ChatStream.Text = full_entry
            if ctrl and hasattr(ctrl, "setText"):
                try:
                    ctrl.setText(full_entry)
                except Exception:
                    pass
            self._scroll_chat_stream_to_end(len(full_entry))
            return


        # 1. First reveal the header
        if has_insert_text:
            live_text = ctrl.getText() if hasattr(ctrl, "getText") else curr
            live_str = live_text or ""
            end_pos = len(live_str) + live_str.count("\n") + 1024
            sel = _make_selection(end_pos)
            if sel is not None:
                was_editable = False
                try:
                    if hasattr(ctrl, "setEditable"):
                        ctrl.setEditable(True)
                        was_editable = True
                    ctrl.insertText(sel, header)
                    self._scroll_chat_stream_to_end(end_pos)
                except Exception:
                    has_insert_text = False
                finally:
                    if was_editable and hasattr(ctrl, "setEditable"):
                        try:
                            ctrl.setEditable(False)
                        except Exception:
                            pass

        if not has_insert_text:
            try:
                self.ChatStream.setPropertyValue("Text", base_text)
            except Exception:
                if hasattr(self.ChatStream, "Text"):
                    self.ChatStream.Text = base_text
            if ctrl and hasattr(ctrl, "setText"):
                try:
                    ctrl.setText(base_text)
                except Exception:
                    pass
            self._scroll_chat_stream_to_end(len(base_text))

        # 2. Reveal text in small natural chunks (~5-7 chars or 1 word + trailing space)
        idx = 0
        n = len(raw_text)
        revealed_prose = ""

        while idx < n:
            if hasattr(self, "_cancel_event") and self._cancel_event.is_set():
                break

            # Find next whitespace or delimiter within a reasonable word window (up to 12 chars)
            next_space = -1
            for pos in range(idx, min(idx + 12, n)):
                if raw_text[pos] in (" ", "\n", "\t"):
                    next_space = pos
                    break

            if next_space != -1 and next_space >= idx:
                next_idx = next_space + 1
            else:
                next_idx = min(idx + 6, n)

            chunk = raw_text[idx:next_idx]
            revealed_prose += chunk
            idx = next_idx

            if has_insert_text:
                live_text = ctrl.getText() if hasattr(ctrl, "getText") else ""
                live_str = live_text or ""
                end_pos = len(live_str) + live_str.count("\n") + 1024
                sel = _make_selection(end_pos)
                if sel is not None:
                    was_editable = False
                    try:
                        if hasattr(ctrl, "setEditable"):
                            ctrl.setEditable(True)
                            was_editable = True
                        ctrl.insertText(sel, chunk)
                        self._scroll_chat_stream_to_end(end_pos)
                    except Exception:
                        has_insert_text = False
                    finally:
                        if was_editable and hasattr(ctrl, "setEditable"):
                            try:
                                ctrl.setEditable(False)
                            except Exception:
                                pass
                else:
                    has_insert_text = False

            if not has_insert_text:
                current_display = base_text + revealed_prose
                if ctrl and hasattr(ctrl, "setText"):
                    try:
                        ctrl.setText(current_display)
                    except Exception:
                        pass
                else:
                    try:
                        self.ChatStream.setPropertyValue("Text", current_display)
                    except Exception:
                        if hasattr(self.ChatStream, "Text"):
                            self.ChatStream.Text = current_display
                self._scroll_chat_stream_to_end(len(current_display))

            time.sleep(0.03 if tools_on else 0.05)

        # 3. Append final spacing
        if has_insert_text:
            live_text = ctrl.getText() if hasattr(ctrl, "getText") else ""
            live_str = live_text or ""
            end_pos = len(live_str) + live_str.count("\n") + 1024
            sel = _make_selection(end_pos)
            if sel is not None:
                try:
                    if hasattr(ctrl, "isEditable"):
                        if not ctrl.isEditable() and hasattr(ctrl, "setEditable"):
                            ctrl.setEditable(True)
                    elif hasattr(ctrl, "setEditable"):
                        ctrl.setEditable(True)
                    ctrl.insertText(sel, "\n\n")
                    self._scroll_chat_stream_to_end(end_pos)
                except Exception:
                    pass
                finally:
                    if hasattr(self, "_lock_chat_stream_readonly"):
                        self._lock_chat_stream_readonly()
                    elif hasattr(ctrl, "setEditable"):
                        try:
                            ctrl.setEditable(False)
                        except Exception:
                            pass

        # 4. Synchronize the underlying model Text ONCE at the end ONLY if fallback mode was used
        # If has_insert_text succeeded, do NOT overwrite self.ChatStream.Text = final_text in live UNO,
        # because ctrl.insertText already updated the model and overwriting .Text jumps the scrollbar back to Line 0!
        is_mock_model = bool(hasattr(self, "ChatStream") and "mock" in type(self.ChatStream).__name__.lower())
        if not has_insert_text or is_mock_model:
            final_text = base_text + revealed_prose + "\n\n"
            try:
                self.ChatStream.setPropertyValue("Text", final_text)
            except Exception:
                if hasattr(self.ChatStream, "Text"):
                    self.ChatStream.Text = final_text
            if ctrl and hasattr(ctrl, "setText"):
                try:
                    ctrl.setText(final_text)
                except Exception:
                    pass
            self._scroll_chat_stream_to_end(len(final_text))

    def _get_peer_scale(self) -> Tuple[float, float]:
        """
        Computes the true runtime Pixel-per-MAU ratio measured from a stable control peer (HeaderIcon)
        or from the dialog container. Returns (scale_x, scale_y).
        """
        dlg_view = getattr(self, "dialog", None) or getattr(self, "DialogContainer", None)
        if dlg_view and hasattr(dlg_view, "getControl"):
            icon_ctrl = dlg_view.getControl("HeaderIcon")
            if icon_ctrl:
                pos = getattr(icon_ctrl, "PosSize", None)
                if not pos and hasattr(icon_ctrl, "getPosSize"):
                    try:
                        pos = icon_ctrl.getPosSize()
                    except Exception:
                        pos = None
                if pos and getattr(pos, "Height", 0) > 0:
                    icon_model_h = getattr(getattr(self, "HeaderIcon", None), "Height", 14)
                    icon_model_w = getattr(getattr(self, "HeaderIcon", None), "Width", 14)
                    if icon_model_h > 0:
                        sy = float(pos.Height) / float(icon_model_h)
                        sx = float(pos.Width) / float(icon_model_w) if (getattr(pos, "Width", 0) > 0 and icon_model_w > 0) else sy
                        if sx > 0.1 and sy > 0.1:
                            return (sx, sy)

        # Fallback to DialogContainer Size vs DialogModel Width
        if dlg_view and hasattr(dlg_view, "Size"):
            w = getattr(dlg_view.Size, "Width", 0)
            h = getattr(dlg_view.Size, "Height", 0)
            model_w = getattr(getattr(self, "DialogModel", None), "Width", 160)
            model_h = getattr(getattr(self, "DialogModel", None), "Height", 308)
            if w > 0 and model_w > 0:
                sx = float(w) / float(model_w)
                sy = (float(h) / float(model_h)) if (h > 0 and model_h > 0) else sx
                if sx > 0.1 and sy > 0.1:
                    return (sx, sy)

        return (1.0, 1.0)

    def _update_control_geometry(self, name: str, mau_x: int, mau_y: int, mau_w: int, mau_h: int):
        """
        Safely sets Map AppFont Unit (MAU) coordinates on the DialogModel property
        and converts to screen pixels before invoking peer setPosSize.
        NEVER passes raw MAUs into peer setPosSize.
        """
        model = getattr(self, name, None)
        if not model and hasattr(self, "DialogModel") and self.DialogModel and hasattr(self.DialogModel, "hasByName") and self.DialogModel.hasByName(name):
            model = self.DialogModel.getByName(name)
        if model:
            if hasattr(model, "PositionX"):
                model.PositionX = int(mau_x)
            if hasattr(model, "PositionY"):
                model.PositionY = int(mau_y)
            if hasattr(model, "Width"):
                model.Width = int(mau_w)
            if hasattr(model, "Height"):
                model.Height = int(mau_h)

        dlg_view = getattr(self, "dialog", None) or getattr(self, "DialogContainer", None)
        if dlg_view and hasattr(dlg_view, "getControl"):
            c = dlg_view.getControl(name)
            if c and hasattr(c, "setPosSize"):
                sx, sy = self._get_peer_scale()
                px_x = int(round(mau_x * sx))
                px_y = int(round(mau_y * sy))
                px_w = int(round(mau_w * sx))
                px_h = int(round(mau_h * sy))
                if hasattr(c, "getPosSize"):
                    try:
                        ps = c.getPosSize()
                        if (ps and getattr(ps, "X", None) == px_x and getattr(ps, "Y", None) == px_y
                                and getattr(ps, "Width", None) == px_w and getattr(ps, "Height", None) == px_h):
                            return
                    except Exception:
                        pass
                c.setPosSize(px_x, px_y, px_w, px_h, 15)

    def update_drawer_layout(self):
        """Applies vertical position shifts to all controls below the collapsible drawer."""
        expanded = getattr(self, "drawer_expanded", False)
        shift = 17 if expanded else 0

        dlg_view = getattr(self, "dialog", None) or getattr(self, "DialogContainer", None)
        if dlg_view and hasattr(dlg_view, "getControl"):
            ctrl = dlg_view.getControl("OllamaUrlInput")
            if ctrl and hasattr(ctrl, "setVisible"):
                ctrl.setVisible(expanded)

        dialog_h = 308 + shift
        if hasattr(self, "DialogModel") and self.DialogModel and hasattr(self.DialogModel, "Height"):
            self.DialogModel.Height = dialog_h

        pad = 6
        usable_w = getattr(getattr(self, "ChatStream", None), "Width", 148) or 148
        half_w = (usable_w - 4) // 2
        third_w = (usable_w - 4) // 3

        # Row 6: Tools Toggle & Submit (Y = 219 + shift, H = 14)
        tools_y = 219 + shift
        self._update_control_geometry("ToolsToggle", pad, tools_y, half_w, 14)
        self._update_control_geometry("Submit", pad + half_w + 4, tools_y, half_w, 14)

        # Row 7: 3-Column Scope Pill Bar (Y = 237 + shift, H = 14)
        pill_y = 237 + shift
        self._update_control_geometry("SelectedTextOption", pad, pill_y, third_w, 14)
        self._update_control_geometry("EntireDocumentOption", pad + third_w + 2, pill_y, third_w, 14)
        self._update_control_geometry("SmartRagCheckbox", pad + (third_w + 2) * 2, pill_y, usable_w - (third_w + 2) * 2, 14)

        # Row 8: Full-Width Persona Dropdown (Y = 255 + shift, H = 14)
        dna_y = 255 + shift
        self._update_control_geometry("DnaCombo", pad, dna_y, usable_w, 14)

        # Row 9: Stop / Kill Model & Save Prompt (Y = 273 + shift, H = 14)
        action_y = 273 + shift
        self._update_control_geometry("StopBtn", pad, action_y, half_w, 14)
        self._update_control_geometry("SavePrompt", pad + half_w + 4, action_y, half_w, 14)

        # Row 10: Footer Status Line (Y = 291 + shift, H = 12)
        status_y = 291 + shift
        self._update_control_geometry("StatusText", pad, status_y, usable_w, 12)

    # -----------------------------------------------------------
    # Live Context & Token Counter Engine
    # -----------------------------------------------------------
    def _get_safe_doc_char_count(self) -> int:
        """Reads document text length strictly from document model text if available, never touching controllers."""
        try:
            ctx = getattr(self, "LocalContext", None) or getattr(self, "ctx", None)
            if ctx:
                desktop = ctx.ServiceManager.createInstanceWithContext("com.sun.star.frame.Desktop", ctx)
                doc = desktop.getCurrentComponent()
                if doc and hasattr(doc, "getText"):
                    t = doc.getText()
                    if t and hasattr(t, "getString"):
                        cnt = len(t.getString())
                        self._cached_doc_char_count = cnt
                        return cnt
        except Exception:
            pass
        return getattr(self, "_cached_doc_char_count", 0) or 2000

    def update_token_counter(self):
        """Dynamically estimates token usage based on prompt text and active context scope."""
        try:
            prompt_txt = ""
            if hasattr(self, "get_clean_prompt"):
                prompt_txt = self.get_clean_prompt()
            elif hasattr(self, "DialogContainer") and self.DialogContainer and hasattr(self.DialogContainer, "getControl"):
                p_ctrl = self.DialogContainer.getControl("Prompt")
                if p_ctrl and hasattr(p_ctrl, "getText"):
                    t = p_ctrl.getText().strip()
                    if t != getattr(self, "PLACEHOLDER_TEXT", "Ask me anything..."):
                        prompt_txt = t
            if not prompt_txt and hasattr(self, "Prompt") and hasattr(self.Prompt, "Text"):
                t = str(self.Prompt.Text).strip()
                if t != getattr(self, "PLACEHOLDER_TEXT", "Ask me anything..."):
                    prompt_txt = t

            prompt_chars = len(prompt_txt)

            # Scope addition - uses cached counts, NEVER calls get_all_txt() or get_selected_txt()
            scope_chars = 0
            if getattr(self, "SmartRagCheckbox", None) and getattr(self.SmartRagCheckbox, "State", 0):
                scope_chars = 2000
            elif getattr(self, "EntireDocumentOption", None) and getattr(self.EntireDocumentOption, "State", False):
                cached = getattr(self, "_cached_doc_char_count", 0)
                if cached > 0:
                    scope_chars = cached
                else:
                    scope_chars = self._get_safe_doc_char_count()
            elif getattr(self, "SelectedTextOption", None) and getattr(self.SelectedTextOption, "State", False):
                cached = getattr(self, "_cached_selection_char_count", 0)
                scope_chars = cached if cached > 0 else 500

            total_chars = prompt_chars + scope_chars
            tokens = max(0, total_chars // 4)

            if tokens >= 1000:
                tok_str = f"~{tokens / 1000:.1f}k"
            else:
                tok_str = f"~{tokens}"

            k_val = getattr(self, "max_context_k", None) or (getattr(self, "max_context_tokens", 4096) // 1024)
            if tokens > 0:
                label_text = f"Context: {tok_str} / {k_val}k tokens"
            else:
                label_text = f"Max Context: {k_val}k tokens"

            if hasattr(self, "ContextTokenLabel") and self.ContextTokenLabel:
                self.ContextTokenLabel.Label = label_text
            dlg_view = getattr(self, "dialog", None) or getattr(self, "DialogContainer", None)
            if dlg_view and hasattr(dlg_view, "getControl"):
                lbl_ctrl = dlg_view.getControl("ContextTokenLabel")
                if lbl_ctrl and hasattr(lbl_ctrl, "setText"):
                    lbl_ctrl.setText(label_text)
        except Exception:
            pass

    # -----------------------------------------------------------
    # Unified Pill Bar Context Switcher
    # -----------------------------------------------------------
    def set_context_scope(self, scope: str):
        """Sets active context scope ('selected', 'entire_doc', 'smart_rag') and updates pill bar styling."""
        if scope == "selected":
            if hasattr(self, "SelectedTextOption") and self.SelectedTextOption:
                self.SelectedTextOption.State = True
            if hasattr(self, "EntireDocumentOption") and self.EntireDocumentOption:
                self.EntireDocumentOption.State = False
        elif scope == "entire_doc":
            if hasattr(self, "SelectedTextOption") and self.SelectedTextOption:
                self.SelectedTextOption.State = False
            if hasattr(self, "EntireDocumentOption") and self.EntireDocumentOption:
                self.EntireDocumentOption.State = True
        elif scope == "smart_rag":
            if hasattr(self, "SmartRagCheckbox") and self.SmartRagCheckbox:
                curr = getattr(self.SmartRagCheckbox, "State", 0)
                self.SmartRagCheckbox.State = 0 if curr else 1

        self._refresh_pill_bar_styling()
        self.update_token_counter()

    def _refresh_pill_bar_styling(self):
        """Updates labels and active indicators for the unified 3-column pill bar."""
        sel_active = bool(getattr(self.SelectedTextOption, "State", False))
        doc_active = bool(getattr(self.EntireDocumentOption, "State", False))
        rag_active = bool(getattr(self.SmartRagCheckbox, "State", 0))

        sel_lbl = "● Selected" if sel_active else "Selected"
        doc_lbl = "● Entire Doc" if doc_active else "Entire Doc"
        rag_lbl = "● Smart RAG" if rag_active else "Smart RAG"

        if hasattr(self, "SelectedTextOption") and self.SelectedTextOption:
            self.SelectedTextOption.Label = sel_lbl
            if hasattr(self, "DialogContainer") and self.DialogContainer and hasattr(self.DialogContainer, "getControl"):
                c = self.DialogContainer.getControl("SelectedTextOption")
                if c and hasattr(c, "setLabel"):
                    c.setLabel(sel_lbl)

        if hasattr(self, "EntireDocumentOption") and self.EntireDocumentOption:
            self.EntireDocumentOption.Label = doc_lbl
            if hasattr(self, "DialogContainer") and self.DialogContainer and hasattr(self.DialogContainer, "getControl"):
                c = self.DialogContainer.getControl("EntireDocumentOption")
                if c and hasattr(c, "setLabel"):
                    c.setLabel(doc_lbl)

        if hasattr(self, "SmartRagCheckbox") and self.SmartRagCheckbox:
            self.SmartRagCheckbox.Label = rag_lbl
            if hasattr(self, "DialogContainer") and self.DialogContainer and hasattr(self.DialogContainer, "getControl"):
                c = self.DialogContainer.getControl("SmartRagCheckbox")
                if c and hasattr(c, "setLabel"):
                    c.setLabel(rag_lbl)

    def ToolsToggle_OnClick(self):
        """Toggles tool execution state and updates button label."""
        self.tools_enabled = not getattr(self, "tools_enabled", False)
        new_label = "● Tools: ON" if self.tools_enabled else "● Tools: OFF"
        if hasattr(self, "ToolsToggle") and self.ToolsToggle:
            self.ToolsToggle.Label = new_label
        dlg_view = getattr(self, "dialog", None) or getattr(self, "DialogContainer", None)
        if dlg_view and hasattr(dlg_view, "getControl"):
            c = dlg_view.getControl("ToolsToggle")
            if c and hasattr(c, "setLabel"):
                c.setLabel(new_label)

    def SelectedText_OnClick(self):
        self.set_context_scope("selected")

    def EntireDoc_OnClick(self):
        self.set_context_scope("entire_doc")

    def SmartRag_OnClick(self):
        self.set_context_scope("smart_rag")

    # -----------------------------------------------------------
    # Window events & Dynamic Responsiveness
    # -----------------------------------------------------------
    def windowResized(self, oWindowEvent):
        self.resizeControls(dialog=oWindowEvent.Source)

    def resizeControls(self, dialog=None):
        """Dynamically resizes responsive widths while keeping ChatStream and vertical stacking locked."""
        try:
            dlg = dialog or getattr(self, "dialog", None) or getattr(self, "DialogContainer", None)
            if not dlg or not hasattr(dlg, "Size"):
                return

            if getattr(self, "_last_dialog_size", None) == (dlg.Size.Width, dlg.Size.Height):
                return
            self._last_dialog_size = (dlg.Size.Width, dlg.Size.Height)

            self._is_resizing = True
            try:
                pad = 6
                scale_x, scale_y = self._get_peer_scale()
                px_w = getattr(dlg.Size, "Width", 0)
                if px_w > 0:
                    mau_w = px_w / scale_x if scale_x > 0 else px_w
                    usable_w = max(148, int(round(mau_w - 12)))
                else:
                    usable_w = 148

                # Row 1: Header (HeaderIcon, StatusBar, ClearBrainBtn)
                clear_w = 44
                clear_x = pad + usable_w - clear_w
                self._update_control_geometry("HeaderIcon", pad, 4, 14, 14)
                status_bar_w = max(20, clear_x - 24 - 4)
                self._update_control_geometry("StatusBar", 24, 9, status_bar_w, 3)
                self._update_control_geometry("ClearBrainBtn", clear_x, 4, clear_w, 14)

                # Row 2: Chat Stream
                self._update_control_geometry("ChatStream", pad, 22, usable_w, 122)

                # Row 3: Prompt Input
                self._update_control_geometry("Prompt", pad, 148, usable_w, 36)

                # Row 4: Context Token Counter + Max Context Slider
                slider_w = 48
                token_lbl_w = max(40, usable_w - slider_w - 4)
                self._update_control_geometry("ContextTokenLabel", pad, 187, token_lbl_w, 11)
                self._update_control_geometry("ContextSlider", pad + usable_w - slider_w, 187, slider_w, 11)
                self._update_control_geometry("ContextTokenBar", pad + usable_w - slider_w, 187, slider_w, 11)

                # Row 5: Model Row (ModelCombo, MicBtn, EndpointToggleBtn)
                mic_w = 30
                gear_w = 23
                model_w = max(40, usable_w - mic_w - gear_w - 5)
                self._update_control_geometry("ModelCombo", pad, 201, model_w, 14)
                self._update_control_geometry("MicBtn", pad + model_w + 3, 201, mic_w, 14)
                self._update_control_geometry("EndpointToggleBtn", pad + model_w + mic_w + 5, 201, gear_w, 14)

                # Collapsible Drawer
                self._update_control_geometry("OllamaUrlInput", pad, 218, usable_w, 14)

                # Rows 6-10 (shifted by drawer state)
                self.update_drawer_layout()
            finally:
                self._is_resizing = False
        except Exception:
            pass
        except Exception:
            pass

    def get_active_ollama_url(self) -> str:
        """
        Dynamically resolves the active Ollama URL in priority order:
        1. Live OllamaUrlInput text control (if user edited it)
        2. OllamaUrlInput dialog model
        3. settings.ollamaUrl
        4. client_bridge.ollama_url
        5. Fallback: http://127.0.0.1:11434
        """
        candidate = ""
        try:
            dlg = getattr(self, "dialog", None) or getattr(self, "DialogContainer", None)
            if dlg and hasattr(dlg, "getControl"):
                ctrl = dlg.getControl("OllamaUrlInput")
                if ctrl and hasattr(ctrl, "getText"):
                    candidate = ctrl.getText().strip()
        except Exception:
            pass

        if not candidate and hasattr(self, "OllamaUrlInput") and self.OllamaUrlInput:
            candidate = getattr(self.OllamaUrlInput, "Text", "").strip()

        if not candidate and hasattr(self, "settings") and self.settings:
            candidate = getattr(self.settings, "ollamaUrl", "").strip()

        if not candidate and hasattr(self, "client_bridge") and self.client_bridge:
            candidate = getattr(self.client_bridge, "ollama_url", "").strip()

        if not candidate:
            candidate = "http://127.0.0.1:11434"

        if not candidate.startswith("http://") and not candidate.startswith("https://"):
            candidate = f"http://{candidate}"

        return candidate.rstrip("/")

    # -----------------------------------------------------------
    # Dynamic Ollama Endpoint Ping, Validation & Model Refresh
    # -----------------------------------------------------------
    def ping_and_refresh_ollama(self, target_url: Optional[str] = None):
        """Asynchronously validates Ollama connectivity, refreshes models, and updates backend routing."""
        threading.Thread(
            target=self._ping_and_refresh_worker,
            args=(target_url,),
            daemon=True
        ).start()

    def _ping_and_refresh_worker(self, target_url: Optional[str] = None):
        import urllib.request
        import urllib.error
        import json

        # 1. Resolve candidate endpoint URL
        candidate = (target_url or "").strip()
        if not candidate:
            candidate = self.get_active_ollama_url()

        # Format URL cleanly
        if not candidate.startswith("http://") and not candidate.startswith("https://"):
            candidate = f"http://{candidate}"
        candidate = candidate.rstrip("/")

        is_local = candidate in ("http://localhost:11434", "http://127.0.0.1:11434")

        # Ping against <ollama_url>/api/tags with 5.0s timeout (resilient to LAN / cold start)
        tags_url = f"{candidate}/api/tags"
        connected = False
        models = []
        provider = "unknown"
        try:
            req = urllib.request.Request(tags_url, method="GET")
            req.add_header("Accept", "application/json")
            with urllib.request.urlopen(req, timeout=5.0) as resp:
                if resp.status == 200:
                    raw = resp.read().decode("utf-8", errors="replace")
                    data = json.loads(raw)
                    raw_models = data.get("models", [])
                    for m in raw_models:
                        m_name = m.get("name", "").strip() if isinstance(m, dict) else str(m).strip()
                        if m_name and m_name not in models:
                            models.append(m_name)
                    if models:
                        connected = True
                        provider = "ollama"
        except Exception:
            connected = False

        # If /api/tags failed or returned empty list, fall back to /v1/models (llama-server / OpenAI)
        if not connected or not models:
            try:
                v1_url = f"{candidate}/v1/models"
                req_v1 = urllib.request.Request(v1_url, method="GET")
                req_v1.add_header("Accept", "application/json")
                with urllib.request.urlopen(req_v1, timeout=5.0) as resp_v1:
                    if resp_v1.status == 200:
                        raw_v1 = resp_v1.read().decode("utf-8", errors="replace")
                        data_v1 = json.loads(raw_v1)
                        raw_data = data_v1.get("data", []) if isinstance(data_v1, dict) else (data_v1 if isinstance(data_v1, list) else [])
                        for item in raw_data:
                            m_id = item.get("id", "").strip() if isinstance(item, dict) else str(item).strip()
                            if m_id and m_id not in models:
                                models.append(m_id)
                        if models:
                            connected = True
                            provider = "openai"
            except Exception:
                pass

        # Auto-fallback server detection: if saved Host URL is unreachable,
        # automatically probe http://127.0.0.1:11434 (Ollama) and http://127.0.0.1:8080 (llama-server)
        if not connected:
            fallback_targets = [
                ("http://127.0.0.1:11434", "ollama"),
                ("http://127.0.0.1:8080", "openai")
            ]
            for fb_url, fb_default_prov in fallback_targets:
                if fb_url == candidate:
                    continue
                # Try Ollama /api/tags
                try:
                    req_fb = urllib.request.Request(f"{fb_url}/api/tags", method="GET")
                    req_fb.add_header("Accept", "application/json")
                    with urllib.request.urlopen(req_fb, timeout=3.0) as resp_fb:
                        if resp_fb.status == 200:
                            raw_fb = resp_fb.read().decode("utf-8", errors="replace")
                            data_fb = json.loads(raw_fb)
                            fb_models = []
                            for m in data_fb.get("models", []):
                                m_name = m.get("name", "").strip() if isinstance(m, dict) else str(m).strip()
                                if m_name and m_name not in fb_models:
                                    fb_models.append(m_name)
                            if fb_models:
                                candidate = fb_url
                                models = fb_models
                                connected = True
                                provider = "ollama"
                                break
                except Exception:
                    pass

                # Try llama-server / OpenAI /v1/models
                try:
                    req_fb_v1 = urllib.request.Request(f"{fb_url}/v1/models", method="GET")
                    req_fb_v1.add_header("Accept", "application/json")
                    with urllib.request.urlopen(req_fb_v1, timeout=3.0) as resp_fb_v1:
                        if resp_fb_v1.status == 200:
                            raw_fb_v1 = resp_fb_v1.read().decode("utf-8", errors="replace")
                            data_fb_v1 = json.loads(raw_fb_v1)
                            raw_items = data_fb_v1.get("data", []) if isinstance(data_fb_v1, dict) else (data_fb_v1 if isinstance(data_fb_v1, list) else [])
                            fb_models = []
                            for item in raw_items:
                                m_id = item.get("id", "").strip() if isinstance(item, dict) else str(item).strip()
                                if m_id and m_id not in fb_models:
                                    fb_models.append(m_id)
                            if fb_models:
                                candidate = fb_url
                                models = fb_models
                                connected = True
                                provider = "openai"
                                break
                except Exception:
                    pass

        if connected:
            if hasattr(self, "settings") and self.settings:
                try:
                    if hasattr(self.settings, "saveOllamaUrl"):
                        self.settings.saveOllamaUrl(candidate)
                    else:
                        self.settings.ollamaUrl = candidate
                except Exception:
                    pass
            if hasattr(self, "client_bridge") and self.client_bridge:
                try:
                    self.client_bridge.set_ollama_url(candidate)
                except Exception:
                    pass
            try:
                b_url = getattr(getattr(self, "client_bridge", None), "server_url", "http://127.0.0.1:8000")
                req_sync = urllib.request.Request(
                    f"{b_url}/api/v2/ollama/endpoint",
                    data=json.dumps({"url": candidate}).encode("utf-8"),
                    headers={"Content-Type": "application/json"}
                )
                urllib.request.urlopen(req_sync, timeout=2.0)
            except Exception:
                pass

        # 2. Update UI safely
        def _apply_ui_update():
            try:
                badge_lbl = "✓" if connected else "✕"
                badge_col = 0x22C55E if connected else 0xEF4444

                toggle_lbl = f"{badge_lbl} ⚙"
                if hasattr(self, "EndpointToggleBtn") and self.EndpointToggleBtn:
                    if hasattr(self.EndpointToggleBtn, "Label"):
                        self.EndpointToggleBtn.Label = toggle_lbl
                    if hasattr(self.EndpointToggleBtn, "TextColor"):
                        self.EndpointToggleBtn.TextColor = badge_col

                # Update input model:
                if hasattr(self, "OllamaUrlInput") and self.OllamaUrlInput:
                    if hasattr(self.OllamaUrlInput, "Text"):
                        if connected and self.OllamaUrlInput.Text != candidate:
                            self.OllamaUrlInput.Text = candidate
                        elif not is_local:
                            self.OllamaUrlInput.Text = candidate
                    if hasattr(self.OllamaUrlInput, "TextColor"):
                        self.OllamaUrlInput.TextColor = 0xFFFFFF

                # Update live dialog controls if available
                if hasattr(self, "DialogContainer") and self.DialogContainer and hasattr(self.DialogContainer, "getControl"):
                    ep_ctrl = self.DialogContainer.getControl("EndpointToggleBtn")
                    if ep_ctrl:
                        if hasattr(ep_ctrl, "setLabel"):
                            ep_ctrl.setLabel(toggle_lbl)
                        if hasattr(ep_ctrl, "getModel") and hasattr(ep_ctrl.getModel(), "TextColor"):
                            ep_ctrl.getModel().TextColor = badge_col

                    u_ctrl = self.DialogContainer.getControl("OllamaUrlInput")
                    if u_ctrl:
                        if hasattr(u_ctrl, "getText"):
                            if connected and u_ctrl.getText().strip() != candidate:
                                u_ctrl.setText(candidate)
                            elif not is_local and u_ctrl.getText().strip() != candidate:
                                u_ctrl.setText(candidate)
                        if hasattr(u_ctrl, "getModel") and hasattr(u_ctrl.getModel(), "TextColor"):
                            u_ctrl.getModel().TextColor = 0xFFFFFF

                # Clear existing UNO items before populating ComboBox
                if hasattr(self, "DialogContainer") and self.DialogContainer:
                    try:
                        combo = self.DialogContainer.getControl("ModelCombo")
                        if combo and hasattr(combo, "getItemCount") and hasattr(combo, "removeItems"):
                            count = combo.getItemCount()
                            if count > 0:
                                combo.removeItems(0, count)
                    except Exception:
                        pass

                # Dynamic Model Refresh: Update ModelCombo strictly from live list, or placeholder
                if connected and models and hasattr(self, "ModelCombo") and self.ModelCombo:
                    current_model = ""
                    try:
                        if hasattr(self, "DialogContainer") and self.DialogContainer:
                            m_ctrl = self.DialogContainer.getControl("ModelCombo")
                            if m_ctrl and hasattr(m_ctrl, "getText"):
                                current_model = m_ctrl.getText().strip()
                    except Exception:
                        pass
                    selected = current_model if current_model in models else models[0]
                    self.ModelCombo.StringItemList = tuple(models)
                    self.ModelCombo.Text = selected
                    if hasattr(self, "DialogContainer") and self.DialogContainer:
                        m_ctrl = self.DialogContainer.getControl("ModelCombo")
                        if m_ctrl and hasattr(m_ctrl, "setText"):
                            m_ctrl.setText(selected)
                else:
                    if hasattr(self, "ModelCombo") and self.ModelCombo:
                        self.ModelCombo.StringItemList = ("No models found",)
                        self.ModelCombo.Text = "No models found"
                    if hasattr(self, "DialogContainer") and self.DialogContainer:
                        m_ctrl = self.DialogContainer.getControl("ModelCombo")
                        if m_ctrl and hasattr(m_ctrl, "setText"):
                            m_ctrl.setText("No models found")

                # Update status bar text dynamically according to provider
                provider_title = "Ollama" if provider == "ollama" else ("LLM (OpenAI/llama.cpp)" if provider == "openai" else "LLM")
                if connected:
                    if models:
                        msg = f"{provider_title} online ({candidate}): {len(models)} model(s) ready."
                    else:
                        msg = f"{provider_title} online ({candidate}): No models found."
                else:
                    msg = f"LLM unreachable: {candidate}"
                self.set_status_text(msg)
            except Exception as e:
                print(f"[Aethel OllamaUI] UI update notice: {e}")

        try:
            uno.invoke(_apply_ui_update, "__call__", ())
        except Exception:
            _apply_ui_update()

        # 3. Persist URL in settings & route backend daemon:
        # If connected OR if user specified a custom remote IP, persist it so it isn't lost!
        if connected or not is_local:
            if hasattr(self, "settings") and self.settings:
                try:
                    if hasattr(self.settings, "saveOllamaUrl"):
                        self.settings.saveOllamaUrl(candidate)
                    else:
                        self.settings.ollamaUrl = candidate
                        if hasattr(self.settings, "_persist"):
                            self.settings._persist()
                except Exception as ex:
                    print(f"[Aethel Settings] Failed to persist ollamaUrl: {ex}")

            if hasattr(self, "client_bridge") and self.client_bridge:
                try:
                    if hasattr(self.client_bridge, "set_ollama_url"):
                        self.client_bridge.set_ollama_url(candidate)
                    else:
                        self.client_bridge.ollama_url = candidate
                except Exception as ex:
                    print(f"[Aethel ClientBridge] Failed to set ollama_url: {ex}")


# Backward compatibility alias
Panel1_UI = SidebarUI

__all__ = ["SidebarUI", "Panel1_UI", "resolve_icon_url"]
