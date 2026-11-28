# -*- coding: utf-8 -*-
"""
Project Aethel Core Extension Package.
Provides unified access to Sidebar controllers, UI panels, Bridge client,
and Universal Action Registry.
"""
from ui_logic.sidebar import Sidebar, Panel1, AethelPanelController
from ui_logic.client_bridge import AethelClientBridge
from ui.sidebar_ui import SidebarUI, Panel1_UI
from aethel.actions import (
    UniversalActionRegistry,
    action_registry,
    extract_action_packet,
    parse_execution_block,
    validate_action,
    sanitize_execution_packet_in_text,
)

__all__ = [
    "Sidebar",
    "Panel1",
    "AethelPanelController",
    "AethelClientBridge",
    "SidebarUI",
    "Panel1_UI",
    "UniversalActionRegistry",
    "action_registry",
    "extract_action_packet",
    "parse_execution_block",
    "validate_action",
    "sanitize_execution_packet_in_text",
]
