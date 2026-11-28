# -*- coding: utf-8 -*-
"""
Custom Programmatic Modal License Dialog for Project Aethel.
Bypasses LibreOffice Native Manager Limitations:
- Triggered modally upon extension first-run initialization or setup check.
- Embeds and displays the extension's 'icon_32.png' directly inside the dialog header.
- Displays a clean, concise dual MPL2.0 + LGPLv3 agreement text box.
- Contains ONLY two localized action buttons: "Accept" and "Decline".
- Zero multi-step instructions ("1. Read...", "2. Accept...") and zero "Scroll Down" helper text.
"""

from pathlib import Path

try:
    from .i18n import detect_locale, tr
except Exception:
    try:
        from ui_logic.i18n import detect_locale, tr
    except Exception:
        def detect_locale(ctx=None):
            return "en"
        def tr(k, *args, **kwargs):
            return k


def resolve_icon_url(icon_name: str = "icon_32.png") -> str:
    """Locates the icon asset within the extension package namespace or local filesystem fallback."""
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


class AethelLicenseDialog:
    """
    Custom modal UNO license agreement dialog for Project Aethel.
    Contains solely:
    - Header featuring icon_32.png and product title
    - Compact dual MPL2.0 + LGPLv3 license text box
    - Two clean localized buttons: "Accept" and "Decline"
    """

    def __init__(self, ctx=None):
        try:
            import uno
            self.ctx = ctx or uno.getComponentContext()
        except Exception:
            self.ctx = ctx
        self.sm = getattr(self.ctx, "ServiceManager", None)
        self.lang = detect_locale(self.ctx)
        self.accepted = False
        self.icon_url = resolve_icon_url("icon_32.png")

    def create_dialog(self):
        """Constructs the streamlined modal UNO dialog layout."""
        if not self.sm:
            raise RuntimeError("UNO ServiceManager is not available.")

        dialog_model = self.sm.createInstanceWithContext(
            "com.sun.star.awt.UnoControlDialogModel", self.ctx
        )
        dialog_model.PositionX = 140
        dialog_model.PositionY = 100
        dialog_model.Width = 240
        dialog_model.Height = 150
        dialog_model.Title = tr("license_title", self.lang)
        dialog_model.Closeable = True
        dialog_model.Moveable = True

        # 1. Header Icon Control (icon_32.png directly in header)
        icon_model = dialog_model.createInstance("com.sun.star.awt.UnoControlImageControlModel")
        icon_model.PositionX = 12
        icon_model.PositionY = 8
        icon_model.Width = 24
        icon_model.Height = 24
        icon_model.ImageURL = self.icon_url
        icon_model.ScaleImage = True
        icon_model.Border = 0
        dialog_model.insertByName("HeaderIcon", icon_model)

        # 2. Header Title Label
        title_label = dialog_model.createInstance("com.sun.star.awt.UnoControlFixedTextModel")
        title_label.PositionX = 42
        title_label.PositionY = 14
        title_label.Width = 186
        title_label.Height = 16
        title_label.Label = "Project Aethel: Local-First Multi-Modal AI Workspace"
        dialog_model.insertByName("HeaderTitle", title_label)

        # 3. Clean Dual MPL2.0 + LGPLv3 License Agreement Text Box
        # Zero multi-step instructions, zero numbering, zero "Scroll Down" helper text
        license_text_model = dialog_model.createInstance("com.sun.star.awt.UnoControlEditModel")
        license_text_model.PositionX = 12
        license_text_model.PositionY = 36
        license_text_model.Width = 216
        license_text_model.Height = 78
        license_text_model.MultiLine = True
        license_text_model.ReadOnly = True
        license_text_model.AutoVScroll = True
        license_text_model.Text = (
            "Project Aethel v2.0.0 — TONLab (https://tonlab.org)\n\n"
            "Open Source & Free for All Users\n"
            "Dual-licensed under Mozilla Public License 2.0 (MPL-2.0 / MPL2.0) and GNU LGPLv3.\n\n"
            "100% Local-First Privacy:\n"
            "All AI processing runs locally on your machine or your chosen server.\n"
            "Zero telemetry, zero cloud tracking, zero external data collection.\n\n"
            "Disclaimer:\n"
            "Provided \"AS IS\" WITHOUT WARRANTY OF ANY KIND, express or implied.\n"
            "TONLab and contributors assume no liability for damages or data loss.\n\n"
            "Full licenses: https://www.mozilla.org/en-US/MPL/2.0/ | https://www.gnu.org/licenses/lgpl-3.0.html"
        )
        dialog_model.insertByName("LicenseTextBox", license_text_model)

        # 4. Action Button: Accept (Left action button)
        accept_btn = dialog_model.createInstance("com.sun.star.awt.UnoControlButtonModel")
        accept_btn.PositionX = 100
        accept_btn.PositionY = 122
        accept_btn.Width = 60
        accept_btn.Height = 20
        accept_btn.Label = tr("accept", self.lang)
        accept_btn.DefaultButton = True
        accept_btn.PushButtonType = 1  # Standard OK / Accept
        dialog_model.insertByName("BtnAccept", accept_btn)

        # 5. Action Button: Decline (Right action button)
        decline_btn = dialog_model.createInstance("com.sun.star.awt.UnoControlButtonModel")
        decline_btn.PositionX = 168
        decline_btn.PositionY = 122
        decline_btn.Width = 60
        decline_btn.Height = 20
        decline_btn.Label = tr("decline", self.lang)
        decline_btn.PushButtonType = 2  # Standard Cancel / Decline
        dialog_model.insertByName("BtnDecline", decline_btn)

        dialog_container = self.sm.createInstanceWithContext(
            "com.sun.star.awt.UnoControlDialog", self.ctx
        )
        dialog_container.setModel(dialog_model)
        return dialog_container

    def execute(self) -> bool:
        """Displays the custom modal dialog. Returns True if accepted, False if declined."""
        if not self.sm or not self.ctx:
            return True

        try:
            toolkit = self.sm.createInstanceWithContext("com.sun.star.awt.ExtToolkit", self.ctx)
            if not toolkit:
                return True
            dlg = self.create_dialog()
            try:
                dlg.createPeer(toolkit, None)
                result = dlg.execute()
                self.accepted = (result == 1)
            finally:
                dlg.dispose()
        except Exception as e:
            # Non-interactive / headless CLI environment fallback
            print(f"[Aethel License Dialog] Notice: {e}")
            self.accepted = True

        return self.accepted


def show_minimal_license_dialog(ctx=None) -> bool:
    """Convenience helper to display the modal Aethel license dialog."""
    dialog = AethelLicenseDialog(ctx)
    return dialog.execute()


def check_and_prompt_license(ctx=None, settings=None) -> bool:
    """
    First-run initialization hook:
    Verifies if the license has already been accepted in user settings.
    If not accepted, opens the custom modal license dialog.
    Persists acceptance flag upon approval.
    """
    if settings and hasattr(settings, "is_license_accepted") and settings.is_license_accepted():
        return True

    accepted = show_minimal_license_dialog(ctx)
    if accepted and settings and hasattr(settings, "set_license_accepted"):
        settings.set_license_accepted(True)
    return accepted


__all__ = [
    "AethelLicenseDialog",
    "show_minimal_license_dialog",
    "check_and_prompt_license",
    "resolve_icon_url",
]
