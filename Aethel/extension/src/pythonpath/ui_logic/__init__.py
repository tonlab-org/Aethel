# -*- coding: utf-8 -*-
"""
UI Logic and Transaction Engine for Project Aethel LibreOffice Sidebar.
"""
from .sidebar import Sidebar, Panel1, AethelPanelController, SidebarController
from .client_bridge import AethelClientBridge, BridgeResponse
from .settings import Settings
from .i18n import detect_locale, tr, I18N_STRINGS
from .license_dialog import AethelLicenseDialog, show_minimal_license_dialog, check_and_prompt_license

__all__ = [
    "Sidebar",
    "Panel1",
    "AethelPanelController",
    "SidebarController",
    "AethelClientBridge",
    "BridgeResponse",
    "Settings",
    "detect_locale",
    "tr",
    "I18N_STRINGS",
    "AethelLicenseDialog",
    "show_minimal_license_dialog",
    "check_and_prompt_license",
]
