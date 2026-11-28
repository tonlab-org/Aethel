import json
try:
    import uno
except Exception:
    uno = None
from pathlib import Path
from typing import Optional


class Settings:
    def __init__(self, ctx):
        self.settingsFilePath = self.getSettingsFilePath(ctx)
        legacyPath = self.getLegacySettingsFilePath(ctx)

        data: dict = {}
        if self.settingsFilePath.exists():
            try:
                with open(self.settingsFilePath, "r", encoding="utf-8") as f:
                    data = json.load(f)
            except Exception:
                pass
        elif legacyPath.exists():
            try:
                with open(legacyPath, "r", encoding="utf-8") as f:
                    data = json.load(f)
            except Exception:
                pass

        self.modelId = data.get("modelId", "")
        self.apiKey = data.get("apiKey", "")
        self.modelUrl = data.get("modelUrl", "http://127.0.0.1:8000")
        self.serverUrl = data.get("serverUrl", "http://127.0.0.1:8000")
        self.ollamaUrl = data.get("ollamaUrl", "http://localhost:11434")
        self.savedPrompt = data.get("savedPrompt", "")
        self.savedPersona = data.get("savedPersona", "Default Assistant")
        self.licenseAccepted = bool(data.get("licenseAccepted", False))

    @staticmethod
    def getSettingsFilePath(ctx) -> Path:
        try:
            path_settings = ctx.getByName("/singletons/com.sun.star.util.thePathSettings")
            user_config_url = path_settings.getPropertyValue("UserConfig")
            user_config_path = Path(uno.fileUrlToSystemPath(user_config_url))
            return user_config_path / "AethelConfig.json"
        except Exception:
            return Path.home() / ".aethel" / "AethelConfig.json"

    @staticmethod
    def getLegacySettingsFilePath(ctx) -> Path:
        try:
            path_settings = ctx.getByName("/singletons/com.sun.star.util.thePathSettings")
            user_config_url = path_settings.getPropertyValue("UserConfig")
            user_config_path = Path(uno.fileUrlToSystemPath(user_config_url))
            return user_config_path / "LibreThinkerConfig.json"
        except Exception:
            return Path.home() / ".aethel" / "LibreThinkerConfig.json"

    def is_license_accepted(self) -> bool:
        return self.licenseAccepted

    def set_license_accepted(self, val: bool):
        self.licenseAccepted = bool(val)
        self._persist()

    def save(self, modelId: str, apiKey: str, modelUrl: str, serverUrl: str = "http://127.0.0.1:8000", ollamaUrl: Optional[str] = None):
        self.modelId = modelId
        self.apiKey = apiKey
        self.modelUrl = modelUrl
        self.serverUrl = serverUrl
        if ollamaUrl:
            self.ollamaUrl = ollamaUrl
        self._persist()

    def saveOllamaUrl(self, url: str):
        self.ollamaUrl = (url or "http://localhost:11434").rstrip("/")
        self._persist()

    def savePrompt(self, prompt: str):
        self.savedPrompt = prompt
        self._persist()

    def clearPrompt(self):
        self.savedPrompt = ""
        self._persist()

    def savePersona(self, persona: str):
        self.savedPersona = persona
        self._persist()

    def _persist(self):
        data = {
            "modelId": self.modelId,
            "apiKey": self.apiKey,
            "modelUrl": self.modelUrl,
            "serverUrl": self.serverUrl,
            "ollamaUrl": self.ollamaUrl,
            "savedPrompt": self.savedPrompt,
            "savedPersona": self.savedPersona,
            "licenseAccepted": self.licenseAccepted,
        }
        try:
            self.settingsFilePath.parent.mkdir(parents=True, exist_ok=True)
            with open(self.settingsFilePath, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2)
        except Exception as e:
            print(f"[Aethel Settings] Warning: could not persist settings: {e}")
