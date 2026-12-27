import base64
import ctypes
import hashlib
import html
import http.server
import json
import math
import os
import re
import secrets
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
import zipfile
from datetime import datetime
from pathlib import Path

try:
    from PySide6.QtCore import (
        QEvent,
        QEventLoop,
        QObject,
        QPoint,
        QPointF,
        QRectF,
        QSize,
        Qt,
        QThread,
        QTimer,
        QUrl,
        Signal,
    )
    from PySide6.QtGui import (
        QBrush,
        QColor,
        QDesktopServices,
        QFont,
        QFontMetrics,
        QIcon,
        QPainter,
        QPainterPath,
        QPalette,
        QPen,
        QPixmap,
    )
    from PySide6.QtWidgets import (
        QApplication,
        QButtonGroup,
        QCheckBox,
        QDialog,
        QFileDialog,
        QFrame,
        QHBoxLayout,
        QLabel,
        QLineEdit,
        QListWidget,
        QListWidgetItem,
        QPushButton,
        QRadioButton,
        QScrollArea,
        QStyle,
        QStyledItemDelegate,
        QStyleOptionViewItem,
        QTextEdit,
        QVBoxLayout,
        QWidget,
    )
except ImportError:
    print("PySide6 is required for the smooth anti-aliased GUI.")
    print("Install it once using:  pip install PySide6")
    try:
        import tkinter as _tk
        from tkinter import messagebox as _mb
        _r = _tk.Tk()
        _r.withdraw()
        _mb.showinfo(
            "PySide6 Required",
            "Please install PySide6 to launch the desktop interface:\n\npip install PySide6\n\nOnce installed, run exporter_gui.py again.",
        )
        _r.destroy()
    except Exception:
        pass
    sys.exit(1)


APP_NAME = "Apps Script Exporter GUI"
APP_VERSION = "v1.1"
APP_SHORT_DESCRIPTION = (
    "Export Apps Script. No CLI Required. "
    "Read-only desktop tool to browse, split, and export your Google Apps Script projects locally."
)
APP_GITHUB_REPO = "apps-script-exporter-gui"

DEVELOPER_NAME = "Shahil Shajahan"
DEVELOPER_CREDIT = "Developed by Shahil Shajahan"
DEVELOPER_GITHUB_USERNAME = "shahilshajahan"

ABOUT_SOCIAL_LINKS = [
    {
        "id": "github",
        "label": "GitHub",
        "url": "https://github.com/shahilshajahan",
        "bg": "#24292E",
        "hover": "#343B42",
        "fg": "#FFFFFF",
    },
    {
        "id": "linkedin",
        "label": "LinkedIn",
        "url": "https://www.linkedin.com/in/shahilshajahan/",
        "bg": "#0A66C2",
        "hover": "#0855A3",
        "fg": "#FFFFFF",
    },
    {
        "id": "website",
        "label": "Website",
        "url": "https://shahilshajahan.vercel.app/",
        "bg": "#0078D7",
        "hover": "#0066B8",
        "fg": "#FFFFFF",
    },
]

ABOUT_SUPPORT_BUTTONS = [
    {
        "id": "buy_me_a_coffee",
        "label": "☕ Buy Me a Coffee",
        "url": "https://buymeacoffee.com/shahils",
        "bg": "#FFDD00",
        "hover": "#ECCD00",
        "fg": "#000000",
    },
    {
        "id": "kofi",
        "label": "❤ Support on Ko-fi",
        "url": "https://ko-fi.com/shahilshajahan",
        "bg": "#FF5E5B",
        "hover": "#E64E4B",
        "fg": "#FFFFFF",
    },
]

DEFAULT_OUT_DIR = str(Path.home() / "Downloads" / "app script")

CORE_READONLY_OAUTH_SCOPES = [
    "https://www.googleapis.com/auth/script.projects.readonly",
    "https://www.googleapis.com/auth/userinfo.email",
]

DRIVE_METADATA_SCOPE = "https://www.googleapis.com/auth/drive.metadata.readonly"

READONLY_OAUTH_SCOPES = [
    CORE_READONLY_OAUTH_SCOPES[0],
    DRIVE_METADATA_SCOPE,
    CORE_READONLY_OAUTH_SCOPES[1],
]


def get_oauth_scopes(enable_drive: bool = False) -> list[str]:
    if enable_drive:
        return list(READONLY_OAUTH_SCOPES)
    return list(CORE_READONLY_OAUTH_SCOPES)

# Read-only browser console snippet for script.google.com/home/all:
# Scans ALL rendered standalone + container-bound (Sheets/Docs/Forms) projects,
# copies clean JSON to clipboard AND downloads apps-script-projects.json.
DASHBOARD_EXTRACTOR_JS = (
    "(() => {"
    " const out = [], seen = new Set();"
    " const skipLabel = /^(open\\s+(sheet|spreadsheet|doc|document|form|slide|slides|presentation|file|container)|more|open|edit|view|star|menu|details)$/i;"
    " const add = (id, name) => {"
    "   if (!id || id.length < 25 || seen.has(id) || id.includes('googleusercontent')) return;"
    "   const rawName = (name || '').replace(/\\s+/g, ' ').trim();"
    "   if (/^open\\s+(sheet|spreadsheet|doc|document|form|slide|slides|presentation|file|container)$/i.test(rawName)) return;"
    "   seen.add(id);"
    "   const cleanName = rawName.slice(0, 90) || ('Script ' + id.slice(0, 8));"
    "   out.push({ id, name: cleanName });"
    " };"
    " document.querySelectorAll('[data-script-id], a[href*=\"/home/projects/\"], a[href*=\"script.google.com\"][href*=\"/d/\"]').forEach(el => {"
    "   const href = el.getAttribute('href') || '';"
    "   if (href && (href.includes('docs.google.com/') || href.includes('drive.google.com/'))) return;"
    "   const id = el.getAttribute('data-script-id') || (href.match(/(?:home\\/projects|macros\\/d|d)\\/([A-Za-z0-9_-]{25,})/) || [])[1];"
    "   if (!id) return;"
    "   const row = el.closest('[role=\"row\"], tr, li') || el;"
    "   const lines = (row.innerText || '').split('\\n').map(s => s.trim()).filter(s => s && !skipLabel.test(s));"
    "   const labelAttr = (el.getAttribute('aria-label') || el.getAttribute('title') || '').trim();"
    "   const title = lines[0] || (!skipLabel.test(labelAttr) ? labelAttr : '');"
    "   add(id, title);"
    " });"
    " if (!out.length) {"
    "   const raw = document.documentElement.innerHTML;"
    "   const rx = /data-script-id=[\"']([A-Za-z0-9_-]{25,})[\"']/g;"
    "   let m; while ((m = rx.exec(raw)) !== null) add(m[1], '');"
    " }"
    " const json = JSON.stringify(out, null, 2);"
    " try { copy(json); } catch (_) {}"
    " try { navigator.clipboard && navigator.clipboard.writeText(json); } catch (_) {}"
    " if (out.length) {"
    "   const a = document.createElement('a');"
    "   a.href = URL.createObjectURL(new Blob([json], { type: 'application/json' }));"
    "   a.download = 'apps-script-projects.json';"
    "   document.body.appendChild(a); a.click(); a.remove();"
    " }"
    " console.log('Extracted ' + out.length + ' Apps Script projects! Copied to clipboard & downloaded apps-script-projects.json.');"
    " return out.length + ' projects extracted';"
    "})();"
)

THEMES = {
    "dark": {
        "bg": "#0b1120",
        "panel": "#111a2e",
        "card": "#131e35",
        "input": "#1a2640",
        "input_hover": "#233354",
        "border": "#2a3a58",
        "win_border": "#334568",
        "text": "#f1f5f9",
        "muted": "#94a3b8",
        "placeholder": "#64748b",
        "accent": "#2563eb",
        "accent_hover": "#1d4ed8",
        "success": "#059669",
        "success_hover": "#047857",
        "danger": "#dc2626",
        "danger_hover": "#b91c1c",
        "warn": "#f59e0b",
        "prog_track": "#1d2a44",
        "prog_fill": "#38bdf8",
        "console_bg": "#060b16",
        "console_fg": "#34d399",
        "row_alt": "#16223b",
        "row_sel": "#2563eb",
        "scroll_thumb": "#334568",
        "scroll_hover": "#4b628f",
        "shadow_rgb": (0, 0, 0),
        "shadow_alpha": 92,
        "toggle_bg": "#1e2c48",
        "toggle_hover": "#2b3e63",
        "toggle_fg": "#fbbf24",
        "btn_sec_bg": "#1a2640",
        "btn_sec_hover": "#253556",
        "btn_sec_border": "#314466",
    },
    "light": {
        "bg": "#f1f5f9",
        "panel": "#ffffff",
        "card": "#ffffff",
        "input": "#f1f5f9",
        "input_hover": "#e2e8f0",
        "border": "#cbd5e1",
        "win_border": "#cbd5e1",
        "text": "#0f172a",
        "muted": "#64748b",
        "placeholder": "#94a3b8",
        "accent": "#2563eb",
        "accent_hover": "#1d4ed8",
        "success": "#059669",
        "success_hover": "#047857",
        "danger": "#dc2626",
        "danger_hover": "#b91c1c",
        "warn": "#d97706",
        "prog_track": "#e2e8f0",
        "prog_fill": "#0284c7",
        "console_bg": "#0f172a",
        "console_fg": "#e2e8f0",
        "row_alt": "#f8fafc",
        "row_sel": "#2563eb",
        "scroll_thumb": "#94a3b8",
        "scroll_hover": "#64748b",
        "shadow_rgb": (15, 23, 42),
        "shadow_alpha": 40,
        "toggle_bg": "#e2e8f0",
        "toggle_hover": "#cbd5e1",
        "toggle_fg": "#1e293b",
        "btn_sec_bg": "#e8edf4",
        "btn_sec_hover": "#dbe3ee",
        "btn_sec_border": "#cbd5e1",
    },
}


# ---------------- Local App Storage (Zero Personal Data in Source Code) ----------------

def get_app_data_dir() -> Path:
    if os.name == "nt":
        base = Path(os.environ.get("LOCALAPPDATA") or str(Path.home()))
    elif sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support"
    else:
        base = Path(os.environ.get("XDG_DATA_HOME") or (Path.home() / ".local" / "share"))
    folder = base / "AppsScriptExporter"
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def get_cache_file() -> Path:
    return get_app_data_dir() / "session_cache.json"


def get_oauth_client_file() -> Path:
    return get_app_data_dir() / "oauth_client.json"


def get_oauth_token_file() -> Path:
    return get_app_data_dir() / "oauth_token.json"


def get_ai_config_file() -> Path:
    return get_app_data_dir() / "gemini_ai.json"


def get_guide_override_file() -> Path:
    return get_app_data_dir() / "setup_guide_override.json"


AI_MODEL_AUTO = "auto"
SETUP_GUIDE_SCHEMA_VERSION = 2

DEFAULT_SETUP_GUIDE_STEPS: list[dict] = [
    {
        "step": "01",
        "title": "Turn ON Apps Script API (Account Toggle)",
        "purpose": "Allows your Google account to connect with the Apps Script API.",
        "bullets": [
            "Click 'Open User Settings' on the right.",
            "Locate 'Google Apps Script API' on the page.",
            "Switch the toggle ON (it is OFF by default for Google accounts).",
        ],
        "button_text": "Open User Settings",
        "url": "https://script.google.com/home/usersettings",
    },
    {
        "step": "02",
        "title": "Create a Free Google Cloud Project",
        "purpose": "Creates your own free personal workspace (no card or billing needed).",
        "bullets": [
            "Click 'Create Project' and sign in with your Google account.",
            "Enter any project name (for example: Apps Script Exporter).",
            "Click 'Create' and wait a few seconds for Google Cloud to select it.",
        ],
        "button_text": "Create Project",
        "url": "https://console.cloud.google.com/projectcreate",
    },
    {
        "step": "03",
        "title": "Enable Google Apps Script API",
        "purpose": "Required to read and download your JS, HTML, and JSON code files.",
        "bullets": [
            "Confirm your new project is selected in the top-left project picker.",
            "Click 'Open Apps Script API' to open its API Library page.",
            "Click the blue 'Enable' button and wait for it to activate.",
        ],
        "button_text": "Open Apps Script API",
        "url": "https://console.cloud.google.com/apis/library/script.googleapis.com",
    },
    {
        "step": "04",
        "title": "Enable Google Drive API",
        "purpose": "Required to automatically list your standalone Apps Script projects.",
        "bullets": [
            "Confirm the same project is still selected at the top of Cloud Console.",
            "Click 'Open Drive API' to open the Google Drive API Library page.",
            "Click the blue 'Enable' button (same one-time setup, completely free).",
        ],
        "button_text": "Open Drive API",
        "url": "https://console.cloud.google.com/apis/library/drive.googleapis.com",
    },
    {
        "step": "05",
        "title": "Configure Google Auth Branding (Overview)",
        "purpose": "Completes the one-time OAuth app consent setup before adding test users.",
        "bullets": [
            "Click 'Open Auth Overview' and click 'Get Started' (if shown).",
            "Enter App name & User support email, then pick 'External' under Audience.",
            "Enter Contact email, accept the User Data Policy, and click 'Create'.",
        ],
        "button_text": "Open Auth Overview",
        "url": "https://console.cloud.google.com/auth/overview",
    },
    {
        "step": "06",
        "title": "Add Your Gmail as a Test User (Required!)",
        "purpose": "Without this step, Google blocks sign-in with 'Error 403: access_denied'.",
        "bullets": [
            "Click 'Open Audience Page' (or select 'Audience' in the left sidebar).",
            "Scroll down to the 'Test users' section and click '+ Add users'.",
            "Enter your exact Gmail address and click 'Save'.",
        ],
        "button_text": "Open Audience Page",
        "url": "https://console.cloud.google.com/auth/audience",
    },
    {
        "step": "07",
        "title": "Create Desktop OAuth Client & Load credentials.json",
        "purpose": "Downloads your credentials.json file so you can sign in right away.",
        "bullets": [
            "Click 'Open OAuth Clients' (or 'Clients' in the sidebar) and click '+ Create Client'.",
            "Set Application type to 'Desktop app', enter a name, click 'Create', then 'Download JSON'.",
            "Click 'Load credentials.json' below, pick the file, and Sign In (click 'Continue' on the test-app notice).",
        ],
        "button_text": "Open OAuth Clients",
        "url": "https://console.cloud.google.com/auth/clients",
    },
]


def load_ai_config() -> dict:
    p = get_ai_config_file()
    if p.exists():
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                raw_model = str(data.get("model") or AI_MODEL_AUTO).strip()
                if not raw_model:
                    raw_model = AI_MODEL_AUTO
                return {
                    "api_key": str(data.get("api_key") or "").strip(),
                    "model": raw_model,
                }
        except Exception:
            pass
    return {"api_key": "", "model": AI_MODEL_AUTO}


def save_ai_config(api_key: str, model: str = AI_MODEL_AUTO):
    try:
        get_ai_config_file().write_text(
            json.dumps(
                {
                    "api_key": (api_key or "").strip(),
                    "model": (model or AI_MODEL_AUTO).strip(),
                },
                indent=2,
            ),
            encoding="utf-8",
        )
    except Exception:
        pass


_EXCLUDED_GEMINI_MODEL_TOKENS = (
    "embedding",
    "aqa",
    "imagen",
    "veo",
    "lyria",
    "tts",
    "-image",
    "image-generation",
    "image-preview",
    "nano-banana",
    "transcribe",
    "native-audio",
    "audio-preview",
    "robotics",
    "computer-use",
    "deep-research",
    "customtools",
    "live-",
    "-live",
    "vision",
    "bisection",
)


def classify_gemini_model_tier(model_id: str, display_name: str = "", description: str = "") -> str:
    """
    Classifies a Gemini text-generation model into 'free' (Free Tier eligible) or 'paid' (Paid Tier only).
    Google's ListModels API does not expose a billing tier field, so we classify using official
    Gemini API tier conventions (Flash / Flash-Lite / Hydrogen / Helium = Free Tier;
    Pro / Ultra / Argon / Carbon / Neon / Omni = Paid Tier).
    """
    mid = (model_id or "").lower()
    disp = (display_name or "").lower()
    desc = (description or "").lower()

    # Paid-only flagship / Pro / Omni families
    if "omni" in mid or "omni" in disp:
        return "paid"
    if any(tok in mid for tok in ("-pro", "pro-", "ultra", "argon", "carbon", "neon", "spark")):
        if "flash" not in mid and "lite" not in mid:
            return "paid"
    if any(tok in disp for tok in ("argon", "carbon", "neon", "ultra")):
        if "flash" not in disp and "lite" not in disp:
            return "paid"

    # Free-tier eligible fast / lightweight families
    if any(tok in mid for tok in ("flash", "lite", "hydrogen", "helium", "nano")):
        return "free"
    if any(tok in disp for tok in ("flash", "lite", "hydrogen", "helium", "nano")):
        return "free"

    if "paid only" in desc or "paid tier" in desc:
        return "paid"
    return "free"


def _gemini_model_priority_key(item: dict) -> tuple:
    """Sorts confirmed reliable Free Tier & newest stable models first within each tier."""
    mid = (item.get("id") or "").lower()
    # Extract numeric generation (e.g., gemini-3.8-flash -> (3, 8); gemini-4-hydrogen -> (4, 1))
    m_ver = re.search(r"gemini-(\d+)(?:\.(\d+))?", mid)
    if m_ver:
        major = int(m_ver.group(1))
        minor = int(m_ver.group(2) or 0)
        # Prefer confirmed Free Tier Gemini 4 Hydrogen slightly ahead of Gemini 4 Helium
        if major == 4 and "hydrogen" in mid:
            minor = 6
        elif major == 4 and "helium" in mid:
            minor = 5
        elif major == 4 and "carbon" in mid:
            minor = 4
        elif major == 4 and "neon" in mid:
            minor = 3
        elif major == 4 and "argon" in mid:
            minor = 2
    elif "hydrogen" in mid:
        major, minor = 4, 6
    elif "helium" in mid:
        major, minor = 4, 5
    elif "carbon" in mid:
        major, minor = 4, 4
    elif "neon" in mid:
        major, minor = 4, 3
    elif "argon" in mid:
        major, minor = 4, 2
    else:
        major, minor = 0, 0

    is_legacy = 1 if re.search(r"gemini-(1\.0|1\.5|2\.0)\b", mid) else 0
    is_dated_or_exp = 1 if re.search(r"(-\d{2}-\d{2}|-\d{3}|-exp\b|experimental)", mid) else 0
    is_preview = 1 if "preview" in mid else 0
    is_latest_alias = 1 if mid.endswith("-latest") else 0
    # Within Free Tier prefer standard Flash / Hydrogen ahead of Flash-Lite (same major.minor)
    is_lite = 1 if "lite" in mid else 0

    return (
        is_legacy,       # non-legacy first
        -major,          # higher major version first
        -minor,          # higher minor version first
        is_dated_or_exp, # stable aliases before dated/exp snapshots
        is_preview,      # stable before preview
        is_lite,         # flash before flash-lite
        -is_latest_alias,
        mid,
    )


def parse_gemini_models_payload(raw_models: list[dict]) -> dict[str, list[dict]]:
    """Filters and splits raw Gemini ListModels entries into sorted 'free' and 'paid' model lists."""
    all_usable: list[dict] = []
    seen: set[str] = set()

    for m in raw_models or []:
        if not isinstance(m, dict):
            continue
        methods = m.get("supportedGenerationMethods") or []
        if "generateContent" not in methods:
            continue
        raw_name = str(m.get("name") or "").strip()
        model_id = raw_name.split("/")[-1].strip()
        if not model_id or model_id in seen:
            continue
        low = model_id.lower()
        if not low.startswith("gemini-"):
            continue
        if any(ex in low for ex in _EXCLUDED_GEMINI_MODEL_TOKENS):
            continue
        seen.add(model_id)
        disp = str(m.get("displayName") or model_id).strip()
        desc = str(m.get("description") or "").strip()
        tier = classify_gemini_model_tier(model_id, disp, desc)
        all_usable.append({
            "id": model_id,
            "display_name": disp,
            "tier": tier,
            "description": desc,
        })

    # Filter out retired legacy generations (1.0 / 1.5 / 2.0) when newer models exist
    modern = [m for m in all_usable if not re.search(r"^gemini-(1\.0|1\.5|2\.0)\b", m["id"].lower())]
    selected_pool = modern if modern else all_usable

    free_list = sorted([m for m in selected_pool if m["tier"] == "free"], key=_gemini_model_priority_key)
    paid_list = sorted([m for m in selected_pool if m["tier"] == "paid"], key=_gemini_model_priority_key)
    return {"free": free_list, "paid": paid_list}


def list_gemini_models(api_key: str, log_fn=None) -> dict[str, list[dict]]:
    """Queries Google's live Gemini ListModels API for this API key and returns {'free': [...], 'paid': [...]}."""
    key = (api_key or "").strip()
    if not key:
        raise RuntimeError("Please enter your Gemini API key first.")

    raw_models: list[dict] = []
    page_token = ""
    for _ in range(5):
        url = "https://generativelanguage.googleapis.com/v1beta/models?pageSize=200"
        if page_token:
            url += f"&pageToken={urllib.parse.quote(page_token)}"
        req = urllib.request.Request(
            url,
            headers={"x-goog-api-key": key, "Accept": "application/json"},
            method="GET",
        )
        try:
            with urllib.request.urlopen(req, timeout=25) as resp:
                payload = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as he:
            err_body = ""
            try:
                err_body = he.read().decode("utf-8", errors="replace")[:260]
            except Exception:
                pass
            if he.code in (400, 401, 403):
                raise RuntimeError(
                    "Invalid or unauthorized Gemini API key. Check your key at https://aistudio.google.com/apikey."
                )
            raise RuntimeError(f"Could not fetch models from Gemini API (HTTP {he.code}: {err_body or he.reason}).")
        except Exception as e:
            raise RuntimeError(f"Could not connect to Gemini API: {e}")

        raw_models.extend(payload.get("models") or [])
        page_token = str(payload.get("nextPageToken") or "").strip()
        if not page_token:
            break

    grouped = parse_gemini_models_payload(raw_models)
    if log_fn:
        log_fn(
            f"[AI] Discovered {len(grouped['free'])} Free Tier and {len(grouped['paid'])} Paid Tier Gemini models."
        )
    if not grouped["free"] and not grouped["paid"]:
        raise RuntimeError("No Gemini text-generation models were returned for this API key.")
    return grouped


def is_allowed_google_setup_url(url: str) -> bool:
    try:
        parsed = urllib.parse.urlparse((url or "").strip())
        if parsed.scheme != "https":
            return False
        host = (parsed.hostname or "").lower()
        return host in (
            "script.google.com",
            "console.cloud.google.com",
            "aistudio.google.com",
            "developers.google.com",
            "support.google.com",
        ) or host.endswith(".google.com")
    except Exception:
        return False


def validate_setup_guide_steps(raw_steps) -> list[dict]:
    if not isinstance(raw_steps, list):
        return []
    cleaned: list[dict] = []
    for idx, item in enumerate(raw_steps[:9], start=1):
        if not isinstance(item, dict):
            continue
        title = re.sub(r"\s+", " ", str(item.get("title") or "")).strip()
        # Strip redundant leading step numbers (e.g. '5. ', '05 - ', 'Step 5:') since UI shows the step badge
        title = re.sub(r"^(?:step\s*)?0?\d+\s*[.):\-–—]\s*", "", title, flags=re.I).strip()[:110]
        purpose = re.sub(r"\s+", " ", str(item.get("purpose") or "")).strip()[:180]
        raw_bullets = item.get("bullets") or []
        if isinstance(raw_bullets, str):
            raw_bullets = [ln.strip(" -•*\t") for ln in raw_bullets.splitlines() if ln.strip()]
        bullets = [
            re.sub(r"^\d+\s*[.)]\s*", "", re.sub(r"\s+", " ", str(b)).strip()).strip()[:220]
            for b in raw_bullets
            if str(b).strip()
        ][:5]
        btn = re.sub(r"\s+", " ", str(item.get("button_text") or "Open Page")).strip()[:36]
        url = str(item.get("url") or "").strip()
        if not title or not bullets:
            continue
        if not is_allowed_google_setup_url(url):
            # Safely fall back to matching built-in Google Console URL if AI returned a non-Google URL
            fallback_idx = min(idx - 1, len(DEFAULT_SETUP_GUIDE_STEPS) - 1)
            url = DEFAULT_SETUP_GUIDE_STEPS[fallback_idx]["url"]
        cleaned.append({
            "step": f"{len(cleaned) + 1:02d}",
            "title": title,
            "purpose": purpose,
            "bullets": bullets,
            "button_text": btn or "Open Page",
            "url": url,
        })
    return cleaned if len(cleaned) >= 5 else []


def load_setup_guide_data() -> tuple[list[dict], str]:
    p = get_guide_override_file()
    if p.exists():
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
            if isinstance(data, dict) and int(data.get("schema_version") or 1) >= SETUP_GUIDE_SCHEMA_VERSION:
                steps = validate_setup_guide_steps(data.get("steps"))
                if steps:
                    ts = str(data.get("updated_at") or "").strip()
                    mdl = str(data.get("model") or "Gemini AI").strip()
                    meta = f"Live AI Guide ({mdl}" + (f" • updated {ts}" if ts else "") + ")"
                    return steps, meta
        except Exception:
            pass
    return [dict(s) for s in DEFAULT_SETUP_GUIDE_STEPS], ""


def extract_json_from_ai_text(raw_text: str):
    s = (raw_text or "").strip()
    if not s:
        raise ValueError("Empty response from Gemini API.")
    fence = re.search(r"```(?:json)?\s*([\s\S]*?)\s*```", s, re.I)
    if fence:
        s = fence.group(1).strip()
    try:
        return json.loads(s)
    except Exception:
        pass
    m_obj = re.search(r"(\{[\s\S]*\})", s)
    if m_obj:
        return json.loads(m_obj.group(1))
    m_arr = re.search(r"(\[[\s\S]*\])", s)
    if m_arr:
        return json.loads(m_arr.group(1))
    raise ValueError("Could not parse valid JSON from Gemini API response.")


def _extract_gemini_http_error_summary(err_body: str, fallback_reason: str) -> str:
    try:
        parsed = json.loads(err_body)
        if isinstance(parsed, dict) and isinstance(parsed.get("error"), dict):
            msg = str(parsed["error"].get("message") or "").strip()
            if msg:
                return msg[:220]
    except Exception:
        pass
    clean = re.sub(r"\s+", " ", (err_body or fallback_reason or "")).strip()
    return clean[:220]


OFFICIAL_GOOGLE_OAUTH_DOC_URLS = (
    ("Google Workspace — Create OAuth Credentials", "https://developers.google.com/workspace/guides/create-credentials"),
    ("Google Workspace — Configure OAuth Consent / Audience", "https://developers.google.com/workspace/guides/configure-oauth-consent"),
    ("Google Apps Script API — Enable Guide", "https://developers.google.com/apps-script/api/how-tos/enable"),
)


def _strip_html_to_clean_text(raw_html: str, max_chars: int = 3600) -> str:
    """Extracts readable documentation text from an official Google Developers HTML page."""
    if not raw_html:
        return ""
    body = raw_html
    m_art = re.search(r"<article\b[^>]*>([\s\S]*?)</article>", body, re.I)
    if m_art:
        body = m_art.group(1)
    else:
        m_main = re.search(r"<main\b[^>]*>([\s\S]*?)</main>", body, re.I)
        if m_main:
            body = m_main.group(1)
    body = re.sub(r"<(script|style|noscript|svg|nav|header|footer|aside)\b[^>]*>[\s\S]*?</\1>", " ", body, flags=re.I)
    body = re.sub(r"<(h[1-6]|p|li|tr|br|div)\b[^>]*>", "\n", body, flags=re.I)
    body = re.sub(r"<[^>]+>", " ", body)
    body = html.unescape(body)
    lines = [re.sub(r"\s+", " ", ln).strip() for ln in body.splitlines()]
    lines = [ln for ln in lines if len(ln) >= 4]
    text = "\n".join(lines)
    return text[:max_chars]


def fetch_official_google_oauth_docs_context(log_fn=None) -> str:
    """
    Directly fetches public official Google Developers documentation over HTTPS (100% free, zero API quota)
    so Gemini always formats today's real Google Cloud Console / Auth Platform menus even on a Free Tier key.
    """
    chunks: list[str] = []
    for label, doc_url in OFFICIAL_GOOGLE_OAUTH_DOC_URLS:
        try:
            req = urllib.request.Request(
                doc_url,
                headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppsScriptExporter/1.0"},
                method="GET",
            )
            with urllib.request.urlopen(req, timeout=7) as resp:
                raw = resp.read().decode("utf-8", errors="replace")
            clean = _strip_html_to_clean_text(raw, max_chars=3400)
            if clean:
                chunks.append(f"=== {label} ({doc_url}) ===\n{clean}")
        except Exception:
            continue
    if log_fn and chunks:
        log_fn(f"[AI] Loaded {len(chunks)} live official Google Developers documentation pages as context.")
    return "\n\n".join(chunks)


def fetch_latest_setup_guide_via_gemini(
    api_key: str,
    model: str = AI_MODEL_AUTO,
    discovered_models: dict | None = None,
    log_fn=None,
) -> tuple[list[dict], str]:
    """
    Uses the user's own Gemini API key to generate the latest Google Cloud Console / Google Auth Platform
    setup guide in our strict card JSON schema so it always renders natively in our Dark/Light theme.
    - Fetches live public Google Developers docs directly via HTTPS (no Paid Search Grounding needed!).
    - Uses standard generateContent (with JSON responseMimeType) so Free Tier Gmail API keys never hit
      the Search Grounding HTTP 429 block.
    - When model == 'auto', dynamically queries live models for the API key and tries available Free Tier
      models in priority order until one succeeds (automatically skipping 404/429 models).
    - Never modifies Python source code — only returns strictly validated guide JSON.
    """
    key = (api_key or "").strip()
    if not key:
        raise RuntimeError("Please enter your Gemini API key first.")

    selected = (model or AI_MODEL_AUTO).strip()
    is_auto = selected.lower() == AI_MODEL_AUTO

    candidate_models: list[str] = []
    if is_auto:
        grouped = discovered_models if (
            isinstance(discovered_models, dict)
            and (discovered_models.get("free") or discovered_models.get("paid"))
        ) else list_gemini_models(key, log_fn=log_fn)

        free_ids = [m["id"] for m in (grouped.get("free") or []) if m.get("id")]
        paid_ids = [m["id"] for m in (grouped.get("paid") or []) if m.get("id")]
        # Auto mode strictly uses Free Tier models; only falls back to Paid if API returned zero Free models
        candidate_models = free_ids if free_ids else paid_ids
        if not candidate_models:
            raise RuntimeError("No available Gemini models were found for this API key.")
    else:
        bare_id = selected.split("/")[-1].strip()
        candidate_models = [bare_id]

    live_docs_context = fetch_official_google_oauth_docs_context(log_fn=log_fn)
    today_str = datetime.now().strftime("%Y-%m-%d")

    docs_section = (
        "\n\nLIVE OFFICIAL GOOGLE DOCUMENTATION FETCHED TODAY (use these exact current menu names & steps):\n"
        f"{live_docs_context}\n"
        if live_docs_context
        else ""
    )

    prompt = (
        f"Today's date is {today_str}. Create the clearest, most up-to-date beginner step-by-step setup guide "
        "for setting up a FREE personal Desktop App OAuth client (credentials.json) in Google Cloud Console / "
        "Google Auth Platform for a local read-only Google Apps Script Exporter desktop app.\n\n"
        "Return ONLY a single valid JSON object (no markdown fences, no extra text) matching this exact schema:\n"
        "{\n"
        '  "steps": [\n'
        "    {\n"
        '      "title": "Short step title (max 60 chars)",\n'
        '      "purpose": "One short sentence explaining why this step is needed",\n'
        '      "bullets": ["Short click-by-click instruction 1", "Short instruction 2", "Short instruction 3"],\n'
        '      "button_text": "Short button label (2-4 words)",\n'
        '      "url": "https://... (official google.com URL)"\n'
        "    }\n"
        "  ]\n"
        "}\n\n"
        "Include these exact 7 cards in order, using plain, beginner-friendly English (do NOT put step numbers inside the title string, and do NOT add an extra script-listing step after downloading credentials.json):\n"
        "1. Turn ON Google Apps Script API user toggle (url: https://script.google.com/home/usersettings)\n"
        "2. Create a free Google Cloud project (url: https://console.cloud.google.com/projectcreate)\n"
        "3. Enable 'Google Apps Script API' in the API Library (url: https://console.cloud.google.com/apis/library/script.googleapis.com)\n"
        "4. Enable 'Google Drive API' in the API Library (url: https://console.cloud.google.com/apis/library/drive.googleapis.com)\n"
        "5. Configure Google Auth Platform Branding / Overview — click Get Started, enter App name & User support email, pick External, enter Contact email, accept policy, and click Create (url: https://console.cloud.google.com/auth/overview)\n"
        "6. Add Your Gmail as a Test User — open Audience, scroll to Test users, click + Add users, enter your exact Gmail, and click Save; warn clearly that skipping this causes Error 403: access_denied (url: https://console.cloud.google.com/auth/audience)\n"
        "7. Create Desktop OAuth Client & Load credentials.json — open Clients, click + Create Client, pick Desktop app, click Create & Download JSON, then click 'Load credentials.json' below and Sign In (click Continue on test-app notice) (url: https://console.cloud.google.com/auth/clients)\n"
        "Keep every step crisp (3 bullets each) so it renders cleanly in our desktop UI cards."
        f"{docs_section}"
    )

    attempt_errors: list[str] = []
    quota_hits = 0

    for mdl in candidate_models:
        bare = mdl.split("/")[-1].strip()
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{urllib.parse.quote(bare)}:generateContent"
        # Standard generateContent (Free Tier compatible): try strict JSON mode first, fallback to plain text JSON if 400
        for use_json_mime in (True, False):
            gen_cfg: dict = {"temperature": 0.2}
            if use_json_mime:
                gen_cfg["responseMimeType"] = "application/json"
            payload = {
                "contents": [{"parts": [{"text": prompt}]}],
                "generationConfig": gen_cfg,
            }
            body = json.dumps(payload).encode("utf-8")
            req = urllib.request.Request(
                url,
                data=body,
                headers={
                    "Content-Type": "application/json",
                    "x-goog-api-key": key,
                },
                method="POST",
            )
            try:
                if log_fn:
                    mode_txt = "JSON mode" if use_json_mime else "plain text mode"
                    log_fn(f"[AI] Trying {bare} ({mode_txt})...")
                with urllib.request.urlopen(req, timeout=45) as resp:
                    resp_json = json.loads(resp.read().decode("utf-8"))
                cands = resp_json.get("candidates") or []
                parts = ((cands[0].get("content") or {}).get("parts") or []) if cands else []
                text_out = "\n".join(str(pt.get("text") or "") for pt in parts if pt.get("text")).strip()
                parsed = extract_json_from_ai_text(text_out)
                raw_steps = parsed.get("steps") if isinstance(parsed, dict) else parsed
                validated = validate_setup_guide_steps(raw_steps)
                if not validated:
                    raise ValueError("Gemini returned an incomplete step list.")
                if log_fn:
                    log_fn(f"[AI] Guide updated successfully using {bare}.")
                return validated, bare
            except urllib.error.HTTPError as he:
                err_body = ""
                try:
                    err_body = he.read().decode("utf-8", errors="replace")[:500]
                except Exception:
                    pass
                summary = _extract_gemini_http_error_summary(err_body, he.reason)
                if log_fn:
                    log_fn(f"[AI] {bare} returned HTTP {he.code}: {summary}")

                if he.code in (401, 403):
                    low_s = summary.lower()
                    if "api key" in low_s or "unauthenticated" in low_s or "invalid" in low_s or not is_auto:
                        raise RuntimeError(
                            f"API key / permission error on {bare} (HTTP {he.code}): {summary}"
                        )
                    attempt_errors.append(f"{bare}: HTTP {he.code}")
                    break

                if he.code == 404:
                    attempt_errors.append(f"{bare}: unavailable (404)")
                    if not is_auto:
                        raise RuntimeError(
                            f"Model '{bare}' is not available for your API key (HTTP 404).\n\n"
                            f"{summary}\n\n"
                            "Tip: Click 'Apply / Search' to load active models or select 'Auto (Best Free Model)'."
                        )
                    break

                if he.code == 429:
                    quota_hits += 1
                    attempt_errors.append(f"{bare}: quota/rate limit (429)")
                    if not is_auto:
                        tier = classify_gemini_model_tier(bare)
                        hint = (
                            "This model requires a Paid billing tier (limit: 0 on Free Tier). Switch to a Free Tier model or 'Auto (Best Free Model)'."
                            if tier == "paid"
                            else "Free tier quota or rate limit hit on this model. Wait a minute or select 'Auto (Best Free Model)'."
                        )
                        raise RuntimeError(f"Quota / rate limit reached on '{bare}' (HTTP 429).\n\n{hint}")
                    # Try next available Free model in Auto mode
                    break

                if he.code == 400 and use_json_mime:
                    # Some models don't support responseMimeType -> retry same model without it
                    continue

                attempt_errors.append(f"{bare}: HTTP {he.code} ({summary})")
                break
            except Exception as e:
                attempt_errors.append(f"{bare}: {e}")
                if not use_json_mime:
                    break
                continue

    if quota_hits > 0 and quota_hits >= max(1, len(candidate_models) // 2):
        raise RuntimeError(
            "Your Gemini API Free Tier quota / rate limit was reached across available models (HTTP 429).\n\n"
            "• Wait ~60 seconds and click 'Fetch Latest Guide' again, OR\n"
            "• Check your project's free quota status at https://aistudio.google.com/rate-limit."
        )
    detail = "; ".join(attempt_errors[:4]) or "unknown error"
    raise RuntimeError(f"Could not refresh guide via Gemini API.\nTried: {detail}")


def is_corrupted_oauth_script_entry(entry: dict) -> bool:
    """Detects accidentally imported Google OAuth client_id entries so they are auto-cleaned."""
    if not isinstance(entry, dict):
        return True
    sid = str(entry.get("id") or "")
    name = str(entry.get("name") or "")
    if '"installed"' in name or '"client_id"' in name or '"web"' in name:
        return True
    if "googleusercontent.com" in sid or "googleusercontent.com" in name:
        return True
    if re.match(r"^\d{10,}-[a-z0-9]{20,}$", sid):
        return True
    return False


def is_container_link_entry(entry: dict) -> bool:
    """Detects Google Sheets/Docs/Forms/Slides container link entries (e.g. 'Open Sheet') accidentally extracted via /d/ links."""
    if not isinstance(entry, dict):
        return True
    name = re.sub(r"\s+", " ", str(entry.get("name") or "")).strip()
    if re.match(r"^open\s+(sheet|spreadsheet|doc|document|form|slide|slides|presentation|file|container)$", name, re.I):
        return True
    return False


def load_cache() -> dict:
    p = get_cache_file()
    if p.exists():
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                data.setdefault("theme", "dark")
                data.setdefault("out_dir", DEFAULT_OUT_DIR)
                data.setdefault("last_email", "")
                data.setdefault("last_project_by_email", {})
                data.setdefault("saved_scripts", {})
                data.setdefault("single_window_mode", True)
                data.setdefault("sort_order", "Latest Updated")
                data.setdefault("enable_drive_scope", False)
                data.setdefault("use_clasp_mode", False)
                data.setdefault("export_mode", "folder")
                data.setdefault("export_format", "Original (.js/.html/.json)")
                if data.get("export_mode") not in ("folder", "zip"):
                    data["export_mode"] = "folder"
                dirty = False
                for acct, lst in list(data.get("saved_scripts", {}).items()):
                    if isinstance(lst, list):
                        cleaned = [x for x in lst if not is_corrupted_oauth_script_entry(x) and not is_container_link_entry(x)]
                        if len(cleaned) != len(lst):
                            data["saved_scripts"][acct] = cleaned
                            dirty = True
                for acct, item in list(data.get("last_project_by_email", {}).items()):
                    if is_corrupted_oauth_script_entry(item) or is_container_link_entry(item):
                        data["last_project_by_email"].pop(acct, None)
                        dirty = True
                if dirty:
                    save_cache(data)
                return data
        except Exception:
            pass
    return {
        "theme": "dark",
        "out_dir": DEFAULT_OUT_DIR,
        "last_email": "",
        "last_project_by_email": {},
        "saved_scripts": {},
        "single_window_mode": True,
        "sort_order": "Latest Updated",
        "enable_drive_scope": False,
        "use_clasp_mode": False,
        "export_mode": "folder",
        "export_format": "Original (.js/.html/.json)",
    }


def save_cache(data: dict):
    try:
        get_cache_file().write_text(json.dumps(data, indent=2), encoding="utf-8")
    except Exception:
        pass


# ---------------- OAuth Client (Desktop JSON) & PKCE Helpers ----------------

def looks_like_oauth_credentials_json(raw_text: str) -> bool:
    s = (raw_text or "").strip()
    if not s.startswith("{"):
        return False
    try:
        parsed = json.loads(s)
        if isinstance(parsed, dict) and ("installed" in parsed or "web" in parsed):
            blk = parsed.get("installed") or parsed.get("web") or {}
            if isinstance(blk, dict) and "client_id" in blk:
                return True
    except Exception:
        pass
    return False


def validate_oauth_client_json(raw_text: str) -> tuple[dict | None, str]:
    """Validates a Google Cloud Desktop App OAuth credentials.json file."""
    try:
        parsed = json.loads(raw_text)
    except Exception as e:
        return None, f"Invalid JSON file: {e}"
    if not isinstance(parsed, dict):
        return None, "Invalid credentials format."
    cfg = parsed.get("installed")
    if not isinstance(cfg, dict):
        if "web" in parsed:
            return None, (
                "This file is a 'Web application' OAuth client. In Google Cloud Console, "
                "please create an OAuth Client ID with the 'Desktop app' type and download its JSON."
            )
        return None, "Missing 'installed' block. Please select a Google Cloud Desktop OAuth credentials.json file."
    client_id = (cfg.get("client_id") or "").strip()
    if not client_id or not client_id.endswith(".apps.googleusercontent.com"):
        return None, "A valid Google client_id was not found in this file."
    cleaned = {
        "client_id": client_id,
        "client_secret": (cfg.get("client_secret") or "").strip(),
        "auth_uri": (cfg.get("auth_uri") or "https://accounts.google.com/o/oauth2/auth").strip(),
        "token_uri": (cfg.get("token_uri") or "https://oauth2.googleapis.com/token").strip(),
        "project_id": (cfg.get("project_id") or "").strip(),
    }
    return cleaned, ""


def load_oauth_client() -> dict | None:
    p = get_oauth_client_file()
    if not p.exists():
        return None
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            cid = str(data.get("client_id") or "").strip()
            auth_uri = str(data.get("auth_uri") or "").strip()
            token_uri = str(data.get("token_uri") or "").strip()
            if cid.endswith(".apps.googleusercontent.com") and auth_uri and token_uri:
                return data
    except Exception:
        pass
    return None


def make_pkce_pair() -> tuple[str, str]:
    verifier = secrets.token_urlsafe(64)
    digest = hashlib.sha256(verifier.encode("ascii")).digest()
    challenge = base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")
    return verifier, challenge


def load_native_token() -> dict | None:
    p = get_oauth_token_file()
    if not p.exists():
        return None
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        if isinstance(data, dict) and (data.get("access_token") or data.get("refresh_token")):
            return data
    except Exception:
        pass
    return None


def save_native_token(tok: dict):
    try:
        get_oauth_token_file().write_text(json.dumps(tok, indent=2), encoding="utf-8")
    except Exception:
        pass


def is_clasp_mode_enabled() -> bool:
    p = get_cache_file()
    if p.exists():
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return bool(data.get("use_clasp_mode", False))
        except Exception:
            pass
    return False


def get_active_auth_mode() -> str:
    return "clasp" if is_clasp_mode_enabled() else "native"


# ---------------- Pure Parsing & Splitting Helpers ----------------

def extract_script_id(raw: str) -> str:
    s = (raw or "").strip()
    if not s:
        return ""
    m = re.search(r"script\.google\.com/(?:u/\d+/)?(?:home/projects|macros/d|d)/([A-Za-z0-9_-]{20,})", s)
    if m:
        return m.group(1)
    m2 = re.search(r"([A-Za-z0-9_-]{25,})", s)
    return m2.group(1) if m2 else s


def extract_scripts_from_text_or_html(raw: str) -> list[dict]:
    """Extracts project IDs + titles from 1-Click Extractor JSON, saved script.google.com HTML, or pasted text."""
    text = (raw or "").strip()
    if not text:
        return []
    if looks_like_oauth_credentials_json(text):
        return []

    results: list[dict] = []
    seen = set()

    # Pattern 0: JSON array from 1-Click Dashboard Extractor snippet
    if text.startswith("[") and text.endswith("]"):
        try:
            arr = json.loads(text)
            if isinstance(arr, list):
                for item in arr:
                    if isinstance(item, dict) and item.get("id"):
                        sid = extract_script_id(str(item["id"]))
                        nm = str(item.get("name") or "").strip() or f"Imported ({sid[:8]}…)"
                        entry_cand = {"id": sid, "name": nm[:90], "source": "Imported"}
                        if sid and sid not in seen and not is_corrupted_oauth_script_entry(entry_cand) and not is_container_link_entry(entry_cand):
                            seen.add(sid)
                            results.append(entry_cand)
                if results:
                    return results
        except Exception:
            pass

    # Pattern 1: data-script-id attributes inside script.google.com/home/all HTML
    for m in re.finditer(r'data-script-id=["\']([A-Za-z0-9_-]{25,})["\']', text):
        sid = m.group(1)
        if sid in seen:
            continue
        snippet = text[m.start():m.start() + 900]
        title = ""
        for tpat in (
            r'aria-label=["\']([^"\']{2,100})["\']',
            r'title=["\']([^"\']{2,100})["\']',
            r'>\s*([^<]{2,90}?)\s*</(?:div|span|a)>',
        ):
            tm = re.search(tpat, snippet)
            if tm:
                cand = html.unescape(tm.group(1)).strip()
                if cand and not re.match(r"^(more|open|edit|view|star|menu|details|open\s+(sheet|spreadsheet|doc|document|form|slide|slides|presentation|file|container))$", cand, re.I):
                    title = cand
                    break
        seen.add(sid)
        results.append({"id": sid, "name": title or f"Imported ({sid[:8]}…)", "source": "Imported"})

    # Pattern 2: Clean URL & anchor-text extraction from HTML or plain text
    for m in re.finditer(
        r"(?:https?://)?script\.google\.com/(?:u/\d+/)?(?:home/projects|macros/d|d)/([A-Za-z0-9_-]{25,})",
        text,
    ):
        sid = m.group(1)
        if sid in seen:
            continue
        name = ""
        after = text[m.end():m.end() + 260]
        am = re.search(r'>\s*([^<]{2,90}?)\s*</a>', after)
        if am:
            cand = html.unescape(am.group(1)).strip()
            if cand and "http" not in cand.lower():
                name = cand
        if not name:
            line_start = max(0, text.rfind("\n", 0, m.start()) + 1)
            prefix = text[line_start:m.start()]
            prefix = re.sub(r"<[^>]*$", "", prefix)
            prefix = re.sub(r"<[^>]+>", " ", prefix)
            prefix = re.sub(r"https?://\S*", "", prefix)
            prefix = html.unescape(prefix).strip(" -–—:\t|,;\"'")
            if 2 <= len(prefix) <= 90 and "<" not in prefix:
                name = prefix
        seen.add(sid)
        results.append({"id": sid, "name": name or f"Imported ({sid[:8]}…)", "source": "Imported"})

    # Pattern 3: Line-by-line plain IDs ("Name | ID" or "Name - ID") — skips JSON/HTML
    if "<html" not in text.lower() and "<div" not in text.lower() and not text.startswith("{"):
        for raw_line in text.splitlines():
            line = raw_line.strip()
            if not line or "googleusercontent" in line or "client_id" in line:
                continue
            m_id = re.search(r"\b([A-Za-z0-9_-]{35,})\b", line)
            if not m_id:
                continue
            sid = m_id.group(1)
            before = line[:m_id.start()].strip(" -–—:\t|,;")
            name = before[:80] if before else f"Imported ({sid[:8]}…)"
            if sid in seen or is_corrupted_oauth_script_entry({"id": sid, "name": line}) or is_container_link_entry({"id": sid, "name": name}):
                continue
            seen.add(sid)
            results.append({"id": sid, "name": name, "source": "Imported"})

    return results


WINDOWS_RESERVED_NAMES = {
    "CON", "PRN", "AUX", "NUL",
    "COM1", "COM2", "COM3", "COM4", "COM5", "COM6", "COM7", "COM8", "COM9",
    "LPT1", "LPT2", "LPT3", "LPT4", "LPT5", "LPT6", "LPT7", "LPT8", "LPT9",
}


def sanitize_folder_name(raw_name: str, fallback: str = "Apps Script Project") -> str:
    """Turns an Apps Script project name into a safe cross-platform folder / ZIP filename."""
    cleaned = re.sub(r'[<>:"/\\|?*\x00-\x1f]+', " ", str(raw_name or ""))
    cleaned = re.sub(r"\s+", " ", cleaned).strip(" .")
    if len(cleaned) > 80:
        cleaned = cleaned[:80].strip(" .")
    if not cleaned:
        cleaned = fallback
    if cleaned.upper() in WINDOWS_RESERVED_NAMES:
        cleaned = f"{cleaned}_project"
    return cleaned


def resolve_unique_export_targets(
    base_dir: Path,
    project_name: str,
    mode: str,
    fallback: str = "Apps Script Project",
) -> tuple[str, Path, Path]:
    """
    Returns (unique_name, folder_path, zip_path) inside base_dir using Chrome-style
    auto-numbering: 'Name', 'Name (1)', 'Name (2)', ... without overwriting existing exports.
    """
    safe_base = sanitize_folder_name(project_name, fallback=fallback)
    idx = 0
    while True:
        cand = safe_base if idx == 0 else f"{safe_base} ({idx})"
        folder_path = base_dir / cand
        zip_path = base_dir / f"{cand}.zip"
        if mode == "zip":
            if not zip_path.exists():
                return cand, folder_path, zip_path
        else:
            if not folder_path.exists():
                return cand, folder_path, zip_path
        idx += 1


def is_placeholder_project_name(name: str) -> bool:
    s = (name or "").strip()
    if not s:
        return True
    if s in ("Selected Apps Script Project", "Untitled Project"):
        return True
    if re.match(r"^(Saved|Imported|Script)\s*\(", s, re.I):
        return True
    return False


def fetch_project_title_readonly(script_id: str) -> str:
    """Fetches official Apps Script project title via read-only metadata GET."""
    try:
        token = extract_oauth_token()
        if not token:
            return ""
        url = f"https://script.googleapis.com/v1/projects/{urllib.parse.quote(script_id)}"
        req = urllib.request.Request(url, headers={"Authorization": f"Bearer {token}"})
        with urllib.request.urlopen(req, timeout=15) as resp:
            return str(json.loads(resp.read().decode("utf-8")).get("title") or "").strip()
    except Exception:
        return ""


def sanitize_log_line(line: str) -> str:
    if not line:
        return ""
    cleaned = re.sub(r"\x1b\[[0-9;]*m", "", line)
    cleaned = re.sub(r"https?://\S+", "[OAuth URL opened in browser]", cleaned)
    cleaned = cleaned.replace("`🔑 Authorize clasp by visiting this url:", "[AUTH]")
    if "code_challenge=" in cleaned and len(cleaned) > 140:
        return "[AUTH] Waiting for Google sign-in approval..."
    return cleaned.strip()


_CONSOLE_HWND = 0
_CONSOLE_IS_DEDICATED = False


def _get_windows_process_basename(pid: int) -> str:
    """Returns lowercase executable basename (e.g. 'python.exe', 'py.exe') for a Windows PID."""
    if os.name != "nt" or not pid:
        return ""
    try:
        kernel32 = ctypes.windll.kernel32
        PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
        hproc = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, int(pid))
        if not hproc:
            return ""
        try:
            buf_len = ctypes.c_uint32(1024)
            buf = ctypes.create_unicode_buffer(1024)
            if kernel32.QueryFullProcessImageNameW(hproc, 0, buf, ctypes.byref(buf_len)):
                return Path(buf.value).name.lower()
        finally:
            kernel32.CloseHandle(hproc)
    except Exception:
        pass
    return ""


def _is_python_launcher_exe(name: str) -> bool:
    low = (name or "").lower()
    if low in ("py.exe", "pyw.exe", "python.exe", "pythonw.exe"):
        return True
    return bool(re.match(r"^python3(\.\d+)?w?\.exe$", low))


def hide_dedicated_console_window():
    """
    On Windows, keep the terminal out of the way once the GUI opens:
    - If launched in its own dedicated console window (double-clicking exporter_gui.py,
      either directly via python.exe or via Windows Python Launcher py.exe -> python.exe),
      hide and detach it completely so it exits automatically when the GUI closes.
    - If launched from a shared CMD / PowerShell window, minimize that terminal to the taskbar.
    """
    global _CONSOLE_HWND, _CONSOLE_IS_DEDICATED
    if os.name != "nt":
        return
    try:
        kernel32 = ctypes.windll.kernel32
        user32 = ctypes.windll.user32
        hwnd = int(kernel32.GetConsoleWindow() or 0)
        if not hwnd:
            return
        _CONSOLE_HWND = hwnd
        pid_buf = (ctypes.c_uint32 * 16)()
        count = int(kernel32.GetConsoleProcessList(pid_buf, 16))
        attached_names = [
            _get_windows_process_basename(int(pid_buf[i]))
            for i in range(min(count, 16))
        ]
        is_dedicated = (count == 1) or (
            count > 0 and all(_is_python_launcher_exe(nm) for nm in attached_names if nm)
            and any(attached_names)
        )
        _CONSOLE_IS_DEDICATED = is_dedicated
        if is_dedicated:
            user32.ShowWindow(hwnd, 0)  # SW_HIDE
            kernel32.FreeConsole()
        elif user32.IsWindowVisible(hwnd):
            user32.ShowWindow(hwnd, 6)  # SW_MINIMIZE to taskbar
    except Exception:
        pass


def terminate_process_tree(proc: subprocess.Popen | None):
    """Force-terminates a subprocess and any Windows child processes so nothing holds console handles open."""
    if proc is None:
        return
    try:
        if proc.poll() is not None:
            return
        proc.terminate()
        try:
            proc.wait(timeout=0.35)
            return
        except Exception:
            pass
        if os.name == "nt":
            subprocess.run(
                ["taskkill", "/F", "/T", "/PID", str(proc.pid)],
                capture_output=True,
                creationflags=_no_window_flags(),
                timeout=2,
            )
        else:
            proc.kill()
    except Exception:
        pass


def finalize_console_cleanup():
    """Final safety cleanup on app exit so a dedicated hidden console never lingers in the background."""
    if os.name != "nt":
        return
    try:
        kernel32 = ctypes.windll.kernel32
        user32 = ctypes.windll.user32
        if _CONSOLE_IS_DEDICATED and _CONSOLE_HWND and user32.IsWindow(_CONSOLE_HWND):
            WM_CLOSE = 0x0010
            user32.PostMessageW(_CONSOLE_HWND, WM_CLOSE, 0, 0)
        kernel32.FreeConsole()
    except Exception:
        pass


def classify_browser_window_title_for_signin(title: str) -> dict:
    """
    Pure classifier for a top-level window title during OAuth sign-in.
    Distinguishes browser windows, active Google Sign-In / OAuth tabs, and Gmail/Mail tabs (2FA).
    """
    low = (title or "").strip().lower()
    if not low:
        return {"is_browser": False, "is_auth_tab": False, "is_mail_tab": False}
    browsers = ("chrome", "edge", "brave", "firefox", "opera", "vivaldi", "arc")
    is_browser = any(b in low for b in browsers)
    if not is_browser:
        return {"is_browser": False, "is_auth_tab": False, "is_mail_tab": False}

    auth_markers = (
        "sign in",
        "google accounts",
        "accounts.google",
        "choose an account",
        "access blocked",
        "authorization",
        "error 403",
        "error 400",
        "oauth",
        "localhost",
        "127.0.0.1",
        "logged in!",
        "apps script exporter",
        "2-step verification",
        "verify it's you",
        "confirm your choices",
    )
    mail_markers = ("gmail", "mail.google", "inbox (", "- mail", "outlook", "proton mail")
    is_auth = any(m in low for m in auth_markers)
    is_mail = (not is_auth) and any(m in low for m in mail_markers)
    return {"is_browser": True, "is_auth_tab": is_auth, "is_mail_tab": is_mail}


def inspect_signin_browser_state(app_hwnd: int = 0) -> dict | None:
    """
    Inspects visible browser windows & active foreground window on Windows during Google Sign-In.
    Detects both closing the entire browser AND closing just the Google Sign-In tab.
    Returns None on non-Windows platforms.
    """
    if os.name != "nt":
        return None
    try:
        user32 = ctypes.windll.user32
        fg = int(user32.GetForegroundWindow() or 0)
        state = {
            "any_browser_open": False,
            "auth_tab_visible": False,
            "mail_tab_visible": False,
            "app_is_foreground": bool(app_hwnd and fg == int(app_hwnd)),
        }

        @ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
        def _enum_cb(hwnd, _lparam):
            if not user32.IsWindowVisible(hwnd):
                return True
            length = user32.GetWindowTextLengthW(hwnd)
            if length <= 0:
                return True
            buf = ctypes.create_unicode_buffer(length + 1)
            user32.GetWindowTextW(hwnd, buf, length + 1)
            info = classify_browser_window_title_for_signin(buf.value)
            if info["is_browser"]:
                state["any_browser_open"] = True
                if info["is_auth_tab"]:
                    state["auth_tab_visible"] = True
                if info["is_mail_tab"]:
                    state["mail_tab_visible"] = True
            return True

        user32.EnumWindows(_enum_cb, 0)
        return state
    except Exception:
        return None


def has_open_browser_window() -> bool | None:
    st = inspect_signin_browser_state(0)
    return None if st is None else bool(st["any_browser_open"])


def is_auth_callback_browser_title(title: str) -> bool:
    """
    Returns True ONLY when a browser window's active tab title matches a localhost OAuth
    completion page (clasp or Native OAuth), never regular work tabs.
    """
    low = (title or "").strip().lower()
    if not low:
        return False
    browsers = ("chrome", "edge", "brave", "firefox", "opera", "vivaldi", "arc")
    if not any(b in low for b in browsers):
        return False
    excluded = (
        "console.cloud.google",
        "script.google.com",
        "aistudio.google",
        "gemini",
        "github",
        "gmail",
        "google sheets",
        "google docs",
        "google drive",
        "youtube",
    )
    if any(ex in low for ex in excluded):
        return False
    auth_markers = (
        "localhost",
        "127.0.0.1",
        "logged in!",
        "logged in -",
        "you may close this page",
        "apps script exporter",
        "authorization successful",
        "signed in successfully",
    )
    return any(m in low for m in auth_markers)


def _win32_activate_hwnd(hwnd: int) -> bool:
    if os.name != "nt" or not hwnd:
        return False
    try:
        user32 = ctypes.windll.user32
        kernel32 = ctypes.windll.kernel32
        if not user32.IsWindow(hwnd):
            return False
        if user32.IsIconic(hwnd):
            user32.ShowWindow(hwnd, 9)  # SW_RESTORE
        fg = user32.GetForegroundWindow()
        cur_tid = kernel32.GetCurrentThreadId()
        fg_tid = user32.GetWindowThreadProcessId(fg, None) if fg else 0
        tgt_tid = user32.GetWindowThreadProcessId(hwnd, None)
        attached_fg = False
        attached_tgt = False
        try:
            if fg_tid and fg_tid != cur_tid:
                attached_fg = bool(user32.AttachThreadInput(cur_tid, fg_tid, True))
            if tgt_tid and tgt_tid != cur_tid and tgt_tid != fg_tid:
                attached_tgt = bool(user32.AttachThreadInput(cur_tid, tgt_tid, True))
            user32.BringWindowToTop(hwnd)
            user32.SetForegroundWindow(hwnd)
        finally:
            if attached_tgt:
                user32.AttachThreadInput(cur_tid, tgt_tid, False)
            if attached_fg:
                user32.AttachThreadInput(cur_tid, fg_tid, False)
        return True
    except Exception:
        return False


def _find_auth_callback_browser_hwnd() -> int:
    if os.name != "nt":
        return 0
    try:
        user32 = ctypes.windll.user32
        # Check current foreground window first
        fg = int(user32.GetForegroundWindow() or 0)
        if fg and user32.IsWindowVisible(fg):
            ln = user32.GetWindowTextLengthW(fg)
            if ln > 0:
                buf = ctypes.create_unicode_buffer(ln + 1)
                user32.GetWindowTextW(fg, buf, ln + 1)
                if is_auth_callback_browser_title(buf.value):
                    return fg

        # Otherwise scan ALL visible browser windows (handles tiled / side-by-side / background Chrome)
        matched = [0]

        @ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
        def _cb(hwnd, _lp):
            if not user32.IsWindowVisible(hwnd):
                return True
            ln = user32.GetWindowTextLengthW(hwnd)
            if ln <= 0:
                return True
            buf = ctypes.create_unicode_buffer(ln + 1)
            user32.GetWindowTextW(hwnd, buf, ln + 1)
            if is_auth_callback_browser_title(buf.value):
                matched[0] = int(hwnd)
                return False
            return True

        user32.EnumWindows(_cb, 0)
        return matched[0]
    except Exception:
        return 0


def close_localhost_auth_tab(max_wait: float = 1.6) -> bool:
    """
    Reliably finds and closes the localhost / 'Logged in!' OAuth callback tab in Chrome/Edge/etc.
    even when the browser is tiled side-by-side or no longer the foreground window.
    """
    if os.name != "nt":
        return False
    try:
        user32 = ctypes.windll.user32
        deadline = time.monotonic() + max(0.2, float(max_wait))
        target_hwnd = 0
        while time.monotonic() <= deadline:
            target_hwnd = _find_auth_callback_browser_hwnd()
            if target_hwnd:
                break
            time.sleep(0.14)
        if not target_hwnd:
            return False

        # Ensure the browser window receives Ctrl+W safely
        if int(user32.GetForegroundWindow() or 0) != target_hwnd:
            _win32_activate_hwnd(target_hwnd)
            time.sleep(0.09)

        # Re-verify foreground window still holds the auth callback tab before sending Ctrl+W
        fg = int(user32.GetForegroundWindow() or 0)
        if not fg:
            return False
        ln = user32.GetWindowTextLengthW(fg)
        buf = ctypes.create_unicode_buffer(ln + 1)
        user32.GetWindowTextW(fg, buf, ln + 1)
        if not is_auth_callback_browser_title(buf.value):
            return False

        VK_CONTROL, VK_W, KEYEVENTF_KEYUP = 0x11, 0x57, 0x0002
        user32.keybd_event(VK_CONTROL, 0, 0, 0)
        user32.keybd_event(VK_W, 0, 0, 0)
        time.sleep(0.05)
        user32.keybd_event(VK_W, 0, KEYEVENTF_KEYUP, 0)
        user32.keybd_event(VK_CONTROL, 0, KEYEVENTF_KEYUP, 0)
        time.sleep(0.08)
        return True
    except Exception:
        return False


def parse_clasp_list_output(output: str) -> list[dict]:
    clean = re.sub(r"\x1b\[[0-9;]*m", "", output or "")
    projects = []
    seen = set()
    pattern = re.compile(
        r"^(.*?)\s*[-–—]\s*https://script\.google\.com/(?:u/\d+/)?(?:d|home/projects)/([A-Za-z0-9_-]+)(?:/edit)?\s*$"
    )
    for raw in clean.splitlines():
        line = raw.strip()
        if not line:
            continue
        m = pattern.match(line)
        if m:
            name = m.group(1).strip() or "Untitled Script"
            sid = m.group(2).strip()
            if sid and sid not in seen:
                seen.add(sid)
                projects.append({"name": name, "id": sid, "modified": "", "source": "Standalone"})
    return projects


def split_code_by_functions(content: str, parts: int) -> list[str]:
    if parts <= 1:
        return [content]
    lines = content.splitlines(keepends=True)
    if len(lines) <= parts:
        return [content]

    depth = 0
    in_str = None
    escape = False
    boundary_indices = []
    func_pattern = re.compile(
        r"^\s*(async\s+function\b|function\b|class\b|const\s+\w+\s*=\s*(async\s*)?\(|var\s+\w+\s*=\s*function\b)"
    )

    for idx, line in enumerate(lines):
        if idx > 0 and depth == 0 and func_pattern.match(line):
            boundary_indices.append(idx)
        for ch in line:
            if escape:
                escape = False
                continue
            if ch == "\\":
                escape = True
                continue
            if in_str:
                if ch == in_str:
                    in_str = None
                continue
            if ch in ("'", '"', "`"):
                in_str = ch
                continue
            if ch == "{":
                depth += 1
            elif ch == "}":
                depth = max(0, depth - 1)

    target_size = max(1, len(lines) // parts)
    chunks = []
    start = 0

    for _ in range(1, parts):
        ideal = min(len(lines), start + target_size)
        if ideal >= len(lines):
            break
        window = max(10, target_size // 4)
        candidates = [b for b in boundary_indices if start < b and abs(b - ideal) <= window]
        split_at = min(candidates, key=lambda b: abs(b - ideal)) if candidates else ideal
        chunks.append("".join(lines[start:split_at]))
        start = split_at

    chunks.append("".join(lines[start:]))
    return [c for c in chunks if c.strip() != ""] or [content]


def find_token_dicts(obj) -> list[dict]:
    found = []
    if isinstance(obj, dict):
        if "refresh_token" in obj or "access_token" in obj:
            found.append(obj)
        for v in obj.values():
            found.extend(find_token_dicts(v))
    elif isinstance(obj, list):
        for item in obj:
            found.extend(find_token_dicts(item))
    return found


def has_local_creds() -> bool:
    if get_active_auth_mode() == "native":
        return load_oauth_client() is not None and load_native_token() is not None
    clasprc = Path.home() / ".clasprc.json"
    if not clasprc.exists():
        return False
    try:
        data = json.loads(clasprc.read_text(encoding="utf-8"))
        return len(find_token_dicts(data)) > 0
    except Exception:
        return False


def extract_oauth_token() -> str:
    """Gets a fresh OAuth access token from Native OAuth (preferred) or ~/.clasprc.json."""
    client = load_oauth_client() if get_active_auth_mode() == "native" else None
    if client:
        tok = load_native_token()
        if not tok:
            return ""
        now = time.time()
        access_token = tok.get("access_token", "")
        expires_at = float(tok.get("expires_at") or 0)
        refresh_token = tok.get("refresh_token", "")
        if access_token and now < expires_at - 60:
            return access_token
        if refresh_token:
            try:
                form = {
                    "client_id": client["client_id"],
                    "refresh_token": refresh_token,
                    "grant_type": "refresh_token",
                }
                if client.get("client_secret"):
                    form["client_secret"] = client["client_secret"]
                body = urllib.parse.urlencode(form).encode("utf-8")
                req = urllib.request.Request(client["token_uri"], data=body, method="POST")
                with urllib.request.urlopen(req, timeout=20) as resp:
                    refreshed = json.loads(resp.read().decode("utf-8"))
                if refreshed.get("access_token"):
                    tok["access_token"] = refreshed["access_token"]
                    tok["expires_at"] = time.time() + int(refreshed.get("expires_in", 3500))
                    if refreshed.get("scope"):
                        tok["scope"] = refreshed["scope"]
                    save_native_token(tok)
                    return tok["access_token"]
            except Exception:
                pass
        return access_token

    clasprc = Path.home() / ".clasprc.json"
    if not clasprc.exists():
        return ""
    data = json.loads(clasprc.read_text(encoding="utf-8"))
    oauth_cfg = data.get("oauth2ClientSettings") or {}
    global_cid = data.get("client_id") or oauth_cfg.get("clientId") or oauth_cfg.get("client_id")
    global_csec = data.get("client_secret") or oauth_cfg.get("clientSecret") or oauth_cfg.get("client_secret")
    candidates = find_token_dicts(data)

    for blk in candidates:
        access_token = blk.get("access_token")
        refresh_token = blk.get("refresh_token")
        client_id = blk.get("client_id") or blk.get("clientId") or global_cid
        client_secret = blk.get("client_secret") or blk.get("clientSecret") or global_csec
        if refresh_token and client_id:
            try:
                form = {
                    "client_id": client_id,
                    "refresh_token": refresh_token,
                    "grant_type": "refresh_token",
                }
                if client_secret:
                    form["client_secret"] = client_secret
                body = urllib.parse.urlencode(form).encode("utf-8")
                req = urllib.request.Request("https://oauth2.googleapis.com/token", data=body, method="POST")
                with urllib.request.urlopen(req, timeout=20) as resp:
                    refreshed = json.loads(resp.read().decode("utf-8"))
                    if refreshed.get("access_token"):
                        return refreshed["access_token"]
            except Exception:
                pass
        if access_token:
            return access_token
    return ""


def get_token_info(token: str) -> dict:
    if not token:
        return {}
    try:
        url = f"https://oauth2.googleapis.com/tokeninfo?access_token={urllib.parse.quote(token)}"
        with urllib.request.urlopen(url, timeout=12) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except Exception:
        return {}


def fetch_userinfo_email(token: str) -> str:
    if not token:
        return ""
    try:
        ureq = urllib.request.Request(
            "https://www.googleapis.com/oauth2/v2/userinfo",
            headers={"Authorization": f"Bearer {token}"},
        )
        with urllib.request.urlopen(ureq, timeout=12) as uresp:
            return json.loads(uresp.read().decode("utf-8")).get("email", "")
    except Exception:
        return ""


def resolve_clasp() -> str:
    found = shutil.which("clasp") or shutil.which("clasp.cmd")
    if found:
        return found
    npm_global = Path(os.environ.get("APPDATA", "")) / "npm" / "clasp.cmd"
    if npm_global.exists():
        return str(npm_global)
    raise RuntimeError(
        "clasp CLI was not found. Open Settings to load your Google Cloud credentials.json "
        "(no Node.js or clasp required), or install clasp with: npm install -g @google/clasp"
    )


def _no_window_flags() -> int:
    return subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0


def _clasp_subprocess_args(clasp_cmd: str, *args: str) -> list[str]:
    if os.name == "nt":
        return ["cmd.exe", "/c", clasp_cmd, *args]
    return [clasp_cmd, *args]


def _parse_version_tuple(raw_ver: str) -> tuple[int, ...]:
    cleaned = re.sub(r"^[^0-9]+", "", str(raw_ver or "").strip())
    nums = [int(n) for n in re.findall(r"\d+", cleaned)]
    return tuple(nums) if nums else (0,)


def is_newer_version(latest_tag: str, current_ver: str) -> bool:
    lat = _parse_version_tuple(latest_tag)
    cur = _parse_version_tuple(current_ver)
    max_len = max(len(lat), len(cur))
    lat_pad = lat + (0,) * (max_len - len(lat))
    cur_pad = cur + (0,) * (max_len - len(cur))
    return lat_pad > cur_pad


def find_qr_code_image(filename: str = "qr-code.jpg") -> Path | None:
    """Looks up optional QR code in executable directory first, then current working directory."""
    candidates: list[Path] = []
    if getattr(sys, "frozen", False):
        candidates.append(Path(sys.executable).resolve().parent / filename)
        meipass = getattr(sys, "_MEIPASS", None)
        if meipass:
            candidates.append(Path(meipass) / filename)
    else:
        candidates.append(Path(__file__).resolve().parent / filename)
    candidates.append(Path.cwd() / filename)
    for cand in candidates:
        try:
            if cand.is_file():
                return cand
        except Exception:
            continue
    return None


_CACHED_APP_ICON: QIcon | None = None


def find_bundled_resource(filename: str) -> Path | None:
    """Finds a bundled or local asset (icon, QR image, etc.) across PyInstaller, macOS .app, and source runs."""
    candidates: list[Path] = []
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        candidates.append(Path(meipass) / filename)
    if getattr(sys, "frozen", False):
        exe_dir = Path(sys.executable).resolve().parent
        candidates.append(exe_dir / filename)
        # macOS .app bundle Resources folder
        candidates.append(exe_dir.parent / "Resources" / filename)
    else:
        candidates.append(Path(__file__).resolve().parent / filename)
    candidates.append(Path.cwd() / filename)
    for cand in candidates:
        try:
            if cand.is_file():
                return cand
        except Exception:
            continue
    return None


def load_app_icon() -> QIcon:
    """Loads the multi-size application icon consistently on Windows (x64/ARM64), macOS, and Linux."""
    global _CACHED_APP_ICON
    if _CACHED_APP_ICON is not None and not _CACHED_APP_ICON.isNull():
        return _CACHED_APP_ICON
    search_order = ("icon.ico", "icon.png", "wm_app_icon.ico") if os.name == "nt" else ("icon.png", "icon.ico", "icon.icns")
    for fname in search_order:
        res = find_bundled_resource(fname)
        if res is not None:
            ic = QIcon(str(res))
            if not ic.isNull():
                _CACHED_APP_ICON = ic
                return ic
    return QIcon()


def load_app_icon_pixmap(size: int = 22) -> QPixmap:
    """Returns a crisp HiDPI QPixmap of the app logo for custom window title bars."""
    scale = 3
    target_px = max(16, int(size)) * scale
    for fname in ("icon.png", "icon.ico", "wm_app_icon.ico", "icon.icns"):
        res = find_bundled_resource(fname)
        if res is not None:
            pm = QPixmap(str(res))
            if not pm.isNull():
                scaled = pm.scaled(
                    target_px,
                    target_px,
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
                scaled.setDevicePixelRatio(scale)
                return scaled
    ic = load_app_icon()
    if not ic.isNull():
        pm = ic.pixmap(size, size)
        if not pm.isNull():
            return pm
    return QPixmap()


def _configure_windows_taskbar_app_id():
    """Sets an explicit Windows AppUserModelID (x64 & ARM64) so Taskbar always shows our custom app icon."""
    if os.name != "nt":
        return
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("ShahilShajahan.AppsScriptExporter.1")
    except Exception:
        pass


# ---------------- Crisp HiDPI Vector Icons ----------------

def make_icon(name: str, color_hex: str, size: int = 16) -> QIcon:
    scale = 3
    px = size * scale
    pm = QPixmap(px, px)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)

    col = QColor(color_hex)
    pen = QPen(col, 1.75 * scale, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.BrushStyle.NoBrush)

    s = float(px)
    if name == "scripts":
        p.drawLine(QPointF(s * 0.18, s * 0.28), QPointF(s * 0.82, s * 0.28))
        p.drawLine(QPointF(s * 0.18, s * 0.50), QPointF(s * 0.82, s * 0.50))
        p.drawLine(QPointF(s * 0.18, s * 0.72), QPointF(s * 0.62, s * 0.72))
    elif name == "key":
        p.drawEllipse(QRectF(s * 0.12, s * 0.34, s * 0.34, s * 0.34))
        p.drawLine(QPointF(s * 0.46, s * 0.51), QPointF(s * 0.88, s * 0.51))
        p.drawLine(QPointF(s * 0.70, s * 0.51), QPointF(s * 0.70, s * 0.70))
        p.drawLine(QPointF(s * 0.86, s * 0.51), QPointF(s * 0.86, s * 0.67))
    elif name == "download":
        p.drawLine(QPointF(s * 0.50, s * 0.16), QPointF(s * 0.50, s * 0.63))
        p.drawLine(QPointF(s * 0.30, s * 0.45), QPointF(s * 0.50, s * 0.65))
        p.drawLine(QPointF(s * 0.70, s * 0.45), QPointF(s * 0.50, s * 0.65))
        p.drawLine(QPointF(s * 0.18, s * 0.82), QPointF(s * 0.82, s * 0.82))
    elif name == "split":
        p.drawRoundedRect(QRectF(s * 0.14, s * 0.22, s * 0.30, s * 0.56), s * 0.08, s * 0.08)
        p.drawRoundedRect(QRectF(s * 0.56, s * 0.22, s * 0.30, s * 0.56), s * 0.08, s * 0.08)
    elif name == "folder":
        path = QPainterPath()
        path.moveTo(s * 0.14, s * 0.26)
        path.lineTo(s * 0.40, s * 0.26)
        path.lineTo(s * 0.49, s * 0.36)
        path.lineTo(s * 0.86, s * 0.36)
        path.lineTo(s * 0.86, s * 0.78)
        path.lineTo(s * 0.14, s * 0.78)
        path.closeSubpath()
        p.drawPath(path)
    elif name == "terminal":
        p.drawLine(QPointF(s * 0.18, s * 0.30), QPointF(s * 0.42, s * 0.50))
        p.drawLine(QPointF(s * 0.42, s * 0.50), QPointF(s * 0.18, s * 0.70))
        p.drawLine(QPointF(s * 0.52, s * 0.70), QPointF(s * 0.82, s * 0.70))
    elif name == "login":
        p.drawLine(QPointF(s * 0.56, s * 0.18), QPointF(s * 0.82, s * 0.18))
        p.drawLine(QPointF(s * 0.82, s * 0.18), QPointF(s * 0.82, s * 0.82))
        p.drawLine(QPointF(s * 0.82, s * 0.82), QPointF(s * 0.56, s * 0.82))
        p.drawLine(QPointF(s * 0.16, s * 0.50), QPointF(s * 0.62, s * 0.50))
        p.drawLine(QPointF(s * 0.44, s * 0.32), QPointF(s * 0.62, s * 0.50))
        p.drawLine(QPointF(s * 0.44, s * 0.68), QPointF(s * 0.62, s * 0.50))
    elif name == "logout":
        p.drawLine(QPointF(s * 0.44, s * 0.18), QPointF(s * 0.18, s * 0.18))
        p.drawLine(QPointF(s * 0.18, s * 0.18), QPointF(s * 0.18, s * 0.82))
        p.drawLine(QPointF(s * 0.18, s * 0.82), QPointF(s * 0.44, s * 0.82))
        p.drawLine(QPointF(s * 0.42, s * 0.50), QPointF(s * 0.86, s * 0.50))
        p.drawLine(QPointF(s * 0.68, s * 0.32), QPointF(s * 0.86, s * 0.50))
        p.drawLine(QPointF(s * 0.68, s * 0.68), QPointF(s * 0.86, s * 0.50))
    elif name == "refresh":
        p.drawArc(QRectF(s * 0.18, s * 0.18, s * 0.64, s * 0.64), 35 * 16, 285 * 16)
        head = QPainterPath()
        head.moveTo(s * 0.72, s * 0.16)
        head.lineTo(s * 0.86, s * 0.37)
        head.lineTo(s * 0.62, s * 0.36)
        head.closeSubpath()
        p.setBrush(QBrush(col))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawPath(head)
    elif name == "plus":
        p.drawLine(QPointF(s * 0.50, s * 0.22), QPointF(s * 0.50, s * 0.78))
        p.drawLine(QPointF(s * 0.22, s * 0.50), QPointF(s * 0.78, s * 0.50))
    elif name == "globe":
        p.drawEllipse(QRectF(s * 0.16, s * 0.16, s * 0.68, s * 0.68))
        p.drawLine(QPointF(s * 0.16, s * 0.50), QPointF(s * 0.84, s * 0.50))
        p.drawEllipse(QRectF(s * 0.35, s * 0.16, s * 0.30, s * 0.68))
    elif name == "import":
        p.drawRoundedRect(QRectF(s * 0.16, s * 0.16, s * 0.68, s * 0.68), s * 0.12, s * 0.12)
        p.drawLine(QPointF(s * 0.50, s * 0.32), QPointF(s * 0.50, s * 0.66))
        p.drawLine(QPointF(s * 0.34, s * 0.52), QPointF(s * 0.50, s * 0.68))
        p.drawLine(QPointF(s * 0.66, s * 0.52), QPointF(s * 0.50, s * 0.68))
    elif name == "trash":
        p.drawLine(QPointF(s * 0.20, s * 0.28), QPointF(s * 0.80, s * 0.28))
        p.drawLine(QPointF(s * 0.38, s * 0.18), QPointF(s * 0.62, s * 0.18))
        p.drawRoundedRect(QRectF(s * 0.28, s * 0.28, s * 0.44, s * 0.54), s * 0.08, s * 0.08)
        p.drawLine(QPointF(s * 0.43, s * 0.42), QPointF(s * 0.43, s * 0.68))
        p.drawLine(QPointF(s * 0.57, s * 0.42), QPointF(s * 0.57, s * 0.68))
    elif name == "gear":
        cx, cy = s / 2.0, s / 2.0
        p.drawEllipse(QRectF(cx - s * 0.16, cy - s * 0.16, s * 0.32, s * 0.32))
        for deg in range(0, 360, 45):
            rad = math.radians(deg)
            p.drawLine(
                QPointF(cx + math.cos(rad) * s * 0.24, cy + math.sin(rad) * s * 0.24),
                QPointF(cx + math.cos(rad) * s * 0.38, cy + math.sin(rad) * s * 0.38),
            )
    elif name == "guide":
        p.drawEllipse(QRectF(s * 0.14, s * 0.14, s * 0.72, s * 0.72))
        p.drawLine(QPointF(s * 0.50, s * 0.46), QPointF(s * 0.50, s * 0.70))
        p.setBrush(QBrush(col))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(QRectF(s * 0.45, s * 0.29, s * 0.10, s * 0.10))
    elif name == "warn":
        tri = QPainterPath()
        tri.moveTo(s * 0.50, s * 0.14)
        tri.lineTo(s * 0.88, s * 0.82)
        tri.lineTo(s * 0.12, s * 0.82)
        tri.closeSubpath()
        p.drawPath(tri)
        p.drawLine(QPointF(s * 0.50, s * 0.38), QPointF(s * 0.50, s * 0.58))
        p.setBrush(QBrush(col))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(QRectF(s * 0.45, s * 0.66, s * 0.10, s * 0.10))
    elif name == "check":
        p.drawEllipse(QRectF(s * 0.14, s * 0.14, s * 0.72, s * 0.72))
        p.drawLine(QPointF(s * 0.33, s * 0.51), QPointF(s * 0.46, s * 0.64))
        p.drawLine(QPointF(s * 0.46, s * 0.64), QPointF(s * 0.69, s * 0.38))
    elif name == "copy":
        p.drawRoundedRect(QRectF(s * 0.30, s * 0.30, s * 0.52, s * 0.54), s * 0.08, s * 0.08)
        p.drawLine(QPointF(s * 0.20, s * 0.64), QPointF(s * 0.20, s * 0.20))
        p.drawLine(QPointF(s * 0.20, s * 0.20), QPointF(s * 0.62, s * 0.20))
    elif name == "paste":
        p.drawRoundedRect(QRectF(s * 0.22, s * 0.22, s * 0.56, s * 0.64), s * 0.09, s * 0.09)
        p.drawRoundedRect(QRectF(s * 0.36, s * 0.12, s * 0.28, s * 0.16), s * 0.05, s * 0.05)
    elif name == "sun":
        p.setBrush(QBrush(col))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(QRectF(s * 0.31, s * 0.31, s * 0.38, s * 0.38))
        p.setPen(QPen(col, 1.8 * scale, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        cx, cy = s / 2, s / 2
        for deg in range(0, 360, 45):
            rad = math.radians(deg)
            p.drawLine(
                QPointF(cx + math.cos(rad) * s * 0.29, cy + math.sin(rad) * s * 0.29),
                QPointF(cx + math.cos(rad) * s * 0.41, cy + math.sin(rad) * s * 0.41),
            )
    elif name == "eye":
        ep = QPainterPath()
        ep.moveTo(s * 0.12, s * 0.50)
        ep.quadTo(s * 0.50, s * 0.16, s * 0.88, s * 0.50)
        ep.quadTo(s * 0.50, s * 0.84, s * 0.12, s * 0.50)
        ep.closeSubpath()
        p.drawPath(ep)
        p.drawEllipse(QRectF(s * 0.37, s * 0.37, s * 0.26, s * 0.26))
    elif name == "eye_off":
        ep = QPainterPath()
        ep.moveTo(s * 0.12, s * 0.50)
        ep.quadTo(s * 0.50, s * 0.16, s * 0.88, s * 0.50)
        ep.quadTo(s * 0.50, s * 0.84, s * 0.12, s * 0.50)
        ep.closeSubpath()
        p.drawPath(ep)
        p.drawEllipse(QRectF(s * 0.37, s * 0.37, s * 0.26, s * 0.26))
        p.drawLine(QPointF(s * 0.18, s * 0.82), QPointF(s * 0.82, s * 0.18))
    elif name == "search":
        p.drawEllipse(QRectF(s * 0.16, s * 0.16, s * 0.48, s * 0.48))
        p.drawLine(QPointF(s * 0.58, s * 0.58), QPointF(s * 0.84, s * 0.84))
    elif name == "sparkle":
        star = QPainterPath()
        star.moveTo(s * 0.50, s * 0.12)
        star.quadTo(s * 0.50, s * 0.50, s * 0.88, s * 0.50)
        star.quadTo(s * 0.50, s * 0.50, s * 0.50, s * 0.88)
        star.quadTo(s * 0.50, s * 0.50, s * 0.12, s * 0.50)
        star.quadTo(s * 0.50, s * 0.50, s * 0.50, s * 0.12)
        star.closeSubpath()
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(col))
        p.drawPath(star)
    elif name == "clear":
        p.drawLine(QPointF(s * 0.25, s * 0.25), QPointF(s * 0.75, s * 0.75))
        p.drawLine(QPointF(s * 0.75, s * 0.25), QPointF(s * 0.25, s * 0.75))
    elif name == "stop":
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(col))
        p.drawRoundedRect(QRectF(s * 0.24, s * 0.24, s * 0.52, s * 0.52), s * 0.10, s * 0.10)
    elif name == "zip":
        p.drawRoundedRect(QRectF(s * 0.20, s * 0.14, s * 0.60, s * 0.72), s * 0.10, s * 0.10)
        p.drawLine(QPointF(s * 0.46, s * 0.24), QPointF(s * 0.54, s * 0.24))
        p.drawLine(QPointF(s * 0.46, s * 0.36), QPointF(s * 0.54, s * 0.36))
        p.drawLine(QPointF(s * 0.46, s * 0.48), QPointF(s * 0.54, s * 0.48))
        p.drawRoundedRect(QRectF(s * 0.42, s * 0.58, s * 0.16, s * 0.16), s * 0.04, s * 0.04)
    elif name == "file_code":
        fp = QPainterPath()
        fp.moveTo(s * 0.22, s * 0.14)
        fp.lineTo(s * 0.58, s * 0.14)
        fp.lineTo(s * 0.78, s * 0.34)
        fp.lineTo(s * 0.78, s * 0.86)
        fp.lineTo(s * 0.22, s * 0.86)
        fp.closeSubpath()
        p.drawPath(fp)
        p.drawLine(QPointF(s * 0.42, s * 0.52), QPointF(s * 0.34, s * 0.60))
        p.drawLine(QPointF(s * 0.34, s * 0.60), QPointF(s * 0.42, s * 0.68))
        p.drawLine(QPointF(s * 0.58, s * 0.52), QPointF(s * 0.66, s * 0.60))
        p.drawLine(QPointF(s * 0.66, s * 0.60), QPointF(s * 0.58, s * 0.68))
    elif name == "file_txt":
        fp = QPainterPath()
        fp.moveTo(s * 0.22, s * 0.14)
        fp.lineTo(s * 0.58, s * 0.14)
        fp.lineTo(s * 0.78, s * 0.34)
        fp.lineTo(s * 0.78, s * 0.86)
        fp.lineTo(s * 0.22, s * 0.86)
        fp.closeSubpath()
        p.drawPath(fp)
        p.drawLine(QPointF(s * 0.34, s * 0.48), QPointF(s * 0.66, s * 0.48))
        p.drawLine(QPointF(s * 0.34, s * 0.62), QPointF(s * 0.66, s * 0.62))
        p.drawLine(QPointF(s * 0.34, s * 0.74), QPointF(s * 0.54, s * 0.74))
    elif name == "file_mix":
        p.drawRoundedRect(QRectF(s * 0.16, s * 0.22, s * 0.44, s * 0.58), s * 0.08, s * 0.08)
        p.drawLine(QPointF(s * 0.40, s * 0.22), QPointF(s * 0.40, s * 0.14))
        p.drawLine(QPointF(s * 0.40, s * 0.14), QPointF(s * 0.84, s * 0.14))
        p.drawLine(QPointF(s * 0.84, s * 0.14), QPointF(s * 0.84, s * 0.68))
        p.drawLine(QPointF(s * 0.84, s * 0.68), QPointF(s * 0.60, s * 0.68))
        p.drawLine(QPointF(s * 0.27, s * 0.45), QPointF(s * 0.49, s * 0.45))
        p.drawLine(QPointF(s * 0.27, s * 0.60), QPointF(s * 0.49, s * 0.60))
    elif name == "undo":
        p.drawArc(QRectF(s * 0.22, s * 0.28, s * 0.58, s * 0.52), -90 * 16, 210 * 16)
        head = QPainterPath()
        head.moveTo(s * 0.16, s * 0.36)
        head.lineTo(s * 0.36, s * 0.20)
        head.lineTo(s * 0.36, s * 0.44)
        head.closeSubpath()
        p.setBrush(QBrush(col))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawPath(head)
    elif name == "shield":
        sh = QPainterPath()
        sh.moveTo(s * 0.50, s * 0.12)
        sh.lineTo(s * 0.82, s * 0.24)
        sh.lineTo(s * 0.82, s * 0.50)
        sh.quadTo(s * 0.82, s * 0.76, s * 0.50, s * 0.88)
        sh.quadTo(s * 0.18, s * 0.76, s * 0.18, s * 0.50)
        sh.lineTo(s * 0.18, s * 0.24)
        sh.closeSubpath()
        p.drawPath(sh)
        p.drawLine(QPointF(s * 0.36, s * 0.51), QPointF(s * 0.46, s * 0.61))
        p.drawLine(QPointF(s * 0.46, s * 0.61), QPointF(s * 0.65, s * 0.40))
    elif name == "window":
        p.drawRoundedRect(QRectF(s * 0.14, s * 0.20, s * 0.72, s * 0.60), s * 0.10, s * 0.10)
        p.drawLine(QPointF(s * 0.14, s * 0.38), QPointF(s * 0.86, s * 0.38))
    elif name == "moon":
        outer = QPainterPath()
        outer.addEllipse(QRectF(s * 0.16, s * 0.16, s * 0.68, s * 0.68))
        cut = QPainterPath()
        cut.addEllipse(QRectF(s * 0.34, s * 0.08, s * 0.62, s * 0.62))
        crescent = outer.subtracted(cut)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(col))
        p.drawPath(crescent)

    p.end()
    pm.setDevicePixelRatio(scale)
    return QIcon(pm)


def apply_placeholder_palette(widget: QLineEdit | QTextEdit, hex_color: str):
    pal = widget.palette()
    pal.setColor(QPalette.ColorRole.PlaceholderText, QColor(hex_color))
    widget.setPalette(pal)


# ---------------- Custom Smooth Anti-Aliased Widgets ----------------

class TrafficDot(QPushButton):
    def __init__(self, color_hex: str, symbol: str, size: int = 20, parent=None):
        super().__init__(parent)
        self.dot_color = QColor(color_hex)
        self.symbol = symbol
        self._hovered = False
        self.setFixedSize(size, size)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFlat(True)

    def enterEvent(self, event):
        self._hovered = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._hovered = False
        self.update()
        super().leaveEvent(event)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        r = QRectF(1.0, 1.0, self.width() - 2.0, self.height() - 2.0)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(self.dot_color)
        p.drawEllipse(r)
        if self._hovered:
            pen = QPen(QColor("#0f172a"), 1.7, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
            p.setPen(pen)
            p.setBrush(Qt.BrushStyle.NoBrush)
            cx, cy = self.width() / 2.0, self.height() / 2.0
            if self.symbol == "min":
                p.drawLine(QPointF(cx - 4.0, cy), QPointF(cx + 4.0, cy))
            elif self.symbol == "max":
                p.drawRoundedRect(QRectF(cx - 3.6, cy - 3.6, 7.2, 7.2), 1.0, 1.0)
            elif self.symbol == "close":
                p.drawLine(QPointF(cx - 3.5, cy - 3.5), QPointF(cx + 3.5, cy + 3.5))
                p.drawLine(QPointF(cx + 3.5, cy - 3.5), QPointF(cx - 3.5, cy + 3.5))
        p.end()


class ThemeToggleButton(QPushButton):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("ThemeToggleBtn")
        self.setFlat(True)
        self.setFixedSize(32, 32)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.mode = "dark"
        self.t = THEMES["dark"]
        self._hovered = False
        self._icon = QIcon()

    def apply_theme(self, mode: str, theme: dict):
        self.mode = mode
        self.t = theme
        icon_name = "sun" if mode == "dark" else "moon"
        self._icon = make_icon(icon_name, theme["toggle_fg"], 18)
        self.setToolTip("Switch to Light Theme" if mode == "dark" else "Switch to Dark Theme")
        self.update()

    def enterEvent(self, event):
        self._hovered = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._hovered = False
        self.update()
        super().leaveEvent(event)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        bg = QColor(self.t["toggle_hover"] if self._hovered else self.t["toggle_bg"])
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(bg)
        p.drawEllipse(QRectF(1.0, 1.0, self.width() - 2.0, self.height() - 2.0))
        if not self._icon.isNull():
            icon_rect = QRectF((self.width() - 18) / 2.0, (self.height() - 18) / 2.0, 18.0, 18.0).toRect()
            self._icon.paint(p, icon_rect)
        p.end()


class DropdownPopup(QWidget):
    chosen = Signal(str)

    def __init__(
        self,
        values: list[str],
        current: str,
        theme: dict,
        width: int,
        parent=None,
        item_icons: dict[str, QIcon] | None = None,
    ):
        super().__init__(parent)
        self.setWindowFlags(
            Qt.WindowType.Popup
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.NoDropShadowWindowHint
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self._owner = parent
        self._awaiting_trigger_release = True
        self._pressed_idx = -1
        self.values = values
        self.current = current
        self.t = theme
        self.item_icons = item_icons or {}
        self.item_h = 32
        self.pad = 6
        self.hover_idx = -1
        self.setMouseTracking(True)

        # Align '->' arrows into a clean vertical column when multiple rows use ' -> '
        bold_font = QFont("Segoe UI", 9)
        bold_font.setBold(True)
        fm = QFontMetrics(bold_font)
        arrow_rows = [v.split(" -> ", 1) for v in values if " -> " in v]
        self._align_arrows = len(arrow_rows) >= 2
        self._arrow_gap_l = 12
        self._arrow_gap_r = 12
        if self._align_arrows:
            self._arrow_max_left = max(fm.horizontalAdvance(lhs) for lhs, _ in arrow_rows)
            self._arrow_w = fm.horizontalAdvance("->")
            max_rhs = max(fm.horizontalAdvance(rhs) for _, rhs in arrow_rows)
            aligned_w = self._arrow_max_left + self._arrow_gap_l + self._arrow_w + self._arrow_gap_r + max_rhs
            plain_w = max((fm.horizontalAdvance(v) for v in values if " -> " not in v), default=0)
            max_text_w = max(plain_w, aligned_w)
        else:
            self._arrow_max_left = 0
            self._arrow_w = 0
            max_text_w = max((fm.horizontalAdvance(v) for v in values), default=60)

        icon_extra = 22 if self.item_icons else 0
        needed_w = max(110, width, max_text_w + icon_extra + 38)
        self.setFixedSize(needed_w, len(values) * self.item_h + self.pad * 2)

    def _item_index_at(self, y: float) -> int:
        idx = int((y - self.pad) // self.item_h)
        return idx if 0 <= idx < len(self.values) else -1

    def _notify_closed(self):
        if self._owner is not None and getattr(self._owner, "_popup", None) is self:
            self._owner._popup_closed_at = time.monotonic()
            self._owner._popup = None

    def closeEvent(self, event):
        self._notify_closed()
        super().closeEvent(event)

    def hideEvent(self, event):
        self._notify_closed()
        super().hideEvent(event)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        t = self.t
        rect = QRectF(0.5, 0.5, self.width() - 1.0, self.height() - 1.0)
        p.setPen(QPen(QColor(t["border"]), 1.0))
        p.setBrush(QColor(t["panel"]))
        p.drawRoundedRect(rect, 11.0, 11.0)

        for idx, val in enumerate(self.values):
            y = self.pad + idx * self.item_h
            row_r = QRectF(6.0, y + 1.0, self.width() - 12.0, self.item_h - 2.0)
            is_hov = idx == self.hover_idx
            is_sel = val == self.current
            if is_hov:
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(t["accent"]))
                p.drawRoundedRect(row_r, 7.0, 7.0)
                txt_col = QColor("#ffffff")
            elif is_sel:
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(t["input_hover"]))
                p.drawRoundedRect(row_r, 7.0, 7.0)
                txt_col = QColor(t["text"])
            else:
                txt_col = QColor(t["text"])

            left_pad = 10
            ic = self.item_icons.get(val)
            if ic is not None and not ic.isNull():
                ic_size = 15
                ic_rect = QRectF(
                    row_r.left() + 9.0,
                    row_r.center().y() - ic_size / 2.0,
                    ic_size,
                    ic_size,
                ).toRect()
                ic.paint(p, ic_rect)
                left_pad = 31

            font = QFont("Segoe UI", 9)
            font.setBold(is_sel)
            p.setFont(font)
            p.setPen(txt_col)
            if self._align_arrows and " -> " in val:
                lhs, rhs = val.split(" -> ", 1)
                base_x = row_r.left() + left_pad
                arrow_x = base_x + self._arrow_max_left + self._arrow_gap_l
                rhs_x = arrow_x + self._arrow_w + self._arrow_gap_r
                lhs_r = QRectF(base_x, row_r.top(), self._arrow_max_left + 4.0, row_r.height())
                arr_r = QRectF(arrow_x, row_r.top(), self._arrow_w + 4.0, row_r.height())
                rhs_r = QRectF(rhs_x, row_r.top(), max(20.0, row_r.right() - rhs_x - 8.0), row_r.height())
                p.drawText(lhs_r, Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, lhs)
                p.setPen(QColor("#ffffff") if is_hov else QColor(t["prog_fill"]))
                p.drawText(arr_r, Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, "->")
                p.setPen(txt_col)
                p.drawText(rhs_r, Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, rhs)
            else:
                p.drawText(row_r.adjusted(left_pad, 0, -8, 0), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, val)
        p.end()

    def mousePressEvent(self, event):
        if self.rect().contains(event.position().toPoint()):
            self._awaiting_trigger_release = False
            self._pressed_idx = self._item_index_at(event.position().y())
            event.accept()
            return
        self.close()
        event.accept()

    def mouseMoveEvent(self, event):
        new_idx = self._item_index_at(event.position().y()) if self.rect().contains(event.position().toPoint()) else -1
        if new_idx != self.hover_idx:
            self.hover_idx = new_idx
            self.update()

    def leaveEvent(self, event):
        self.hover_idx = -1
        self.update()
        super().leaveEvent(event)

    def mouseReleaseEvent(self, event):
        if self.rect().contains(event.position().toPoint()):
            idx = self._item_index_at(event.position().y())
            if 0 <= idx < len(self.values):
                val = self.values[idx]
                self.close()
                self.chosen.emit(val)
                return
            self._awaiting_trigger_release = False
            return
        if self._awaiting_trigger_release:
            # Consume the trigger button's own mouse-up so a normal click keeps the popup open
            self._awaiting_trigger_release = False
            event.accept()
            return
        self.close()


class ModernDropdown(QWidget):
    changed = Signal(str)

    def __init__(
        self,
        values: list[str],
        initial: str = "",
        width: int = 160,
        height: int = 34,
        parent=None,
        item_icons: dict[str, QIcon] | None = None,
    ):
        super().__init__(parent)
        self.values = list(values)
        self._value = initial if initial in values else (values[0] if values else "")
        self.item_icons: dict[str, QIcon] = dict(item_icons or {})
        self.t = THEMES["dark"]
        self._hovered = False
        self._popup: DropdownPopup | None = None
        self._popup_closed_at = 0.0
        self.setFixedSize(width, height)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def set_item_icons(self, item_icons: dict[str, QIcon]):
        self.item_icons = dict(item_icons or {})
        self.update()

    def value(self) -> str:
        return self._value

    def set_value(self, val: str, emit: bool = False, allow_unlisted: bool = False):
        if allow_unlisted or val in self.values:
            self._value = val
            self.update()
            if emit:
                self.changed.emit(val)

    def apply_theme(self, theme: dict):
        self.t = theme
        self.update()

    def enterEvent(self, event):
        self._hovered = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._hovered = False
        self.update()
        super().leaveEvent(event)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            if self._popup is not None and self._popup.isVisible():
                self._popup.close()
                return
            if time.monotonic() - self._popup_closed_at < 0.20:
                return
            pop = DropdownPopup(
                self.values,
                self._value,
                self.t,
                self.width(),
                parent=self,
                item_icons=self.item_icons,
            )
            pop.chosen.connect(lambda val: self.set_value(val, emit=True))
            pop.move(self.mapToGlobal(QPoint(0, self.height() + 4)))
            pop.show()
            self._popup = pop

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        t = self.t
        bg = QColor(t["input_hover"] if self._hovered else t["input"])
        rect = QRectF(0.5, 0.5, self.width() - 1.0, self.height() - 1.0)
        p.setPen(QPen(QColor(t["border"]), 1.0))
        p.setBrush(bg)
        p.drawRoundedRect(rect, 9.0, 9.0)

        left_pad = 12
        ic = self.item_icons.get(self._value)
        if ic is not None and not ic.isNull():
            ic_size = 15
            ic_rect = QRectF(10.0, (self.height() - ic_size) / 2.0, ic_size, ic_size).toRect()
            ic.paint(p, ic_rect)
            left_pad = 30

        font = QFont("Segoe UI", 9)
        p.setFont(font)
        p.setPen(QColor(t["text"]))
        text_rect = rect.adjusted(left_pad, 0, -24, 0)
        elided = QFontMetrics(font).elidedText(self._value, Qt.TextElideMode.ElideRight, int(text_rect.width()))
        p.drawText(text_rect, Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, elided)

        pen = QPen(QColor(t["muted"]), 1.7, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
        p.setPen(pen)
        cx, cy = self.width() - 15.0, self.height() / 2.0
        p.drawLine(QPointF(cx - 4.0, cy - 1.8), QPointF(cx, cy + 2.2))
        p.drawLine(QPointF(cx, cy + 2.2), QPointF(cx + 4.0, cy - 1.8))
        p.end()


class SoftWindowFrame(QWidget):
    SHADOW_PAD = 12
    CORNER_RADIUS = 16

    def __init__(self, parent=None):
        super().__init__(parent)
        self.t = THEMES["dark"]
        self.maximized_mode = False
        self.shell = QWidget(self)
        self.shell.setObjectName("WindowShell")
        self.outer_layout = QVBoxLayout(self)
        self.outer_layout.setContentsMargins(self.SHADOW_PAD, self.SHADOW_PAD, self.SHADOW_PAD, self.SHADOW_PAD)
        self.outer_layout.addWidget(self.shell)

    def set_maximized_mode(self, flag: bool):
        self.maximized_mode = flag
        pad = 0 if flag else self.SHADOW_PAD
        self.outer_layout.setContentsMargins(pad, pad, pad, pad)
        self.update()

    def apply_theme(self, theme: dict):
        self.t = theme
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        t = self.t
        if self.maximized_mode:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(t["bg"]))
            p.drawRect(self.rect())
            p.end()
            return

        pad = self.SHADOW_PAD
        sr, sg, sb = t["shadow_rgb"]
        base_alpha = t["shadow_alpha"]
        for i in range(6, 0, -1):
            a = int(base_alpha * (0.20 / (i * 0.55 + 0.5)))
            inset = pad - i * 1.4
            sh_rect = QRectF(inset, inset + 2.0, self.width() - inset * 2.0, self.height() - inset * 2.0)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(sr, sg, sb, max(3, a)))
            p.drawRoundedRect(sh_rect, self.CORNER_RADIUS + i * 1.1, self.CORNER_RADIUS + i * 1.1)

        body_rect = QRectF(pad + 0.5, pad + 0.5, self.width() - pad * 2.0 - 1.0, self.height() - pad * 2.0 - 1.0)
        p.setPen(QPen(QColor(t["win_border"]), 1.0))
        p.setBrush(QColor(t["bg"]))
        p.drawRoundedRect(body_rect, self.CORNER_RADIUS, self.CORNER_RADIUS)
        p.end()


class TitleBarHeader(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.t = THEMES["dark"]
        self.maximized_mode = False
        self.setFixedHeight(48)

    def apply_theme(self, theme: dict, maximized: bool = False):
        self.t = theme
        self.maximized_mode = maximized
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        w, h = float(self.width()), float(self.height())
        if self.maximized_mode:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(self.t["panel"]))
            p.drawRect(self.rect())
        else:
            r = 15.0
            path = QPainterPath()
            path.moveTo(0.5, h)
            path.lineTo(0.5, r)
            path.quadTo(0.5, 0.5, r, 0.5)
            path.lineTo(w - r, 0.5)
            path.quadTo(w - 0.5, 0.5, w - 0.5, r)
            path.lineTo(w - 0.5, h)
            path.closeSubpath()
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(self.t["panel"]))
            p.drawPath(path)

        p.setPen(QPen(QColor(self.t["border"]), 1.0))
        p.drawLine(QPointF(0.5, h - 0.5), QPointF(w - 0.5, h - 0.5))
        p.end()


class RoundedCardWidget(QFrame):
    def __init__(self, radius: int = 12, use_console_bg: bool = False, parent=None):
        super().__init__(parent)
        self.radius = radius
        self.use_console_bg = use_console_bg
        self.t = THEMES["dark"]
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, False)

    def apply_theme(self, theme: dict):
        self.t = theme
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        bg = QColor(self.t["console_bg"] if self.use_console_bg else self.t["card"])
        rect = QRectF(0.75, 0.75, self.width() - 1.5, self.height() - 1.5)
        p.setPen(QPen(QColor(self.t["border"]), 1.0))
        p.setBrush(bg)
        p.drawRoundedRect(rect, float(self.radius), float(self.radius))
        p.end()


class SmoothProgressBar(QWidget):
    def __init__(self, height: int = 10, parent=None):
        super().__init__(parent)
        self.setFixedHeight(height)
        self._value = 0
        self._busy = False
        self._busy_pos = 0.0
        self._busy_dir = 1.0
        self.t = THEMES["dark"]
        self._anim_timer = QTimer(self)
        self._anim_timer.setInterval(24)
        self._anim_timer.timeout.connect(self._tick_busy)

    def setValue(self, val: int):
        self._value = max(0, min(100, int(val)))
        self.update()

    def setBusy(self, active: bool):
        active = bool(active)
        if active == self._busy:
            return
        self._busy = active
        if active:
            self._busy_pos = 0.0
            self._busy_dir = 1.0
            self._anim_timer.start()
        else:
            self._anim_timer.stop()
        self.update()

    def _tick_busy(self):
        self._busy_pos += 0.022 * self._busy_dir
        if self._busy_pos >= 1.0:
            self._busy_pos = 1.0
            self._busy_dir = -1.0
        elif self._busy_pos <= 0.0:
            self._busy_pos = 0.0
            self._busy_dir = 1.0
        self.update()

    def apply_theme(self, theme: dict):
        self.t = theme
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        w, h = float(self.width()), float(self.height())
        r = h / 2.0
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(self.t["prog_track"]))
        p.drawRoundedRect(QRectF(0, 0, w, h), r, r)
        if self._busy:
            seg_w = max(h * 3.0, w * 0.28)
            x = self._busy_pos * max(0.0, w - seg_w)
            p.setBrush(QColor(self.t["prog_fill"]))
            p.drawRoundedRect(QRectF(x, 0, seg_w, h), r, r)
        elif self._value > 0:
            fw = max(h, w * (self._value / 100.0))
            p.setBrush(QColor(self.t["prog_fill"]))
            p.drawRoundedRect(QRectF(0, 0, fw, h), r, r)
        p.end()


class ToggleSwitch(QWidget):
    """Smooth anti-aliased pill toggle switch for Settings."""
    toggled = Signal(bool)

    def __init__(self, checked: bool = False, parent=None):
        super().__init__(parent)
        self._checked = bool(checked)
        self.t = THEMES["dark"]
        self.setFixedSize(44, 24)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def isChecked(self) -> bool:
        return self._checked

    def setChecked(self, val: bool, emit: bool = False):
        new_val = bool(val)
        if new_val != self._checked:
            self._checked = new_val
            self.update()
            if emit:
                self.toggled.emit(self._checked)

    def apply_theme(self, theme: dict):
        self.t = theme
        self.update()

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self.rect().contains(event.position().toPoint()):
            self.setChecked(not self._checked, emit=True)
        super().mouseReleaseEvent(event)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        track_col = QColor(self.t["accent"] if self._checked else self.t["border"])
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(track_col)
        p.drawRoundedRect(QRectF(1.0, 1.0, self.width() - 2.0, self.height() - 2.0), 11.0, 11.0)
        thumb_x = self.width() - 20.0 if self._checked else 4.0
        p.setBrush(QColor("#ffffff"))
        p.drawEllipse(QRectF(thumb_x, 4.0, 16.0, 16.0))
        p.end()


class StatusCheckBox(QWidget):
    """Crisp HiDPI Green checkmark (included) / Red cross (excluded) checkbox for Export Project rows."""
    toggled = Signal(bool)

    def __init__(self, checked: bool = True, size: int = 22, parent=None):
        super().__init__(parent)
        self._checked = bool(checked)
        self._hovered = False
        self.t = THEMES["dark"]
        self.setFixedSize(size, size)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._update_tooltip()

    def _update_tooltip(self):
        self.setToolTip(
            "Included in export (click to exclude)"
            if self._checked
            else "Excluded from export (click to include)"
        )

    def isChecked(self) -> bool:
        return self._checked

    def setChecked(self, val: bool, emit: bool = False):
        new_val = bool(val)
        if new_val != self._checked:
            self._checked = new_val
            self._update_tooltip()
            self.update()
            if emit:
                self.toggled.emit(self._checked)

    def apply_theme(self, theme: dict):
        self.t = theme
        self.update()

    def enterEvent(self, event):
        self._hovered = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._hovered = False
        self.update()
        super().leaveEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self.rect().contains(event.position().toPoint()):
            self.setChecked(not self._checked, emit=True)
        super().mouseReleaseEvent(event)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        w, h = float(self.width()), float(self.height())
        rect = QRectF(1.0, 1.0, w - 2.0, h - 2.0)

        if self._checked:
            fill_col = QColor("#10b981" if self._hovered else "#059669")
            border_col = QColor("#34d399" if self._hovered else "#10b981")
        else:
            fill_col = QColor("#ef4444" if self._hovered else "#dc2626")
            border_col = QColor("#f87171" if self._hovered else "#ef4444")

        p.setPen(QPen(border_col, 1.1))
        p.setBrush(fill_col)
        p.drawRoundedRect(rect, 6.0, 6.0)

        pen = QPen(QColor("#ffffff"), 2.1, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)

        if self._checked:
            p.drawLine(QPointF(w * 0.27, h * 0.52), QPointF(w * 0.44, h * 0.69))
            p.drawLine(QPointF(w * 0.44, h * 0.69), QPointF(w * 0.74, h * 0.34))
        else:
            p.drawLine(QPointF(w * 0.31, h * 0.31), QPointF(w * 0.69, h * 0.69))
            p.drawLine(QPointF(w * 0.69, h * 0.31), QPointF(w * 0.31, h * 0.69))
        p.end()


EXPORT_FORMAT_PRESETS = [
    "Original (.js/.html/.json)",
    "All as .txt",
    "JS -> .txt (keep HTML/JSON)",
    "HTML -> .txt (keep JS/JSON)",
    "JSON -> .txt (keep JS/HTML)",
    "JS & HTML -> .txt (keep JSON)",
    "JS & JSON -> .txt (keep HTML)",
]


def resolve_preset_ext(orig_ext: str, preset: str) -> str:
    ext = (orig_ext or ".js").lower()
    if not ext.startswith("."):
        ext = "." + ext
    if preset == "All as .txt":
        return ".txt"
    if preset in ("JS -> .txt (keep HTML/JSON)", "JS -> .txt (keep HTML)") and ext in (".js", ".gs"):
        return ".txt"
    if preset == "HTML -> .txt (keep JS/JSON)" and ext in (".html", ".htm"):
        return ".txt"
    if preset == "JSON -> .txt (keep JS/HTML)" and ext == ".json":
        return ".txt"
    if preset == "JS & HTML -> .txt (keep JSON)" and ext in (".js", ".gs", ".html", ".htm"):
        return ".txt"
    if preset == "JS & JSON -> .txt (keep HTML)" and ext in (".js", ".gs", ".json"):
        return ".txt"
    return ext


def detect_matching_format_preset(file_ext_pairs: list[tuple[str, str]], preferred_preset: str = "") -> str:
    """Returns the matching global format preset name if every file matches it, else 'Custom'."""
    if not file_ext_pairs:
        return preferred_preset if preferred_preset in EXPORT_FORMAT_PRESETS else EXPORT_FORMAT_PRESETS[0]
    candidates: list[str] = []
    if preferred_preset in EXPORT_FORMAT_PRESETS:
        candidates.append(preferred_preset)
    for pr in EXPORT_FORMAT_PRESETS:
        if pr not in candidates:
            candidates.append(pr)
    for pr in candidates:
        if all(chosen == resolve_preset_ext(orig, pr) for orig, chosen in file_ext_pairs):
            return pr
    return "Custom"


STEP_ACCENT_PALETTES: list[dict[str, dict[str, str]]] = [
    # 01 - Blue
    {
        "dark": {
            "card_bg": "#111e38",
            "card_bd": "#284675",
            "badge_bg": "#1c3866",
            "badge_bd": "#3b82f6",
            "badge_fg": "#93c5fd",
            "mini_bg": "#162748",
            "mini_bd": "#2b4d82",
            "dot_bg": "#3b82f6",
            "arrow": "#60a5fa",
        },
        "light": {
            "card_bg": "#f5f9ff",
            "card_bd": "#bfdbfe",
            "badge_bg": "#dbeafe",
            "badge_bd": "#60a5fa",
            "badge_fg": "#1d4ed8",
            "mini_bg": "#ffffff",
            "mini_bd": "#bfdbfe",
            "dot_bg": "#2563eb",
            "arrow": "#3b82f6",
        },
    },
    # 02 - Cyan / Teal
    {
        "dark": {
            "card_bg": "#0f2433",
            "card_bd": "#1f536b",
            "badge_bg": "#144054",
            "badge_bd": "#06b6d4",
            "badge_fg": "#67e8f9",
            "mini_bg": "#132e42",
            "mini_bd": "#225f7a",
            "dot_bg": "#06b6d4",
            "arrow": "#22d3ee",
        },
        "light": {
            "card_bg": "#f2fcfe",
            "card_bd": "#a5f3fc",
            "badge_bg": "#cffafe",
            "badge_bd": "#22d3ee",
            "badge_fg": "#0e7490",
            "mini_bg": "#ffffff",
            "mini_bd": "#a5f3fc",
            "dot_bg": "#0891b2",
            "arrow": "#06b6d4",
        },
    },
    # 03 - Emerald / Green
    {
        "dark": {
            "card_bg": "#0f2622",
            "card_bd": "#1f5b4d",
            "badge_bg": "#134237",
            "badge_bd": "#10b981",
            "badge_fg": "#6ee7b7",
            "mini_bg": "#14312b",
            "mini_bd": "#226b5a",
            "dot_bg": "#10b981",
            "arrow": "#34d399",
        },
        "light": {
            "card_bg": "#f2fdf7",
            "card_bd": "#a7f3d0",
            "badge_bg": "#d1fae5",
            "badge_bd": "#34d399",
            "badge_fg": "#047857",
            "mini_bg": "#ffffff",
            "mini_bd": "#a7f3d0",
            "dot_bg": "#059669",
            "arrow": "#10b981",
        },
    },
    # 04 - Indigo
    {
        "dark": {
            "card_bg": "#171c3a",
            "card_bd": "#374285",
            "badge_bg": "#242c61",
            "badge_bd": "#6366f1",
            "badge_fg": "#a5b4fc",
            "mini_bg": "#1d234a",
            "mini_bd": "#3f4c99",
            "dot_bg": "#6366f1",
            "arrow": "#818cf8",
        },
        "light": {
            "card_bg": "#f6f7ff",
            "card_bd": "#c7d2fe",
            "badge_bg": "#e0e7ff",
            "badge_bd": "#818cf8",
            "badge_fg": "#4338ca",
            "mini_bg": "#ffffff",
            "mini_bd": "#c7d2fe",
            "dot_bg": "#4f46e5",
            "arrow": "#6366f1",
        },
    },
    # 05 - Violet / Purple
    {
        "dark": {
            "card_bg": "#1e1938",
            "card_bd": "#4c3982",
            "badge_bg": "#32245c",
            "badge_bd": "#a855f7",
            "badge_fg": "#d8b4fe",
            "mini_bg": "#261f47",
            "mini_bd": "#594396",
            "dot_bg": "#a855f7",
            "arrow": "#c084fc",
        },
        "light": {
            "card_bg": "#faf5ff",
            "card_bd": "#e9d5ff",
            "badge_bg": "#f3e8ff",
            "badge_bd": "#c084fc",
            "badge_fg": "#7e22ce",
            "mini_bg": "#ffffff",
            "mini_bd": "#e9d5ff",
            "dot_bg": "#9333ea",
            "arrow": "#a855f7",
        },
    },
    # 06 - Amber / Orange (Required Test User step stands out!)
    {
        "dark": {
            "card_bg": "#261e13",
            "card_bd": "#70511c",
            "badge_bg": "#473312",
            "badge_bd": "#f59e0b",
            "badge_fg": "#fcd34d",
            "mini_bg": "#2f2517",
            "mini_bd": "#825e21",
            "dot_bg": "#f59e0b",
            "arrow": "#fbbf24",
        },
        "light": {
            "card_bg": "#fffbf0",
            "card_bd": "#fde68a",
            "badge_bg": "#fef3c7",
            "badge_bd": "#fbbf24",
            "badge_fg": "#b45309",
            "mini_bg": "#ffffff",
            "mini_bd": "#fde68a",
            "dot_bg": "#d97706",
            "arrow": "#f59e0b",
        },
    },
    # 07 - Rose Accent
    {
        "dark": {
            "card_bg": "#261728",
            "card_bd": "#6e3256",
            "badge_bg": "#471e38",
            "badge_bd": "#ec4899",
            "badge_fg": "#f9a8d4",
            "mini_bg": "#301c32",
            "mini_bd": "#823c66",
            "dot_bg": "#ec4899",
            "arrow": "#f472b6",
        },
        "light": {
            "card_bg": "#fff5fa",
            "card_bd": "#fbcfe8",
            "badge_bg": "#fce7f3",
            "badge_bd": "#f472b6",
            "badge_fg": "#be185d",
            "mini_bg": "#ffffff",
            "mini_bd": "#fbcfe8",
            "dot_bg": "#db2777",
            "arrow": "#ec4899",
        },
    },
]


class StepFlowArrow(QWidget):
    """Crisp anti-aliased downward flow connector arrow between instruction blocks."""
    def __init__(self, color_hex: str, height: int = 16, bold: bool = False, parent=None):
        super().__init__(parent)
        self._color = QColor(color_hex)
        self._bold = bold
        self.setFixedHeight(height)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        cx = self.width() / 2.0
        h = float(self.height())
        pen_w = 2.0 if self._bold else 1.6
        p.setPen(QPen(self._color, pen_w, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        top_y = 2.0
        tip_y = h - 3.0
        p.drawLine(QPointF(cx, top_y), QPointF(cx, tip_y))
        wing = 4.2 if self._bold else 3.4
        p.drawLine(QPointF(cx - wing, tip_y - wing), QPointF(cx, tip_y))
        p.drawLine(QPointF(cx + wing, tip_y - wing), QPointF(cx, tip_y))
        p.end()


def build_step_flow_card(
    step_num: str,
    title_text: str,
    purpose_text: str,
    bullets: list[str],
    theme: dict,
    is_dark: bool,
    color_idx: int = 0,
    action_button: QPushButton | None = None,
) -> QFrame:
    """
    Builds a color-accented step card containing point-by-point mini instruction blocks
    connected cleanly by downward flow arrows (zero dense text arrows).
    """
    pal = STEP_ACCENT_PALETTES[color_idx % len(STEP_ACCENT_PALETTES)]["dark" if is_dark else "light"]

    card = QFrame()
    card.setObjectName("StepFlowCard")
    card.setStyleSheet(
        f"QFrame#StepFlowCard {{ background-color: {pal['card_bg']}; "
        f"border: 1px solid {pal['card_bd']}; border-radius: 12px; }}"
    )
    bl = QVBoxLayout(card)
    bl.setContentsMargins(13, 11, 13, 11)
    bl.setSpacing(8)

    # Header row: Colored step badge + title/purpose + optional action button
    top_r = QHBoxLayout()
    top_r.setSpacing(10)

    badge = QLabel(step_num)
    badge.setFixedSize(30, 30)
    badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
    badge.setStyleSheet(
        f"background-color: {pal['badge_bg']}; color: {pal['badge_fg']}; "
        f"border: 1.3px solid {pal['badge_bd']}; border-radius: 15px; "
        "font-family: Consolas; font-size: 9pt; font-weight: 700;"
    )
    top_r.addWidget(badge, 0, Qt.AlignmentFlag.AlignVCenter)

    head_col = QVBoxLayout()
    head_col.setSpacing(2)
    tl = QLabel(title_text)
    tl.setStyleSheet(f"font-size: 9.5pt; font-weight: 700; color: {theme['text']}; border: none; background: transparent;")
    head_col.addWidget(tl)
    if purpose_text:
        pl = QLabel(purpose_text)
        pl.setWordWrap(True)
        pl.setStyleSheet(f"font-size: 8.2pt; color: {theme['muted']}; border: none; background: transparent;")
        head_col.addWidget(pl)
    top_r.addLayout(head_col, 1)

    if action_button is not None:
        top_r.addWidget(action_button, 0, Qt.AlignmentFlag.AlignVCenter)
    bl.addLayout(top_r)

    # Mini instruction blocks with downward flow arrows between them
    flow_col = QVBoxLayout()
    flow_col.setContentsMargins(36, 2, 2, 0)
    flow_col.setSpacing(0)

    norm_bullets = []
    for b in (bullets or []):
        if isinstance(b, dict):
            bt = str(b.get("text") or "").strip()
            if bt:
                norm_bullets.append(b)
        else:
            bt = str(b).strip()
            if bt:
                norm_bullets.append({"text": bt})

    for b_idx, b_item in enumerate(norm_bullets, start=1):
        b_txt = str(b_item.get("text") or "").strip()
        copy_phrase = str(b_item.get("copy_text") or "").strip()
        copy_hint = str(b_item.get("copy_hint") or "Click to Copy").strip()

        mini = QFrame()
        mini.setObjectName("StepMiniBlock")
        mini.setStyleSheet(
            f"QFrame#StepMiniBlock {{ background-color: {pal['mini_bg']}; "
            f"border: 1px solid {pal['mini_bd']}; border-radius: 8px; }}"
        )
        ml = QHBoxLayout(mini)
        ml.setContentsMargins(10, 7, 11, 7)
        ml.setSpacing(9)

        dot = QLabel(str(b_idx))
        dot.setFixedSize(20, 20)
        dot.setAlignment(Qt.AlignmentFlag.AlignCenter)
        dot.setStyleSheet(
            f"background-color: {pal['dot_bg']}; color: #ffffff; border: none; "
            "border-radius: 10px; font-family: Consolas; font-size: 8pt; font-weight: 700;"
        )
        ml.addWidget(dot, 0, Qt.AlignmentFlag.AlignTop)

        content_col = QVBoxLayout()
        content_col.setContentsMargins(0, 0, 0, 0)
        content_col.setSpacing(7)

        txt_lbl = QLabel(b_txt)
        txt_lbl.setWordWrap(True)
        txt_lbl.setStyleSheet(
            f"font-size: 8.6pt; color: {theme['text']}; border: none; background: transparent;"
        )
        content_col.addWidget(txt_lbl)

        if copy_phrase:
            pill_bg = "#2a2011" if is_dark else "#fef3c7"
            pill_hover = "#3a2c15" if is_dark else "#fde68a"
            pill_bd = "#f59e0b" if is_dark else "#d97706"
            pill_fg = "#fde047" if is_dark else "#92400e"
            copied_bg = "#0f3328" if is_dark else "#d1fae5"
            copied_bd = "#10b981" if is_dark else "#059669"
            copied_fg = "#6ee7b7" if is_dark else "#065f46"

            copy_row = QHBoxLayout()
            copy_row.setContentsMargins(0, 0, 0, 0)
            copy_row.setSpacing(8)

            btn_copy_phrase = QPushButton(f"  {copy_phrase}   •   {copy_hint}")
            btn_copy_phrase.setCursor(Qt.CursorShape.PointingHandCursor)
            btn_copy_phrase.setIcon(make_icon("copy", pill_fg, 15))
            btn_copy_phrase.setIconSize(QSize(15, 15))
            btn_copy_phrase.setFixedHeight(34)
            btn_copy_phrase.setToolTip(f"Click to copy '{copy_phrase}' to clipboard")

            default_qss = (
                f"QPushButton {{ background-color: {pill_bg}; color: {pill_fg}; "
                f"border: 1.5px solid {pill_bd}; border-radius: 9px; "
                "padding: 4px 14px; font-family: Consolas, 'Segoe UI'; "
                "font-size: 9.8pt; font-weight: 700; text-align: left; }"
                f"QPushButton:hover {{ background-color: {pill_hover}; }}"
            )
            copied_qss = (
                f"QPushButton {{ background-color: {copied_bg}; color: {copied_fg}; "
                f"border: 1.5px solid {copied_bd}; border-radius: 9px; "
                "padding: 4px 14px; font-family: Consolas, 'Segoe UI'; "
                "font-size: 9.8pt; font-weight: 700; text-align: left; }}"
            )
            btn_copy_phrase.setStyleSheet(default_qss)

            def _do_copy_phrase(_checked=False, b_ref=btn_copy_phrase, phrase=copy_phrase, hint=copy_hint, d_qss=default_qss, c_qss=copied_qss, p_fg=pill_fg, c_fg=copied_fg):
                QApplication.clipboard().setText(phrase)
                b_ref.setStyleSheet(c_qss)
                b_ref.setIcon(make_icon("check", c_fg, 15))
                b_ref.setText(f"  Copied '{phrase}'!  Paste in Console + Enter")
                QTimer.singleShot(
                    1800,
                    lambda: (
                        b_ref.setStyleSheet(d_qss),
                        b_ref.setIcon(make_icon("copy", p_fg, 15)),
                        b_ref.setText(f"  {phrase}   •   {hint}"),
                    ) if b_ref.isVisible() else None,
                )

            btn_copy_phrase.clicked.connect(_do_copy_phrase)
            copy_row.addWidget(btn_copy_phrase, 0, Qt.AlignmentFlag.AlignLeft)
            copy_row.addStretch(1)
            content_col.addLayout(copy_row)

        ml.addLayout(content_col, 1)
        flow_col.addWidget(mini)

        if b_idx < len(norm_bullets):
            flow_col.addWidget(StepFlowArrow(pal["arrow"], height=15, bold=False))

    bl.addLayout(flow_col)
    return card


class ProjectListDelegate(QStyledItemDelegate):
    """Clean project row: theme-aware rounded checkbox + project name + subtle highlight tag badge on right corner."""
    CHECKBOX_HIT_RIGHT = 40

    def __init__(self, theme: dict, is_dark: bool = True, checked_ids: set[str] | None = None, parent=None):
        super().__init__(parent)
        self.t = theme
        self.is_dark = is_dark
        self.checked_ids: set[str] = checked_ids if checked_ids is not None else set()

    def apply_theme(self, theme: dict, is_dark: bool):
        self.t = theme
        self.is_dark = is_dark

    @staticmethod
    def checkbox_rect(item_rect: QRectF) -> QRectF:
        cb_size = 19.0
        return QRectF(
            item_rect.left() + 12.0,
            item_rect.center().y() - cb_size / 2.0,
            cb_size,
            cb_size,
        )

    def sizeHint(self, option: QStyleOptionViewItem, index) -> QSize:
        return QSize(option.rect.width(), 44)

    def paint(self, painter: QPainter, option: QStyleOptionViewItem, index):
        proj = index.data(Qt.ItemDataRole.UserRole)
        if not isinstance(proj, dict):
            super().paint(painter, option, index)
            return

        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        t = self.t
        rect = QRectF(option.rect).adjusted(2.0, 2.0, -2.0, -2.0)
        is_sel = bool(option.state & QStyle.StateFlag.State_Selected)
        is_hov = bool(option.state & QStyle.StateFlag.State_MouseOver)
        pid = str(proj.get("id") or "")
        is_checked = bool(pid and pid in self.checked_ids)

        if is_sel:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(t["row_sel"]))
            painter.drawRoundedRect(rect, 9.0, 9.0)
        elif is_checked:
            chk_bg = QColor("#172c4d" if self.is_dark else "#e0edff")
            chk_bd = QColor("#2c5491" if self.is_dark else "#93c5fd")
            painter.setPen(QPen(chk_bd, 1.0))
            painter.setBrush(chk_bg)
            painter.drawRoundedRect(rect, 9.0, 9.0)
        elif is_hov:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(t["input_hover"]))
            painter.drawRoundedRect(rect, 9.0, 9.0)

        # Rounded curved theme-based checkbox on the left
        cb_r = self.checkbox_rect(rect)
        if is_checked:
            if is_sel:
                cb_fill = QColor("#ffffff")
                cb_bd = QColor("#ffffff")
                tick_col = QColor(t["accent"])
            else:
                cb_fill = QColor(t["accent"])
                cb_bd = QColor("#60a5fa" if self.is_dark else t["accent_hover"])
                tick_col = QColor("#ffffff")
            painter.setPen(QPen(cb_bd, 1.3))
            painter.setBrush(cb_fill)
            painter.drawRoundedRect(cb_r, 6.0, 6.0)

            tick_pen = QPen(
                tick_col,
                2.1,
                Qt.PenStyle.SolidLine,
                Qt.PenCapStyle.RoundCap,
                Qt.PenJoinStyle.RoundJoin,
            )
            painter.setPen(tick_pen)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            x0, y0, cw, ch = cb_r.left(), cb_r.top(), cb_r.width(), cb_r.height()
            painter.drawLine(QPointF(x0 + cw * 0.25, y0 + ch * 0.52), QPointF(x0 + cw * 0.43, y0 + ch * 0.70))
            painter.drawLine(QPointF(x0 + cw * 0.43, y0 + ch * 0.70), QPointF(x0 + cw * 0.76, y0 + ch * 0.32))
        else:
            if is_sel:
                cb_fill = QColor(255, 255, 255, 26)
                cb_bd = QColor(255, 255, 255, 200)
            elif is_hov:
                cb_fill = QColor("#0f172a" if self.is_dark else "#ffffff")
                cb_bd = QColor("#60a5fa" if self.is_dark else t["accent"])
            else:
                cb_fill = QColor("#0f172a" if self.is_dark else "#ffffff")
                cb_bd = QColor("#4b628f" if self.is_dark else "#94a3b8")
            painter.setPen(QPen(cb_bd, 1.5))
            painter.setBrush(cb_fill)
            painter.drawRoundedRect(cb_r, 6.0, 6.0)

        tag = str(proj.get("source") or "Standalone")
        badge_font = QFont("Segoe UI", 8)
        badge_font.setWeight(QFont.Weight.DemiBold)
        bfm = QFontMetrics(badge_font)
        badge_w = bfm.horizontalAdvance(tag) + 18.0
        badge_h = 22.0
        badge_x = rect.right() - badge_w - 10.0
        badge_y = rect.center().y() - badge_h / 2.0
        badge_rect = QRectF(badge_x, badge_y, badge_w, badge_h)

        if is_sel:
            b_bg = QColor(255, 255, 255, 48)
            b_bd = QColor(255, 255, 255, 92)
            b_fg = QColor("#ffffff")
        elif tag == "Standalone":
            b_bg = QColor("#103b32" if self.is_dark else "#dcfce7")
            b_bd = QColor("#1d6b57" if self.is_dark else "#86efac")
            b_fg = QColor("#34d399" if self.is_dark else "#15803d")
        elif tag == "Saved":
            b_bg = QColor("#1b3556" if self.is_dark else "#dbeafe")
            b_bd = QColor("#2f5c94" if self.is_dark else "#93c5fd")
            b_fg = QColor("#60a5fa" if self.is_dark else "#1d4ed8")
        else:  # Imported
            b_bg = QColor("#2a254d" if self.is_dark else "#ede9fe")
            b_bd = QColor("#4f4685" if self.is_dark else "#c4b5fd")
            b_fg = QColor("#a5b4fc" if self.is_dark else "#5b21b6")

        painter.setPen(QPen(b_bd, 1.0))
        painter.setBrush(b_bg)
        painter.drawRoundedRect(badge_rect, 11.0, 11.0)
        painter.setFont(badge_font)
        painter.setPen(b_fg)
        painter.drawText(badge_rect, Qt.AlignmentFlag.AlignCenter, tag)

        # Optional modified date (shown subtly to the left of badge if Drive API provided it)
        right_edge = badge_x - 12.0
        mod_raw = str(proj.get("modified") or "")[:10]
        if mod_raw:
            date_font = QFont("Segoe UI", 8)
            dfm = QFontMetrics(date_font)
            dw = dfm.horizontalAdvance(mod_raw)
            date_rect = QRectF(right_edge - dw, rect.top(), dw, rect.height())
            painter.setFont(date_font)
            painter.setPen(QColor(255, 255, 255, 185) if is_sel else QColor(t["muted"]))
            painter.drawText(date_rect, Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight, mod_raw)
            right_edge = date_rect.left() - 12.0

        # Clean project name to the right of the checkbox
        text_left = cb_r.right() + 12.0
        name_text = str(proj.get("name") or "Untitled Project")
        name_font = QFont("Segoe UI", 9)
        name_font.setPointSizeF(9.6)
        name_font.setWeight(QFont.Weight.DemiBold if (is_sel or is_checked) else QFont.Weight.Medium)
        nfm = QFontMetrics(name_font)
        avail_w = max(80.0, right_edge - text_left)
        elided = nfm.elidedText(name_text, Qt.TextElideMode.ElideRight, int(avail_w))
        name_rect = QRectF(text_left, rect.top(), avail_w, rect.height())
        painter.setFont(name_font)
        painter.setPen(QColor("#ffffff") if is_sel else QColor(t["text"]))
        painter.drawText(name_rect, Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, elided)
        painter.restore()


class ProjectListWidget(QListWidget):
    """QListWidget with smooth checkbox click, Ctrl+Click multi-toggle, Shift+Click range check, and Space toggle."""
    toggle_requested = Signal(str)
    range_check_requested = Signal(int, int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._last_anchor_row = -1

    def _is_checkbox_hit(self, pos: QPoint, item: QListWidgetItem) -> bool:
        vrect = self.visualItemRect(item)
        return (pos.x() - vrect.left()) <= ProjectListDelegate.CHECKBOX_HIT_RIGHT

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            pos = event.position().toPoint()
            item = self.itemAt(pos)
            if item is not None:
                row = self.row(item)
                proj = item.data(Qt.ItemDataRole.UserRole)
                pid = str(proj.get("id") or "") if isinstance(proj, dict) else ""
                mods = event.modifiers()
                if self._is_checkbox_hit(pos, item) or bool(mods & Qt.KeyboardModifier.ControlModifier):
                    self.setCurrentItem(item)
                    self._last_anchor_row = row
                    if pid:
                        self.toggle_requested.emit(pid)
                    event.accept()
                    return
                if bool(mods & Qt.KeyboardModifier.ShiftModifier) and self._last_anchor_row >= 0:
                    self.setCurrentItem(item)
                    self.range_check_requested.emit(self._last_anchor_row, row)
                    event.accept()
                    return
                self._last_anchor_row = row
        super().mousePressEvent(event)

    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            pos = event.position().toPoint()
            item = self.itemAt(pos)
            if item is not None:
                mods = event.modifiers()
                if self._is_checkbox_hit(pos, item) or bool(mods & Qt.KeyboardModifier.ControlModifier):
                    proj = item.data(Qt.ItemDataRole.UserRole)
                    pid = str(proj.get("id") or "") if isinstance(proj, dict) else ""
                    if pid:
                        self.toggle_requested.emit(pid)
                    event.accept()
                    return
        super().mouseDoubleClickEvent(event)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Space:
            item = self.currentItem()
            if item is not None:
                proj = item.data(Qt.ItemDataRole.UserRole)
                pid = str(proj.get("id") or "") if isinstance(proj, dict) else ""
                if pid:
                    self.toggle_requested.emit(pid)
                    event.accept()
                    return
        super().keyPressEvent(event)


def build_qss(t: dict) -> str:
    return f"""
    QWidget#WindowShell {{
        background: transparent;
    }}
    QWidget {{
        font-family: "Segoe UI", "Arial", sans-serif;
        color: {t["text"]};
    }}
    QLabel {{
        background: transparent;
        border: none;
    }}
    QToolTip {{
        background-color: {t["panel"]};
        color: {t["text"]};
        border: 1px solid {t["border"]};
        border-radius: 8px;
        padding: 6px 10px;
        font-family: "Segoe UI", "Arial", sans-serif;
        font-size: 8.6pt;
    }}
    QLineEdit {{
        background-color: {t["input"]};
        color: {t["text"]};
        border: 1px solid {t["border"]};
        border-radius: 10px;
        padding: 7px 12px;
        font-family: "Consolas", "Segoe UI", monospace;
        font-size: 10pt;
        selection-background-color: {t["accent"]};
        selection-color: #ffffff;
    }}
    QLineEdit:focus {{
        border: 1.5px solid {t["prog_fill"]};
    }}
    QLineEdit#SearchBox {{
        font-family: "Segoe UI", sans-serif;
        font-size: 9.4pt;
        padding: 4px 10px;
    }}
    QPushButton#PrimaryBtn {{
        background-color: {t["accent"]};
        color: #ffffff;
        border: none;
        border-radius: 10px;
        padding: 8px 16px;
        font-size: 9.2pt;
        font-weight: 600;
    }}
    QPushButton#PrimaryBtn:hover {{
        background-color: {t["accent_hover"]};
    }}
    QPushButton#PrimaryBtn:disabled {{
        background-color: {t["border"]};
        color: {t["muted"]};
    }}
    QPushButton#SuccessBtn {{
        background-color: {t["success"]};
        color: #ffffff;
        border: none;
        border-radius: 10px;
        padding: 8px 16px;
        font-size: 9.2pt;
        font-weight: 600;
    }}
    QPushButton#SuccessBtn:hover {{
        background-color: {t["success_hover"]};
    }}
    QPushButton#SuccessBtn:disabled {{
        background-color: {t["border"]};
        color: {t["muted"]};
    }}
    QPushButton#DangerBtn {{
        background-color: {t["danger"]};
        color: #ffffff;
        border: none;
        border-radius: 12px;
        padding: 5px 13px;
        font-size: 8.8pt;
        font-weight: 600;
    }}
    QPushButton#DangerBtn:hover {{
        background-color: {t["danger_hover"]};
    }}
    QPushButton#DangerBtn:disabled {{
        background-color: {t["border"]};
        color: {t["muted"]};
    }}
    QPushButton#StopBtn {{
        background-color: {t["danger"]};
        color: #ffffff;
        border: none;
        border-radius: 9px;
        padding: 3px 11px;
        font-size: 8.4pt;
        font-weight: 600;
    }}
    QPushButton#StopBtn:hover {{
        background-color: {t["danger_hover"]};
    }}
    QPushButton#AuthBtn {{
        background-color: {t["accent"]};
        color: #ffffff;
        border: none;
        border-radius: 12px;
        padding: 5px 13px;
        font-size: 8.8pt;
        font-weight: 600;
    }}
    QPushButton#AuthBtn:hover {{
        background-color: {t["accent_hover"]};
    }}
    QPushButton#TopPillBtn {{
        background-color: {t["btn_sec_bg"]};
        color: {t["text"]};
        border: 1px solid {t["btn_sec_border"]};
        border-radius: 12px;
        padding: 5px 11px;
        font-size: 8.6pt;
        font-weight: 600;
    }}
    QPushButton#TopPillBtn:hover {{
        background-color: {t["btn_sec_hover"]};
    }}
    QPushButton#SecondaryBtn {{
        background-color: {t["btn_sec_bg"]};
        color: {t["text"]};
        border: 1px solid {t["btn_sec_border"]};
        border-radius: 10px;
        padding: 8px 14px;
        font-size: 9.2pt;
        font-weight: 600;
    }}
    QPushButton#SecondaryBtn:hover {{
        background-color: {t["btn_sec_hover"]};
    }}
    QPushButton#SecondaryBtn:disabled {{
        background-color: {t["panel"]};
        color: {t["placeholder"]};
        border-color: {t["border"]};
    }}
    QPushButton#SmallSecBtn {{
        background-color: {t["btn_sec_bg"]};
        color: {t["text"]};
        border: 1px solid {t["btn_sec_border"]};
        border-radius: 9px;
        padding: 5px 11px;
        font-size: 8.6pt;
        font-weight: 600;
    }}
    QPushButton#SmallSecBtn:hover {{
        background-color: {t["btn_sec_hover"]};
    }}
    QPushButton#SmallSuccessBtn {{
        background-color: {t["success"]};
        color: #ffffff;
        border: none;
        border-radius: 9px;
        padding: 5px 12px;
        font-size: 8.6pt;
        font-weight: 600;
    }}
    QPushButton#SmallSuccessBtn:hover {{
        background-color: {t["success_hover"]};
    }}
    QRadioButton {{
        color: {t["text"]};
        background: transparent;
        spacing: 6px;
        font-size: 9.2pt;
    }}
    QPushButton#ThemeToggleBtn {{
        background: transparent;
        border: none;
        padding: 0px;
    }}
    QRadioButton::indicator {{
        width: 15px;
        height: 15px;
        border-radius: 9px;
        border: 1.5px solid {t["muted"]};
        background-color: {t["input"]};
    }}
    QRadioButton::indicator:checked {{
        width: 9px;
        height: 9px;
        border-radius: 9px;
        border: 4.5px solid {t["accent"]};
        background-color: #ffffff;
    }}
    QCheckBox {{
        color: {t["text"]};
        background: transparent;
        spacing: 6px;
    }}
    QCheckBox::indicator {{
        width: 16px;
        height: 16px;
        border-radius: 5px;
        border: 1.5px solid {t["border"]};
        background-color: {t["input"]};
    }}
    QCheckBox::indicator:checked {{
        background-color: {t["accent"]};
        border-color: {t["accent"]};
    }}
    QTextEdit {{
        background-color: transparent;
        color: {t["console_fg"]};
        border: none;
        font-family: "Consolas", monospace;
        font-size: 9pt;
    }}
    QListWidget {{
        background-color: transparent;
        color: {t["text"]};
        border: none;
        outline: none;
        font-size: 9.5pt;
        padding: 2px;
    }}
    QListWidget::item {{
        padding: 8px 10px;
        border-radius: 8px;
        margin: 1px 2px;
    }}
    QListWidget::item:hover {{
        background-color: {t["input_hover"]};
    }}
    QListWidget::item:selected {{
        background-color: {t["row_sel"]};
        color: #ffffff;
    }}
    QScrollArea {{
        border: none;
        background: transparent;
    }}
    QScrollBar:vertical {{
        background: transparent;
        width: 8px;
        margin: 4px 2px 4px 2px;
    }}
    QScrollBar::handle:vertical {{
        background: {t["scroll_thumb"]};
        min-height: 28px;
        border-radius: 3px;
    }}
    QScrollBar::handle:vertical:hover {{
        background: {t["scroll_hover"]};
    }}
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical,
    QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{
        background: none;
        height: 0px;
        border: none;
    }}
    QScrollBar:horizontal {{
        height: 0px;
    }}
    """


# ---------------- Background QThreads (Native OAuth + clasp Fallback) ----------------

class SessionCheckWorker(QThread):
    done = Signal(bool, str)

    def __init__(self, cached_email: str):
        super().__init__()
        self.cached_email = cached_email

    def run(self):
        if not has_local_creds():
            self.done.emit(False, "")
            return
        email = self.cached_email
        token = extract_oauth_token()
        if token:
            fetched = fetch_userinfo_email(token)
            if fetched:
                email = fetched
        self.done.emit(True, email)


class LoginWorker(QThread):
    log_msg = Signal(str)
    progress = Signal(int, str)
    done = Signal(bool, str, str)

    def __init__(self, enable_drive_scope: bool = False, app_hwnd: int = 0):
        super().__init__()
        self.enable_drive_scope = bool(enable_drive_scope)
        self.app_hwnd = int(app_hwnd or 0)
        self._cancel_event = threading.Event()
        self._proc: subprocess.Popen | None = None

    def _new_browser_watch_state(self) -> dict:
        return {
            "browser_seen": False,
            "auth_tab_seen": False,
            "browser_closed_since": None,
            "auth_gone_since": None,
            "app_returned_since": None,
        }

    def _poll_browser_cancelled(self, watch: dict, elapsed: int) -> str:
        """
        Returns a non-empty cancellation reason string if the user closed the browser or
        closed the Google Sign-In tab without completing login; returns '' while login is still active.
        """
        if elapsed < 2:
            return ""
        st = inspect_signin_browser_state(self.app_hwnd)
        if st is None:
            return ""
        now = time.monotonic()

        # 1. Entire browser window closed
        if st["any_browser_open"]:
            watch["browser_seen"] = True
            watch["browser_closed_since"] = None
        elif watch["browser_seen"]:
            if watch["browser_closed_since"] is None:
                watch["browser_closed_since"] = now
            elif now - watch["browser_closed_since"] >= 1.2:
                return "Sign-in cancelled — browser window was closed."

        # 2. Google Sign-In / OAuth tab tracking
        if st["auth_tab_visible"]:
            watch["auth_tab_seen"] = True
            watch["auth_gone_since"] = None
            watch["app_returned_since"] = None
            return ""

        # Sign-In tab is NOT currently visible in any browser window:
        # Case A: User closed the Sign-In tab and switched back to Apps Script Exporter
        if watch["auth_tab_seen"] and st["app_is_foreground"]:
            if watch["app_returned_since"] is None:
                watch["app_returned_since"] = now
            elif now - watch["app_returned_since"] >= 1.2:
                return "Sign-in cancelled — browser sign-in tab was closed."
        elif watch["browser_seen"] and not watch["auth_tab_seen"] and elapsed >= 4 and st["app_is_foreground"]:
            # User closed the newly opened tab before Chrome even finished showing 'Sign in' title & returned to app
            if watch["app_returned_since"] is None:
                watch["app_returned_since"] = now
            elif now - watch["app_returned_since"] >= 2.0:
                return "Sign-in cancelled — returned to app before sign-in completed."
        else:
            watch["app_returned_since"] = None

        # Case B: User closed the Sign-In tab while keeping Chrome open on another non-mail tab (e.g. tiled side by side)
        if watch["auth_tab_seen"] and not st["mail_tab_visible"]:
            if watch["auth_gone_since"] is None:
                watch["auth_gone_since"] = now
            elif now - watch["auth_gone_since"] >= 4.5:
                return "Sign-in cancelled — browser sign-in tab was closed."
        else:
            watch["auth_gone_since"] = None

        return ""

    def request_cancel(self):
        self._cancel_event.set()
        terminate_process_tree(self._proc)

    def _run_native_oauth(self, client: dict):
        verifier, challenge = make_pkce_pair()
        state = secrets.token_urlsafe(24)
        auth_result = {"code": "", "error": "", "state": "", "done": False}

        class CallbackHandler(http.server.BaseHTTPRequestHandler):
            def log_message(self, format, *args):
                pass

            def do_GET(self):
                parsed = urllib.parse.urlparse(self.path)
                if parsed.path == "/favicon.ico":
                    self.send_response(204)
                    self.end_headers()
                    return
                params = urllib.parse.parse_qs(parsed.query)
                if "code" not in params and "error" not in params:
                    self.send_response(204)
                    self.end_headers()
                    return
                auth_result["code"] = (params.get("code") or [""])[0]
                auth_result["error"] = (params.get("error") or [""])[0]
                auth_result["state"] = (params.get("state") or [""])[0]
                auth_result["done"] = True

                ok_flag = bool(auth_result["code"]) and not auth_result["error"]
                body_html = (
                    "<!doctype html><html><head><meta charset='utf-8'><title>Apps Script Exporter GUI</title>"
                    "<style>body{font-family:Segoe UI,Arial,sans-serif;background:#0b1120;color:#f1f5f9;"
                    "display:flex;align-items:center;justify-content:center;height:100vh;margin:0;}"
                    ".card{background:#131e35;border:1px solid #2a3a58;border-radius:14px;padding:28px 34px;text-align:center;}"
                    "h2{margin:0 0 8px;font-size:18px;}p{margin:0;color:#94a3b8;font-size:14px;}</style></head><body>"
                    f"<div class='card'><h2>{'Signed in successfully!' if ok_flag else 'Sign-in cancelled'}</h2>"
                    "<p>You can return to Apps Script Exporter GUI. Closing tab...</p></div>"
                    "<script>setTimeout(function(){window.close();}, 900);</script></body></html>"
                ).encode("utf-8")

                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body_html)))
                self.end_headers()
                self.wfile.write(body_html)

        self.progress.emit(15, "Preparing secure Google Sign-In...")
        server = http.server.HTTPServer(("127.0.0.1", 0), CallbackHandler)
        server.timeout = 0.45
        port = server.server_address[1]
        redirect_uri = f"http://127.0.0.1:{port}"

        params = {
            "client_id": client["client_id"],
            "redirect_uri": redirect_uri,
            "response_type": "code",
            "scope": " ".join(get_oauth_scopes(self.enable_drive_scope)),
            "access_type": "offline",
            "prompt": "consent select_account",
            "code_challenge": challenge,
            "code_challenge_method": "S256",
            "state": state,
        }
        auth_url = f"{client['auth_uri']}?{urllib.parse.urlencode(params)}"

        self.progress.emit(30, "Opening browser for Google Sign-In...")
        self.log_msg.emit("[AUTH] Starting native Read-Only Google OAuth (PKCE)...")
        webbrowser.open(auth_url)

        start_ts = time.monotonic()
        last_tick = -1
        watch = self._new_browser_watch_state()
        timeout_sec = 180

        try:
            while not auth_result["done"]:
                if self._cancel_event.is_set():
                    self.log_msg.emit("[AUTH] Sign-in stopped by user.")
                    self.done.emit(False, "", "Sign-in stopped.")
                    return

                elapsed = int(time.monotonic() - start_ts)
                if elapsed >= timeout_sec:
                    self.log_msg.emit("[AUTH] Sign-in timed out.")
                    self.done.emit(False, "", "Sign-in timed out — please try again.")
                    return

                if elapsed != last_tick:
                    last_tick = elapsed
                    pct = min(65, 30 + elapsed // 4)
                    self.progress.emit(pct, f"Waiting for Google Sign-In in browser... ({elapsed}s)")

                cancel_reason = self._poll_browser_cancelled(watch, elapsed)
                if cancel_reason and not auth_result["done"]:
                    self.log_msg.emit(f"[AUTH] {cancel_reason}")
                    self.done.emit(False, "", cancel_reason)
                    return

                server.handle_request()
        finally:
            server.server_close()

        if self._cancel_event.is_set():
            self.done.emit(False, "", "Sign-in stopped.")
            return

        if auth_result["error"] or not auth_result["code"]:
            reason = auth_result["error"] or "Sign-in cancelled."
            self.log_msg.emit(f"[AUTH] {reason}")
            self.done.emit(False, "", f"Sign-in cancelled ({reason}).")
            return
        if auth_result["state"] != state:
            raise RuntimeError("OAuth state mismatch. Please try signing in again.")

        self.progress.emit(75, "Verifying sign-in with Google...")
        form = {
            "client_id": client["client_id"],
            "code": auth_result["code"],
            "code_verifier": verifier,
            "redirect_uri": redirect_uri,
            "grant_type": "authorization_code",
        }
        if client.get("client_secret"):
            form["client_secret"] = client["client_secret"]

        body = urllib.parse.urlencode(form).encode("utf-8")
        req = urllib.request.Request(client["token_uri"], data=body, method="POST")
        with urllib.request.urlopen(req, timeout=20) as resp:
            tok_data = json.loads(resp.read().decode("utf-8"))

        if self._cancel_event.is_set():
            self.done.emit(False, "", "Sign-in stopped.")
            return

        access_token = tok_data.get("access_token", "")
        if not access_token:
            raise RuntimeError("Google did not return an access token.")

        self.progress.emit(90, "Loading account profile...")
        email = fetch_userinfo_email(access_token)
        save_native_token({
            "access_token": access_token,
            "refresh_token": tok_data.get("refresh_token", ""),
            "expires_at": time.time() + int(tok_data.get("expires_in", 3500)),
            "scope": tok_data.get("scope", ""),
            "email": email,
        })
        time.sleep(0.15)
        close_localhost_auth_tab(max_wait=1.2)
        self.log_msg.emit(f"[AUTH] Native Read-Only sign-in succeeded{': ' + email if email else ''}.")
        self.done.emit(True, email, "")

    def _run_clasp_login(self):
        clasp_cmd = resolve_clasp()
        self.progress.emit(20, "Opening browser for Google Sign-In (clasp)...")
        self.log_msg.emit("[AUTH] Starting clasp login...")
        proc = subprocess.Popen(
            _clasp_subprocess_args(clasp_cmd, "login"),
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            creationflags=_no_window_flags(),
        )
        self._proc = proc
        detected = {"email": ""}

        def _reader():
            if proc.stdout:
                for line in proc.stdout:
                    self.log_msg.emit(line)
                    m = re.search(r"logged in as\s+([^\s]+@[^\s]+)", line, re.I)
                    if m:
                        detected["email"] = m.group(1).rstrip(".")

        reader_th = threading.Thread(target=_reader, daemon=True)
        reader_th.start()

        start_ts = time.monotonic()
        last_tick = -1
        watch = self._new_browser_watch_state()

        while proc.poll() is None:
            if self._cancel_event.is_set():
                terminate_process_tree(proc)
                self._proc = None
                self.log_msg.emit("[AUTH] Sign-in stopped by user.")
                self.done.emit(False, "", "Sign-in stopped.")
                return

            elapsed = int(time.monotonic() - start_ts)
            if elapsed != last_tick:
                last_tick = elapsed
                pct = min(65, 25 + elapsed // 4)
                self.progress.emit(pct, f"Waiting for Google Sign-In in browser... ({elapsed}s)")

            cancel_reason = self._poll_browser_cancelled(watch, elapsed)
            if cancel_reason and proc.poll() is None:
                terminate_process_tree(proc)
                self._proc = None
                self.log_msg.emit(f"[AUTH] {cancel_reason}")
                self.done.emit(False, "", cancel_reason)
                return

            time.sleep(0.35)

        reader_th.join(timeout=1.0)
        self._proc = None

        if proc.returncode == 0 and has_local_creds():
            self.progress.emit(90, "Closing sign-in tab & finalizing...")
            close_localhost_auth_tab(max_wait=1.8)
            email = detected["email"] or fetch_userinfo_email(extract_oauth_token())
            self.done.emit(True, email, "")
        else:
            self.done.emit(False, "", "Sign-in cancelled or failed.")

    def run(self):
        try:
            if get_active_auth_mode() == "native":
                client = load_oauth_client()
                if not client:
                    self.log_msg.emit("[AUTH] Blocked sign-in: credentials.json is not loaded.")
                    self.done.emit(False, "", "Please add credentials.json first, then Sign In.")
                    return
                self._run_native_oauth(client)
            else:
                self._run_clasp_login()
        except Exception as e:
            self.log_msg.emit(f"[ERROR] {e}")
            self.done.emit(False, "", f"Sign-in failed: {e}")


class LogoutWorker(QThread):
    log_msg = Signal(str)
    progress = Signal(int, str)
    done = Signal(bool)

    def __init__(self):
        super().__init__()
        self._cancel_event = threading.Event()
        self._proc: subprocess.Popen | None = None

    def request_cancel(self):
        self._cancel_event.set()
        terminate_process_tree(self._proc)

    def run(self):
        self.progress.emit(25, "Signing out & clearing saved credentials...")
        try:
            get_oauth_token_file().unlink(missing_ok=True)
        except Exception:
            pass
        try:
            get_oauth_client_file().unlink(missing_ok=True)
        except Exception:
            pass

        clasprc = Path.home() / ".clasprc.json"
        if clasprc.exists() and not self._cancel_event.is_set():
            self.progress.emit(60, "Signing out of clasp session...")
            try:
                clasp_cmd = resolve_clasp()
                proc = subprocess.Popen(
                    _clasp_subprocess_args(clasp_cmd, "logout"),
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True,
                    creationflags=_no_window_flags(),
                )
                self._proc = proc
                deadline = time.monotonic() + 8.0
                while proc.poll() is None:
                    if self._cancel_event.is_set() or time.monotonic() > deadline:
                        terminate_process_tree(proc)
                        break
                    time.sleep(0.15)
                self._proc = None
            except Exception:
                pass
            try:
                clasprc.unlink(missing_ok=True)
            except Exception:
                pass

        self.progress.emit(90, "Clearing local session cache...")
        time.sleep(0.12)
        self.log_msg.emit("[AUTH] Signed out, removed credentials.json, and cleared local session cache.")
        self.done.emit(True)


class FetchTitleWorker(QThread):
    done = Signal(str, str)

    def __init__(self, script_id: str):
        super().__init__()
        self.script_id = script_id

    def run(self):
        title = fetch_project_title_readonly(self.script_id)
        if title:
            self.done.emit(self.script_id, title)


class ListProjectsWorker(QThread):
    log_msg = Signal(str)
    done = Signal(int, list, str, int, str)

    def __init__(self, req_seq: int, cached_email: str, saved_scripts_map: dict):
        super().__init__()
        self.req_seq = req_seq
        self.cached_email = cached_email
        self.saved_scripts_map = saved_scripts_map

    def _query_drive(self, token: str, corpora_params: str) -> list[dict]:
        q = urllib.parse.quote("mimeType='application/vnd.google-apps.script' and trashed=false")
        found = []
        seen = set()
        page_token = ""
        for _ in range(5):
            url = (
                f"https://www.googleapis.com/drive/v3/files?q={q}"
                "&fields=nextPageToken,files(id,name,modifiedTime)"
                f"&orderBy=modifiedTime%20desc&pageSize=100{corpora_params}"
            )
            if page_token:
                url += f"&pageToken={urllib.parse.quote(page_token)}"
            req = urllib.request.Request(url, headers={"Authorization": f"Bearer {token}"})
            with urllib.request.urlopen(req, timeout=20) as resp:
                payload = json.loads(resp.read().decode("utf-8"))
            for f in payload.get("files", []):
                fid = f.get("id")
                if fid and fid not in seen:
                    seen.add(fid)
                    found.append({
                        "id": fid,
                        "name": f.get("name", "Untitled"),
                        "modified": f.get("modifiedTime", ""),
                        "source": "Standalone",
                    })
            page_token = payload.get("nextPageToken", "")
            if not page_token:
                break
        return found

    def run(self):
        email = self.cached_email
        standalone: list[dict] = []
        seen_ids = set()
        diag = ""
        has_drive_scope = False

        try:
            token = extract_oauth_token()
            if token:
                fetched_email = fetch_userinfo_email(token)
                if fetched_email:
                    email = fetched_email

                # Automatically detect whether the active token includes Drive metadata permission
                info = get_token_info(token)
                scopes_str = (info.get("scope") or "").lower()
                if scopes_str:
                    has_drive_scope = any(
                        s in scopes_str
                        for s in ("drive.metadata.readonly", "drive.readonly", "auth/drive ")
                    ) or scopes_str.endswith("auth/drive")

                if has_drive_scope:
                    try:
                        found = self._query_drive(token, "&spaces=drive")
                        if not found:
                            found = self._query_drive(
                                token,
                                "&includeItemsFromAllDrives=true&supportsAllDrives=true&corpora=allDrives",
                            )
                        for p in found:
                            if p["id"] not in seen_ids:
                                seen_ids.add(p["id"])
                                standalone.append(p)
                    except urllib.error.HTTPError as he:
                        err_body = ""
                        try:
                            err_body = he.read().decode("utf-8", errors="replace")[:200]
                        except Exception:
                            pass
                        if he.code == 403 and "has not been used" in err_body.lower():
                            diag = "DRIVE_API_DISABLED"
                        else:
                            diag = f"Drive API HTTP {he.code}: {err_body or he.reason}"
                        self.log_msg.emit(f"[INFO] {diag}")
                    except Exception as de:
                        diag = f"Drive API error: {de}"
                        self.log_msg.emit(f"[INFO] {diag}")
        except Exception as e:
            diag = f"Token error: {e}"
            self.log_msg.emit(f"[INFO] {diag}")

        if not standalone and has_drive_scope and get_active_auth_mode() == "clasp":
            try:
                clasp_cmd = resolve_clasp()
                for args in (["list-scripts", "--noShorten"], ["list-scripts"], ["list", "--noShorten"], ["list"]):
                    proc = subprocess.run(
                        _clasp_subprocess_args(clasp_cmd, *args),
                        capture_output=True,
                        text=True,
                        creationflags=_no_window_flags(),
                    )
                    if proc.returncode == 0:
                        parsed = parse_clasp_list_output(proc.stdout)
                        for p in parsed:
                            if p["id"] not in seen_ids:
                                seen_ids.add(p["id"])
                                standalone.append(p)
                        if standalone:
                            diag = ""
                            break
            except Exception as cli_err:
                self.log_msg.emit(f"[INFO] clasp list fallback note: {cli_err}")

        # Merge ONLY valid scripts saved under THIS signed-in email
        combined = list(standalone)
        acct_key = email or "_default"
        for idx, s in enumerate(self.saved_scripts_map.get(acct_key, [])):
            if is_corrupted_oauth_script_entry(s) or is_container_link_entry(s):
                continue
            sid = s.get("id")
            if sid and sid not in seen_ids:
                seen_ids.add(sid)
                combined.append({
                    "id": sid,
                    "name": s.get("name", f"Saved ({sid[:8]}…)"),
                    "modified": "",
                    "saved_at": s.get("saved_at", ""),
                    "_seq": idx,
                    "source": s.get("source", "Saved"),
                })

        if not standalone and not diag:
            diag = (
                "Click 'Import Bound Scripts' above to add Google Sheets, Docs, or Forms bound scripts "
                "(or use 'Script ID' on the main screen)."
            )

        self.done.emit(self.req_seq, combined, email, len(standalone), diag)


def fetch_project_files_readonly(script_id: str, log_fn) -> list[tuple[str, str]]:
    """Read-only fetch: Apps Script API GET content first, then isolated `clasp pull` fallback."""
    api_error_msg = ""
    try:
        token = extract_oauth_token()
        if not token:
            raise RuntimeError("No usable OAuth token found. Click Sign In.")
        url = f"https://script.googleapis.com/v1/projects/{urllib.parse.quote(script_id)}/content"
        req = urllib.request.Request(url, headers={"Authorization": f"Bearer {token}"})
        with urllib.request.urlopen(req, timeout=30) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
        files = []
        for f in payload.get("files", []):
            name = f.get("name", "Untitled")
            ftype = (f.get("type") or "").upper()
            source = f.get("source", "")
            ext = ".html" if ftype == "HTML" else (".json" if ftype == "JSON" else ".js")
            files.append((f"{name}{ext}", source))
        log_fn(f"[OK] Fetched {len(files)} files via Apps Script API (Read-Only).")
        return files
    except urllib.error.HTTPError as he:
        err_txt = ""
        try:
            err_txt = he.read().decode("utf-8", errors="replace")[:260]
        except Exception:
            pass
        if he.code == 403 and "user has not enabled the apps script api" in err_txt.lower():
            raise RuntimeError(
                "The Google Apps Script API is turned OFF for your account. Open Settings, click 'Step-by-Step Guide', "
                "and complete Step 1 at script.google.com/home/usersettings to turn it ON."
            )
        api_error_msg = f"HTTP {he.code}: {err_txt or he.reason}"
        if get_active_auth_mode() == "native":
            raise RuntimeError(api_error_msg)
        log_fn(f"[INFO] Direct API skipped ({api_error_msg}) -> trying read-only clasp pull...")
    except Exception as api_err:
        api_error_msg = str(api_err)
        if get_active_auth_mode() == "native":
            raise RuntimeError(api_error_msg)
        log_fn(f"[INFO] Direct API skipped ({api_error_msg}) -> trying read-only clasp pull...")

    clasp_cmd = resolve_clasp()
    temp_dir = Path(tempfile.mkdtemp(prefix="clasp_pull_"))
    try:
        (temp_dir / ".clasp.json").write_text(
            json.dumps({"scriptId": script_id, "rootDir": "."}),
            encoding="utf-8",
        )
        proc = subprocess.run(
            _clasp_subprocess_args(clasp_cmd, "pull"),
            cwd=str(temp_dir),
            capture_output=True,
            text=True,
            creationflags=_no_window_flags(),
        )
        if proc.stdout:
            for ln in proc.stdout.splitlines():
                log_fn(ln)
        if proc.stderr:
            for ln in proc.stderr.splitlines():
                log_fn(ln)
        if proc.returncode != 0:
            raise RuntimeError((proc.stderr or proc.stdout or api_error_msg or "clasp pull failed").strip())

        files = []
        for item in temp_dir.rglob("*"):
            if item.is_file() and not item.name.startswith(".clasp"):
                rel_name = str(item.relative_to(temp_dir)).replace("\\", "/")
                files.append((rel_name, item.read_text(encoding="utf-8", errors="replace")))
        return files
    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)


class LoadFilesWorker(QThread):
    log_msg = Signal(str)
    done = Signal(str, list, str)

    def __init__(self, script_id: str):
        super().__init__()
        self.script_id = script_id
        self._cancel_event = threading.Event()

    def request_cancel(self):
        self._cancel_event.set()

    def run(self):
        try:
            if self._cancel_event.is_set():
                self.done.emit(self.script_id, [], "CANCELLED")
                return
            files = fetch_project_files_readonly(self.script_id, self.log_msg.emit)
            if self._cancel_event.is_set():
                self.done.emit(self.script_id, [], "CANCELLED")
                return
            if not files:
                raise RuntimeError("No files found in this project.")
            self.done.emit(self.script_id, files, "")
        except Exception as e:
            if self._cancel_event.is_set():
                self.done.emit(self.script_id, [], "CANCELLED")
            else:
                self.done.emit(self.script_id, [], str(e))


class ExportWorker(QThread):
    log_msg = Signal(str)
    progress = Signal(int, str)
    done = Signal(bool, str, list)

    def __init__(
        self,
        script_id: str,
        out_dir: Path,
        mode: str,
        ext_mode: str,
        global_split: int,
        rules: dict | None,
        cached_files: list[tuple[str, str]] | None,
        project_name: str = "",
    ):
        super().__init__()
        self.script_id = script_id
        self.out_dir = out_dir
        self.mode = mode
        self.ext_mode = ext_mode
        self.global_split = global_split
        self.rules = rules
        self.cached_files = cached_files
        self.project_name = project_name
        self._cancel_event = threading.Event()

    def request_cancel(self):
        self._cancel_event.set()

    def _write_files_into(self, target_root: Path, files: list[tuple[str, str]], unique_name: str) -> list[Path] | None:
        written_paths: list[Path] = []
        total_files = max(1, len(files))
        for idx, (filename, content) in enumerate(files, start=1):
            if self._cancel_event.is_set():
                return None

            pct = 45 + int((idx / total_files) * 35)
            self.progress.emit(pct, f"Writing {filename} ({idx}/{total_files})...")

            if self.rules and filename in self.rules:
                if not self.rules[filename].get("include", True):
                    continue
                file_split_parts = int(self.rules[filename].get("parts", 1))
            else:
                file_split_parts = self.global_split

            base_path = Path(filename)
            ext = base_path.suffix.lower()
            stem = base_path.stem
            parent_rel = base_path.parent

            custom_ext = ""
            if self.rules and filename in self.rules:
                custom_ext = str(self.rules[filename].get("ext") or "").strip().lower()
            if custom_ext:
                final_ext = custom_ext if custom_ext.startswith(".") else f".{custom_ext}"
            else:
                final_ext = resolve_preset_ext(ext or ".js", self.ext_mode)

            target_parent = target_root / parent_rel if str(parent_rel) != "." else target_root
            target_parent.mkdir(parents=True, exist_ok=True)

            if file_split_parts > 1 and ext in (".js", ".gs"):
                chunks = split_code_by_functions(content, file_split_parts)
                parts_dir = target_parent / f"{stem}_parts"
                parts_dir.mkdir(parents=True, exist_ok=True)
                total = len(chunks)
                for i, chunk in enumerate(chunks, start=1):
                    if self._cancel_event.is_set():
                        return None
                    part_file = parts_dir / f"{stem}_part_{i:02d}_of_{total:02d}{final_ext}"
                    part_file.write_text(chunk, encoding="utf-8")
                    written_paths.append(part_file)
            else:
                out_file = target_parent / f"{stem}{final_ext}"
                out_file.write_text(content, encoding="utf-8")
                written_paths.append(out_file)
        return written_paths

    def run(self):
        try:
            if self._cancel_event.is_set():
                self.done.emit(False, "Export stopped.", [])
                return

            self.progress.emit(15, "Fetching project files (read-only)...")
            if self.cached_files:
                files = self.cached_files
                self.log_msg.emit(f"[OK] Using {len(files)} loaded files.")
            else:
                files = fetch_project_files_readonly(self.script_id, self.log_msg.emit)

            if self._cancel_event.is_set():
                self.log_msg.emit("[STOP] Export stopped by user.")
                self.done.emit(False, "Export stopped.", [])
                return

            if not files:
                raise RuntimeError("No files returned. Please verify the Script ID or sign in again.")

            self.progress.emit(35, "Resolving project folder name...")
            effective_name = self.project_name
            if is_placeholder_project_name(effective_name):
                fetched_title = fetch_project_title_readonly(self.script_id)
                if fetched_title:
                    effective_name = fetched_title

            self.out_dir.mkdir(parents=True, exist_ok=True)
            unique_name, folder_target, zip_target = resolve_unique_export_targets(
                self.out_dir,
                effective_name,
                self.mode,
                fallback=f"Apps Script {self.script_id[:8]}",
            )

            if self.mode == "zip":
                with tempfile.TemporaryDirectory(prefix="gas_zip_stage_") as stage_str:
                    stage_root = Path(stage_str)
                    written_paths = self._write_files_into(stage_root, files, unique_name)
                    if written_paths is None:
                        self.log_msg.emit("[STOP] Export stopped by user.")
                        self.done.emit(False, "Export stopped.", [])
                        return
                    if not written_paths:
                        raise RuntimeError("No files were selected for export.")
                    self.progress.emit(88, f"Creating {zip_target.name}...")
                    with zipfile.ZipFile(zip_target, "w", zipfile.ZIP_DEFLATED) as zf:
                        for fp in written_paths:
                            zf.write(fp, arcname=str(fp.relative_to(stage_root)))
                self.log_msg.emit(f"[OK] ZIP saved: {zip_target}")
                self.done.emit(True, f"Saved ZIP: {zip_target.name} ({len(written_paths)} files)", files)
                return

            folder_target.mkdir(parents=True, exist_ok=True)
            written_paths = self._write_files_into(folder_target, files, unique_name)
            if written_paths is None:
                shutil.rmtree(folder_target, ignore_errors=True)
                self.log_msg.emit("[STOP] Export stopped by user (partial folder cleaned up).")
                self.done.emit(False, "Export stopped.", [])
                return
            if not written_paths:
                shutil.rmtree(folder_target, ignore_errors=True)
                raise RuntimeError("No files were selected for export.")

            self.log_msg.emit(f"[OK] Folder saved: {folder_target}")
            self.done.emit(True, f"Saved folder: {unique_name} ({len(written_paths)} files)", files)
        except Exception as e:
            if self._cancel_event.is_set():
                self.done.emit(False, "Export stopped.", [])
            else:
                self.log_msg.emit(f"[ERROR] {e}")
                self.done.emit(False, f"Export failed: {e}", [])


def write_project_files_to_dir(
    target_root: Path,
    files: list[tuple[str, str]],
    rules: dict | None,
    ext_mode: str,
    cancel_event: threading.Event | None = None,
) -> list[Path] | None:
    """Writes a project's files into target_root honoring per-file include, format, and function-aware split rules."""
    written_paths: list[Path] = []
    for filename, content in files:
        if cancel_event is not None and cancel_event.is_set():
            return None

        rule = rules.get(filename) if isinstance(rules, dict) else None
        if rule is not None and not rule.get("include", True):
            continue
        file_split_parts = int(rule.get("parts", 1)) if rule is not None else 1

        base_path = Path(filename)
        ext = base_path.suffix.lower()
        stem = base_path.stem
        parent_rel = base_path.parent

        custom_ext = str(rule.get("ext") or "").strip().lower() if rule is not None else ""
        if custom_ext:
            final_ext = custom_ext if custom_ext.startswith(".") else f".{custom_ext}"
        else:
            final_ext = resolve_preset_ext(ext or ".js", ext_mode)

        target_parent = target_root / parent_rel if str(parent_rel) != "." else target_root
        target_parent.mkdir(parents=True, exist_ok=True)

        if file_split_parts > 1 and ext in (".js", ".gs"):
            chunks = split_code_by_functions(content, file_split_parts)
            parts_dir = target_parent / f"{stem}_parts"
            parts_dir.mkdir(parents=True, exist_ok=True)
            total = len(chunks)
            for i, chunk in enumerate(chunks, start=1):
                if cancel_event is not None and cancel_event.is_set():
                    return None
                part_file = parts_dir / f"{stem}_part_{i:02d}_of_{total:02d}{final_ext}"
                part_file.write_text(chunk, encoding="utf-8")
                written_paths.append(part_file)
        else:
            out_file = target_parent / f"{stem}{final_ext}"
            out_file.write_text(content, encoding="utf-8")
            written_paths.append(out_file)
    return written_paths


class BatchLoadFilesWorker(QThread):
    """Fetches files (read-only) for multiple selected Apps Script projects with progress & Stop support."""
    log_msg = Signal(str)
    progress = Signal(int, str)
    done = Signal(list, bool)

    def __init__(self, projects: list[dict]):
        super().__init__()
        self.projects = [dict(p) for p in (projects or [])]
        self._cancel_event = threading.Event()

    def request_cancel(self):
        self._cancel_event.set()

    def run(self):
        results: list[dict] = []
        total = max(1, len(self.projects))
        for idx, proj in enumerate(self.projects, start=1):
            if self._cancel_event.is_set():
                self.log_msg.emit("[STOP] Multi-project loading stopped by user.")
                self.done.emit(results, True)
                return

            sid = str(proj.get("id") or "").strip()
            pname = str(proj.get("name") or "").strip()
            disp = pname or sid[:14]
            pct = 10 + int(((idx - 1) / total) * 85)
            self.progress.emit(pct, f"Loading project {idx}/{total}: {disp}...")

            try:
                files = fetch_project_files_readonly(sid, self.log_msg.emit)
                if self._cancel_event.is_set():
                    self.log_msg.emit("[STOP] Multi-project loading stopped by user.")
                    self.done.emit(results, True)
                    return
                if is_placeholder_project_name(pname):
                    fetched_title = fetch_project_title_readonly(sid)
                    if fetched_title:
                        pname = fetched_title
                if not files:
                    results.append({
                        "id": sid,
                        "name": pname or f"Apps Script {sid[:8]}",
                        "files": [],
                        "error": "No files found in this project.",
                    })
                else:
                    results.append({
                        "id": sid,
                        "name": pname or f"Apps Script {sid[:8]}",
                        "files": files,
                        "error": "",
                    })
            except Exception as e:
                if self._cancel_event.is_set():
                    self.done.emit(results, True)
                    return
                self.log_msg.emit(f"[ERROR] Could not load '{disp}': {e}")
                results.append({
                    "id": sid,
                    "name": pname or f"Apps Script {sid[:8]}",
                    "files": [],
                    "error": str(e),
                })

        self.progress.emit(100, f"Loaded {len(results)} projects.")
        self.done.emit(results, False)


class BatchExportWorker(QThread):
    """Exports multiple Apps Script projects as individual named folders or one combined ZIP containing named project folders."""
    log_msg = Signal(str)
    progress = Signal(int, str)
    done = Signal(bool, str)

    def __init__(self, out_dir: Path, mode: str, project_jobs: list[dict]):
        super().__init__()
        self.out_dir = out_dir
        self.mode = "zip" if mode == "zip" else "folder"
        self.project_jobs = project_jobs
        self._cancel_event = threading.Event()

    def request_cancel(self):
        self._cancel_event.set()

    def run(self):
        try:
            if self._cancel_event.is_set():
                self.done.emit(False, "Batch export stopped.")
                return
            if not self.project_jobs:
                raise RuntimeError("No projects selected for batch export.")

            self.out_dir.mkdir(parents=True, exist_ok=True)
            total_projects = len(self.project_jobs)
            total_written_files = 0
            exported_names: list[str] = []

            if self.mode == "zip":
                with tempfile.TemporaryDirectory(prefix="gas_batch_zip_") as stage_str:
                    stage_root = Path(stage_str)
                    all_staged_files: list[Path] = []

                    for idx, job in enumerate(self.project_jobs, start=1):
                        if self._cancel_event.is_set():
                            self.log_msg.emit("[STOP] Batch export stopped by user.")
                            self.done.emit(False, "Batch export stopped.")
                            return
                        sid = str(job.get("id") or "")
                        pname = str(job.get("name") or "").strip() or f"Apps Script {sid[:8]}"
                        files = job.get("files") or []
                        rules = job.get("rules") or {}
                        ext_mode = str(job.get("ext_mode") or EXPORT_FORMAT_PRESETS[0])

                        pct = 10 + int(((idx - 1) / total_projects) * 70)
                        self.progress.emit(pct, f"Preparing {idx}/{total_projects}: {pname}...")

                        unique_folder_name, proj_stage_dir, _ = resolve_unique_export_targets(
                            stage_root,
                            pname,
                            "folder",
                            fallback=f"Apps Script {sid[:8]}",
                        )
                        proj_stage_dir.mkdir(parents=True, exist_ok=True)
                        written = write_project_files_to_dir(
                            proj_stage_dir, files, rules, ext_mode, cancel_event=self._cancel_event
                        )
                        if written is None:
                            self.log_msg.emit("[STOP] Batch export stopped by user.")
                            self.done.emit(False, "Batch export stopped.")
                            return
                        if written:
                            all_staged_files.extend(written)
                            total_written_files += len(written)
                            exported_names.append(unique_folder_name)
                            self.log_msg.emit(f"[OK] Staged '{unique_folder_name}' ({len(written)} files).")

                    if not all_staged_files:
                        raise RuntimeError("No files were selected for export across the chosen projects.")

                    zip_base = f"Apps Script Batch Export ({len(exported_names)} projects)"
                    _, _, zip_target = resolve_unique_export_targets(self.out_dir, zip_base, "zip")
                    self.progress.emit(88, f"Creating {zip_target.name}...")

                    with zipfile.ZipFile(zip_target, "w", zipfile.ZIP_DEFLATED) as zf:
                        for fp in all_staged_files:
                            if self._cancel_event.is_set():
                                break
                            zf.write(fp, arcname=str(fp.relative_to(stage_root)))

                    if self._cancel_event.is_set():
                        zip_target.unlink(missing_ok=True)
                        self.log_msg.emit("[STOP] Batch export stopped by user.")
                        self.done.emit(False, "Batch export stopped.")
                        return

                self.log_msg.emit(f"[OK] Batch ZIP saved: {zip_target}")
                self.done.emit(
                    True,
                    f"Saved ZIP: {zip_target.name} ({len(exported_names)} projects, {total_written_files} files)",
                )
                return

            # Folder mode: create one named folder per project directly inside out_dir
            for idx, job in enumerate(self.project_jobs, start=1):
                if self._cancel_event.is_set():
                    self.log_msg.emit("[STOP] Batch export stopped by user.")
                    self.done.emit(False, "Batch export stopped.")
                    return

                sid = str(job.get("id") or "")
                pname = str(job.get("name") or "").strip() or f"Apps Script {sid[:8]}"
                files = job.get("files") or []
                rules = job.get("rules") or {}
                ext_mode = str(job.get("ext_mode") or EXPORT_FORMAT_PRESETS[0])

                pct = 10 + int(((idx - 1) / total_projects) * 85)
                self.progress.emit(pct, f"Exporting {idx}/{total_projects}: {pname}...")

                unique_folder_name, folder_target, _ = resolve_unique_export_targets(
                    self.out_dir,
                    pname,
                    "folder",
                    fallback=f"Apps Script {sid[:8]}",
                )
                folder_target.mkdir(parents=True, exist_ok=True)
                written = write_project_files_to_dir(
                    folder_target, files, rules, ext_mode, cancel_event=self._cancel_event
                )
                if written is None:
                    shutil.rmtree(folder_target, ignore_errors=True)
                    self.log_msg.emit("[STOP] Batch export stopped by user (partial folder cleaned up).")
                    self.done.emit(False, "Batch export stopped.")
                    return
                if not written:
                    shutil.rmtree(folder_target, ignore_errors=True)
                    continue
                total_written_files += len(written)
                exported_names.append(unique_folder_name)
                self.log_msg.emit(f"[OK] Folder saved: {folder_target} ({len(written)} files).")

            if not exported_names:
                raise RuntimeError("No files were selected for export across the chosen projects.")

            self.done.emit(
                True,
                f"Saved {len(exported_names)} project folders ({total_written_files} files total)",
            )
        except Exception as e:
            if self._cancel_event.is_set():
                self.done.emit(False, "Batch export stopped.")
            else:
                self.log_msg.emit(f"[ERROR] {e}")
                self.done.emit(False, f"Batch export failed: {e}")


class AiModelsFetchWorker(QThread):
    log_msg = Signal(str)
    done = Signal(bool, dict, str)

    def __init__(self, api_key: str):
        super().__init__()
        self.api_key = api_key

    def run(self):
        try:
            grouped = list_gemini_models(self.api_key, log_fn=self.log_msg.emit)
            self.done.emit(True, grouped, "")
        except Exception as e:
            self.done.emit(False, {"free": [], "paid": []}, str(e))


class AiGuideRefreshWorker(QThread):
    log_msg = Signal(str)
    done = Signal(bool, list, str, str)

    def __init__(self, api_key: str, model: str, discovered_models: dict | None = None):
        super().__init__()
        self.api_key = api_key
        self.model = model
        self.discovered_models = discovered_models

    def run(self):
        try:
            steps, used_model = fetch_latest_setup_guide_via_gemini(
                self.api_key,
                self.model,
                discovered_models=self.discovered_models,
                log_fn=self.log_msg.emit,
            )
            self.done.emit(True, steps, used_model, "")
        except Exception as e:
            self.done.emit(False, [], "", str(e))


class UpdateCheckWorker(QThread):
    """Checks GitHub Releases for a newer version when APP_GITHUB_REPO is configured."""
    done = Signal(str, str, str)  # status ('update' | 'latest' | 'error'), latest_tag, download_url

    def __init__(self, repo_name: str, current_version: str):
        super().__init__()
        self.repo_name = (repo_name or "").strip()
        self.current_version = (current_version or "").strip()

    def run(self):
        if not self.repo_name:
            self.done.emit("latest", self.current_version, "")
            return
        url = (
            f"https://api.github.com/repos/{DEVELOPER_GITHUB_USERNAME}/"
            f"{urllib.parse.quote(self.repo_name)}/releases/latest"
        )
        req = urllib.request.Request(
            url,
            headers={
                "User-Agent": f"{APP_NAME}-App-Updater",
                "Accept": "application/vnd.github.v3+json",
            },
            method="GET",
        )
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            latest_tag = str(data.get("tag_name") or "").strip()
            dl_url = str(data.get("html_url") or "").strip()
            if latest_tag and is_newer_version(latest_tag, self.current_version):
                self.done.emit("update", latest_tag, dl_url)
            else:
                self.done.emit("latest", latest_tag or self.current_version, dl_url)
        except Exception:
            self.done.emit("error", "", "")


# ---------------- Frameless Rounded Modal Dialogs ----------------

class BaseModalDialog(QDialog):
    EDGE_MARGIN = 8

    def __init__(
        self,
        app: "ExporterWindow",
        title_text: str,
        width: int,
        height: int,
        allow_min_max: bool = False,
        standalone_window: bool = False,
        hide_host_in_single_mode: bool = True,
        host_parent: QWidget | None = None,
    ):
        # Always top-level (parent=None) so hiding the previous window never conflicts with
        # Win32 owned-window focus/visibility or pulls a hidden parent back on screen.
        super().__init__(None)
        self.app = app
        self._host_parent = host_parent if host_parent is not None else app
        self._hide_host_in_single_mode = hide_host_in_single_mode
        self._allow_min_max = allow_min_max
        self._is_maximized = False
        self._prev_geo = None
        self.t = app.theme
        self._drag_offset: QPoint | None = None
        self._single_win_active = False
        self._hidden_hosts: list[QWidget] = []

        use_window_flag = standalone_window or hide_host_in_single_mode
        wtype = Qt.WindowType.Window if use_window_flag else Qt.WindowType.Dialog
        flags = Qt.WindowType.FramelessWindowHint | wtype
        if not hide_host_in_single_mode:
            flags |= Qt.WindowType.WindowStaysOnTopHint
        self.setWindowFlags(flags)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setWindowTitle(title_text)
        app_ic = load_app_icon()
        if not app_ic.isNull():
            self.setWindowIcon(app_ic)
        self.setWindowModality(Qt.WindowModality.ApplicationModal)
        self.setModal(True)
        self.setMouseTracking(allow_min_max)
        self.resize(width + SoftWindowFrame.SHADOW_PAD * 2, height + SoftWindowFrame.SHADOW_PAD * 2)
        if allow_min_max:
            self.setMinimumSize(640, 440)

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        self.frame = SoftWindowFrame(self)
        self.frame.setMouseTracking(allow_min_max)
        self.frame.apply_theme(self.t)
        root.addWidget(self.frame)

        shell_layout = QVBoxLayout(self.frame.shell)
        shell_layout.setContentsMargins(0, 0, 0, 0)
        shell_layout.setSpacing(0)

        self.title_bar = TitleBarHeader(self.frame.shell)
        self.title_bar.apply_theme(self.t, False)
        tb_layout = QHBoxLayout(self.title_bar)
        tb_layout.setContentsMargins(14, 0, 14, 0)
        tb_layout.setSpacing(8)
        modal_logo_pm = load_app_icon_pixmap(19)
        if not modal_logo_pm.isNull():
            modal_logo_lbl = QLabel()
            modal_logo_lbl.setFixedSize(19, 19)
            modal_logo_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            modal_logo_lbl.setPixmap(modal_logo_pm)
            tb_layout.addWidget(modal_logo_lbl, 0, Qt.AlignmentFlag.AlignVCenter)
        title_lbl = QLabel(title_text)
        title_lbl.setStyleSheet(f"font-size: 10pt; font-weight: 700; color: {self.t['text']};")
        tb_layout.addWidget(title_lbl)
        tb_layout.addStretch(1)
        if allow_min_max:
            min_dot = TrafficDot("#22c55e", "min", 19)
            max_dot = TrafficDot("#f59e0b", "max", 19)
            min_dot.clicked.connect(self.showMinimized)
            max_dot.clicked.connect(self.toggle_maximize)
            tb_layout.addWidget(min_dot)
            tb_layout.addWidget(max_dot)
        close_dot = TrafficDot("#ef4444", "close", 19 if allow_min_max else 18)
        close_dot.clicked.connect(self.reject)
        tb_layout.addWidget(close_dot)
        shell_layout.addWidget(self.title_bar)

        self.body = QWidget(self.frame.shell)
        self.body_layout = QVBoxLayout(self.body)
        self.body_layout.setContentsMargins(18, 14, 18, 16)
        self.body_layout.setSpacing(10)
        shell_layout.addWidget(self.body, 1)

        self.title_bar.installEventFilter(self)
        self.setStyleSheet(build_qss(self.t))
        self._center_on_parent()

    def _center_on_parent(self):
        anchor = None
        if (
            not self._hide_host_in_single_mode
            and self.app is not None
            and getattr(self.app, "_modal_stack", None)
            and self.app._modal_stack[-1] is not self
            and self.app._modal_stack[-1].isVisible()
        ):
            anchor = self.app._modal_stack[-1]
        elif self._host_parent is not None and self._host_parent.isVisible():
            anchor = self._host_parent
        else:
            active = QApplication.activeWindow()
            if active is not None and active is not self and active.isVisible():
                anchor = active
            elif self.app is not None and self.app.isVisible():
                anchor = self.app

        if anchor is not None:
            pg = anchor.geometry()
            x = pg.x() + (pg.width() - self.width()) // 2
            y = pg.y() + (pg.height() - self.height()) // 2
        else:
            scr = QApplication.primaryScreen().availableGeometry()
            x = scr.x() + (scr.width() - self.width()) // 2
            y = scr.y() + (scr.height() - self.height()) // 2
        self.move(max(12, x), max(12, y))

    def toggle_maximize(self):
        if not self._allow_min_max:
            return
        if not self._is_maximized:
            self._prev_geo = self.geometry()
            self._is_maximized = True
            self.frame.set_maximized_mode(True)
            self.title_bar.apply_theme(self.t, True)
            self.setGeometry(QApplication.primaryScreen().availableGeometry())
        else:
            self._is_maximized = False
            self.frame.set_maximized_mode(False)
            self.title_bar.apply_theme(self.t, False)
            if self._prev_geo:
                self.setGeometry(self._prev_geo)

    def _hit_resize_edges(self, pos: QPoint):
        if not self._allow_min_max or self._is_maximized:
            return Qt.Edge(0)
        m = self.EDGE_MARGIN + SoftWindowFrame.SHADOW_PAD
        w, h = self.width(), self.height()
        edges = Qt.Edge(0)
        if pos.x() <= m:
            edges |= Qt.Edge.LeftEdge
        elif pos.x() >= w - m:
            edges |= Qt.Edge.RightEdge
        if pos.y() <= m:
            edges |= Qt.Edge.TopEdge
        elif pos.y() >= h - m:
            edges |= Qt.Edge.BottomEdge
        return edges

    def mousePressEvent(self, event):
        if self._allow_min_max and event.button() == Qt.MouseButton.LeftButton and not self._is_maximized:
            edges = self._hit_resize_edges(event.position().toPoint())
            if edges and self.windowHandle():
                self.windowHandle().startSystemResize(edges)
                event.accept()
                return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._allow_min_max and not self._is_maximized:
            edges = self._hit_resize_edges(event.position().toPoint())
            if (edges & (Qt.Edge.LeftEdge | Qt.Edge.TopEdge)) == (Qt.Edge.LeftEdge | Qt.Edge.TopEdge) or (
                edges & (Qt.Edge.RightEdge | Qt.Edge.BottomEdge)
            ) == (Qt.Edge.RightEdge | Qt.Edge.BottomEdge):
                self.setCursor(Qt.CursorShape.SizeFDiagCursor)
            elif (edges & (Qt.Edge.RightEdge | Qt.Edge.TopEdge)) == (Qt.Edge.RightEdge | Qt.Edge.TopEdge) or (
                edges & (Qt.Edge.LeftEdge | Qt.Edge.BottomEdge)
            ) == (Qt.Edge.LeftEdge | Qt.Edge.BottomEdge):
                self.setCursor(Qt.CursorShape.SizeBDiagCursor)
            elif edges & (Qt.Edge.LeftEdge | Qt.Edge.RightEdge):
                self.setCursor(Qt.CursorShape.SizeHorCursor)
            elif edges & (Qt.Edge.TopEdge | Qt.Edge.BottomEdge):
                self.setCursor(Qt.CursorShape.SizeVerCursor)
            else:
                self.unsetCursor()
        super().mouseMoveEvent(event)

    def showEvent(self, event):
        super().showEvent(event)
        if self.app is not None:
            if self._hide_host_in_single_mode:
                if self.app.is_window_suppressed(self):
                    QTimer.singleShot(0, self.app.enforce_single_window_guard)
                    return
                self.setWindowOpacity(1.0)
            self.app.enforce_single_window_guard()
            QTimer.singleShot(0, self.app.enforce_single_window_guard)
            QTimer.singleShot(80, self.app.enforce_single_window_guard)

    def exec(self) -> int:
        pushed = False
        if self._hide_host_in_single_mode and self.app is not None:
            self.app.push_modal_window(self)
            pushed = True
        try:
            return super().exec()
        finally:
            if pushed and self.app is not None:
                self.app.pop_modal_window(self)
            elif self.app is not None:
                self.app.enforce_single_window_guard()
                QTimer.singleShot(0, self.app.enforce_single_window_guard)

    def eventFilter(self, obj, event):
        if obj is self.title_bar:
            if event.type() == QEvent.Type.MouseButtonPress and event.button() == Qt.MouseButton.LeftButton:
                if not self._is_maximized:
                    self._drag_offset = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
                return True
            if event.type() == QEvent.Type.MouseMove and self._drag_offset is not None and not self._is_maximized:
                self.move(event.globalPosition().toPoint() - self._drag_offset)
                return True
            if event.type() == QEvent.Type.MouseButtonRelease:
                self._drag_offset = None
                return True
            if event.type() == QEvent.Type.MouseButtonDblClick and self._allow_min_max:
                self.toggle_maximize()
                return True
        return super().eventFilter(obj, event)


class ThemedMessageDialog(BaseModalDialog):
    """Crisp, readable, Dark/Light-themed alert dialog (fixes black-on-black native Windows popups)."""
    def __init__(
        self,
        app: "ExporterWindow",
        title: str,
        message: str,
        kind: str = "info",
        ok_text: str = "OK",
        cancel_text: str = "",
    ):
        lines = max(2, message.count("\n") + 1 + len(message) // 58)
        height = min(380, max(175, 118 + lines * 20))
        super().__init__(app, title, 480, height, hide_host_in_single_mode=False)
        t = self.t

        icon_map = {
            "info": ("guide", t["accent"]),
            "success": ("check", t["success"]),
            "warn": ("warn", t["warn"]),
            "question": ("guide", t["accent"]),
        }
        ic_name, ic_col = icon_map.get(kind, ("guide", t["accent"]))

        content_row = QHBoxLayout()
        content_row.setSpacing(14)

        ic_lbl = QLabel()
        ic_lbl.setFixedSize(34, 34)
        ic_lbl.setPixmap(make_icon(ic_name, ic_col, 30).pixmap(30, 30))
        ic_lbl.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignHCenter)
        content_row.addWidget(ic_lbl)

        msg_lbl = QLabel(message)
        msg_lbl.setWordWrap(True)
        msg_lbl.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        msg_lbl.setStyleSheet(f"font-size: 9.4pt; color: {t['text']}; line-height: 1.4;")
        content_row.addWidget(msg_lbl, 1)
        self.body_layout.addLayout(content_row, 1)

        foot = QHBoxLayout()
        foot.setSpacing(8)
        foot.addStretch(1)
        if cancel_text:
            b_cancel = QPushButton(cancel_text)
            b_cancel.setObjectName("SecondaryBtn")
            b_cancel.setCursor(Qt.CursorShape.PointingHandCursor)
            b_cancel.clicked.connect(self.reject)
            foot.addWidget(b_cancel)

        b_ok = QPushButton(ok_text)
        b_ok.setObjectName("PrimaryBtn")
        b_ok.setMinimumWidth(92)
        b_ok.setCursor(Qt.CursorShape.PointingHandCursor)
        b_ok.clicked.connect(self.accept)
        foot.addWidget(b_ok)
        self.body_layout.addLayout(foot)


def show_alert(app: "ExporterWindow", title: str, message: str, kind: str = "info", ok_text: str = "OK"):
    ThemedMessageDialog(app, title, message, kind=kind, ok_text=ok_text).exec()


def ask_confirm(app: "ExporterWindow", title: str, message: str, yes_text: str = "Yes", no_text: str = "Cancel") -> bool:
    return ThemedMessageDialog(app, title, message, kind="question", ok_text=yes_text, cancel_text=no_text).exec() == QDialog.DialogCode.Accepted


class GoogleSignInNoticeDialog(BaseModalDialog):
    """Professional pre-sign-in reassurance popup explaining Google's Developer/Testing Mode safety screen."""
    def __init__(self, app: "ExporterWindow"):
        super().__init__(
            app,
            "Before You Sign In — Google Developer Mode Notice",
            560,
            408,
            hide_host_in_single_mode=False,
        )
        t = self.t
        is_dark = self.app.theme_name == "dark"

        # Header reassurance banner
        hdr_row = QHBoxLayout()
        hdr_row.setSpacing(12)

        ic_badge = QLabel()
        ic_badge.setFixedSize(40, 40)
        ic_badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        ic_bg = "#103b32" if is_dark else "#dcfce7"
        ic_bd = "#1d6b57" if is_dark else "#86efac"
        ic_badge.setStyleSheet(
            f"background-color: {ic_bg}; border: 1.2px solid {ic_bd}; border-radius: 20px;"
        )
        ic_badge.setPixmap(make_icon("shield", t["success"], 22).pixmap(22, 22))
        hdr_row.addWidget(ic_badge, 0, Qt.AlignmentFlag.AlignTop)

        hdr_col = QVBoxLayout()
        hdr_col.setSpacing(3)
        h_title = QLabel("Google's safety notice is completely normal")
        h_title.setStyleSheet(f"font-size: 10.2pt; font-weight: 700; color: {t['text']};")
        h_sub = QLabel(
            "This app runs locally in Developer / Testing Mode using your own Google Cloud credentials.json. "
            "Because it is not a public verified store app, Google automatically displays a standard caution screen."
        )
        h_sub.setWordWrap(True)
        h_sub.setStyleSheet(f"font-size: 8.6pt; color: {t['muted']};")
        hdr_col.addWidget(h_title)
        hdr_col.addWidget(h_sub)
        hdr_row.addLayout(hdr_col, 1)
        self.body_layout.addLayout(hdr_row)

        # Amber notice card: Why Chrome shows 'Google hasn't verified this app'
        warn_box = QFrame()
        wb_bg = "#251f15" if is_dark else "#fffbeb"
        wb_bd = "#6b4f1d" if is_dark else "#fcd34d"
        wb_fg = "#fbbf24" if is_dark else "#b45309"
        warn_box.setStyleSheet(
            f"QFrame {{ background-color: {wb_bg}; border: 1px solid {wb_bd}; border-radius: 10px; }}"
        )
        wbl = QHBoxLayout(warn_box)
        wbl.setContentsMargins(12, 9, 12, 9)
        wbl.setSpacing(9)
        w_ic = QLabel()
        w_ic.setFixedSize(18, 18)
        w_ic.setPixmap(make_icon("warn", t["warn"], 17).pixmap(17, 17))
        w_ic.setStyleSheet("border: none; background: transparent;")
        wbl.addWidget(w_ic, 0, Qt.AlignmentFlag.AlignTop)
        w_txt = QLabel(
            f"<b style='color:{wb_fg};'>What you may see in Chrome:</b> "
            "Google may display <b>\"Google hasn't verified this app\"</b> with a <i>Back to safety</i> button. "
            "That warning only means the app uses personal Developer Mode credentials — it is safe to continue."
        )
        w_txt.setTextFormat(Qt.TextFormat.RichText)
        w_txt.setWordWrap(True)
        w_txt.setStyleSheet(f"font-size: 8.4pt; color: {t['text']}; border: none; background: transparent;")
        wbl.addWidget(w_txt, 1)
        self.body_layout.addWidget(warn_box)

        # Clean 3-step instructions card: What to click in Chrome
        steps_card = RoundedCardWidget(radius=11)
        steps_card.apply_theme(t)
        scl = QVBoxLayout(steps_card)
        scl.setContentsMargins(13, 10, 13, 10)
        scl.setSpacing(6)

        st_hdr = QLabel("How to sign in smoothly when Chrome opens:")
        st_hdr.setStyleSheet(f"font-size: 8.8pt; font-weight: 700; color: {t['text']};")
        scl.addWidget(st_hdr)

        dot_bg = "#2563eb"
        chrome_steps = [
            "Choose your Google account (the Gmail added under Test Users).",
            "If Google shows the unverified-app screen, click <b>Continue</b> (or <b>Advanced → Go to<br>[Your&nbsp;App&nbsp;Name]&nbsp;(unsafe)</b>).",
            "Confirm the read-only permissions and click <b>Continue / Allow</b> to return to this app.",
        ]
        for idx, st_html in enumerate(chrome_steps, start=1):
            row_l = QHBoxLayout()
            row_l.setSpacing(9)
            dot = QLabel(str(idx))
            dot.setFixedSize(20, 20)
            dot.setAlignment(Qt.AlignmentFlag.AlignCenter)
            dot.setStyleSheet(
                f"background-color: {dot_bg}; color: #ffffff; border: none; "
                "border-radius: 10px; font-family: Consolas; font-size: 8pt; font-weight: 700;"
            )
            row_l.addWidget(dot, 0, Qt.AlignmentFlag.AlignTop)
            lbl = QLabel(st_html)
            lbl.setTextFormat(Qt.TextFormat.RichText)
            lbl.setWordWrap(True)
            lbl.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
            lbl.setStyleSheet(f"font-size: 8.5pt; color: {t['text']};")
            row_l.addWidget(lbl, 1)
            scl.addLayout(row_l)

        self.body_layout.addWidget(steps_card)

        # Read-only privacy reassurance strip
        priv_row = QHBoxLayout()
        priv_row.setSpacing(7)
        p_ic = QLabel()
        p_ic.setFixedSize(16, 16)
        p_ic.setPixmap(make_icon("check", t["success"], 15).pixmap(15, 15))
        priv_row.addWidget(p_ic, 0, Qt.AlignmentFlag.AlignVCenter)
        p_lbl = QLabel(
            "100% Local & Read-Only — your scripts are never edited, pushed, or deleted."
        )
        p_lbl.setWordWrap(True)
        p_lbl.setStyleSheet(f"font-size: 8.2pt; font-weight: 600; color: {t['muted']};")
        priv_row.addWidget(p_lbl, 1)
        self.body_layout.addLayout(priv_row)

        # Footer action buttons
        foot = QHBoxLayout()
        foot.setSpacing(8)
        foot.addStretch(1)

        b_cancel = QPushButton("Cancel")
        b_cancel.setObjectName("SecondaryBtn")
        b_cancel.setCursor(Qt.CursorShape.PointingHandCursor)
        b_cancel.clicked.connect(self.reject)
        foot.addWidget(b_cancel)

        b_go = QPushButton("Continue to Google Sign-In")
        b_go.setObjectName("PrimaryBtn")
        b_go.setIcon(make_icon("login", "#ffffff", 14))
        b_go.setCursor(Qt.CursorShape.PointingHandCursor)
        b_go.setDefault(True)
        b_go.clicked.connect(self.accept)
        foot.addWidget(b_go)
        self.body_layout.addLayout(foot)

        # Auto-fit dialog height cleanly to wrapped rich-text content so no line gets clipped
        fixed_w = 560 + SoftWindowFrame.SHADOW_PAD * 2
        self.setFixedWidth(fixed_w)
        self.layout().activate()
        hfw = self.layout().heightForWidth(fixed_w)
        fit_h = max(436, hfw if hfw > 0 else 0, self.sizeHint().height()) + 8
        self.setFixedSize(fixed_w, fit_h)
        self._center_on_parent()


class AboutDialog(BaseModalDialog):
    """Themed About modal following Shahil Shajahan's reusable open-source About section layout."""
    def __init__(self, app: "ExporterWindow", host_parent: QWidget | None = None):
        title_str = f"About {APP_NAME} {APP_VERSION}"
        super().__init__(
            app,
            title_str,
            480,
            340,
            allow_min_max=False,
            host_parent=host_parent,
        )
        t = self.t
        self._checking_update = False

        # Adjust body margins to match clean 20px spec padding
        self.body_layout.setContentsMargins(20, 16, 20, 18)
        self.body_layout.setSpacing(14)

        # 1. Header (Centered): Title, Author, Short Description
        hdr_col = QVBoxLayout()
        hdr_col.setSpacing(4)
        hdr_col.setAlignment(Qt.AlignmentFlag.AlignHCenter)

        lbl_title = QLabel(title_str)
        lbl_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl_title.setStyleSheet(f"font-size: 13pt; font-weight: 700; color: {t['text']};")
        hdr_col.addWidget(lbl_title)

        lbl_author = QLabel(DEVELOPER_CREDIT)
        lbl_author.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl_author.setStyleSheet(f"font-size: 9.4pt; font-weight: 600; color: {t['prog_fill']};")
        hdr_col.addWidget(lbl_author)

        lbl_desc = QLabel(APP_SHORT_DESCRIPTION)
        lbl_desc.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl_desc.setWordWrap(True)
        lbl_desc.setStyleSheet(f"font-size: 8.8pt; color: {t['muted']}; padding-top: 2px;")
        hdr_col.addWidget(lbl_desc)
        self.body_layout.addLayout(hdr_col)

        # 2. Social Links Row (Horizontal, Centered) with exact brand colors
        social_row = QHBoxLayout()
        social_row.setSpacing(10)
        social_row.addStretch(1)
        for item in ABOUT_SOCIAL_LINKS:
            btn = QPushButton(item["label"])
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setFixedHeight(34)
            btn.setMinimumWidth(110)
            btn.setToolTip(item["url"])
            btn.setStyleSheet(
                f"QPushButton {{ background-color: {item['bg']}; color: {item['fg']}; "
                "border: none; border-radius: 9px; padding: 6px 14px; "
                "font-size: 9pt; font-weight: 600; }"
                f"QPushButton:hover {{ background-color: {item['hover']}; }}"
            )
            btn.clicked.connect(lambda _=False, u=item["url"]: webbrowser.open(u))
            social_row.addWidget(btn)
        social_row.addStretch(1)
        self.body_layout.addLayout(social_row)

        # 3. Support Card (Themed surface card with border)
        support_card = RoundedCardWidget(radius=12)
        support_card.apply_theme(t)
        sc_l = QHBoxLayout(support_card)
        sc_l.setContentsMargins(16, 14, 16, 14)
        sc_l.setSpacing(16)

        qr_path = find_qr_code_image("qr-code.jpg")
        qr_pixmap = QPixmap(str(qr_path)) if qr_path else QPixmap()
        if not qr_pixmap.isNull():
            qr_box = QFrame()
            qr_box.setFixedSize(100, 100)
            qr_box.setStyleSheet(
                "QFrame { background-color: #FFFFFF; border-radius: 9px; border: none; }"
            )
            qbl = QVBoxLayout(qr_box)
            qbl.setContentsMargins(5, 5, 5, 5)
            qr_lbl = QLabel()
            qr_lbl.setFixedSize(90, 90)
            qr_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            qr_lbl.setPixmap(
                qr_pixmap.scaled(
                    90,
                    90,
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
            )
            qbl.addWidget(qr_lbl)
            sc_l.addWidget(qr_box, 0, Qt.AlignmentFlag.AlignVCenter)

        sup_col = QVBoxLayout()
        sup_col.setSpacing(8)
        sup_heading = QLabel("Support my work:")
        sup_heading.setStyleSheet(f"font-size: 9.2pt; font-weight: 700; color: {t['text']};")
        if qr_pixmap.isNull():
            sup_heading.setAlignment(Qt.AlignmentFlag.AlignCenter)
        sup_col.addWidget(sup_heading)

        for sb in ABOUT_SUPPORT_BUTTONS:
            btn = QPushButton(sb["label"])
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setFixedHeight(35)
            btn.setToolTip(sb["url"])
            btn.setStyleSheet(
                f"QPushButton {{ background-color: {sb['bg']}; color: {sb['fg']}; "
                "border: none; border-radius: 9px; padding: 6px 14px; "
                "font-size: 9.1pt; font-weight: 700; }"
                f"QPushButton:hover {{ background-color: {sb['hover']}; }}"
            )
            btn.clicked.connect(lambda _=False, u=sb["url"]: webbrowser.open(u))
            sup_col.addWidget(btn)

        sc_l.addLayout(sup_col, 1)
        self.body_layout.addWidget(support_card)

        # 4. Footer Actions Row (Horizontal, Centered)
        foot = QHBoxLayout()
        foot.setSpacing(10)
        foot.addStretch(1)

        self.btn_check_updates: QPushButton | None = None
        if APP_GITHUB_REPO.strip():
            self.btn_check_updates = QPushButton("Check for Updates")
            self.btn_check_updates.setObjectName("PrimaryBtn")
            self.btn_check_updates.setFixedHeight(35)
            self.btn_check_updates.setCursor(Qt.CursorShape.PointingHandCursor)
            self.btn_check_updates.clicked.connect(self._check_for_updates)
            foot.addWidget(self.btn_check_updates)

        b_close = QPushButton("Close")
        b_close.setObjectName("SecondaryBtn")
        b_close.setFixedHeight(35)
        b_close.setMinimumWidth(104)
        b_close.setCursor(Qt.CursorShape.PointingHandCursor)
        b_close.clicked.connect(self.accept)
        foot.addWidget(b_close)
        foot.addStretch(1)
        self.body_layout.addLayout(foot)

        # Auto-fit height cleanly to content and re-center
        self.layout().activate()
        fit_h = max(315, self.sizeHint().height())
        self.setFixedSize(480 + SoftWindowFrame.SHADOW_PAD * 2, fit_h)
        self._center_on_parent()

    def _check_for_updates(self):
        if self._checking_update or not APP_GITHUB_REPO.strip():
            return
        self._checking_update = True
        if self.btn_check_updates is not None:
            self.btn_check_updates.setEnabled(False)
            self.btn_check_updates.setText("Checking...")
        w = UpdateCheckWorker(APP_GITHUB_REPO.strip(), APP_VERSION)
        self.app.track_thread(w)
        w.done.connect(self._on_update_result)
        w.start()

    def _on_update_result(self, status: str, latest_tag: str, dl_url: str):
        self._checking_update = False
        if self.btn_check_updates is not None:
            self.btn_check_updates.setEnabled(True)
            self.btn_check_updates.setText("Check for Updates")

        if status == "update":
            if ask_confirm(
                self.app,
                "Update Available",
                f"A newer version ({latest_tag}) is available!\n\n"
                f"Current Version: {APP_VERSION}\n\n"
                "Do you want to download the update from GitHub?",
                yes_text="Download Update",
                no_text="Later",
            ):
                if dl_url:
                    webbrowser.open(dl_url)
        elif status == "latest":
            show_alert(
                self.app,
                f"{APP_NAME} Updater",
                f"Current application is running the latest version ({APP_VERSION}).",
                kind="info",
            )
        else:
            show_alert(
                self.app,
                "Update Error",
                "Unable to check for updates. Please check your internet connection or try again later.",
                kind="warn",
            )


class AiGuideUpdaterDialog(BaseModalDialog):
    """Uses the user's Gemini API key to discover live Free/Paid models and refresh Setup Guide steps."""
    def __init__(self, app: "ExporterWindow", host_parent: QWidget | None = None):
        super().__init__(app, "AI Setup Guide Updater (Gemini API)", 670, 548, host_parent=host_parent)
        self.guide_changed = False
        self._busy = False
        self._discovered_models: dict[str, list[dict]] = {"free": [], "paid": []}
        self._selected_model_id = ""
        self._selected_model_tier = ""
        self._suppress_list_sync = False
        t = self.t
        cfg = load_ai_config()
        saved_model = cfg.get("model", AI_MODEL_AUTO)
        if saved_model and saved_model.lower() != AI_MODEL_AUTO:
            self._selected_model_id = saved_model
            self._selected_model_tier = classify_gemini_model_tier(saved_model)

        desc = QLabel(
            "Enter your Gemini API key and click 'Apply / Search' to load live models available on your account. "
            "Free Tier and Paid Tier models are separated below — or keep 'Auto' to automatically pick an available Free model."
        )
        desc.setWordWrap(True)
        desc.setStyleSheet(f"color: {t['muted']}; font-size: 8.6pt;")
        self.body_layout.addWidget(desc)

        # Card 1: API Key + Apply / Search
        key_card = RoundedCardWidget(radius=11)
        key_card.apply_theme(t)
        kl_lay = QVBoxLayout(key_card)
        kl_lay.setContentsMargins(14, 11, 14, 11)
        kl_lay.setSpacing(8)

        key_hdr = QHBoxLayout()
        kl = QLabel("Gemini API Key")
        kl.setStyleSheet(f"font-size: 8.9pt; font-weight: 700; color: {t['text']};")
        key_hdr.addWidget(kl, 1)

        b_get = QPushButton("Get Free API Key")
        b_get.setObjectName("SmallSecBtn")
        b_get.setIcon(make_icon("globe", t["text"], 13))
        b_get.setCursor(Qt.CursorShape.PointingHandCursor)
        b_get.clicked.connect(lambda: webbrowser.open("https://aistudio.google.com/apikey"))
        key_hdr.addWidget(b_get)
        kl_lay.addLayout(key_hdr)

        key_row = QHBoxLayout()
        key_row.setSpacing(8)
        self.key_edit = QLineEdit(cfg.get("api_key", ""))
        self.key_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self.key_edit.setPlaceholderText("Paste your Gemini API key (AIza...)")
        apply_placeholder_palette(self.key_edit, t["placeholder"])
        self.key_edit.setFixedHeight(34)
        self.key_edit.returnPressed.connect(self._search_models)
        key_row.addWidget(self.key_edit, 1)

        self._key_visible = False
        self.btn_eye = QPushButton()
        self.btn_eye.setObjectName("SmallSecBtn")
        self.btn_eye.setFixedSize(36, 34)
        self.btn_eye.setIcon(make_icon("eye", t["text"], 15))
        self.btn_eye.setToolTip("Show or hide API key")
        self.btn_eye.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_eye.clicked.connect(self._toggle_key_visibility)
        key_row.addWidget(self.btn_eye)

        self.btn_apply_search = QPushButton("Apply / Search")
        self.btn_apply_search.setObjectName("SuccessBtn")
        self.btn_apply_search.setFixedHeight(34)
        self.btn_apply_search.setIcon(make_icon("search", "#ffffff", 14))
        self.btn_apply_search.setToolTip("Verify your Gemini API key and load live Free & Paid models")
        self.btn_apply_search.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_apply_search.clicked.connect(self._search_models)
        key_row.addWidget(self.btn_apply_search)
        kl_lay.addLayout(key_row)
        self.body_layout.addWidget(key_card)

        # Card 2: Model Mode (Auto Free vs Specific) + Separated Free & Paid Live Lists
        mdl_card = RoundedCardWidget(radius=11)
        mdl_card.apply_theme(t)
        ml_lay = QVBoxLayout(mdl_card)
        ml_lay.setContentsMargins(14, 11, 14, 11)
        ml_lay.setSpacing(8)

        mode_row = QHBoxLayout()
        mode_row.setSpacing(12)
        self.mode_group = QButtonGroup(self)
        self.rb_auto = QRadioButton("Auto (Best Free Model)")
        self.rb_auto.setCursor(Qt.CursorShape.PointingHandCursor)
        self.rb_specific = QRadioButton("Specific Model")
        self.rb_specific.setCursor(Qt.CursorShape.PointingHandCursor)
        self.mode_group.addButton(self.rb_auto)
        self.mode_group.addButton(self.rb_specific)
        mode_row.addWidget(self.rb_auto)
        mode_row.addWidget(self.rb_specific)
        mode_row.addStretch(1)

        self.sel_badge = QLabel()
        self.sel_badge.setStyleSheet(f"font-size: 8.2pt; font-weight: 600; color: {t['prog_fill']};")
        mode_row.addWidget(self.sel_badge)
        ml_lay.addLayout(mode_row)

        lists_row = QHBoxLayout()
        lists_row.setSpacing(10)

        # Left panel: Free Tier Models
        free_box = QFrame()
        free_box.setStyleSheet(
            f"QFrame {{ background-color: {t['row_alt']}; border: 1px solid {t['border']}; border-radius: 10px; }}"
        )
        fb_l = QVBoxLayout(free_box)
        fb_l.setContentsMargins(8, 7, 8, 7)
        fb_l.setSpacing(5)
        self.lbl_free_hdr = QLabel("Free Models (0)")
        self.lbl_free_hdr.setStyleSheet(
            f"font-size: 8.4pt; font-weight: 700; color: {t['success']}; border: none; background: transparent;"
        )
        fb_l.addWidget(self.lbl_free_hdr)

        self.free_list = QListWidget()
        self.free_list.setVerticalScrollMode(QListWidget.ScrollMode.ScrollPerPixel)
        self.free_list.setStyleSheet(
            f"QListWidget {{ background: transparent; border: none; font-family: Consolas; font-size: 8.6pt; }}"
            f"QListWidget::item {{ padding: 5px 8px; border-radius: 7px; margin: 1px 0px; }}"
            f"QListWidget::item:hover {{ background-color: {t['input_hover']}; }}"
            f"QListWidget::item:selected {{ background-color: {t['success']}; color: #ffffff; }}"
        )
        self.free_list.itemClicked.connect(lambda it: self._on_model_picked(it, "free"))
        fb_l.addWidget(self.free_list, 1)
        lists_row.addWidget(free_box, 1)

        # Right panel: Paid Tier Models
        paid_box = QFrame()
        paid_box.setStyleSheet(
            f"QFrame {{ background-color: {t['row_alt']}; border: 1px solid {t['border']}; border-radius: 10px; }}"
        )
        pb_l = QVBoxLayout(paid_box)
        pb_l.setContentsMargins(8, 7, 8, 7)
        pb_l.setSpacing(5)
        self.lbl_paid_hdr = QLabel("Paid Models (0)")
        self.lbl_paid_hdr.setStyleSheet(
            f"font-size: 8.4pt; font-weight: 700; color: {t['warn']}; border: none; background: transparent;"
        )
        pb_l.addWidget(self.lbl_paid_hdr)

        self.paid_list = QListWidget()
        self.paid_list.setVerticalScrollMode(QListWidget.ScrollMode.ScrollPerPixel)
        self.paid_list.setStyleSheet(
            f"QListWidget {{ background: transparent; border: none; font-family: Consolas; font-size: 8.6pt; }}"
            f"QListWidget::item {{ padding: 5px 8px; border-radius: 7px; margin: 1px 0px; }}"
            f"QListWidget::item:hover {{ background-color: {t['input_hover']}; }}"
            f"QListWidget::item:selected {{ background-color: {t['accent']}; color: #ffffff; }}"
        )
        self.paid_list.itemClicked.connect(lambda it: self._on_model_picked(it, "paid"))
        pb_l.addWidget(self.paid_list, 1)
        lists_row.addWidget(paid_box, 1)

        ml_lay.addLayout(lists_row, 1)
        self.body_layout.addWidget(mdl_card, 1)

        # Status & Progress
        st_row = QVBoxLayout()
        st_row.setSpacing(6)
        _, current_meta = load_setup_guide_data()
        self.status_lbl = QLabel(current_meta or "Currently using built-in Setup Guide.")
        self.status_lbl.setStyleSheet(f"font-size: 8.4pt; color: {t['muted']};")
        self.status_lbl.setWordWrap(True)
        st_row.addWidget(self.status_lbl)

        self.prog = SmoothProgressBar(height=8)
        self.prog.apply_theme(t)
        st_row.addWidget(self.prog)
        self.body_layout.addLayout(st_row)

        # Footer Buttons
        foot = QHBoxLayout()
        foot.setSpacing(8)
        self.b_fetch = QPushButton("Fetch Latest Guide")
        self.b_fetch.setObjectName("PrimaryBtn")
        self.b_fetch.setIcon(make_icon("sparkle", "#ffffff", 14))
        self.b_fetch.setCursor(Qt.CursorShape.PointingHandCursor)
        self.b_fetch.clicked.connect(self._run_ai_update)
        foot.addWidget(self.b_fetch)

        self.b_reset = QPushButton("Reset Default")
        self.b_reset.setObjectName("SecondaryBtn")
        self.b_reset.setCursor(Qt.CursorShape.PointingHandCursor)
        self.b_reset.setEnabled(bool(current_meta))
        self.b_reset.clicked.connect(self._reset_default)
        foot.addWidget(self.b_reset)

        self.b_clear_key = QPushButton("Clear Key")
        self.b_clear_key.setObjectName("SecondaryBtn")
        self.b_clear_key.setCursor(Qt.CursorShape.PointingHandCursor)
        self.b_clear_key.setEnabled(bool(cfg.get("api_key")))
        self.b_clear_key.clicked.connect(self._clear_key)
        foot.addWidget(self.b_clear_key)

        foot.addStretch(1)
        self.b_close = QPushButton("Close")
        self.b_close.setObjectName("SecondaryBtn")
        self.b_close.setCursor(Qt.CursorShape.PointingHandCursor)
        self.b_close.clicked.connect(self.accept)
        foot.addWidget(self.b_close)
        self.body_layout.addLayout(foot)

        # Initialize radio state & empty live lists (zero hardcoded models!)
        if self._selected_model_id:
            self.rb_specific.setChecked(True)
        else:
            self.rb_auto.setChecked(True)
        self.rb_auto.toggled.connect(self._on_mode_toggled)
        self._show_empty_model_lists()
        self._sync_selection_badge()

        # If user already saved an API key earlier, auto-fetch live models immediately
        if cfg.get("api_key"):
            QTimer.singleShot(120, lambda: self._search_models(silent_if_empty=True))

    def _show_empty_model_lists(self):
        self.free_list.clear()
        self.paid_list.clear()
        self.lbl_free_hdr.setText("Free Models (0)")
        self.lbl_paid_hdr.setText("Paid Models (0)")
        for lw, msg in (
            (self.free_list, "Enter API key & click 'Apply / Search'"),
            (self.paid_list, "Paid / Pro models appear here"),
        ):
            ph = QListWidgetItem(msg)
            ph.setFlags(Qt.ItemFlag.NoItemFlags)
            ph.setForeground(QColor(self.t["placeholder"]))
            lw.addItem(ph)

    def _populate_model_lists(self, grouped: dict):
        self._suppress_list_sync = True
        try:
            free_items = grouped.get("free") or []
            paid_items = grouped.get("paid") or []
            self.free_list.clear()
            self.paid_list.clear()
            self.lbl_free_hdr.setText(f"Free Models ({len(free_items)})")
            self.lbl_paid_hdr.setText(f"Paid Models ({len(paid_items)})")

            matched_saved = False
            if not free_items:
                ph = QListWidgetItem("No free-tier models returned")
                ph.setFlags(Qt.ItemFlag.NoItemFlags)
                ph.setForeground(QColor(self.t["placeholder"]))
                self.free_list.addItem(ph)
            else:
                for m in free_items:
                    it = QListWidgetItem(m["id"])
                    it.setData(Qt.ItemDataRole.UserRole, m)
                    it.setToolTip(f"{m.get('display_name', m['id'])}  •  Free Tier eligible")
                    self.free_list.addItem(it)
                    if self._selected_model_id == m["id"] and self.rb_specific.isChecked():
                        self.free_list.setCurrentItem(it)
                        self._selected_model_tier = "free"
                        matched_saved = True

            if not paid_items:
                ph = QListWidgetItem("No paid-tier models returned")
                ph.setFlags(Qt.ItemFlag.NoItemFlags)
                ph.setForeground(QColor(self.t["placeholder"]))
                self.paid_list.addItem(ph)
            else:
                for m in paid_items:
                    it = QListWidgetItem(m["id"])
                    it.setData(Qt.ItemDataRole.UserRole, m)
                    it.setToolTip(f"{m.get('display_name', m['id'])}  •  Paid Tier (billing required)")
                    self.paid_list.addItem(it)
                    if self._selected_model_id == m["id"] and self.rb_specific.isChecked():
                        self.paid_list.setCurrentItem(it)
                        self._selected_model_tier = "paid"
                        matched_saved = True

            # If a previously saved specific model is no longer available on this key, cleanly switch to Auto
            if self.rb_specific.isChecked() and self._selected_model_id and not matched_saved:
                self._selected_model_id = ""
                self._selected_model_tier = ""
                self.rb_auto.setChecked(True)
        finally:
            self._suppress_list_sync = False
        self._sync_selection_badge()

    def _on_mode_toggled(self, auto_checked: bool):
        if self._suppress_list_sync:
            return
        if auto_checked:
            self.free_list.clearSelection()
            self.paid_list.clearSelection()
            self._selected_model_id = ""
            self._selected_model_tier = ""
        else:
            # If user clicked 'Specific Model' directly without picking one yet, highlight top available Free model
            if not self._selected_model_id:
                free_items = self._discovered_models.get("free") or []
                paid_items = self._discovered_models.get("paid") or []
                if free_items:
                    self._selected_model_id = free_items[0]["id"]
                    self._selected_model_tier = "free"
                    self.free_list.setCurrentRow(0)
                elif paid_items:
                    self._selected_model_id = paid_items[0]["id"]
                    self._selected_model_tier = "paid"
                    self.paid_list.setCurrentRow(0)
        self._sync_selection_badge()

    def _on_model_picked(self, item: QListWidgetItem, tier: str):
        if self._suppress_list_sync or item is None:
            return
        data = item.data(Qt.ItemDataRole.UserRole)
        if not isinstance(data, dict) or not data.get("id"):
            return
        self._suppress_list_sync = True
        try:
            if tier == "free":
                self.paid_list.clearSelection()
            else:
                self.free_list.clearSelection()
            self._selected_model_id = data["id"]
            self._selected_model_tier = tier
            self.rb_specific.setChecked(True)
        finally:
            self._suppress_list_sync = False
        self._sync_selection_badge()

    def _sync_selection_badge(self):
        if self.rb_auto.isChecked() or not self._selected_model_id:
            free_cnt = len(self._discovered_models.get("free") or [])
            if free_cnt > 0:
                self.sel_badge.setText(f"Auto  •  {free_cnt} Free models ready")
            else:
                self.sel_badge.setText("Auto  •  Best Available Free Model")
        else:
            tag = "Free" if self._selected_model_tier == "free" else "Paid"
            self.sel_badge.setText(f"Selected: {self._selected_model_id} ({tag})")

    def _set_busy_ui(self, busy: bool):
        self._busy = busy
        self.btn_apply_search.setEnabled(not busy)
        self.b_fetch.setEnabled(not busy)
        self.key_edit.setEnabled(not busy)
        self.prog.setBusy(busy)

    def _toggle_key_visibility(self):
        self._key_visible = not self._key_visible
        self.key_edit.setEchoMode(
            QLineEdit.EchoMode.Normal if self._key_visible else QLineEdit.EchoMode.Password
        )
        self.btn_eye.setIcon(make_icon("eye_off" if self._key_visible else "eye", self.t["text"], 15))

    def _search_models(self, silent_if_empty: bool = False):
        if self._busy:
            return
        api_key = self.key_edit.text().strip()
        if not api_key:
            if not silent_if_empty:
                show_alert(
                    self.app,
                    "Gemini API Key Needed",
                    "Please paste your Gemini API key from https://aistudio.google.com/apikey first.",
                    kind="warn",
                )
            return

        chosen_save = self._selected_model_id if (self.rb_specific.isChecked() and self._selected_model_id) else AI_MODEL_AUTO
        save_ai_config(api_key, chosen_save)
        self.b_clear_key.setEnabled(True)

        self._set_busy_ui(True)
        self.btn_apply_search.setText("Searching...")
        self.status_lbl.setText("Checking your Gemini API key and loading live available Free & Paid models...")

        w = AiModelsFetchWorker(api_key)
        self.app.track_thread(w)
        w.log_msg.connect(self.app.append_log)
        w.done.connect(self._on_models_loaded)
        w.start()

    def _on_models_loaded(self, ok: bool, grouped: dict, err: str):
        self._set_busy_ui(False)
        self.btn_apply_search.setText("Apply / Search")
        if ok:
            self._discovered_models = grouped
            self._populate_model_lists(grouped)
            f_cnt = len(grouped.get("free") or [])
            p_cnt = len(grouped.get("paid") or [])
            self.prog.setValue(100)
            self.status_lbl.setText(
                f"Live models loaded: {f_cnt} Free Tier & {p_cnt} Paid Tier. "
                "Keep 'Auto' to try Free models automatically, or click any model above."
            )
        else:
            self._discovered_models = {"free": [], "paid": []}
            self._show_empty_model_lists()
            self._sync_selection_badge()
            self.prog.setValue(0)
            self.status_lbl.setText(f"Model search failed: {err}")
            show_alert(self.app, "Could Not Load Models", err or "Failed to load Gemini models.", kind="warn")

    def _run_ai_update(self):
        if self._busy:
            return
        api_key = self.key_edit.text().strip()
        if not api_key:
            show_alert(
                self.app,
                "Gemini API Key Needed",
                "Please paste your Gemini API key from https://aistudio.google.com/apikey first.",
                kind="warn",
            )
            return

        if self.rb_specific.isChecked():
            if not self._selected_model_id:
                show_alert(
                    self.app,
                    "No Model Selected",
                    "Click 'Apply / Search' and pick a model from the Free or Paid list, or switch to 'Auto (Best Free Model)'.",
                    kind="warn",
                )
                return
            model_arg = self._selected_model_id
        else:
            model_arg = AI_MODEL_AUTO

        save_ai_config(api_key, model_arg)
        self.b_clear_key.setEnabled(True)
        self._set_busy_ui(True)
        self.b_fetch.setText("Updating...")
        if model_arg == AI_MODEL_AUTO:
            self.status_lbl.setText("Auto mode: finding & trying available Free Tier Gemini models...")
        else:
            self.status_lbl.setText(f"Fetching latest Google Cloud setup steps via {model_arg}...")

        w = AiGuideRefreshWorker(api_key, model_arg, discovered_models=self._discovered_models)
        self.app.track_thread(w)
        w.log_msg.connect(self.app.append_log)
        w.done.connect(self._on_ai_done)
        w.start()

    def _on_ai_done(self, ok: bool, steps: list, used_model: str, err: str):
        self._set_busy_ui(False)
        self.b_fetch.setText("Fetch Latest Guide")

        if ok and steps:
            stamp = datetime.now().strftime("%Y-%m-%d %H:%M")
            try:
                get_guide_override_file().write_text(
                    json.dumps(
                        {
                            "schema_version": SETUP_GUIDE_SCHEMA_VERSION,
                            "updated_at": stamp,
                            "model": used_model,
                            "steps": steps,
                        },
                        indent=2,
                    ),
                    encoding="utf-8",
                )
            except Exception as e:
                show_alert(self.app, "Save Failed", str(e), kind="warn")
                return
            self.guide_changed = True
            self.b_reset.setEnabled(True)
            self.prog.setValue(100)
            self.status_lbl.setText(f"Updated {len(steps)} setup steps via {used_model} ({stamp}).")
            show_alert(
                self.app,
                "Setup Guide Updated",
                f"Fetched and saved the latest {len(steps)} Google Cloud setup steps using '{used_model}'.",
                kind="success",
            )
            self.accept()
        else:
            self.prog.setValue(0)
            self.status_lbl.setText(f"Update failed: {err.splitlines()[0] if err else 'Unknown error'}")
            show_alert(self.app, "AI Update Failed", err or "Could not update the setup guide.", kind="warn")

    def _reset_default(self):
        try:
            get_guide_override_file().unlink(missing_ok=True)
        except Exception:
            pass
        self.guide_changed = True
        self.b_reset.setEnabled(False)
        self.prog.setValue(0)
        self.status_lbl.setText("Restored built-in default Setup Guide.")

    def _clear_key(self):
        try:
            get_ai_config_file().unlink(missing_ok=True)
        except Exception:
            pass
        self.key_edit.clear()
        self._discovered_models = {"free": [], "paid": []}
        self._selected_model_id = ""
        self._selected_model_tier = ""
        self.rb_auto.setChecked(True)
        self._show_empty_model_lists()
        self._sync_selection_badge()
        self.b_clear_key.setEnabled(False)
        self.prog.setValue(0)
        self.status_lbl.setText("Saved Gemini API key removed from this PC.")


class SetupGuideDialog(BaseModalDialog):
    def __init__(
        self,
        app: "ExporterWindow",
        host_parent: QWidget | None = None,
        show_load_button: bool = False,
    ):
        title = (
            "Google API Setup — Load credentials.json to Sign In"
            if show_load_button
            else "Step-by-Step Guide — Free Google API Setup"
        )
        super().__init__(
            app,
            title,
            760,
            620,
            allow_min_max=True,
            host_parent=host_parent,
        )
        self.credentials_loaded = False
        self._show_load_button = show_load_button
        t = self.t

        hdr_row = QHBoxLayout()
        hdr_row.setSpacing(10)
        intro_col = QVBoxLayout()
        intro_col.setSpacing(2)
        intro = QLabel(
            "Complete this quick one-time setup (~3 mins, 100% free, no billing, no Node.js) to enable both "
            "Google Apps Script API & Google Drive API in one go, then load your downloaded credentials.json:"
        )
        intro.setStyleSheet(f"color: {t['muted']}; font-size: 8.8pt;")
        intro.setWordWrap(True)
        intro_col.addWidget(intro)

        self.guide_meta_lbl = QLabel("")
        self.guide_meta_lbl.setStyleSheet(f"color: {t['prog_fill']}; font-size: 8.1pt; font-weight: 600;")
        self.guide_meta_lbl.setVisible(False)
        intro_col.addWidget(self.guide_meta_lbl)
        hdr_row.addLayout(intro_col, 1)

        b_ai = QPushButton("AI Update Guide")
        b_ai.setObjectName("SmallSecBtn")
        b_ai.setFixedHeight(32)
        b_ai.setIcon(make_icon("sparkle", t["prog_fill"], 14))
        b_ai.setToolTip("Use your free Gemini API key to refresh steps if Google Cloud menus change in the future")
        b_ai.setCursor(Qt.CursorShape.PointingHandCursor)
        b_ai.clicked.connect(self._open_ai_updater)
        hdr_row.addWidget(b_ai, 0, Qt.AlignmentFlag.AlignTop)
        self.body_layout.addLayout(hdr_row)

        card = RoundedCardWidget(radius=12)
        card.apply_theme(t)
        card_l = QVBoxLayout(card)
        card_l.setContentsMargins(8, 8, 8, 8)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        card_l.addWidget(self.scroll)
        self.body_layout.addWidget(card, 1)

        self._render_steps()

        foot = QHBoxLayout()
        foot.setSpacing(8)
        if show_load_button:
            b_load = QPushButton("Load credentials.json && Sign In")
            b_load.setObjectName("PrimaryBtn")
            b_load.setIcon(make_icon("key", "#ffffff", 15))
            b_load.setCursor(Qt.CursorShape.PointingHandCursor)
            b_load.clicked.connect(self._load_and_continue)
            foot.addWidget(b_load)
            foot.addStretch(1)
            b_close = QPushButton("Cancel")
            b_close.setObjectName("SecondaryBtn")
            b_close.setCursor(Qt.CursorShape.PointingHandCursor)
            b_close.clicked.connect(self.reject)
            foot.addWidget(b_close)
        else:
            b_load = QPushButton("Load credentials.json")
            b_load.setObjectName("SuccessBtn")
            b_load.setIcon(make_icon("key", "#ffffff", 15))
            b_load.setCursor(Qt.CursorShape.PointingHandCursor)
            b_load.clicked.connect(self._load_and_continue)
            foot.addWidget(b_load)
            foot.addStretch(1)
            b_ok = QPushButton("Done")
            b_ok.setObjectName("PrimaryBtn")
            b_ok.setCursor(Qt.CursorShape.PointingHandCursor)
            b_ok.clicked.connect(self.accept)
            foot.addWidget(b_ok)
        self.body_layout.addLayout(foot)

    def _render_steps(self):
        t = self.t
        is_dark = self.app.theme_name == "dark"
        steps, meta = load_setup_guide_data()
        if meta:
            self.guide_meta_lbl.setText(meta)
            self.guide_meta_lbl.setVisible(True)
        else:
            self.guide_meta_lbl.setVisible(False)

        inner = QWidget()
        il = QVBoxLayout(inner)
        il.setContentsMargins(6, 6, 8, 6)
        il.setSpacing(0)

        for idx, st in enumerate(steps):
            step_num = str(st.get("step") or f"{idx + 1:02d}")
            title_s = str(st.get("title") or "")
            purpose_s = str(st.get("purpose") or "")
            bullets = list(st.get("bullets") or [])
            btn_txt = str(st.get("button_text") or "Open Page")
            url = str(st.get("url") or "")

            ob = QPushButton(btn_txt)
            ob.setObjectName("SmallSecBtn")
            ob.setFixedHeight(30)
            ob.setIcon(make_icon("globe", t["text"], 13))
            ob.setCursor(Qt.CursorShape.PointingHandCursor)
            ob.clicked.connect(lambda _=False, u=url: webbrowser.open(u))

            card = build_step_flow_card(
                step_num=step_num,
                title_text=title_s,
                purpose_text=purpose_s,
                bullets=bullets,
                theme=t,
                is_dark=is_dark,
                color_idx=idx,
                action_button=ob,
            )
            il.addWidget(card)
            if idx < len(steps) - 1:
                il.addWidget(StepFlowArrow(t["muted"], height=18, bold=True))

        il.addStretch(1)
        self.scroll.setWidget(inner)

    def _open_ai_updater(self):
        if self.app.is_child_modal_open(self):
            return
        dlg = AiGuideUpdaterDialog(self.app, host_parent=self)
        dlg.exec()
        if dlg.guide_changed:
            self._render_steps()

    def _load_and_continue(self):
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Select Google Cloud Desktop OAuth credentials.json",
            str(Path.home() / "Downloads"),
            "JSON Files (*.json);;All Files (*.*)",
        )
        self.app.enforce_single_window_guard()
        QTimer.singleShot(0, self.app.enforce_single_window_guard)
        if not path:
            return
        try:
            raw = Path(path).read_text(encoding="utf-8", errors="replace")
            ok, msg = self.app.install_oauth_credentials_text(raw)
            if not ok:
                show_alert(self.app, "Invalid Credentials File", msg, kind="warn")
                return
            self.credentials_loaded = True
            self.accept()
        except Exception as e:
            show_alert(self.app, "Load Error", str(e), kind="warn")


class SettingHoverPreviewPopup(QWidget):
    """
    Smooth 30fps animated visual explainer popup shown when hovering over Settings cards.
    Uses ToolTip + WA_ShowWithoutActivating so it never steals focus or triggers Single Window Mode.
    """
    def __init__(self, theme: dict, is_dark: bool = True, parent=None):
        super().__init__(parent)
        self.setWindowFlags(
            Qt.WindowType.ToolTip
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.NoDropShadowWindowHint
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.t = theme
        self.is_dark = is_dark
        self.mode_key = "single_window"
        self._phase = 0.0
        self.setFixedSize(430, 214)

        self._timer = QTimer(self)
        self._timer.setInterval(33)
        self._timer.timeout.connect(self._tick)

    def show_for(self, mode_key: str, anchor_widget: QWidget):
        self.mode_key = mode_key
        self._phase = 0.0

        # Smart screen-safe positioning: try right side, then above/below anchor card
        top_left = anchor_widget.mapToGlobal(QPoint(0, 0))
        aw, ah = anchor_widget.width(), anchor_widget.height()
        pw, ph = self.width(), self.height()

        scr_obj = QApplication.screenAt(top_left) or QApplication.primaryScreen()
        scr = scr_obj.availableGeometry()

        if top_left.x() + aw + 14 + pw <= scr.right():
            x = top_left.x() + aw + 14
            y = top_left.y() + (ah - ph) // 2
        elif top_left.x() - 14 - pw >= scr.left():
            x = top_left.x() - 14 - pw
            y = top_left.y() + (ah - ph) // 2
        elif top_left.y() - ph - 10 >= scr.top():
            x = top_left.x() + (aw - pw) // 2
            y = top_left.y() - ph - 10
        else:
            x = top_left.x() + (aw - pw) // 2
            y = top_left.y() + ah + 10

        x = max(scr.left() + 8, min(x, scr.right() - pw - 8))
        y = max(scr.top() + 8, min(y, scr.bottom() - ph - 8))
        self.move(x, y)
        self.show()
        self.raise_()
        if not self._timer.isActive():
            self._timer.start()
        self.update()

    def hide_preview(self):
        if self._timer.isActive():
            self._timer.stop()
        if self.isVisible():
            self.hide()

    def _tick(self):
        self._phase = (self._phase + 0.016) % 1.0
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        t = self.t
        w, h = float(self.width()), float(self.height())

        # Card shell with accent border
        bg_col = QColor(t["panel"])
        bd_col = QColor(t["prog_fill"])
        p.setPen(QPen(bd_col, 1.3))
        p.setBrush(bg_col)
        p.drawRoundedRect(QRectF(1.0, 1.0, w - 2.0, h - 2.0), 13.0, 13.0)

        if self.mode_key == "single_window":
            self._paint_single_window(p, w, h)
        else:
            self._paint_clasp_mode(p, w, h)
        p.end()

    def _paint_mini_window(self, p: QPainter, rect: QRectF, title_col: QColor, body_col: QColor, border_col: QColor, label: str, alpha: float = 1.0):
        if alpha <= 0.02:
            return
        p.save()
        p.setOpacity(max(0.0, min(1.0, alpha)))
        p.setPen(QPen(border_col, 1.1))
        p.setBrush(body_col)
        p.drawRoundedRect(rect, 6.0, 6.0)
        # Mini title bar
        hdr = QRectF(rect.left() + 1.0, rect.top() + 1.0, rect.width() - 2.0, 14.0)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(title_col)
        p.drawRoundedRect(hdr, 5.0, 5.0)
        # Tiny traffic dots
        for idx, dc in enumerate(("#22c55e", "#f59e0b", "#ef4444")):
            p.setBrush(QColor(dc))
            p.drawEllipse(QRectF(rect.right() - 23.0 + idx * 6.5, rect.top() + 5.5, 4.2, 4.2))
        # Label inside mini window
        f = QFont("Segoe UI", 7)
        f.setBold(True)
        p.setFont(f)
        p.setPen(QColor(self.t["text"]))
        p.drawText(rect.adjusted(4, 15, -4, -3), Qt.AlignmentFlag.AlignCenter, label)
        p.restore()

    def _paint_single_window(self, p: QPainter, w: float, h: float):
        t = self.t
        # Header
        hf = QFont("Segoe UI", 9)
        hf.setBold(True)
        p.setFont(hf)
        p.setPen(QColor(t["text"]))
        p.drawText(QRectF(14, 10, w - 28, 20), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, "Single Window Mode — Visual Preview")

        # Smooth transition wave: 0..0.35 = Main open, 0.35..0.55 = switching to Panel, 0.55..0.85 = Panel open, 0.85..1.0 = returning
        ph = self._phase
        if ph < 0.25:
            panel_t = 0.0
        elif ph < 0.45:
            panel_t = (ph - 0.25) / 0.20
        elif ph < 0.78:
            panel_t = 1.0
        else:
            panel_t = max(0.0, 1.0 - (ph - 0.78) / 0.22)
        # Smoothstep easing
        e = panel_t * panel_t * (3.0 - 2.0 * panel_t)

        stage_bg = QColor(t["row_alt"])
        stage_bd = QColor(t["border"])
        half_w = (w - 38.0) / 2.0

        # LEFT STAGE: ON (1 Window at a Time)
        left_r = QRectF(14, 38, half_w, 114)
        p.setPen(QPen(QColor("#10b981"), 1.0))
        p.setBrush(stage_bg)
        p.drawRoundedRect(left_r, 9.0, 9.0)

        bf = QFont("Segoe UI", 7)
        bf.setBold(True)
        p.setFont(bf)
        p.setPen(QColor("#34d399" if self.is_dark else "#059669"))
        p.drawText(QRectF(left_r.left() + 8, left_r.top() + 5, left_r.width() - 16, 15), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, "ON: 1 Window Only")

        # Window A fades out completely as Window B enters
        win_a_l = QRectF(left_r.left() + 26, left_r.top() + 28, left_r.width() - 52, 68)
        self._paint_mini_window(
            p, win_a_l,
            QColor("#1d4ed8"), QColor(t["card"]), QColor("#3b82f6"),
            "Main App", alpha=1.0 - e,
        )
        win_b_l = QRectF(left_r.left() + 26, left_r.top() + 28 + (1.0 - e) * 10.0, left_r.width() - 52, 68)
        self._paint_mini_window(
            p, win_b_l,
            QColor("#059669"), QColor(t["card"]), QColor("#10b981"),
            "Settings / Scripts", alpha=e,
        )

        # RIGHT STAGE: OFF (Both Windows Stay Open)
        right_r = QRectF(24 + half_w, 38, half_w, 114)
        p.setPen(QPen(stage_bd, 1.0))
        p.setBrush(stage_bg)
        p.drawRoundedRect(right_r, 9.0, 9.0)

        p.setFont(bf)
        p.setPen(QColor("#60a5fa" if self.is_dark else "#2563eb"))
        p.drawText(QRectF(right_r.left() + 8, right_r.top() + 5, right_r.width() - 16, 15), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, "OFF: Side-by-Side")

        win_a_r = QRectF(right_r.left() + 12, right_r.top() + 24, right_r.width() - 52, 62)
        self._paint_mini_window(
            p, win_a_r,
            QColor("#1d4ed8"), QColor(t["card"]), QColor("#3b82f6"),
            "Main App", alpha=1.0,
        )
        win_b_r = QRectF(right_r.left() + 40, right_r.top() + 42 + (1.0 - e) * 8.0, right_r.width() - 52, 62)
        self._paint_mini_window(
            p, win_b_r,
            QColor("#7c3aed"), QColor(t["card"]), QColor("#a855f7"),
            "Settings / Scripts", alpha=e,
        )

        # Bottom crisp summary
        sf = QFont("Segoe UI", 8)
        p.setFont(sf)
        p.setPen(QColor(t["text"]))
        p.drawText(
            QRectF(14, 159, w - 28, 46),
            Qt.TextFlag.TextWordWrap | Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            "• ON (Clean Focus): Automatically hides previous window when a new panel opens.\n"
            "• OFF (Multi-Window): Keeps Main App and sub-panels open together on screen.",
        )

    def _paint_clasp_mode(self, p: QPainter, w: float, h: float):
        t = self.t
        hf = QFont("Segoe UI", 9)
        hf.setBold(True)
        p.setFont(hf)
        p.setPen(QColor(t["text"]))
        p.drawText(QRectF(14, 10, w - 28, 20), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, "Native Google API vs clasp CLI — How It Works")

        stage_bg = QColor(t["row_alt"])
        ph = self._phase

        # Row 1: OFF (Recommended — Native Google API)
        r1 = QRectF(14, 36, w - 28, 56)
        p.setPen(QPen(QColor("#10b981"), 1.0))
        p.setBrush(stage_bg)
        p.drawRoundedRect(r1, 9.0, 9.0)

        bf = QFont("Segoe UI", 7)
        bf.setBold(True)
        p.setFont(bf)
        p.setPen(QColor("#34d399" if self.is_dark else "#059669"))
        p.drawText(QRectF(r1.left() + 10, r1.top() + 5, r1.width() - 20, 15), Qt.AlignmentFlag.AlignLeft, "OFF (Recommended): Native Google API — No Node.js / No CLI needed")

        # Direct animated pipeline: [App] ---> [Google API]
        n1 = QRectF(r1.left() + 14, r1.top() + 24, 96, 24)
        n2 = QRectF(r1.right() - 122, r1.top() + 24, 108, 24)
        for nr, lbl, bd in ((n1, "This App", "#3b82f6"), (n2, "Google API", "#10b981")):
            p.setPen(QPen(QColor(bd), 1.1))
            p.setBrush(QColor(t["card"]))
            p.drawRoundedRect(nr, 6.0, 6.0)
            p.setPen(QColor(t["text"]))
            p.drawText(nr, Qt.AlignmentFlag.AlignCenter, lbl)

        line_y = n1.center().y()
        x_start, x_end = n1.right() + 6, n2.left() - 6
        p.setPen(QPen(QColor("#10b981"), 1.6, Qt.PenStyle.DashLine))
        p.drawLine(QPointF(x_start, line_y), QPointF(x_end, line_y))
        dot_x = x_start + ph * (x_end - x_start)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#34d399"))
        p.drawEllipse(QPointF(dot_x, line_y), 4.2, 4.2)

        # Row 2: ON (Fallback — clasp CLI)
        r2 = QRectF(14, 99, w - 28, 62)
        p.setPen(QPen(QColor(t["warn"]), 1.0))
        p.setBrush(stage_bg)
        p.drawRoundedRect(r2, 9.0, 9.0)

        p.setFont(bf)
        p.setPen(QColor("#fbbf24" if self.is_dark else "#b45309"))
        p.drawText(QRectF(r2.left() + 10, r2.top() + 5, r2.width() - 20, 15), Qt.AlignmentFlag.AlignLeft, "ON (Fallback): clasp CLI Mode — Runs Node.js command-line tool")

        m1 = QRectF(r2.left() + 14, r2.top() + 26, 76, 24)
        m2 = QRectF(r2.center().x() - 56, r2.top() + 26, 112, 24)
        m3 = QRectF(r2.right() - 96, r2.top() + 26, 82, 24)
        for nr, lbl, bd in ((m1, "This App", "#3b82f6"), (m2, ">_ clasp CLI", "#f59e0b"), (m3, "Google", "#6366f1")):
            p.setPen(QPen(QColor(bd), 1.1))
            p.setBrush(QColor(t["card"]))
            p.drawRoundedRect(nr, 6.0, 6.0)
            p.setPen(QColor(t["text"]))
            p.drawText(nr, Qt.AlignmentFlag.AlignCenter, lbl)

        ly2 = m1.center().y()
        p.setPen(QPen(QColor("#f59e0b"), 1.5, Qt.PenStyle.DashLine))
        p.drawLine(QPointF(m1.right() + 4, ly2), QPointF(m2.left() - 4, ly2))
        p.drawLine(QPointF(m2.right() + 4, ly2), QPointF(m3.left() - 4, ly2))
        if ph < 0.5:
            t_seg = ph / 0.5
            dx = (m1.right() + 4) + t_seg * ((m2.left() - 4) - (m1.right() + 4))
        else:
            t_seg = (ph - 0.5) / 0.5
            dx = (m2.right() + 4) + t_seg * ((m3.left() - 4) - (m2.right() + 4))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#fbbf24"))
        p.drawEllipse(QPointF(dx, ly2), 4.0, 4.0)

        # Bold command pill + auto-logout notice at bottom
        cf = QFont("Consolas", 8)
        cf.setBold(True)
        p.setFont(cf)
        p.setPen(QColor(t["prog_fill"]))
        p.drawText(
            QRectF(14, 166, w - 28, 18),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            "Requires Node.js + CLI:  npm install -g @google/clasp",
        )
        sf = QFont("Segoe UI", 7)
        sf.setBold(True)
        p.setFont(sf)
        p.setPen(QColor(t["muted"]))
        p.drawText(
            QRectF(14, 185, w - 28, 18),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            "Switching modes automatically signs out & clears saved credentials.",
        )


class HoverSettingCard(RoundedCardWidget):
    """Settings card with smooth hover border glow & animated visual preview trigger."""
    hovered_changed = Signal(bool)

    def __init__(self, radius: int = 11, parent=None):
        super().__init__(radius=radius, parent=parent)
        self._hovered = False

    def enterEvent(self, event):
        self._hovered = True
        self.update()
        self.hovered_changed.emit(True)
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._hovered = False
        self.update()
        self.hovered_changed.emit(False)
        super().leaveEvent(event)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        bg = QColor(self.t["card"])
        bd = QColor(self.t["prog_fill"] if self._hovered else self.t["border"])
        rect = QRectF(0.75, 0.75, self.width() - 1.5, self.height() - 1.5)
        p.setPen(QPen(bd, 1.3 if self._hovered else 1.0))
        p.setBrush(bg)
        p.drawRoundedRect(rect, float(self.radius), float(self.radius))
        p.end()


class ApiSetupDialog(BaseModalDialog):
    def __init__(self, app: "ExporterWindow"):
        super().__init__(app, "Settings & Google API Setup", 660, 520)
        t = self.t
        is_dark = self.app.theme_name == "dark"

        self._hover_preview = SettingHoverPreviewPopup(t, is_dark=is_dark)
        self._pending_preview_key = ""
        self._pending_preview_anchor: QWidget | None = None
        self._hover_delay_timer = QTimer(self)
        self._hover_delay_timer.setSingleShot(True)
        self._hover_delay_timer.setInterval(120)
        self._hover_delay_timer.timeout.connect(self._show_pending_preview)

        pill_bg = "#1b3556" if is_dark else "#dbeafe"
        pill_fg = "#60a5fa" if is_dark else "#1d4ed8"
        pill_bd = "#2f5c94" if is_dark else "#93c5fd"

        # Card 1: Single Window Mode (with icon + bold rich explanation + hover live animation)
        self.win_card = HoverSettingCard(radius=11)
        self.win_card.apply_theme(t)
        self.win_card.hovered_changed.connect(
            lambda hov: self._on_card_hover("single_window", self.win_card, hov)
        )
        wl = QHBoxLayout(self.win_card)
        wl.setContentsMargins(14, 11, 14, 11)
        wl.setSpacing(12)

        w_ic = QLabel()
        w_ic.setFixedSize(28, 28)
        w_ic.setAlignment(Qt.AlignmentFlag.AlignCenter)
        w_ic.setPixmap(make_icon("window", t["prog_fill"], 20).pixmap(20, 20))
        wl.addWidget(w_ic, 0, Qt.AlignmentFlag.AlignTop)

        wtext = QVBoxLayout()
        wtext.setSpacing(3)
        w_hdr = QHBoxLayout()
        w_hdr.setSpacing(8)
        w_title = QLabel("Single Window Mode")
        w_title.setStyleSheet(f"font-size: 9.5pt; font-weight: 700; color: {t['text']};")
        w_hdr.addWidget(w_title)
        w_pill = QLabel("Hover for preview")
        w_pill.setStyleSheet(
            f"background-color: {pill_bg}; color: {pill_fg}; border: 1px solid {pill_bd}; "
            "border-radius: 8px; padding: 1px 7px; font-size: 7.4pt; font-weight: 600;"
        )
        w_hdr.addWidget(w_pill)
        w_hdr.addStretch(1)
        wtext.addLayout(w_hdr)

        w_sub = QLabel(
            f"<b style='color:{t['text']};'>ON:</b> Hides the previous window when a new panel opens and restores it when closed. "
            f"<b style='color:{t['text']};'>OFF:</b> Keeps all windows open side by side."
        )
        w_sub.setTextFormat(Qt.TextFormat.RichText)
        w_sub.setWordWrap(True)
        w_sub.setStyleSheet(f"font-size: 8.3pt; color: {t['muted']};")
        wtext.addWidget(w_sub)
        wl.addLayout(wtext, 1)

        self.single_win_toggle = ToggleSwitch(bool(self.app.cache.get("single_window_mode", True)))
        self.single_win_toggle.apply_theme(t)
        self.single_win_toggle.toggled.connect(self._on_single_window_toggled)
        wl.addWidget(self.single_win_toggle)
        self.body_layout.addWidget(self.win_card)

        # Card 2: clasp CLI Mode (with icon + bold rich explanation + hover live animation)
        self.clasp_card = HoverSettingCard(radius=11)
        self.clasp_card.apply_theme(t)
        self.clasp_card.hovered_changed.connect(
            lambda hov: self._on_card_hover("clasp_mode", self.clasp_card, hov)
        )
        cl = QHBoxLayout(self.clasp_card)
        cl.setContentsMargins(14, 11, 14, 11)
        cl.setSpacing(12)

        c_ic = QLabel()
        c_ic.setFixedSize(28, 28)
        c_ic.setAlignment(Qt.AlignmentFlag.AlignCenter)
        c_ic.setPixmap(make_icon("terminal", t["warn"], 20).pixmap(20, 20))
        cl.addWidget(c_ic, 0, Qt.AlignmentFlag.AlignTop)

        ctext = QVBoxLayout()
        ctext.setSpacing(3)
        c_hdr = QHBoxLayout()
        c_hdr.setSpacing(8)
        c_title = QLabel("clasp CLI Mode (Fallback)")
        c_title.setStyleSheet(f"font-size: 9.5pt; font-weight: 700; color: {t['text']};")
        c_hdr.addWidget(c_title)
        c_pill = QLabel("Hover for preview")
        c_pill.setStyleSheet(
            f"background-color: {pill_bg}; color: {pill_fg}; border: 1px solid {pill_bd}; "
            "border-radius: 8px; padding: 1px 7px; font-size: 7.4pt; font-weight: 600;"
        )
        c_hdr.addWidget(c_pill)
        c_hdr.addStretch(1)
        ctext.addLayout(c_hdr)

        c_sub = QLabel(
            f"<b style='color:{t['success']};'>OFF (Recommended):</b> Direct <b style='color:{t['text']};'>Native Google API</b> using your "
            f"<b style='color:{t['text']};'>credentials.json</b> (no Node.js required).<br>"
            f"<b style='color:{t['warn']};'>ON (Fallback):</b> Uses Google's <b style='color:{t['text']};'>clasp</b> command-line tool "
            "(auto signs out &amp; clears saved credentials when switched)."
        )
        c_sub.setTextFormat(Qt.TextFormat.RichText)
        c_sub.setWordWrap(True)
        c_sub.setStyleSheet(f"font-size: 8.3pt; color: {t['muted']};")
        ctext.addWidget(c_sub)
        cl.addLayout(ctext, 1)

        self.clasp_mode_toggle = ToggleSwitch(bool(self.app.cache.get("use_clasp_mode", False)))
        self.clasp_mode_toggle.apply_theme(t)
        self.clasp_mode_toggle.toggled.connect(self._on_clasp_mode_toggled)
        cl.addWidget(self.clasp_mode_toggle)
        self.body_layout.addWidget(self.clasp_card)

        self.status_card = RoundedCardWidget(radius=11)
        self.status_card.apply_theme(t)
        sl = QVBoxLayout(self.status_card)
        sl.setContentsMargins(14, 11, 14, 11)
        sl.setSpacing(4)

        self.mode_lbl = QLabel()
        self.mode_lbl.setStyleSheet(f"font-size: 9.6pt; font-weight: 700; color: {t['text']};")
        self.detail_lbl = QLabel()
        self.detail_lbl.setWordWrap(True)
        self.detail_lbl.setStyleSheet(f"font-size: 8.6pt; color: {t['muted']};")
        sl.addWidget(self.mode_lbl)
        sl.addWidget(self.detail_lbl)
        self.body_layout.addWidget(self.status_card)

        # Read-Only & Auto-Cleanup Safety Notice Card
        self.notice_card = RoundedCardWidget(radius=11)
        self.notice_card.apply_theme(t)
        nl = QHBoxLayout(self.notice_card)
        nl.setContentsMargins(14, 10, 14, 10)
        nl.setSpacing(10)
        n_ic = QLabel()
        n_ic.setFixedSize(22, 22)
        n_ic.setPixmap(make_icon("guide", t["prog_fill"], 20).pixmap(20, 20))
        n_ic.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignHCenter)
        nl.addWidget(n_ic)
        note = QLabel(
            "Read-Only Safety & Privacy: This app only reads and downloads your Apps Script code — it never edits, "
            "pushes, or deletes any project in your Google account. Your credentials.json and local script list are "
            "stored only on this PC and are automatically cleared whenever you sign out or switch modes."
        )
        note.setWordWrap(True)
        note.setStyleSheet(f"font-size: 8.3pt; color: {t['muted']};")
        nl.addWidget(note, 1)

        self.b_clear_all_data = QPushButton("Clear All Data")
        self.b_clear_all_data.setObjectName("SmallSecBtn")
        self.b_clear_all_data.setFixedHeight(32)
        self.b_clear_all_data.setIcon(make_icon("trash", t["warn"], 14))
        self.b_clear_all_data.setToolTip(
            "Sign out and clear all saved credentials, imported projects, and local cache from this app"
        )
        self.b_clear_all_data.setCursor(Qt.CursorShape.PointingHandCursor)
        self.b_clear_all_data.clicked.connect(self._clear_all_app_data)
        nl.addWidget(self.b_clear_all_data, 0, Qt.AlignmentFlag.AlignVCenter)
        self.body_layout.addWidget(self.notice_card)

        foot = QHBoxLayout()
        foot.setSpacing(8)
        self.b_load = QPushButton("Load credentials.json")
        self.b_load.setObjectName("PrimaryBtn")
        self.b_load.setIcon(make_icon("key", "#ffffff", 15))
        self.b_load.setCursor(Qt.CursorShape.PointingHandCursor)
        self.b_load.clicked.connect(self._load_json)
        foot.addWidget(self.b_load)

        self.b_guide = QPushButton("Step-by-Step Guide")
        self.b_guide.setObjectName("SuccessBtn")
        self.b_guide.setIcon(make_icon("guide", "#ffffff", 15))
        self.b_guide.setCursor(Qt.CursorShape.PointingHandCursor)
        self.b_guide.clicked.connect(self._open_guide)
        foot.addWidget(self.b_guide)

        self.b_ai_guide = QPushButton("AI Guide")
        self.b_ai_guide.setObjectName("SecondaryBtn")
        self.b_ai_guide.setIcon(make_icon("sparkle", t["prog_fill"], 14))
        self.b_ai_guide.setToolTip("Update Setup Guide automatically using your free Gemini API key")
        self.b_ai_guide.setCursor(Qt.CursorShape.PointingHandCursor)
        self.b_ai_guide.clicked.connect(self._open_ai_guide)
        foot.addWidget(self.b_ai_guide)

        foot.addStretch(1)
        b_close = QPushButton("Close")
        b_close.setObjectName("SecondaryBtn")
        b_close.setCursor(Qt.CursorShape.PointingHandCursor)
        b_close.clicked.connect(self.accept)
        foot.addWidget(b_close)
        self.body_layout.addLayout(foot)

        self._refresh_status()

    def _on_card_hover(self, mode_key: str, card_widget: QWidget, entered: bool):
        if entered:
            self._pending_preview_key = mode_key
            self._pending_preview_anchor = card_widget
            self._hover_delay_timer.start()
        else:
            if self._pending_preview_key == mode_key:
                self._hover_delay_timer.stop()
                self._pending_preview_key = ""
                self._pending_preview_anchor = None
            self._hover_preview.hide_preview()

    def _show_pending_preview(self):
        if not self.isVisible() or not self._pending_preview_key or self._pending_preview_anchor is None:
            return
        self._hover_preview.show_for(self._pending_preview_key, self._pending_preview_anchor)

    def _hide_all_previews(self):
        self._hover_delay_timer.stop()
        self._pending_preview_key = ""
        self._pending_preview_anchor = None
        self._hover_preview.hide_preview()

    def hideEvent(self, event):
        self._hide_all_previews()
        super().hideEvent(event)

    def closeEvent(self, event):
        self._hide_all_previews()
        super().closeEvent(event)

    def _on_single_window_toggled(self, enabled: bool):
        self.app.cache["single_window_mode"] = bool(enabled)
        save_cache(self.app.cache)
        self.app.sync_single_window_visibility(focus_top=True)

    def _on_clasp_mode_toggled(self, use_clasp: bool):
        self.app.switch_auth_mode(bool(use_clasp))
        self._refresh_status()

    def _refresh_status(self):
        use_clasp = bool(self.app.cache.get("use_clasp_mode", False))
        client = load_oauth_client()
        self.clasp_mode_toggle.setChecked(use_clasp, emit=False)

        api_controls_enabled = not use_clasp
        self.b_load.setEnabled(api_controls_enabled)
        self.b_guide.setEnabled(api_controls_enabled)
        self.b_ai_guide.setEnabled(api_controls_enabled)
        cur = Qt.CursorShape.PointingHandCursor if api_controls_enabled else Qt.CursorShape.ArrowCursor
        self.b_load.setCursor(cur)
        self.b_guide.setCursor(cur)
        self.b_ai_guide.setCursor(cur)

        if use_clasp:
            tip = "Turn OFF 'clasp CLI Mode' above to use Native Google API Mode and load credentials.json."
            self.b_load.setToolTip(tip)
            self.b_guide.setToolTip(tip)
            self.mode_lbl.setText("Active Mode: clasp CLI Mode")
            self.detail_lbl.setText(
                "Using clasp CLI for sign-in and downloads. Turn OFF 'clasp CLI Mode' above to switch to "
                "Native Google API Mode (no Node.js or clasp needed)."
            )
        elif client:
            self.b_load.setToolTip("Replace your current Google Cloud Desktop OAuth credentials.json")
            self.b_guide.setToolTip("View the step-by-step Google Cloud setup guide")
            cid = client["client_id"]
            short_cid = f"{cid[:18]}…{cid[-22:]}" if len(cid) > 45 else cid
            self.mode_lbl.setText("Active Mode: Native Google API (credentials.json loaded)")
            self.detail_lbl.setText(
                f"Client ID: {short_cid}\n"
                "Click 'Sign In' in the top bar to connect your Google account. "
                "Signing out automatically clears credentials.json and your local script list."
            )
        else:
            self.b_load.setToolTip("Select your downloaded Google Cloud Desktop OAuth credentials.json")
            self.b_guide.setToolTip("View the step-by-step Google Cloud setup guide")
            self.mode_lbl.setText("Active Mode: Native Google API (Setup Required)")
            self.detail_lbl.setText(
                "No credentials.json loaded yet. Open 'Step-by-Step Guide' and load your free Google Cloud "
                "Desktop OAuth JSON, or simply click 'Sign In' on the main screen for guided setup."
            )

    def _open_guide(self):
        self._hide_all_previews()
        if self.app.is_child_modal_open(self):
            return
        dlg = SetupGuideDialog(self.app, host_parent=self)
        dlg.exec()
        self._refresh_status()

    def _open_ai_guide(self):
        self._hide_all_previews()
        if self.app.is_child_modal_open(self):
            return
        AiGuideUpdaterDialog(self.app, host_parent=self).exec()

    def _clear_all_app_data(self):
        self._hide_all_previews()
        if not ask_confirm(
            self.app,
            "Clear All App Data & Sign Out?",
            "Clear all saved data from this app and sign out?\n\n"
            "• Removes credentials.json, sign-in token, and clasp session\n"
            "• Removes saved & imported Apps Script project lists and cache\n"
            "• Removes saved Gemini AI key and cached setup guide\n\n"
            "Note: This clears data ONLY inside this app on your PC. "
            "Your Google Apps Script projects in Google Cloud will NOT be affected.",
            yes_text="Clear All & Sign Out",
            no_text="Cancel",
        ):
            return
        self.app.clear_all_app_data_and_sign_out()
        self.single_win_toggle.setChecked(bool(self.app.cache.get("single_window_mode", True)), emit=False)
        self._refresh_status()
        show_alert(
            self.app,
            "App Data Cleared",
            "All credentials, saved/imported project lists, and local cache have been cleared, "
            "and you have been signed out.\n\n"
            "Your Google Apps Script projects in Google Cloud were not touched.",
            kind="success",
        )

    def _load_json(self):
        self._hide_all_previews()
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Select Google Cloud Desktop OAuth credentials.json",
            str(Path.home() / "Downloads"),
            "JSON Files (*.json);;All Files (*.*)",
        )
        self.app.enforce_single_window_guard()
        QTimer.singleShot(0, self.app.enforce_single_window_guard)
        if not path:
            return
        try:
            raw = Path(path).read_text(encoding="utf-8", errors="replace")
            ok, msg = self.app.install_oauth_credentials_text(raw)
            if not ok:
                show_alert(self.app, "Invalid Credentials File", msg, kind="warn")
                return
            self._refresh_status()
            show_alert(
                self.app,
                "API Credentials Saved",
                "Your credentials.json file has been saved securely.\nClick 'Sign In' in the top bar to connect your Google account.",
                kind="success",
            )
        except Exception as e:
            show_alert(self.app, "Load Error", str(e), kind="warn")


class ScriptIdDialog(BaseModalDialog):
    def __init__(self, app: "ExporterWindow", initial_id: str = "", on_selected=None, host_parent: QWidget | None = None):
        super().__init__(app, "Enter Apps Script ID or URL", 560, 182, host_parent=host_parent)
        self.on_selected = on_selected
        t = self.t

        hint = QLabel("Paste Project Script ID or full script.google.com URL (project name is fetched automatically):")
        hint.setStyleSheet(f"color: {t['muted']}; font-size: 9pt;")
        hint.setWordWrap(True)
        self.body_layout.addWidget(hint)

        self.id_edit = QLineEdit(initial_id)
        self.id_edit.setPlaceholderText("e.g. 1aBcDeFgHiJkLmNoPqRs... or https://script.google.com/home/projects/...")
        apply_placeholder_palette(self.id_edit, t["placeholder"])
        self.id_edit.returnPressed.connect(self._confirm)
        self.body_layout.addWidget(self.id_edit)

        foot = QHBoxLayout()
        foot.setSpacing(8)
        btn_use = QPushButton("Use Project")
        btn_use.setObjectName("PrimaryBtn")
        btn_use.setIcon(make_icon("key", "#ffffff", 15))
        btn_use.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_use.clicked.connect(self._confirm)
        foot.addWidget(btn_use)

        btn_web = QPushButton("Open script.google.com")
        btn_web.setObjectName("SecondaryBtn")
        btn_web.setIcon(make_icon("globe", t["text"], 15))
        btn_web.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_web.clicked.connect(lambda: webbrowser.open("https://script.google.com/home/all"))
        foot.addWidget(btn_web)

        foot.addStretch(1)
        btn_cancel = QPushButton("Cancel")
        btn_cancel.setObjectName("SecondaryBtn")
        btn_cancel.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_cancel.clicked.connect(self.reject)
        foot.addWidget(btn_cancel)
        self.body_layout.addLayout(foot)

        QTimer.singleShot(50, lambda: (self.id_edit.setFocus(), self.id_edit.selectAll()))

    def _confirm(self):
        sid = extract_script_id(self.id_edit.text())
        if not sid:
            show_alert(self.app, "Missing Script ID", "Please paste a valid Apps Script ID or script.google.com URL.", kind="warn")
            return
        self.app.select_project_id(sid, "", save_to_history=True)
        cb = self.on_selected
        self.accept()
        if callable(cb):
            QTimer.singleShot(0, lambda: cb(sid))


class ImportDashboardDialog(BaseModalDialog):
    """Imports Google Sheets / Docs / Forms container-bound scripts via 3 simple steps."""
    def __init__(self, app: "ExporterWindow", host_parent: QWidget | None = None):
        super().__init__(
            app,
            "Import Bound Scripts (Google Sheets, Docs & Forms)",
            740,
            600,
            allow_min_max=True,
            host_parent=host_parent,
        )
        t = self.t
        is_dark = self.app.theme_name == "dark"

        intro = QLabel(
            "Google's API only lists Standalone scripts automatically. Follow these 3 quick steps to download "
            "and load all your Apps Scripts bound to Google Sheets, Docs, Forms, or Slides:"
        )
        intro.setStyleSheet(f"color: {t['muted']}; font-size: 8.7pt;")
        intro.setWordWrap(True)
        self.body_layout.addWidget(intro)

        # Scrollable 3-Step Colored Visual Flow Guide
        steps_card = RoundedCardWidget(radius=12)
        steps_card.apply_theme(t)
        sc_l = QVBoxLayout(steps_card)
        sc_l.setContentsMargins(8, 8, 8, 8)

        guide_scroll = QScrollArea()
        guide_scroll.setWidgetResizable(True)
        guide_inner = QWidget()
        gi_l = QVBoxLayout(guide_inner)
        gi_l.setContentsMargins(4, 4, 6, 4)
        gi_l.setSpacing(0)

        guide_steps = [
            (
                "01",
                "Open Your All Projects Page in Browser",
                "Loads your complete list of standalone and container-bound Apps Scripts.",
                [
                    "Click 'Open All Projects' below to open script.google.com/home/all.",
                    "Scroll down to the bottom of the page so every bound script finishes loading.",
                ],
                0,
            ),
            (
                "02",
                "Copy & Run Command in Browser Console (F12)",
                "Safely scans project names & IDs (read-only) and downloads apps-script-projects.json.",
                [
                    "Click 'Copy Command' below (the command copies instantly to your clipboard).",
                    "Switch to your browser tab, press F12, and open the 'Console' tab.",
                    "Press Ctrl+V and hit Enter to run it — apps-script-projects.json will download automatically.",
                    {
                        "text": (
                            "If your browser blocks Ctrl+V the first time, click the highlighted box below to copy "
                            "the unlock text, paste it in Console, and press Enter (then paste your command again). "
                            "If typing it shows an error, pasting is already enabled on your browser — just paste the main command directly."
                        ),
                        "copy_text": "allow pasting",
                        "copy_hint": "Click to Copy",
                    },
                ],
                1,
            ),
            (
                "03",
                "Load the Downloaded JSON File",
                "Adds all detected bound scripts safely under your signed-in Google account.",
                [
                    "Come back here and click 'Load File' below.",
                    "Select the downloaded apps-script-projects.json file from your Downloads folder.",
                ],
                2,
            ),
        ]

        for idx, (num, heading, purpose, bullets, col_idx) in enumerate(guide_steps):
            step_box = build_step_flow_card(
                step_num=num,
                title_text=heading,
                purpose_text=purpose,
                bullets=bullets,
                theme=t,
                is_dark=is_dark,
                color_idx=col_idx,
            )
            gi_l.addWidget(step_box)
            if idx < len(guide_steps) - 1:
                gi_l.addWidget(StepFlowArrow(t["muted"], height=16, bold=True))

        gi_l.addStretch(1)
        guide_scroll.setWidget(guide_inner)
        sc_l.addWidget(guide_scroll)
        self.body_layout.addWidget(steps_card, 1)

        # Clean 3-button footer: Open All Projects -> Copy Command -> Load File
        foot = QHBoxLayout()
        foot.setSpacing(8)
        b_open = QPushButton("Open All Projects")
        b_open.setObjectName("SecondaryBtn")
        b_open.setIcon(make_icon("globe", t["text"], 14))
        b_open.setCursor(Qt.CursorShape.PointingHandCursor)
        b_open.clicked.connect(lambda: webbrowser.open("https://script.google.com/home/all"))
        foot.addWidget(b_open)

        self.b_copy_cmd = QPushButton("Copy Command")
        self.b_copy_cmd.setObjectName("PrimaryBtn")
        self.b_copy_cmd.setIcon(make_icon("copy", "#ffffff", 14))
        self.b_copy_cmd.setToolTip("Copy the read-only browser Console command directly to clipboard")
        self.b_copy_cmd.setCursor(Qt.CursorShape.PointingHandCursor)
        self.b_copy_cmd.clicked.connect(self._copy_command)
        foot.addWidget(self.b_copy_cmd)

        foot.addStretch(1)
        b_file = QPushButton("Load File")
        b_file.setObjectName("SuccessBtn")
        b_file.setIcon(make_icon("import", "#ffffff", 14))
        b_file.setToolTip("Select the downloaded apps-script-projects.json file")
        b_file.setCursor(Qt.CursorShape.PointingHandCursor)
        b_file.clicked.connect(self._load_file)
        foot.addWidget(b_file)
        self.body_layout.addLayout(foot)

    def _copy_command(self):
        QApplication.clipboard().setText(DASHBOARD_EXTRACTOR_JS)
        self.b_copy_cmd.setText("Copied!")
        self.b_copy_cmd.setIcon(make_icon("check", "#ffffff", 14))
        QTimer.singleShot(
            1600,
            lambda: (
                self.b_copy_cmd.setText("Copy Command"),
                self.b_copy_cmd.setIcon(make_icon("copy", "#ffffff", 14)),
            ) if self.isVisible() else None,
        )

    def _handle_raw_import_text(self, raw_text: str):
        if looks_like_oauth_credentials_json(raw_text):
            if ask_confirm(
                self.app,
                "Google Cloud OAuth File Detected",
                "The file you selected is a Google Cloud credentials.json file, not a project list.\n\n"
                "Would you like to load it into Settings as your Google OAuth credentials instead?",
                yes_text="Load in Settings",
                no_text="Cancel",
            ):
                ok, msg = self.app.install_oauth_credentials_text(raw_text)
                if ok:
                    show_alert(
                        self.app,
                        "API Credentials Loaded",
                        "credentials.json has been saved in Settings.\nClick 'Sign In' in the top bar to connect your account.",
                        kind="success",
                    )
                    self.reject()
                else:
                    show_alert(self.app, "Invalid Credentials File", msg, kind="warn")
            return

        found = extract_scripts_from_text_or_html(raw_text)
        if not found:
            show_alert(
                self.app,
                "No Projects Found",
                "No valid Apps Script IDs or project entries were detected in this file.\n\n"
                "Tip: Click 'Open All Projects', scroll to the bottom, click 'Copy Command', run it in Console (F12), "
                "and load the downloaded apps-script-projects.json file.",
                kind="warn",
            )
            return

        added = self.app.bulk_save_scripts(found)
        show_alert(
            self.app,
            "Imported Successfully!",
            f"{len(found)} Apps Script projects detected ({added} new saved under your account).",
            kind="success",
        )
        self.accept()

    def _load_file(self):
        dl_dir = Path.home() / "Downloads"
        auto_json = dl_dir / "apps-script-projects.json"
        start_path = str(auto_json) if auto_json.exists() else str(dl_dir)

        path, _ = QFileDialog.getOpenFileName(
            self,
            "Select downloaded apps-script-projects.json",
            start_path,
            "Extracted JSON / HTML / Text (*.json *.html *.htm *.txt);;All Files (*.*)",
        )
        self.app.enforce_single_window_guard()
        QTimer.singleShot(0, self.app.enforce_single_window_guard)
        if not path:
            return
        try:
            content = Path(path).read_text(encoding="utf-8", errors="replace")
            self._handle_raw_import_text(content)
        except Exception as e:
            show_alert(self.app, "Read Failed", str(e), kind="warn")


class ProjectsDialog(BaseModalDialog):
    SORT_OPTIONS = ["Latest Updated", "Name (A → Z)", "Name (Z → A)", "Oldest First"]

    def __init__(self, app: "ExporterWindow"):
        super().__init__(
            app,
            "My Google Apps Script Projects",
            780,
            548,
            allow_min_max=True,
            standalone_window=True,
            host_parent=app,
        )
        self.projects: list[dict] = []
        self.filtered: list[dict] = []
        self.checked_ids: set[str] = set()
        self.checked_order: list[str] = []
        self._req_seq = 0
        self._id_panel_visible = False
        t = self.t

        top = QHBoxLayout()
        top.setSpacing(8)
        self.count_lbl = QLabel("Fetching your Apps Script projects...")
        self.count_lbl.setStyleSheet(f"color: {t['muted']}; font-size: 9pt; font-weight: 600;")
        top.addWidget(self.count_lbl, 1)

        btn_imp = QPushButton("Import Bound Scripts")
        btn_imp.setObjectName("SmallSecBtn")
        btn_imp.setIcon(make_icon("import", t["text"], 14))
        btn_imp.setToolTip("Import Apps Script projects attached to Google Sheets, Docs, Forms, or Slides")
        btn_imp.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_imp.clicked.connect(self._open_import)
        top.addWidget(btn_imp)

        btn_ref = QPushButton("Refresh")
        btn_ref.setObjectName("SmallSecBtn")
        btn_ref.setIcon(make_icon("refresh", t["text"], 14))
        btn_ref.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_ref.clicked.connect(self._load_projects)
        top.addWidget(btn_ref)
        self.body_layout.addLayout(top)

        # Clean toolbar: Always-visible full-width Search Bar + Sort dropdown + Show Project ID eye toggle
        filter_row = QHBoxLayout()
        filter_row.setSpacing(8)

        self.search_edit = QLineEdit()
        self.search_edit.setObjectName("SearchBox")
        self.search_edit.setPlaceholderText("Search projects...")
        self.search_edit.setFixedHeight(34)
        self.search_edit.setClearButtonEnabled(True)
        self.search_edit.addAction(
            make_icon("search", t["muted"], 14),
            QLineEdit.ActionPosition.LeadingPosition,
        )
        apply_placeholder_palette(self.search_edit, t["placeholder"])
        self.search_edit.textChanged.connect(self._render_list)
        filter_row.addWidget(self.search_edit, 1)

        saved_sort = self.app.cache.get("sort_order", "Latest Updated")
        if saved_sort not in self.SORT_OPTIONS:
            saved_sort = "Latest Updated"
        self.dd_sort = ModernDropdown(self.SORT_OPTIONS, saved_sort, width=148, height=34)
        self.dd_sort.apply_theme(t)
        self.dd_sort.changed.connect(self._on_sort_changed)
        filter_row.addWidget(self.dd_sort)

        self.btn_select_all = QPushButton("Select All")
        self.btn_select_all.setObjectName("SmallSecBtn")
        self.btn_select_all.setFixedHeight(34)
        self.btn_select_all.setIcon(make_icon("check", t["text"], 14))
        self.btn_select_all.setToolTip("Select or unselect all visible projects for batch export")
        self.btn_select_all.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_select_all.clicked.connect(self._toggle_select_all_visible)
        filter_row.addWidget(self.btn_select_all)

        self.btn_toggle_id = QPushButton("Show Project ID")
        self.btn_toggle_id.setObjectName("SmallSecBtn")
        self.btn_toggle_id.setFixedHeight(34)
        self.btn_toggle_id.setIcon(make_icon("eye", t["text"], 15))
        self.btn_toggle_id.setToolTip("Show or hide selected project's Script ID")
        self.btn_toggle_id.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_toggle_id.clicked.connect(self._toggle_id_panel)
        filter_row.addWidget(self.btn_toggle_id)
        self.body_layout.addLayout(filter_row)

        # Clear disclaimer banner shown when only Standalone scripts are present (before bound scripts are imported)
        self.bound_notice_card = QFrame()
        is_dark = self.app.theme_name == "dark"
        bn_bg = "#251f15" if is_dark else "#fffbeb"
        bn_bd = "#6b4f1d" if is_dark else "#fcd34d"
        bn_title_col = "#fbbf24" if is_dark else "#b45309"
        self.bound_notice_card.setStyleSheet(
            f"QFrame {{ background-color: {bn_bg}; border: 1px solid {bn_bd}; border-radius: 10px; }}"
        )
        bn_l = QHBoxLayout(self.bound_notice_card)
        bn_l.setContentsMargins(12, 8, 12, 8)
        bn_l.setSpacing(10)
        bn_ic = QLabel()
        bn_ic.setFixedSize(20, 20)
        bn_ic.setPixmap(make_icon("warn", t["warn"], 18).pixmap(18, 18))
        bn_ic.setStyleSheet("border: none; background: transparent;")
        bn_l.addWidget(bn_ic, 0, Qt.AlignmentFlag.AlignTop)

        bn_txt_col = QVBoxLayout()
        bn_txt_col.setSpacing(1)
        bn_title = QLabel("Only Standalone scripts are listed automatically")
        bn_title.setStyleSheet(f"font-size: 8.6pt; font-weight: 700; color: {bn_title_col}; border: none; background: transparent;")
        bn_sub = QLabel(
            "Apps Scripts bound to Google Sheets, Docs, or Forms are hidden by Google's API. "
            "Click 'Import Bound Scripts' above and follow the 3-step guide to add them here."
        )
        bn_sub.setWordWrap(True)
        bn_sub.setStyleSheet(f"font-size: 8.1pt; color: {t['muted']}; border: none; background: transparent;")
        bn_txt_col.addWidget(bn_title)
        bn_txt_col.addWidget(bn_sub)
        bn_l.addLayout(bn_txt_col, 1)
        self.bound_notice_card.setVisible(False)
        self.body_layout.addWidget(self.bound_notice_card)

        self.list_card = RoundedCardWidget(radius=12)
        self.list_card.apply_theme(t)
        card_l = QVBoxLayout(self.list_card)
        card_l.setContentsMargins(6, 6, 6, 6)

        self.list_widget = ProjectListWidget()
        self.list_widget.setMouseTracking(True)
        self.list_widget.setVerticalScrollMode(QListWidget.ScrollMode.ScrollPerPixel)
        self.delegate = ProjectListDelegate(
            t,
            is_dark=(self.app.theme_name == "dark"),
            checked_ids=self.checked_ids,
            parent=self.list_widget,
        )
        self.list_widget.setItemDelegate(self.delegate)
        self.list_widget.toggle_requested.connect(self._toggle_project_checked)
        self.list_widget.range_check_requested.connect(self._range_check_projects)
        self.list_widget.currentItemChanged.connect(lambda *_: (self._sync_id_panel(), self._sync_action_buttons()))
        self.list_widget.itemDoubleClicked.connect(lambda _: self._double_click_export_single())
        card_l.addWidget(self.list_widget)
        self.body_layout.addWidget(self.list_card, 1)

        # Collapsible Project ID reveal card (hidden by default for clean list)
        self.id_panel = RoundedCardWidget(radius=10)
        self.id_panel.apply_theme(t)
        idl = QHBoxLayout(self.id_panel)
        idl.setContentsMargins(12, 7, 10, 7)
        idl.setSpacing(8)
        id_cap = QLabel("Project ID:")
        id_cap.setStyleSheet(f"color: {t['muted']}; font-size: 8.6pt; font-weight: 700;")
        idl.addWidget(id_cap)
        self.id_view_edit = QLineEdit()
        self.id_view_edit.setReadOnly(True)
        self.id_view_edit.setPlaceholderText("Select a project to view its Script ID")
        apply_placeholder_palette(self.id_view_edit, t["placeholder"])
        self.id_view_edit.setFixedHeight(30)
        idl.addWidget(self.id_view_edit, 1)
        self.btn_copy_id = QPushButton("Copy ID")
        self.btn_copy_id.setObjectName("SmallSecBtn")
        self.btn_copy_id.setFixedHeight(30)
        self.btn_copy_id.setIcon(make_icon("copy", t["text"], 14))
        self.btn_copy_id.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_copy_id.clicked.connect(self._copy_selected_id)
        idl.addWidget(self.btn_copy_id)
        self.id_panel.setVisible(False)
        self.body_layout.addWidget(self.id_panel)

        self.diag_lbl = QLabel(
            "Tick checkboxes or Ctrl+Click multiple projects for batch export, or double-click a project for quick single export."
        )
        self.diag_lbl.setStyleSheet(f"color: {t['muted']}; font-size: 8.3pt;")
        self.diag_lbl.setWordWrap(True)
        self.body_layout.addWidget(self.diag_lbl)

        foot = QHBoxLayout()
        foot.setSpacing(8)
        self.btn_export_selected = QPushButton("Export Selected")
        self.btn_export_selected.setObjectName("PrimaryBtn")
        self.btn_export_selected.setIcon(make_icon("download", "#ffffff", 15))
        self.btn_export_selected.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_export_selected.clicked.connect(self._use_and_export)
        foot.addWidget(self.btn_export_selected)

        self.btn_clear = QPushButton("Clear")
        self.btn_clear.setObjectName("SecondaryBtn")
        self.btn_clear.setIcon(make_icon("clear", t["text"], 14))
        self.btn_clear.setToolTip(
            "Clear selected project from this app's local list only.\n"
            "Your Google Apps Script project in the cloud will not be deleted."
        )
        self.btn_clear.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_clear.clicked.connect(self._clear_selected_bookmark)
        self.btn_clear.setVisible(False)
        foot.addWidget(self.btn_clear)

        self.btn_clear_all = QPushButton("Clear All")
        self.btn_clear_all.setObjectName("SecondaryBtn")
        self.btn_clear_all.setIcon(make_icon("trash", t["warn"], 14))
        self.btn_clear_all.setToolTip(
            "Clear all saved / imported scripts from this app's local list.\n"
            "Standalone scripts from Drive remain, and you can Undo anytime."
        )
        self.btn_clear_all.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_clear_all.clicked.connect(self._clear_all_bookmarks)
        self.btn_clear_all.setVisible(False)
        foot.addWidget(self.btn_clear_all)

        self.btn_undo_clear = QPushButton("Undo")
        self.btn_undo_clear.setObjectName("SuccessBtn")
        self.btn_undo_clear.setIcon(make_icon("undo", "#ffffff", 14))
        self.btn_undo_clear.setToolTip("Restore the last cleared script(s) back into your list")
        self.btn_undo_clear.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_undo_clear.clicked.connect(self._undo_last_clear)
        self.btn_undo_clear.setVisible(False)
        foot.addWidget(self.btn_undo_clear)

        foot.addStretch(1)
        b_guide = QPushButton("API Guide")
        b_guide.setObjectName("SecondaryBtn")
        b_guide.setIcon(make_icon("guide", t["text"], 14))
        b_guide.setCursor(Qt.CursorShape.PointingHandCursor)
        b_guide.clicked.connect(self._open_guide)
        foot.addWidget(b_guide)
        self.body_layout.addLayout(foot)

        self._load_projects()

    def _on_sort_changed(self, sort_val: str):
        self.app.cache["sort_order"] = sort_val
        save_cache(self.app.cache)
        self._render_list()

    def _toggle_id_panel(self):
        self._id_panel_visible = not self._id_panel_visible
        self.id_panel.setVisible(self._id_panel_visible)
        if self._id_panel_visible:
            self.btn_toggle_id.setText("Hide Project ID")
            self.btn_toggle_id.setIcon(make_icon("eye_off", self.t["text"], 15))
            self._sync_id_panel()
        else:
            self.btn_toggle_id.setText("Show Project ID")
            self.btn_toggle_id.setIcon(make_icon("eye", self.t["text"], 15))

    def _sync_id_panel(self):
        if not self._id_panel_visible:
            return
        item = self.list_widget.currentItem()
        proj = item.data(Qt.ItemDataRole.UserRole) if item else None
        if isinstance(proj, dict) and proj.get("id"):
            self.id_view_edit.setText(proj["id"])
        else:
            self.id_view_edit.clear()

    def _copy_selected_id(self):
        sid = self.id_view_edit.text().strip()
        if not sid:
            return
        QApplication.clipboard().setText(sid)
        self.btn_copy_id.setText("Copied!")
        self.btn_copy_id.setIcon(make_icon("check", self.t["success"], 14))
        QTimer.singleShot(
            1200,
            lambda: (
                self.btn_copy_id.setText("Copy ID"),
                self.btn_copy_id.setIcon(make_icon("copy", self.t["text"], 14)),
            ) if self.isVisible() else None,
        )

    def _load_projects(self):
        self._req_seq += 1
        seq = self._req_seq
        self.count_lbl.setText("Fetching your Apps Script projects...")
        self.list_widget.clear()
        self._sync_id_panel()
        w = ListProjectsWorker(
            seq,
            self.app.signed_in_email,
            dict(self.app.cache.get("saved_scripts", {})),
        )
        self.app.track_thread(w)
        w.log_msg.connect(self.app.append_log)
        w.done.connect(self._on_projects_loaded)
        w.start()

    def _on_projects_loaded(self, seq: int, items: list, email: str, standalone_count: int, diag: str):
        if seq != self._req_seq:
            return
        if email and email != self.app.signed_in_email:
            self.app.set_active_email(email)

        self.projects = items
        saved_cnt = len(items) - standalone_count
        lbl = f"Found {len(items)} scripts ({standalone_count} standalone"
        if saved_cnt > 0:
            lbl += f", {saved_cnt} saved"
        lbl += ")"
        if email:
            lbl += f"  •  {email}"
        self.count_lbl.setText(lbl)
        self.bound_notice_card.setVisible(saved_cnt == 0)

        if diag:
            if diag == "DRIVE_API_DISABLED":
                self.diag_lbl.setStyleSheet(f"color: {self.t['muted']}; font-size: 8.3pt;")
                self.diag_lbl.setText(
                    "Optional: Enable Google Drive API in Google Cloud to auto-list standalone scripts, "
                    "or use 'Import Bound Scripts' for Sheets, Docs & Forms bound scripts."
                )
                if not getattr(self.app, "_drive_api_prompted", False):
                    self.app._drive_api_prompted = True
                    if ask_confirm(
                        self.app,
                        "Optional: Enable Google Drive API?",
                        "Your Google Cloud project does not have the Google Drive API enabled yet.\n\n"
                        "• If you want standalone scripts to auto-list here, click 'Open Drive API Page' and press Enable.\n"
                        "• Otherwise, click 'Skip' and use 'Import Bound Scripts' to import your projects without needing Drive API.",
                        yes_text="Open Drive API Page",
                        no_text="Skip",
                    ):
                        webbrowser.open("https://console.cloud.google.com/apis/library/drive.googleapis.com")
            elif diag.startswith("MISSING_SCOPE:"):
                self.diag_lbl.setStyleSheet(f"color: {self.t['warn']}; font-size: 8.5pt; font-weight: 600;")
                self.diag_lbl.setText(diag.replace("MISSING_SCOPE:", "").strip())
            else:
                self.diag_lbl.setStyleSheet(f"color: {self.t['muted']}; font-size: 8.3pt;")
                self.diag_lbl.setText(diag)
        else:
            self.diag_lbl.setStyleSheet(f"color: {self.t['muted']}; font-size: 8.3pt;")
            self.diag_lbl.setText("Tip: Tick checkboxes or Ctrl+Click multiple projects to batch export, or double-click any project.")

        self._render_list()

    def _sort_projects(self, items: list[dict]) -> list[dict]:
        order = self.dd_sort.value()
        if order == "Name (A → Z)":
            return sorted(items, key=lambda p: (str(p.get("name") or "").lower(), str(p.get("id") or "")))
        if order == "Name (Z → A)":
            return sorted(items, key=lambda p: (str(p.get("name") or "").lower(), str(p.get("id") or "")), reverse=True)
        if order == "Oldest First":
            return sorted(
                items,
                key=lambda p: (
                    0 if (p.get("modified") or p.get("saved_at")) else 1,
                    str(p.get("modified") or p.get("saved_at") or ""),
                    -int(p.get("_seq", 0)),
                ),
            )
        return sorted(
            items,
            key=lambda p: (
                1 if (p.get("modified") or p.get("saved_at")) else 0,
                str(p.get("modified") or p.get("saved_at") or ""),
                -int(p.get("_seq", 0)),
            ),
            reverse=True,
        )

    def _render_list(self):
        q = self.search_edit.text().strip().lower()
        matches = [
            p for p in self.projects
            if not q or q in p["name"].lower() or q in p["id"].lower()
        ]
        self.filtered = self._sort_projects(matches)
        self.list_widget.clear()
        for p in self.filtered:
            item = QListWidgetItem(p.get("name", ""))
            item.setData(Qt.ItemDataRole.UserRole, p)
            self.list_widget.addItem(item)
        if self.filtered:
            self.list_widget.setCurrentRow(0)
        self._sync_id_panel()
        self._sync_action_buttons()

    def _current_project(self) -> dict | None:
        item = self.list_widget.currentItem()
        if not item:
            show_alert(
                self.app,
                "No Project Selected",
                "Please select a project from the list, or click 'Import Bound Scripts' to add your Sheets/Docs bound scripts.",
                kind="warn",
            )
            return None
        return item.data(Qt.ItemDataRole.UserRole)

    def _open_guide(self):
        if self.app.is_child_modal_open(self):
            return
        SetupGuideDialog(self.app, host_parent=self).exec()

    def _open_import(self):
        if self.app.is_child_modal_open(self):
            return
        dlg = ImportDashboardDialog(self.app, host_parent=self)
        if dlg.exec():
            self._load_projects()

    def _undo_stack(self) -> list[list[dict]]:
        acct = self.app.signed_in_email or "_default"
        return self.app._cleared_scripts_stack.setdefault(acct, [])

    def _refresh_counts_banner(self):
        standalone_cnt = sum(1 for p in self.projects if p.get("source") == "Standalone")
        saved_cnt = len(self.projects) - standalone_cnt
        lbl = f"Found {len(self.projects)} scripts ({standalone_cnt} standalone"
        if saved_cnt > 0:
            lbl += f", {saved_cnt} saved"
        lbl += ")"
        if self.app.signed_in_email:
            lbl += f"  •  {self.app.signed_in_email}"
        self.count_lbl.setText(lbl)
        self.bound_notice_card.setVisible(saved_cnt == 0)

    def _sync_action_buttons(self):
        item = self.list_widget.currentItem()
        proj = item.data(Qt.ItemDataRole.UserRole) if item else None
        selected_clearable = isinstance(proj, dict) and proj.get("source") in ("Saved", "Imported")
        clearable_total = sum(1 for p in self.projects if p.get("source") in ("Saved", "Imported"))
        is_searching = bool(self.search_edit.text().strip())

        valid_ids = {p.get("id") for p in self.projects if p.get("id")}
        self.checked_ids.intersection_update(valid_ids)
        self.checked_order = [pid for pid in self.checked_order if pid in self.checked_ids]

        chk_cnt = len(self.checked_ids)
        if chk_cnt > 0:
            self.btn_export_selected.setText(f"Export Selected ({chk_cnt})")
        else:
            self.btn_export_selected.setText("Export Selected")

        vis_ids = [p.get("id") for p in self.filtered if p.get("id")]
        all_vis_checked = bool(vis_ids) and all(pid in self.checked_ids for pid in vis_ids)
        self.btn_select_all.setEnabled(bool(vis_ids))
        self.btn_select_all.setText("Unselect All" if all_vis_checked else "Select All")

        self.btn_clear.setVisible(selected_clearable)
        self.btn_clear_all.setVisible((not is_searching) and (clearable_total > 0))

        stack = self._undo_stack()
        if stack:
            last_cnt = len(stack[-1])
            self.btn_undo_clear.setText(f"Undo ({last_cnt})" if last_cnt > 1 else "Undo")
            self.btn_undo_clear.setToolTip(
                f"Restore the last cleared {last_cnt} script{'s' if last_cnt != 1 else ''} back into your list"
            )
            self.btn_undo_clear.setVisible(True)
        else:
            self.btn_undo_clear.setVisible(False)

    def _clear_selected_bookmark(self):
        proj = self._current_project()
        if not proj:
            return
        if proj.get("source") not in ("Saved", "Imported"):
            show_alert(
                self.app,
                "Cannot Clear",
                "Standalone scripts listed directly from Google Drive cannot be cleared from this local list.",
                kind="info",
            )
            return

        pid = proj["id"]
        pname = proj.get("name") or pid[:12]
        acct = self.app.signed_in_email or "_default"
        saved_list = self.app.cache.get("saved_scripts", {}).get(acct, [])
        removed_cache_entry = next((dict(x) for x in saved_list if x.get("id") == pid), None)
        if removed_cache_entry is None:
            removed_cache_entry = {
                "id": pid,
                "name": pname,
                "source": proj.get("source", "Saved"),
                "saved_at": proj.get("saved_at", ""),
            }
        self._undo_stack().append([removed_cache_entry])

        self.app.cache.setdefault("saved_scripts", {})[acct] = [
            x for x in saved_list if x.get("id") != pid
        ]
        last_entry = self.app.cache.get("last_project_by_email", {}).get(acct)
        if isinstance(last_entry, dict) and last_entry.get("id") == pid:
            self.app.cache["last_project_by_email"].pop(acct, None)
        save_cache(self.app.cache)

        if self.app.selected_script_id == pid:
            self.app.selected_script_id = ""
            self.app.selected_script_name = ""
            self.app._cached_script_id = ""
            self.app._cached_files = []
            self.app._refresh_selected_project_labels()

        self.projects = [p for p in self.projects if p.get("id") != pid]
        self._refresh_counts_banner()
        self.diag_lbl.setStyleSheet(f"color: {self.t['muted']}; font-size: 8.3pt;")
        self.diag_lbl.setText(
            f"Cleared '{pname}' from local list only (cloud project untouched). Click 'Undo' to restore it."
        )
        self._render_list()

    def _clear_all_bookmarks(self):
        clearable = [p for p in self.projects if p.get("source") in ("Saved", "Imported")]
        if not clearable:
            return

        cnt = len(clearable)
        if not ask_confirm(
            self.app,
            "Clear All Saved / Imported Scripts?",
            f"Remove all {cnt} saved / imported script{'s' if cnt != 1 else ''} from this app's local list?\n\n"
            "• Your Google Apps Script projects in Google Cloud will NOT be deleted.\n"
            "• Standalone scripts from Google Drive stay visible, and you can click 'Undo' to restore everything.",
            yes_text=f"Clear All ({cnt})",
            no_text="Cancel",
        ):
            return

        acct = self.app.signed_in_email or "_default"
        saved_list = self.app.cache.get("saved_scripts", {}).get(acct, [])
        clear_ids = {p["id"] for p in clearable}

        # Preserve full original saved entries in order so Undo restores exact names, sources & timestamps
        removed_batch = [dict(x) for x in saved_list if x.get("id") in clear_ids]
        recorded_ids = {x.get("id") for x in removed_batch}
        for p in clearable:
            if p["id"] not in recorded_ids:
                removed_batch.append({
                    "id": p["id"],
                    "name": p.get("name", f"Saved ({p['id'][:8]}…)"),
                    "source": p.get("source", "Saved"),
                    "saved_at": p.get("saved_at", ""),
                })
        if removed_batch:
            self._undo_stack().append(removed_batch)

        self.app.cache.setdefault("saved_scripts", {})[acct] = [
            x for x in saved_list if x.get("id") not in clear_ids
        ]
        last_entry = self.app.cache.get("last_project_by_email", {}).get(acct)
        if isinstance(last_entry, dict) and last_entry.get("id") in clear_ids:
            self.app.cache["last_project_by_email"].pop(acct, None)
        save_cache(self.app.cache)

        if self.app.selected_script_id in clear_ids:
            self.app.selected_script_id = ""
            self.app.selected_script_name = ""
            self.app._cached_script_id = ""
            self.app._cached_files = []
            self.app._refresh_selected_project_labels()

        self.projects = [p for p in self.projects if p.get("id") not in clear_ids]
        self._refresh_counts_banner()
        self.diag_lbl.setStyleSheet(f"color: {self.t['muted']}; font-size: 8.3pt;")
        self.diag_lbl.setText(
            f"Cleared all {len(removed_batch)} saved/imported script{'s' if len(removed_batch) != 1 else ''} from local list. "
            "Click 'Undo' anytime to restore them."
        )
        self._render_list()

    def _undo_last_clear(self):
        stack = self._undo_stack()
        if not stack:
            self._sync_action_buttons()
            return

        batch = stack.pop()
        acct = self.app.signed_in_email or "_default"
        saved_list = self.app.cache.setdefault("saved_scripts", {}).setdefault(acct, [])
        existing_cache_ids = {x.get("id") for x in saved_list}

        restored_entries: list[dict] = []
        for entry in reversed(batch):
            sid = entry.get("id")
            if sid and sid not in existing_cache_ids:
                saved_list.insert(0, dict(entry))
                existing_cache_ids.add(sid)
                restored_entries.append(entry)
        save_cache(self.app.cache)

        # Rebuild visible list keeping all current items + restored scripts cleanly
        existing_proj_ids = {p.get("id") for p in self.projects}
        base_seq = len(self.projects)
        for offset, entry in enumerate(batch):
            sid = entry.get("id")
            if sid and sid not in existing_proj_ids:
                existing_proj_ids.add(sid)
                self.projects.append({
                    "id": sid,
                    "name": entry.get("name", f"Saved ({sid[:8]}…)"),
                    "modified": "",
                    "saved_at": entry.get("saved_at", ""),
                    "_seq": base_seq + offset,
                    "source": entry.get("source", "Saved"),
                })

        self._refresh_counts_banner()
        restored_cnt = len(batch)
        self.diag_lbl.setStyleSheet(f"color: {self.t['success']}; font-size: 8.4pt; font-weight: 600;")
        self.diag_lbl.setText(
            f"Restored {restored_cnt} cleared script{'s' if restored_cnt != 1 else ''} back into your list."
        )
        self._render_list()

    def _toggle_project_checked(self, pid: str):
        if not pid:
            return
        if pid in self.checked_ids:
            self.checked_ids.discard(pid)
            self.checked_order = [x for x in self.checked_order if x != pid]
        else:
            self.checked_ids.add(pid)
            if pid not in self.checked_order:
                self.checked_order.append(pid)
        self.list_widget.viewport().update()
        self._sync_action_buttons()

    def _range_check_projects(self, start_row: int, end_row: int):
        lo, hi = min(start_row, end_row), max(start_row, end_row)
        for r in range(max(0, lo), min(len(self.filtered) - 1, hi) + 1):
            pid = str(self.filtered[r].get("id") or "")
            if pid and pid not in self.checked_ids:
                self.checked_ids.add(pid)
                self.checked_order.append(pid)
        self.list_widget.viewport().update()
        self._sync_action_buttons()

    def _toggle_select_all_visible(self):
        vis_ids = [str(p.get("id") or "") for p in self.filtered if p.get("id")]
        if not vis_ids:
            return
        all_checked = all(pid in self.checked_ids for pid in vis_ids)
        if all_checked:
            for pid in vis_ids:
                self.checked_ids.discard(pid)
            self.checked_order = [pid for pid in self.checked_order if pid in self.checked_ids]
        else:
            for pid in vis_ids:
                if pid not in self.checked_ids:
                    self.checked_ids.add(pid)
                    self.checked_order.append(pid)
        self.list_widget.viewport().update()
        self._sync_action_buttons()

    def _checked_projects_ordered(self) -> list[dict]:
        by_id = {str(p.get("id") or ""): p for p in self.projects if p.get("id")}
        ordered: list[dict] = []
        seen: set[str] = set()
        for pid in self.checked_order:
            if pid in self.checked_ids and pid in by_id and pid not in seen:
                ordered.append(by_id[pid])
                seen.add(pid)
        for p in self.projects:
            pid = str(p.get("id") or "")
            if pid in self.checked_ids and pid not in seen:
                ordered.append(p)
                seen.add(pid)
        return ordered

    def _double_click_export_single(self):
        proj = self._current_project()
        if not proj:
            return
        self.app.select_project_id(proj["id"], proj["name"])
        self.accept()
        QTimer.singleShot(0, self.app.open_export_dialog)

    def _use_and_export(self):
        checked_projects = self._checked_projects_ordered()
        if len(checked_projects) >= 2:
            self.accept()
            QTimer.singleShot(0, lambda projs=checked_projects: self.app.open_batch_export_dialog(projs))
            return
        if len(checked_projects) == 1:
            proj = checked_projects[0]
            self.app.select_project_id(proj["id"], proj["name"])
            self.accept()
            QTimer.singleShot(0, self.app.open_export_dialog)
            return
        proj = self._current_project()
        if not proj:
            return
        self.app.select_project_id(proj["id"], proj["name"])
        self.accept()
        QTimer.singleShot(0, self.app.open_export_dialog)


class FileSplitDialog(BaseModalDialog):
    SPLIT_OPTIONS = ["Single", "2 parts", "3 parts", "5 parts", "10 parts", "Custom"]
    FORMAT_OPTIONS = list(EXPORT_FORMAT_PRESETS)

    def __init__(
        self,
        app: "ExporterWindow",
        script_id: str,
        project_name: str,
        files: list[tuple[str, str]],
        existing_rules: dict,
    ):
        short_title = (project_name or "Project").strip()
        if len(short_title) > 36:
            short_title = short_title[:35] + "…"
        super().__init__(app, f"Export Project — {short_title}  ({len(files)} files)", 835, 575)
        self.script_id = script_id
        self.files = files
        self.rows_ui = []
        self._syncing_formats = False
        t = self.t

        # Unified Export Options Card (Output: Folder only / ZIP only with icons, Format: Original default + icons)
        opts_card = RoundedCardWidget(radius=11)
        opts_card.apply_theme(t)
        ol = QHBoxLayout(opts_card)
        ol.setContentsMargins(14, 10, 14, 10)
        ol.setSpacing(10)

        out_ic = QLabel()
        out_ic.setFixedSize(16, 16)
        out_ic.setPixmap(make_icon("download", t["prog_fill"], 15).pixmap(15, 15))
        ol.addWidget(out_ic)

        lbl_out = QLabel("Output:")
        lbl_out.setStyleSheet(f"color: {t['muted']}; font-size: 8.8pt; font-weight: 700;")
        ol.addWidget(lbl_out)

        self.mode_group = QButtonGroup(self)
        self.radios = {}
        saved_mode = self.app.cache.get("export_mode", "folder")
        if saved_mode not in ("folder", "zip"):
            saved_mode = "folder"
        output_defs = [
            ("Folder only", "folder", "folder", t["warn"]),
            ("ZIP only", "zip", "zip", t["prog_fill"]),
        ]
        for label, val, ic_name, ic_col in output_defs:
            rb = QRadioButton(label)
            rb.setIcon(make_icon(ic_name, ic_col, 15))
            rb.setIconSize(QSize(15, 15))
            rb.setCursor(Qt.CursorShape.PointingHandCursor)
            self.mode_group.addButton(rb)
            self.radios[val] = rb
            ol.addWidget(rb)
        self.radios[saved_mode].setChecked(True)

        ol.addSpacing(14)
        fmt_ic = QLabel()
        fmt_ic.setFixedSize(16, 16)
        fmt_ic.setPixmap(make_icon("file_code", t["prog_fill"], 15).pixmap(15, 15))
        ol.addWidget(fmt_ic)

        lbl_fmt = QLabel("Format:")
        lbl_fmt.setStyleSheet(f"color: {t['muted']}; font-size: 8.8pt; font-weight: 700;")
        ol.addWidget(lbl_fmt)

        # Always default to Original (.js/.html/.json) when opening Export Project
        saved_fmt = self.FORMAT_OPTIONS[0]
        fmt_icons = {
            "Original (.js/.html/.json)": make_icon("file_code", "#38bdf8", 15),
            "All as .txt": make_icon("file_txt", "#34d399", 15),
            "JS -> .txt (keep HTML/JSON)": make_icon("file_mix", "#fbbf24", 15),
            "HTML -> .txt (keep JS/JSON)": make_icon("file_mix", "#a78bfa", 15),
            "JSON -> .txt (keep JS/HTML)": make_icon("file_mix", "#f472b6", 15),
            "JS & HTML -> .txt (keep JSON)": make_icon("file_txt", "#22d3ee", 15),
            "JS & JSON -> .txt (keep HTML)": make_icon("file_txt", "#fb923c", 15),
            "Custom": make_icon("sparkle", "#60a5fa", 15),
        }
        self.dd_ext = ModernDropdown(
            self.FORMAT_OPTIONS,
            saved_fmt,
            width=250,
            height=32,
            item_icons=fmt_icons,
        )
        self.dd_ext.apply_theme(t)
        self.dd_ext.changed.connect(self._on_top_format_changed)
        ol.addWidget(self.dd_ext)
        ol.addStretch(1)
        self.body_layout.addWidget(opts_card)

        top = QHBoxLayout()
        info = QLabel("Select files to include, choose per-file split options, or customize each file's export format:")
        info.setStyleSheet(f"color: {t['muted']}; font-size: 8.8pt;")
        top.addWidget(info, 1)
        b_rst = QPushButton("Reset All Single")
        b_rst.setObjectName("SmallSecBtn")
        b_rst.setCursor(Qt.CursorShape.PointingHandCursor)
        b_rst.clicked.connect(self._reset_all_single)
        top.addWidget(b_rst)
        self.body_layout.addLayout(top)

        hdr = QWidget()
        hl = QHBoxLayout(hdr)
        hl.setContentsMargins(14, 2, 18, 2)
        hl.setSpacing(10)
        for txt, w, al in [
            ("Export", 46, Qt.AlignmentFlag.AlignCenter),
            ("File Name", 268, Qt.AlignmentFlag.AlignLeft),
            ("Lines", 68, Qt.AlignmentFlag.AlignRight),
            ("Split Option", 160, Qt.AlignmentFlag.AlignLeft),
            ("Format", 96, Qt.AlignmentFlag.AlignLeft),
        ]:
            lb = QLabel(txt)
            lb.setFixedWidth(w)
            lb.setAlignment(al | Qt.AlignmentFlag.AlignVCenter)
            lb.setStyleSheet(f"color: {t['muted']}; font-size: 8.5pt; font-weight: 700;")
            hl.addWidget(lb)
        hl.addStretch(1)
        self.body_layout.addWidget(hdr)

        list_card = RoundedCardWidget(radius=12)
        list_card.apply_theme(t)
        card_l = QVBoxLayout(list_card)
        card_l.setContentsMargins(6, 6, 6, 6)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        inner = QWidget()
        inner_l = QVBoxLayout(inner)
        inner_l.setContentsMargins(2, 2, 4, 2)
        inner_l.setSpacing(4)

        for idx, (fname, content) in enumerate(self.files):
            row = QFrame()
            row_bg = t["row_alt"] if idx % 2 == 1 else "transparent"
            row.setStyleSheet(f"QFrame {{ background-color: {row_bg}; border-radius: 8px; }}")
            rl = QHBoxLayout(row)
            rl.setContentsMargins(10, 6, 10, 6)
            rl.setSpacing(10)

            orig_ext = Path(fname).suffix.lower() or ".js"
            is_js = orig_ext in (".js", ".gs")
            line_count = len(content.splitlines())
            rule = existing_rules.get(fname, {"include": True, "parts": 1})

            cb_wrap = QWidget()
            cb_wrap.setFixedWidth(46)
            cb_wrap.setStyleSheet("background: transparent;")
            cbl = QHBoxLayout(cb_wrap)
            cbl.setContentsMargins(0, 0, 0, 0)
            cbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            cb = StatusCheckBox(checked=bool(rule.get("include", True)), size=22)
            cb.apply_theme(t)
            cbl.addWidget(cb)
            rl.addWidget(cb_wrap)

            fn_lbl = QLabel(fname)
            fn_lbl.setFixedWidth(268)
            fn_lbl.setToolTip(fname)
            fn_lbl.setStyleSheet(f"font-family: Consolas; font-size: 9.2pt; color: {t['text']}; background: transparent;")
            rl.addWidget(fn_lbl)

            ln_col = t["warn"] if line_count >= 1000 else t["muted"]
            ln_wt = "700" if line_count >= 1000 else "400"
            ln_lbl = QLabel(f"{line_count:,}")
            ln_lbl.setFixedWidth(68)
            ln_lbl.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            ln_lbl.setStyleSheet(f"font-family: Consolas; font-size: 9pt; color: {ln_col}; font-weight: {ln_wt}; background: transparent;")
            rl.addWidget(ln_lbl)

            # Fixed-width Split Option slot so Format dropdowns align cleanly across JS and non-JS files
            split_slot = QWidget()
            split_slot.setFixedWidth(160)
            split_slot.setStyleSheet("background: transparent;")
            sl = QHBoxLayout(split_slot)
            sl.setContentsMargins(0, 0, 0, 0)
            sl.setSpacing(6)

            dd = None
            cust_edit = None
            if is_js:
                parts_val = int(rule.get("parts", 1))
                preset_map = {1: "Single", 2: "2 parts", 3: "3 parts", 5: "5 parts", 10: "10 parts"}
                init_label = preset_map.get(parts_val, "Custom")
                dd = ModernDropdown(self.SPLIT_OPTIONS, init_label, width=96, height=30)
                dd.apply_theme(t)
                sl.addWidget(dd)

                cust_edit = QLineEdit(str(parts_val if init_label == "Custom" else 4))
                cust_edit.setFixedSize(52, 30)
                cust_edit.setAlignment(Qt.AlignmentFlag.AlignCenter)
                cust_edit.setVisible(init_label == "Custom")
                dd.changed.connect(lambda val, e=cust_edit: e.setVisible(val == "Custom"))
                sl.addWidget(cust_edit)
                sl.addStretch(1)
            else:
                non_js = QLabel("No split (non-JS)")
                non_js.setStyleSheet(f"color: {t['muted']}; font-size: 8.4pt; background: transparent;")
                sl.addWidget(non_js)
                sl.addStretch(1)
            rl.addWidget(split_slot)

            # Per-file Format dropdown (defaults to top Format preset; individual edit switches top Format to 'Custom')
            fmt_options = [".txt"] if orig_ext == ".txt" else [orig_ext, ".txt"]
            saved_row_ext = str(rule.get("ext") or "").strip().lower()
            if saved_row_ext in fmt_options:
                init_ext = saved_row_ext
            else:
                init_ext = resolve_preset_ext(orig_ext, saved_fmt)
                if init_ext not in fmt_options:
                    init_ext = fmt_options[0]

            row_fmt_icons = {
                ext_opt: make_icon(
                    "file_txt" if ext_opt == ".txt" else "file_code",
                    "#34d399" if ext_opt == ".txt" else "#38bdf8",
                    14,
                )
                for ext_opt in fmt_options
            }
            fmt_dd = ModernDropdown(fmt_options, init_ext, width=96, height=30, item_icons=row_fmt_icons)
            fmt_dd.apply_theme(t)
            fmt_dd.changed.connect(self._on_row_format_changed)
            rl.addWidget(fmt_dd)

            self.rows_ui.append({
                "filename": fname,
                "orig_ext": orig_ext,
                "is_js": is_js,
                "cb": cb,
                "dd": dd,
                "cust": cust_edit,
                "fmt_dd": fmt_dd,
            })

            rl.addStretch(1)
            inner_l.addWidget(row)

        inner_l.addStretch(1)
        scroll.setWidget(inner)
        card_l.addWidget(scroll)
        self.body_layout.addWidget(list_card, 1)

        foot = QHBoxLayout()
        foot.setSpacing(8)
        b_exp = QPushButton("Export Files")
        b_exp.setObjectName("PrimaryBtn")
        b_exp.setIcon(make_icon("download", "#ffffff", 15))
        b_exp.setCursor(Qt.CursorShape.PointingHandCursor)
        b_exp.clicked.connect(self._export_now)
        foot.addWidget(b_exp)

        foot.addStretch(1)
        b_cancel = QPushButton("Cancel")
        b_cancel.setObjectName("SecondaryBtn")
        b_cancel.setCursor(Qt.CursorShape.PointingHandCursor)
        b_cancel.clicked.connect(self.reject)
        foot.addWidget(b_cancel)
        self.body_layout.addLayout(foot)

        # Ensure top Format box accurately reflects restored per-file choices (or 'Custom')
        self._sync_top_format_from_rows(preferred=saved_fmt)

    def _selected_mode(self) -> str:
        return "zip" if self.radios["zip"].isChecked() else "folder"

    def _on_top_format_changed(self, preset: str):
        if self._syncing_formats:
            return
        self._syncing_formats = True
        try:
            for r in self.rows_ui:
                target_ext = resolve_preset_ext(r["orig_ext"], preset)
                if target_ext in r["fmt_dd"].values:
                    r["fmt_dd"].set_value(target_ext, emit=False)
        finally:
            self._syncing_formats = False

    def _on_row_format_changed(self, _new_ext: str):
        if self._syncing_formats:
            return
        self._sync_top_format_from_rows(preferred=self.dd_ext.value())

    def _sync_top_format_from_rows(self, preferred: str = ""):
        pairs = [(r["orig_ext"], r["fmt_dd"].value()) for r in self.rows_ui]
        matched = detect_matching_format_preset(pairs, preferred_preset=preferred)
        self._syncing_formats = True
        try:
            self.dd_ext.set_value(matched, emit=False, allow_unlisted=True)
        finally:
            self._syncing_formats = False

    def _reset_all_single(self):
        for r in self.rows_ui:
            r["cb"].setChecked(True)
            if r["is_js"] and r["dd"] is not None:
                r["dd"].set_value("Single", emit=True)

    def _collect_rules(self) -> dict:
        rules = {}
        for r in self.rows_ui:
            parts = 1
            if r["is_js"] and r["dd"] is not None:
                ch = r["dd"].value()
                if ch == "Single":
                    parts = 1
                elif ch == "Custom":
                    try:
                        parts = max(1, int(r["cust"].text().strip()))
                    except ValueError:
                        parts = 1
                else:
                    parts = int(ch.split()[0])
            rules[r["filename"]] = {
                "include": r["cb"].isChecked(),
                "parts": parts,
                "ext": r["fmt_dd"].value(),
            }
        return rules

    def _export_now(self):
        rules = self._collect_rules()
        if not any(r.get("include") for r in rules.values()):
            show_alert(self.app, "No Files Selected", "Please select at least one file to export.", kind="warn")
            return
        mode = self._selected_mode()
        ext_mode = self.dd_ext.value()
        self.app.cache["export_mode"] = mode
        if ext_mode in self.FORMAT_OPTIONS:
            self.app.cache["export_format"] = ext_mode
        save_cache(self.app.cache)
        self.app.set_per_file_rules(self.script_id, self.files, rules)
        self.accept()
        self.app.start_export(mode=mode, ext_mode=ext_mode, use_cached=True)


class BatchExportDialog(BaseModalDialog):
    """Multi-project batch export configurator: pick Folder/ZIP, click each project to customize files, formats & splits."""
    SPLIT_OPTIONS = ["Single", "2 parts", "3 parts", "5 parts", "10 parts", "Custom"]
    FORMAT_OPTIONS = list(EXPORT_FORMAT_PRESETS)

    def __init__(self, app: "ExporterWindow", loaded_projects: list[dict]):
        super().__init__(
            app,
            f"Batch Export Projects  ({len(loaded_projects)} selected)",
            980,
            630,
            allow_min_max=True,
        )
        self.t = self.app.theme
        self.is_dark = self.app.theme_name == "dark"
        t = self.t

        self.projects_data: list[dict] = []
        self.project_states: dict[str, dict] = {}
        self.project_nav_ui: dict[str, dict] = {}
        self.active_pid: str = ""
        self.active_rows_ui: list[dict] = []
        self._syncing_formats = False

        self.fmt_icons = {
            "Original (.js/.html/.json)": make_icon("file_code", "#38bdf8", 15),
            "All as .txt": make_icon("file_txt", "#34d399", 15),
            "JS -> .txt (keep HTML/JSON)": make_icon("file_mix", "#fbbf24", 15),
            "HTML -> .txt (keep JS/JSON)": make_icon("file_mix", "#a78bfa", 15),
            "JSON -> .txt (keep JS/HTML)": make_icon("file_mix", "#f472b6", 15),
            "JS & HTML -> .txt (keep JSON)": make_icon("file_txt", "#22d3ee", 15),
            "JS & JSON -> .txt (keep HTML)": make_icon("file_txt", "#fb923c", 15),
            "Custom": make_icon("sparkle", "#60a5fa", 15),
        }

        default_preset = self.FORMAT_OPTIONS[0]
        for proj in loaded_projects:
            pid = str(proj.get("id") or "")
            pname = str(proj.get("name") or f"Apps Script {pid[:8]}")
            files = list(proj.get("files") or [])
            err = str(proj.get("error") or "")
            self.projects_data.append({"id": pid, "name": pname, "files": files, "error": err})

            existing = self.app._per_file_rules.get(pid, {})
            rules: dict[str, dict] = {}
            for fname, _content in files:
                orig_ext = Path(fname).suffix.lower() or ".js"
                fmt_options = [".txt"] if orig_ext == ".txt" else [orig_ext, ".txt"]
                prev = existing.get(fname, {})
                saved_ext = str(prev.get("ext") or "").strip().lower()
                init_ext = saved_ext if saved_ext in fmt_options else resolve_preset_ext(orig_ext, default_preset)
                if init_ext not in fmt_options:
                    init_ext = fmt_options[0]
                rules[fname] = {
                    "include": bool(prev.get("include", True)),
                    "parts": max(1, int(prev.get("parts", 1))),
                    "ext": init_ext,
                }
            pairs = [((Path(fn).suffix.lower() or ".js"), rules[fn]["ext"]) for fn, _ in files]
            matched_preset = detect_matching_format_preset(pairs, preferred_preset=default_preset)
            self.project_states[pid] = {
                "include_project": bool(files) and not err,
                "ext_mode": matched_preset,
                "rules": rules,
            }

        # Top Bar: Global Output Mode (Folder per project / Single combined ZIP) + Quick Apply Format to All
        opts_card = RoundedCardWidget(radius=11)
        opts_card.apply_theme(t)
        ol = QHBoxLayout(opts_card)
        ol.setContentsMargins(14, 10, 14, 10)
        ol.setSpacing(10)

        out_ic = QLabel()
        out_ic.setFixedSize(16, 16)
        out_ic.setPixmap(make_icon("download", t["prog_fill"], 15).pixmap(15, 15))
        ol.addWidget(out_ic)

        lbl_out = QLabel("Output:")
        lbl_out.setStyleSheet(f"color: {t['muted']}; font-size: 8.8pt; font-weight: 700;")
        ol.addWidget(lbl_out)

        self.mode_group = QButtonGroup(self)
        self.radios = {}
        saved_mode = self.app.cache.get("export_mode", "folder")
        if saved_mode not in ("folder", "zip"):
            saved_mode = "folder"
        output_defs = [
            ("Folder per project", "folder", "folder", t["warn"], "Creates a separate named folder for each project in Save Directory"),
            ("Single combined ZIP", "zip", "zip", t["prog_fill"], "Creates one ZIP archive containing each project inside its own named folder"),
        ]
        for label, val, ic_name, ic_col, tip in output_defs:
            rb = QRadioButton(label)
            rb.setIcon(make_icon(ic_name, ic_col, 15))
            rb.setIconSize(QSize(15, 15))
            rb.setToolTip(tip)
            rb.setCursor(Qt.CursorShape.PointingHandCursor)
            self.mode_group.addButton(rb)
            self.radios[val] = rb
            ol.addWidget(rb)
        self.radios[saved_mode].setChecked(True)

        ol.addStretch(1)

        lbl_all_fmt = QLabel("All Projects Format:")
        lbl_all_fmt.setStyleSheet(f"color: {t['muted']}; font-size: 8.5pt; font-weight: 700;")
        ol.addWidget(lbl_all_fmt)

        self.dd_global_fmt = ModernDropdown(
            self.FORMAT_OPTIONS,
            default_preset,
            width=222,
            height=32,
            item_icons=self.fmt_icons,
        )
        self.dd_global_fmt.apply_theme(t)
        ol.addWidget(self.dd_global_fmt)

        b_apply_all = QPushButton("Apply to All")
        b_apply_all.setObjectName("SmallSecBtn")
        b_apply_all.setFixedHeight(32)
        b_apply_all.setToolTip("Apply the selected format preset to every project in this batch")
        b_apply_all.setCursor(Qt.CursorShape.PointingHandCursor)
        b_apply_all.clicked.connect(self._apply_format_to_all_projects)
        ol.addWidget(b_apply_all)

        self.body_layout.addWidget(opts_card)

        # Two-Pane Master-Detail Area
        split_row = QHBoxLayout()
        split_row.setSpacing(12)

        # LEFT PANE: Selected Projects Navigation List
        left_card = RoundedCardWidget(radius=12)
        left_card.apply_theme(t)
        left_card.setFixedWidth(275)
        ll = QVBoxLayout(left_card)
        ll.setContentsMargins(10, 10, 10, 10)
        ll.setSpacing(8)

        lhdr = QLabel(f"Projects ({len(self.projects_data)})")
        lhdr.setStyleSheet(f"color: {t['muted']}; font-size: 8.6pt; font-weight: 700;")
        ll.addWidget(lhdr)

        left_scroll = QScrollArea()
        left_scroll.setWidgetResizable(True)
        left_inner = QWidget()
        left_inner_l = QVBoxLayout(left_inner)
        left_inner_l.setContentsMargins(0, 0, 2, 0)
        left_inner_l.setSpacing(6)

        nav_name_fm = QFontMetrics(QFont("Segoe UI", 9, QFont.Weight.Bold))
        for proj in self.projects_data:
            pid = proj["id"]
            pname = proj["name"]
            err = proj["error"]
            st = self.project_states[pid]

            pbox = QFrame()
            pbox.setObjectName("BatchProjNav")
            pbox.setCursor(Qt.CursorShape.PointingHandCursor)
            pbl = QHBoxLayout(pbox)
            pbl.setContentsMargins(9, 8, 9, 8)
            pbl.setSpacing(8)

            cb = StatusCheckBox(checked=st["include_project"], size=20)
            cb.apply_theme(t)
            if err or not proj["files"]:
                cb.setEnabled(False)
            cb.toggled.connect(lambda val, p_id=pid: self._on_project_included_toggled(p_id, val))
            pbl.addWidget(cb, 0, Qt.AlignmentFlag.AlignTop)

            text_col = QVBoxLayout()
            text_col.setContentsMargins(0, 0, 0, 0)
            text_col.setSpacing(2)

            elided_nm = nav_name_fm.elidedText(pname, Qt.TextElideMode.ElideRight, 198)
            name_lbl = QLabel(elided_nm)
            name_lbl.setToolTip(pname)
            name_lbl.setStyleSheet(f"font-size: 9pt; font-weight: 700; color: {t['text']}; background: transparent;")
            text_col.addWidget(name_lbl)

            sub_lbl = QLabel()
            sub_lbl.setStyleSheet(f"font-size: 7.9pt; color: {t['muted']}; background: transparent;")
            text_col.addWidget(sub_lbl)
            pbl.addLayout(text_col, 1)

            pbox.mousePressEvent = lambda ev, p_id=pid: (
                self._select_active_project(p_id) if ev.button() == Qt.MouseButton.LeftButton else None
            )
            left_inner_l.addWidget(pbox)
            self.project_nav_ui[pid] = {
                "frame": pbox,
                "cb": cb,
                "name_lbl": name_lbl,
                "sub_lbl": sub_lbl,
            }

        left_inner_l.addStretch(1)
        left_scroll.setWidget(left_inner)
        ll.addWidget(left_scroll, 1)
        split_row.addWidget(left_card)

        # RIGHT PANE: Active Project Files, Format & Split Configuration
        right_card = RoundedCardWidget(radius=12)
        right_card.apply_theme(t)
        rl_main = QVBoxLayout(right_card)
        rl_main.setContentsMargins(12, 10, 12, 10)
        rl_main.setSpacing(8)

        rtop = QHBoxLayout()
        rtop.setSpacing(8)
        self.active_proj_title = QLabel("Project Files")
        self.active_proj_title.setStyleSheet(f"font-size: 9.8pt; font-weight: 700; color: {t['text']};")
        rtop.addWidget(self.active_proj_title, 1)

        lbl_pfmt = QLabel("Project Format:")
        lbl_pfmt.setStyleSheet(f"color: {t['muted']}; font-size: 8.4pt; font-weight: 700;")
        rtop.addWidget(lbl_pfmt)

        self.dd_proj_fmt = ModernDropdown(
            self.FORMAT_OPTIONS,
            default_preset,
            width=218,
            height=30,
            item_icons=self.fmt_icons,
        )
        self.dd_proj_fmt.apply_theme(t)
        self.dd_proj_fmt.changed.connect(self._on_active_proj_format_changed)
        rtop.addWidget(self.dd_proj_fmt)

        self.btn_reset_single = QPushButton("Reset Single")
        self.btn_reset_single.setObjectName("SmallSecBtn")
        self.btn_reset_single.setFixedHeight(30)
        self.btn_reset_single.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_reset_single.clicked.connect(self._reset_active_project_single)
        rtop.addWidget(self.btn_reset_single)
        rl_main.addLayout(rtop)

        hdr = QWidget()
        hl = QHBoxLayout(hdr)
        hl.setContentsMargins(8, 2, 12, 2)
        hl.setSpacing(8)
        for txt, w, al in [
            ("Export", 44, Qt.AlignmentFlag.AlignCenter),
            ("File Name", 220, Qt.AlignmentFlag.AlignLeft),
            ("Lines", 60, Qt.AlignmentFlag.AlignRight),
            ("Split Option", 150, Qt.AlignmentFlag.AlignLeft),
            ("Format", 92, Qt.AlignmentFlag.AlignLeft),
        ]:
            lb = QLabel(txt)
            lb.setFixedWidth(w)
            lb.setAlignment(al | Qt.AlignmentFlag.AlignVCenter)
            lb.setStyleSheet(f"color: {t['muted']}; font-size: 8.3pt; font-weight: 700;")
            hl.addWidget(lb)
        hl.addStretch(1)
        rl_main.addWidget(hdr)

        self.files_scroll = QScrollArea()
        self.files_scroll.setWidgetResizable(True)
        rl_main.addWidget(self.files_scroll, 1)

        split_row.addWidget(right_card, 1)
        self.body_layout.addLayout(split_row, 1)

        # Footer Row
        foot = QHBoxLayout()
        foot.setSpacing(10)
        self.btn_export_all = QPushButton("Export All Projects")
        self.btn_export_all.setObjectName("PrimaryBtn")
        self.btn_export_all.setIcon(make_icon("download", "#ffffff", 15))
        self.btn_export_all.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_export_all.clicked.connect(self._export_batch_now)
        foot.addWidget(self.btn_export_all)

        self.summary_lbl = QLabel()
        self.summary_lbl.setStyleSheet(f"color: {t['muted']}; font-size: 8.6pt; font-weight: 600;")
        foot.addWidget(self.summary_lbl, 1)

        b_cancel = QPushButton("Cancel")
        b_cancel.setObjectName("SecondaryBtn")
        b_cancel.setCursor(Qt.CursorShape.PointingHandCursor)
        b_cancel.clicked.connect(self.reject)
        foot.addWidget(b_cancel)
        self.body_layout.addLayout(foot)

        for proj in self.projects_data:
            self._update_nav_item_visual(proj["id"])
        if self.projects_data:
            first_valid = next((p["id"] for p in self.projects_data if p["files"]), self.projects_data[0]["id"])
            self._select_active_project(first_valid)
        self._update_footer_summary()

    def _get_proj_meta(self, pid: str) -> dict | None:
        return next((p for p in self.projects_data if p["id"] == pid), None)

    def _save_active_project_ui_to_state(self):
        if not self.active_pid or self.active_pid not in self.project_states:
            return
        st = self.project_states[self.active_pid]
        if not self.active_rows_ui:
            return
        rules: dict[str, dict] = {}
        pairs: list[tuple[str, str]] = []
        for r in self.active_rows_ui:
            parts = 1
            if r["is_js"] and r["dd"] is not None:
                ch = r["dd"].value()
                if ch == "Single":
                    parts = 1
                elif ch == "Custom":
                    try:
                        parts = max(1, int(r["cust"].text().strip()))
                    except ValueError:
                        parts = 1
                else:
                    parts = int(ch.split()[0])
            chosen_ext = r["fmt_dd"].value()
            rules[r["filename"]] = {
                "include": r["cb"].isChecked(),
                "parts": parts,
                "ext": chosen_ext,
            }
            pairs.append((r["orig_ext"], chosen_ext))
        st["rules"] = rules
        st["ext_mode"] = detect_matching_format_preset(pairs, preferred_preset=self.dd_proj_fmt.value())

    def _select_active_project(self, pid: str):
        if self.active_pid == pid:
            return
        self._save_active_project_ui_to_state()
        prev_pid = self.active_pid
        self.active_pid = pid
        if prev_pid:
            self._update_nav_item_visual(prev_pid)
        self._render_active_project_files()
        self._update_nav_item_visual(pid)
        self._update_footer_summary()

    def _render_active_project_files(self):
        t = self.t
        self.active_rows_ui = []
        proj = self._get_proj_meta(self.active_pid)
        if not proj:
            return
        st = self.project_states[self.active_pid]
        files = proj["files"]
        err = proj["error"]

        short_nm = proj["name"]
        if len(short_nm) > 34:
            short_nm = short_nm[:33] + "…"
        self.active_proj_title.setText(f"{short_nm}  ({len(files)} files)")

        self._syncing_formats = True
        try:
            self.dd_proj_fmt.set_value(st["ext_mode"], emit=False, allow_unlisted=True)
        finally:
            self._syncing_formats = False

        has_files = bool(files) and not err
        self.dd_proj_fmt.setEnabled(has_files)
        self.btn_reset_single.setEnabled(has_files)

        inner = QWidget()
        inner_l = QVBoxLayout(inner)
        inner_l.setContentsMargins(2, 2, 4, 2)
        inner_l.setSpacing(4)

        if err or not files:
            err_lbl = QLabel(f"Could not load files for this project:\n{err or 'No files found.'}")
            err_lbl.setWordWrap(True)
            err_lbl.setStyleSheet(f"color: {t['warn']}; font-size: 9pt; padding: 14px;")
            inner_l.addWidget(err_lbl)
            inner_l.addStretch(1)
            self.files_scroll.setWidget(inner)
            return

        rules = st["rules"]
        for idx, (fname, content) in enumerate(files):
            row = QFrame()
            row_bg = t["row_alt"] if idx % 2 == 1 else "transparent"
            row.setStyleSheet(f"QFrame {{ background-color: {row_bg}; border-radius: 8px; }}")
            rl = QHBoxLayout(row)
            rl.setContentsMargins(8, 6, 8, 6)
            rl.setSpacing(8)

            orig_ext = Path(fname).suffix.lower() or ".js"
            is_js = orig_ext in (".js", ".gs")
            line_count = len(content.splitlines())
            rule = rules.get(fname, {"include": True, "parts": 1, "ext": orig_ext})

            cb_wrap = QWidget()
            cb_wrap.setFixedWidth(44)
            cb_wrap.setStyleSheet("background: transparent;")
            cbl = QHBoxLayout(cb_wrap)
            cbl.setContentsMargins(0, 0, 0, 0)
            cbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            cb = StatusCheckBox(checked=bool(rule.get("include", True)), size=21)
            cb.apply_theme(t)
            cb.toggled.connect(lambda _v: self._on_active_row_edited())
            cbl.addWidget(cb)
            rl.addWidget(cb_wrap)

            fn_lbl = QLabel(fname)
            fn_lbl.setFixedWidth(220)
            fn_lbl.setToolTip(fname)
            fn_lbl.setStyleSheet(f"font-family: Consolas; font-size: 9pt; color: {t['text']}; background: transparent;")
            rl.addWidget(fn_lbl)

            ln_col = t["warn"] if line_count >= 1000 else t["muted"]
            ln_wt = "700" if line_count >= 1000 else "400"
            ln_lbl = QLabel(f"{line_count:,}")
            ln_lbl.setFixedWidth(60)
            ln_lbl.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            ln_lbl.setStyleSheet(f"font-family: Consolas; font-size: 8.8pt; color: {ln_col}; font-weight: {ln_wt}; background: transparent;")
            rl.addWidget(ln_lbl)

            split_slot = QWidget()
            split_slot.setFixedWidth(150)
            split_slot.setStyleSheet("background: transparent;")
            sl = QHBoxLayout(split_slot)
            sl.setContentsMargins(0, 0, 0, 0)
            sl.setSpacing(5)

            dd = None
            cust_edit = None
            if is_js:
                parts_val = int(rule.get("parts", 1))
                preset_map = {1: "Single", 2: "2 parts", 3: "3 parts", 5: "5 parts", 10: "10 parts"}
                init_label = preset_map.get(parts_val, "Custom")
                dd = ModernDropdown(self.SPLIT_OPTIONS, init_label, width=92, height=29)
                dd.apply_theme(t)
                sl.addWidget(dd)

                cust_edit = QLineEdit(str(parts_val if init_label == "Custom" else 4))
                cust_edit.setFixedSize(48, 29)
                cust_edit.setAlignment(Qt.AlignmentFlag.AlignCenter)
                cust_edit.setVisible(init_label == "Custom")
                dd.changed.connect(lambda val, e=cust_edit: (e.setVisible(val == "Custom"), self._on_active_row_edited()))
                cust_edit.textChanged.connect(lambda _t: self._on_active_row_edited())
                sl.addWidget(cust_edit)
                sl.addStretch(1)
            else:
                non_js = QLabel("No split (non-JS)")
                non_js.setStyleSheet(f"color: {t['muted']}; font-size: 8.2pt; background: transparent;")
                sl.addWidget(non_js)
                sl.addStretch(1)
            rl.addWidget(split_slot)

            fmt_options = [".txt"] if orig_ext == ".txt" else [orig_ext, ".txt"]
            init_ext = str(rule.get("ext") or orig_ext).strip().lower()
            if init_ext not in fmt_options:
                init_ext = fmt_options[0]

            row_fmt_icons = {
                ext_opt: make_icon(
                    "file_txt" if ext_opt == ".txt" else "file_code",
                    "#34d399" if ext_opt == ".txt" else "#38bdf8",
                    14,
                )
                for ext_opt in fmt_options
            }
            fmt_dd = ModernDropdown(fmt_options, init_ext, width=92, height=29, item_icons=row_fmt_icons)
            fmt_dd.apply_theme(t)
            fmt_dd.changed.connect(self._on_active_row_format_changed)
            rl.addWidget(fmt_dd)

            self.active_rows_ui.append({
                "filename": fname,
                "orig_ext": orig_ext,
                "is_js": is_js,
                "cb": cb,
                "dd": dd,
                "cust": cust_edit,
                "fmt_dd": fmt_dd,
            })

            rl.addStretch(1)
            inner_l.addWidget(row)

        inner_l.addStretch(1)
        self.files_scroll.setWidget(inner)

    def _on_active_row_edited(self):
        self._save_active_project_ui_to_state()
        self._update_nav_item_visual(self.active_pid)
        self._update_footer_summary()

    def _on_active_proj_format_changed(self, preset: str):
        if self._syncing_formats:
            return
        self._syncing_formats = True
        try:
            for r in self.active_rows_ui:
                target_ext = resolve_preset_ext(r["orig_ext"], preset)
                if target_ext in r["fmt_dd"].values:
                    r["fmt_dd"].set_value(target_ext, emit=False)
        finally:
            self._syncing_formats = False
        self._save_active_project_ui_to_state()
        self._update_nav_item_visual(self.active_pid)
        self._update_footer_summary()

    def _on_active_row_format_changed(self, _new_ext: str):
        if self._syncing_formats:
            return
        pairs = [(r["orig_ext"], r["fmt_dd"].value()) for r in self.active_rows_ui]
        matched = detect_matching_format_preset(pairs, preferred_preset=self.dd_proj_fmt.value())
        self._syncing_formats = True
        try:
            self.dd_proj_fmt.set_value(matched, emit=False, allow_unlisted=True)
        finally:
            self._syncing_formats = False
        self._save_active_project_ui_to_state()
        self._update_nav_item_visual(self.active_pid)
        self._update_footer_summary()

    def _reset_active_project_single(self):
        for r in self.active_rows_ui:
            r["cb"].setChecked(True)
            if r["is_js"] and r["dd"] is not None:
                r["dd"].set_value("Single", emit=True)
        self._save_active_project_ui_to_state()
        self._update_nav_item_visual(self.active_pid)
        self._update_footer_summary()

    def _apply_format_to_all_projects(self):
        preset = self.dd_global_fmt.value()
        self._save_active_project_ui_to_state()
        for proj in self.projects_data:
            pid = proj["id"]
            st = self.project_states[pid]
            for fname, _content in proj["files"]:
                orig_ext = Path(fname).suffix.lower() or ".js"
                fmt_options = [".txt"] if orig_ext == ".txt" else [orig_ext, ".txt"]
                target_ext = resolve_preset_ext(orig_ext, preset)
                if target_ext not in fmt_options:
                    target_ext = fmt_options[0]
                if fname in st["rules"]:
                    st["rules"][fname]["ext"] = target_ext
            st["ext_mode"] = preset
            self._update_nav_item_visual(pid)

        self._syncing_formats = True
        try:
            self.dd_proj_fmt.set_value(preset, emit=False, allow_unlisted=True)
            for r in self.active_rows_ui:
                target_ext = resolve_preset_ext(r["orig_ext"], preset)
                if target_ext in r["fmt_dd"].values:
                    r["fmt_dd"].set_value(target_ext, emit=False)
        finally:
            self._syncing_formats = False
        self._update_footer_summary()

    def _on_project_included_toggled(self, pid: str, checked: bool):
        if pid in self.project_states:
            self.project_states[pid]["include_project"] = bool(checked)
            self._update_nav_item_visual(pid)
            self._update_footer_summary()

    def _short_format_tag(self, ext_mode: str) -> str:
        short_map = {
            "Original (.js/.html/.json)": "Original",
            "All as .txt": "All .txt",
            "JS -> .txt (keep HTML/JSON)": "JS→.txt",
            "HTML -> .txt (keep JS/JSON)": "HTML→.txt",
            "JSON -> .txt (keep JS/HTML)": "JSON→.txt",
            "JS & HTML -> .txt (keep JSON)": "JS+HTML→.txt",
            "JS & JSON -> .txt (keep HTML)": "JS+JSON→.txt",
        }
        return short_map.get(ext_mode, ext_mode)

    def _update_nav_item_visual(self, pid: str):
        ui = self.project_nav_ui.get(pid)
        proj = self._get_proj_meta(pid)
        st = self.project_states.get(pid)
        if not ui or not proj or not st:
            return
        t = self.t
        is_active = pid == self.active_pid
        is_inc = st["include_project"]

        if is_active:
            bg = "#1e3a6e" if self.is_dark else "#dbeafe"
            bd = t["accent"]
            bw = "1.5px"
        elif not is_inc:
            bg = "transparent"
            bd = t["border"]
            bw = "1px"
        else:
            bg = t["row_alt"]
            bd = t["border"]
            bw = "1px"

        ui["frame"].setStyleSheet(
            f"QFrame#BatchProjNav {{ background-color: {bg}; border: {bw} solid {bd}; border-radius: 9px; }}"
        )

        if proj["error"] or not proj["files"]:
            ui["sub_lbl"].setText("Load failed (skipped)")
            ui["sub_lbl"].setStyleSheet(f"font-size: 7.9pt; color: {t['warn']}; background: transparent;")
        else:
            tot = len(proj["files"])
            inc_files = sum(1 for r in st["rules"].values() if r.get("include", True))
            splits = sum(1 for r in st["rules"].values() if r.get("include", True) and int(r.get("parts", 1)) > 1)
            fmt_tag = self._short_format_tag(st["ext_mode"])
            sub = f"{inc_files}/{tot} files • {fmt_tag}"
            if splits > 0:
                sub += f" • {splits} split"
            if not is_inc:
                sub = "Excluded from batch"
            ui["sub_lbl"].setText(sub)
            ui["sub_lbl"].setStyleSheet(
                f"font-size: 7.9pt; color: {t['prog_fill'] if is_active else t['muted']}; background: transparent;"
            )

    def _update_footer_summary(self):
        inc_projects = 0
        inc_files_total = 0
        for proj in self.projects_data:
            pid = proj["id"]
            st = self.project_states[pid]
            if st["include_project"] and proj["files"] and not proj["error"]:
                cnt = sum(1 for r in st["rules"].values() if r.get("include", True))
                if cnt > 0:
                    inc_projects += 1
                    inc_files_total += cnt

        self.btn_export_all.setText(f"Export All ({inc_projects} Projects)" if inc_projects != 1 else "Export 1 Project")
        self.btn_export_all.setEnabled(inc_projects > 0)
        self.summary_lbl.setText(
            f"Ready: {inc_projects} project{'s' if inc_projects != 1 else ''} • {inc_files_total} file{'s' if inc_files_total != 1 else ''} selected"
        )

    def _selected_mode(self) -> str:
        return "zip" if self.radios["zip"].isChecked() else "folder"

    def _export_batch_now(self):
        self._save_active_project_ui_to_state()
        jobs: list[dict] = []
        for proj in self.projects_data:
            pid = proj["id"]
            st = self.project_states[pid]
            if not st["include_project"] or proj["error"] or not proj["files"]:
                continue
            if not any(r.get("include", True) for r in st["rules"].values()):
                continue
            self.app._per_file_rules[pid] = dict(st["rules"])
            jobs.append({
                "id": pid,
                "name": proj["name"],
                "files": proj["files"],
                "rules": dict(st["rules"]),
                "ext_mode": st["ext_mode"],
            })

        if not jobs:
            show_alert(
                self.app,
                "Nothing Selected",
                "Please include at least one project with at least one selected file to export.",
                kind="warn",
            )
            return

        mode = self._selected_mode()
        self.app.cache["export_mode"] = mode
        save_cache(self.app.cache)
        self.accept()
        self.app.start_batch_export(mode=mode, project_jobs=jobs)


# ---------------- Main Application Window ----------------

class _SingleWindowEventGuard(QObject):
    """Application-level event guard that prevents suppressed windows from leaking during Single Window Mode."""
    def __init__(self, app_win: "ExporterWindow"):
        super().__init__(app_win)
        self.app_win = app_win

    def eventFilter(self, obj, event):
        etype = event.type()
        if etype == QEvent.Type.ApplicationActivate:
            if self.app_win.has_active_single_window_modal():
                QTimer.singleShot(0, self.app_win.enforce_single_window_guard)
                QTimer.singleShot(40, self.app_win.enforce_single_window_guard)
            return False

        if etype in (
            QEvent.Type.Show,
            QEvent.Type.ShowToParent,
            QEvent.Type.WindowActivate,
            QEvent.Type.WindowStateChange,
            QEvent.Type.Expose,
        ):
            if isinstance(obj, QWidget) and self.app_win.is_window_suppressed(obj):
                self.app_win._suppress_window(obj)
                QTimer.singleShot(0, self.app_win.enforce_single_window_guard)
                return etype in (QEvent.Type.Show, QEvent.Type.ShowToParent)
        return False


class ExporterWindow(QWidget):
    APP_WIDTH = 780
    EDGE_MARGIN = 8

    def __init__(self):
        super().__init__()
        self.setWindowTitle(APP_NAME)
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.Window)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setMinimumWidth(780)
        self.setMouseTracking(True)

        self.cache = load_cache()
        self.theme_name = self.cache.get("theme", "dark")
        if self.theme_name not in THEMES:
            self.theme_name = "dark"
        self.theme = THEMES[self.theme_name]

        self.logged_in = False
        self.signed_in_email = ""
        self.selected_script_id = ""
        self.selected_script_name = ""

        self._console_visible = False
        self._is_maximized = False
        self._prev_geo = None
        self._drag_offset: QPoint | None = None

        self._cached_script_id = ""
        self._cached_files: list[tuple[str, str]] = []
        self._per_file_rules: dict[str, dict] = {}
        self._cleared_scripts_stack: dict[str, list[list[dict]]] = {}
        self._active_threads: list[QThread] = []
        self._current_op_worker: QThread | None = None
        self._auth_busy = False
        self._single_window_hide_depth = 0
        self._modal_stack: list[BaseModalDialog] = []
        self._drive_api_prompted = False

        self._single_win_guard_timer = QTimer(self)
        self._single_win_guard_timer.setInterval(120)
        self._single_win_guard_timer.timeout.connect(self.enforce_single_window_guard)

        self._single_win_event_guard = _SingleWindowEventGuard(self)
        qapp = QApplication.instance()
        if qapp is not None:
            qapp.installEventFilter(self._single_win_event_guard)

        self._build_ui()
        self.apply_theme(self.theme_name)
        self._fit_window_height(center=True)

        w = SessionCheckWorker(self.cache.get("last_email", ""))
        self.track_thread(w)
        w.done.connect(self._on_session_checked)
        w.start()

    # ---------------- Centralized Single-Window Stack Manager ----------------

    def has_active_single_window_modal(self) -> bool:
        return bool(self.cache.get("single_window_mode", True)) and bool(self._modal_stack)

    def is_child_modal_open(self, parent_dlg: BaseModalDialog) -> bool:
        return bool(self._modal_stack and self._modal_stack[-1] is not parent_dlg)

    def is_window_suppressed(self, w: QWidget) -> bool:
        if not self.has_active_single_window_modal():
            return False
        top = self._modal_stack[-1]
        if w is self:
            return True
        if isinstance(w, BaseModalDialog):
            if w is top or isinstance(w, (ThemedMessageDialog, GoogleSignInNoticeDialog)):
                return False
            return True
        return False

    def _suppress_window(self, w: QWidget):
        """Hides a background window cleanly with zero 1-frame flash (Opacity 0 + Qt hide + Win32 SW_HIDE)."""
        try:
            if w.windowOpacity() != 0.0:
                w.setWindowOpacity(0.0)
            if w.isVisible():
                w.hide()
            if os.name == "nt" and w.testAttribute(Qt.WidgetAttribute.WA_WState_Created):
                hwnd = int(w.winId() or 0)
                if hwnd and ctypes.windll.user32.IsWindowVisible(hwnd):
                    ctypes.windll.user32.ShowWindow(hwnd, 0)  # SW_HIDE
        except Exception:
            pass

    def _restore_window(self, w: QWidget, focus: bool = True):
        """Restores full opacity and visibility when a window becomes active again."""
        try:
            if w.windowOpacity() != 1.0:
                w.setWindowOpacity(1.0)
            if not w.isVisible():
                w.show()
            if os.name == "nt" and w.testAttribute(Qt.WidgetAttribute.WA_WState_Created):
                hwnd = int(w.winId() or 0)
                if hwnd and not ctypes.windll.user32.IsWindowVisible(hwnd):
                    ctypes.windll.user32.ShowWindow(hwnd, 5)  # SW_SHOW
            if focus:
                w.raise_()
                w.activateWindow()
                _win32_activate_hwnd(int(w.winId()))
        except Exception:
            pass

    def _update_single_win_timer(self):
        if self.has_active_single_window_modal():
            if not self._single_win_guard_timer.isActive():
                self._single_win_guard_timer.start()
        else:
            if self._single_win_guard_timer.isActive():
                self._single_win_guard_timer.stop()

    def push_modal_window(self, dlg: BaseModalDialog):
        if dlg not in self._modal_stack:
            self._modal_stack.append(dlg)
        self._single_window_hide_depth = len(self._modal_stack)
        self.sync_single_window_visibility(focus_top=False, top_entering=True)

    def pop_modal_window(self, dlg: BaseModalDialog):
        # Hide the closing modal FIRST so it never overlaps the restored lower/main window
        self._suppress_window(dlg)
        self._modal_stack = [w for w in self._modal_stack if w is not dlg]
        self._single_window_hide_depth = len(self._modal_stack)
        self.sync_single_window_visibility(focus_top=True, top_entering=False)
        QTimer.singleShot(0, self.enforce_single_window_guard)
        QTimer.singleShot(80, self.enforce_single_window_guard)

    def enforce_single_window_guard(self):
        """Continuously guarantees ONLY the active modal window (plus small alerts) is visible in Single Window Mode."""
        self._update_single_win_timer()
        if not self.has_active_single_window_modal():
            return
        top = self._modal_stack[-1]
        self._suppress_window(self)
        for lower in self._modal_stack[:-1]:
            if lower is not top:
                self._suppress_window(lower)
        # Also suppress any stray/duplicate top-level BaseModalDialog widgets not at the top of the stack
        for w in QApplication.topLevelWidgets():
            if w is top or w is self:
                continue
            if isinstance(w, BaseModalDialog) and not isinstance(w, (ThemedMessageDialog, GoogleSignInNoticeDialog)):
                self._suppress_window(w)
        if top.windowOpacity() != 1.0:
            top.setWindowOpacity(1.0)

    def sync_single_window_visibility(self, focus_top: bool = True, top_entering: bool = False):
        qapp = QApplication.instance()
        single_on = bool(self.cache.get("single_window_mode", True))
        self._update_single_win_timer()

        if not self._modal_stack:
            self._restore_window(self, focus=focus_top)
            if qapp is not None:
                qapp.setQuitOnLastWindowClosed(True)
            return

        top = self._modal_stack[-1]
        if single_on:
            if qapp is not None:
                qapp.setQuitOnLastWindowClosed(False)
            self._suppress_window(self)
            for lower in self._modal_stack[:-1]:
                if lower is not top:
                    self._suppress_window(lower)
            for w in QApplication.topLevelWidgets():
                if w is top or w is self:
                    continue
                if isinstance(w, BaseModalDialog) and not isinstance(w, (ThemedMessageDialog, GoogleSignInNoticeDialog)):
                    self._suppress_window(w)
            if top.windowOpacity() != 1.0:
                top.setWindowOpacity(1.0)
            if not top_entering:
                self._restore_window(top, focus=focus_top)
            if qapp is not None:
                qapp.processEvents(QEventLoop.ProcessEventsFlag.ExcludeUserInputEvents)
        else:
            if qapp is not None:
                qapp.setQuitOnLastWindowClosed(True)
            self._restore_window(self, focus=False)
            for lower in self._modal_stack[:-1]:
                self._restore_window(lower, focus=False)
            if not top_entering:
                self._restore_window(top, focus=focus_top)
            elif focus_top:
                top.raise_()
                top.activateWindow()
                _win32_activate_hwnd(int(top.winId()))

    def showEvent(self, event):
        super().showEvent(event)
        if self.has_active_single_window_modal():
            self._suppress_window(self)
            top = self._modal_stack[-1]
            QTimer.singleShot(0, self.enforce_single_window_guard)
            QTimer.singleShot(10, lambda t=top: (t.raise_(), t.activateWindow()) if t.isVisible() else None)

    def track_thread(self, thread: QThread):
        self._active_threads.append(thread)
        thread.finished.connect(lambda: self._cleanup_thread(thread))

    def _cleanup_thread(self, thread: QThread):
        if thread in self._active_threads:
            self._active_threads.remove(thread)
        thread.deleteLater()

    def stop_active_operations(self):
        """Requests immediate cancellation of any active Sign-In, Sign-Out, Load, or Export operation."""
        cancelled_any = False
        for th in list(self._active_threads):
            if hasattr(th, "request_cancel"):
                try:
                    th.request_cancel()
                    cancelled_any = True
                except Exception:
                    pass
        if cancelled_any:
            self.btn_stop.setEnabled(False)
            self.set_progress(0, "Stopping operation...")
            self.prog_bar.setBusy(True)

    def _begin_operation(self, worker: QThread, status: str, pct: int = 10, busy: bool = True):
        self._current_op_worker = worker
        self.btn_stop.setEnabled(True)
        self.btn_stop.setVisible(True)
        self.set_progress(pct, status)
        self.prog_bar.setBusy(busy)

    def _end_operation(self, worker: QThread | None = None):
        if worker is None or self._current_op_worker is worker:
            self._current_op_worker = None
            self.prog_bar.setBusy(False)
            self.btn_stop.setVisible(False)
            self.btn_stop.setEnabled(True)

    def closeEvent(self, event):
        try:
            self._single_win_guard_timer.stop()
        except Exception:
            pass
        qapp = QApplication.instance()
        if qapp is not None:
            try:
                qapp.removeEventFilter(self._single_win_event_guard)
            except Exception:
                pass
            qapp.setQuitOnLastWindowClosed(True)
        self.stop_active_operations()
        for th in list(self._active_threads):
            try:
                if th.isRunning():
                    th.wait(500)
            except Exception:
                pass
        # Safety watchdog: guarantees the Python process & hidden console never linger on shutdown
        def _force_exit_watchdog():
            finalize_console_cleanup()
            os._exit(0)

        watchdog = threading.Timer(1.2, _force_exit_watchdog)
        watchdog.daemon = True
        watchdog.start()
        super().closeEvent(event)
        QApplication.quit()

    def install_oauth_credentials_text(self, raw_text: str) -> tuple[bool, str]:
        cleaned, err = validate_oauth_client_json(raw_text)
        if err or not cleaned:
            return False, err or "Invalid JSON"
        get_oauth_client_file().write_text(json.dumps(cleaned, indent=2), encoding="utf-8")
        get_oauth_token_file().unlink(missing_ok=True)
        self.cache["use_clasp_mode"] = False
        save_cache(self.cache)
        self.on_auth_mode_changed()
        return True, ""

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        self.win_frame = SoftWindowFrame(self)
        self.win_frame.setMouseTracking(True)
        root.addWidget(self.win_frame)

        shell_l = QVBoxLayout(self.win_frame.shell)
        shell_l.setContentsMargins(0, 0, 0, 0)
        shell_l.setSpacing(0)

        self.title_bar = TitleBarHeader(self.win_frame.shell)
        tb = QHBoxLayout(self.title_bar)
        tb.setContentsMargins(14, 0, 14, 0)
        tb.setSpacing(8)

        self.title_logo_lbl = QLabel()
        self.title_logo_lbl.setFixedSize(22, 22)
        self.title_logo_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        logo_pm = load_app_icon_pixmap(22)
        if not logo_pm.isNull():
            self.title_logo_lbl.setPixmap(logo_pm)
            tb.addWidget(self.title_logo_lbl, 0, Qt.AlignmentFlag.AlignVCenter)
        else:
            self.title_logo_lbl.setVisible(False)

        self.title_lbl = QLabel(APP_NAME)
        self.title_lbl.setStyleSheet("font-size: 10pt; font-weight: 700;")
        tb.addWidget(self.title_lbl)

        self.email_lbl = QLabel("")
        self.email_lbl.setStyleSheet("font-size: 8.5pt;")
        tb.addWidget(self.email_lbl)
        tb.addStretch(1)

        self.btn_about = QPushButton("About")
        self.btn_about.setObjectName("TopPillBtn")
        self.btn_about.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_about.setToolTip(f"About {APP_NAME} {APP_VERSION} & developer info")
        self.btn_about.clicked.connect(self.handle_about)
        tb.addWidget(self.btn_about)

        self.btn_api_setup = QPushButton("Settings")
        self.btn_api_setup.setObjectName("TopPillBtn")
        self.btn_api_setup.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_api_setup.setToolTip("Single Window Mode, Google Cloud OAuth credentials.json & Step-by-Step Guide")
        self.btn_api_setup.clicked.connect(self.handle_settings)
        tb.addWidget(self.btn_api_setup)

        self.btn_auth = QPushButton("Sign In")
        self.btn_auth.setObjectName("AuthBtn")
        self.btn_auth.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_auth.clicked.connect(self.toggle_auth)
        tb.addWidget(self.btn_auth)

        self.theme_btn = ThemeToggleButton()
        self.theme_btn.clicked.connect(self.toggle_theme)
        tb.addWidget(self.theme_btn)

        dots_wrap = QHBoxLayout()
        dots_wrap.setSpacing(7)
        self.dot_min = TrafficDot("#22c55e", "min", 19)
        self.dot_max = TrafficDot("#f59e0b", "max", 19)
        self.dot_cls = TrafficDot("#ef4444", "close", 19)
        self.dot_min.clicked.connect(self.showMinimized)
        self.dot_max.clicked.connect(self.toggle_maximize)
        self.dot_cls.clicked.connect(self.close)
        dots_wrap.addWidget(self.dot_min)
        dots_wrap.addWidget(self.dot_max)
        dots_wrap.addWidget(self.dot_cls)
        tb.addLayout(dots_wrap)

        self.title_bar.installEventFilter(self)
        shell_l.addWidget(self.title_bar)

        body = QWidget(self.win_frame.shell)
        self.body_layout = QVBoxLayout(body)
        self.body_layout.setContentsMargins(18, 14, 18, 16)
        self.body_layout.setSpacing(12)
        shell_l.addWidget(body, 1)

        self.proj_card = RoundedCardWidget(radius=12)
        pl = QHBoxLayout(self.proj_card)
        pl.setContentsMargins(14, 11, 14, 11)
        pl.setSpacing(10)

        self.btn_my_scripts = QPushButton("My Scripts")
        self.btn_my_scripts.setObjectName("PrimaryBtn")
        self.btn_my_scripts.setFixedHeight(36)
        self.btn_my_scripts.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_my_scripts.clicked.connect(self.handle_my_scripts)
        pl.addWidget(self.btn_my_scripts)

        self.btn_script_id = QPushButton("Script ID")
        self.btn_script_id.setObjectName("SecondaryBtn")
        self.btn_script_id.setFixedHeight(36)
        self.btn_script_id.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_script_id.clicked.connect(self.handle_script_id)
        pl.addWidget(self.btn_script_id)

        info_col = QVBoxLayout()
        info_col.setSpacing(2)
        self.active_title_lbl = QLabel()
        self.active_title_lbl.setStyleSheet("font-size: 9.6pt; font-weight: 700;")
        self.active_id_lbl = QLabel()
        self.active_id_lbl.setStyleSheet("font-family: Consolas; font-size: 8.3pt;")
        info_col.addWidget(self.active_title_lbl)
        info_col.addWidget(self.active_id_lbl)
        pl.addLayout(info_col, 1)
        self.body_layout.addWidget(self.proj_card)

        dir_group = QVBoxLayout()
        dir_group.setSpacing(5)
        self.lbl_dir = QLabel("Save Directory  (auto-creates folder / ZIP with project name)")
        self.lbl_dir.setStyleSheet("font-size: 8.8pt; font-weight: 700;")
        dir_group.addWidget(self.lbl_dir)

        dir_row = QHBoxLayout()
        dir_row.setSpacing(10)
        self.dir_edit = QLineEdit(self.cache.get("out_dir") or DEFAULT_OUT_DIR)
        self.dir_edit.setFixedHeight(36)
        dir_row.addWidget(self.dir_edit, 1)

        self.btn_browse = QPushButton("Browse")
        self.btn_browse.setObjectName("SecondaryBtn")
        self.btn_browse.setFixedSize(112, 36)
        self.btn_browse.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_browse.clicked.connect(self.browse_dir)
        dir_row.addWidget(self.btn_browse)
        dir_group.addLayout(dir_row)
        self.body_layout.addLayout(dir_group)

        btns = QHBoxLayout()
        btns.setSpacing(9)
        self.btn_export = QPushButton("Export Now")
        self.btn_export.setObjectName("PrimaryBtn")
        self.btn_export.setFixedHeight(36)
        self.btn_export.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_export.clicked.connect(self.handle_export)
        btns.addWidget(self.btn_export)

        self.btn_open = QPushButton("Open Folder")
        self.btn_open.setObjectName("SecondaryBtn")
        self.btn_open.setFixedHeight(36)
        self.btn_open.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_open.clicked.connect(self.open_folder)
        btns.addWidget(self.btn_open)

        btns.addStretch(1)
        self.btn_console = QPushButton("Show Console")
        self.btn_console.setObjectName("SecondaryBtn")
        self.btn_console.setFixedHeight(36)
        self.btn_console.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_console.clicked.connect(self.toggle_console)
        btns.addWidget(self.btn_console)
        self.body_layout.addLayout(btns)

        self.prog_card = RoundedCardWidget(radius=12)
        pgl = QVBoxLayout(self.prog_card)
        pgl.setContentsMargins(14, 11, 14, 12)
        pgl.setSpacing(8)
        top_st = QHBoxLayout()
        top_st.setSpacing(8)
        self.status_lbl = QLabel("Checking saved Google session...")
        self.status_lbl.setStyleSheet("font-size: 9.2pt; font-weight: 700;")
        self.pct_lbl = QLabel("0%")
        self.pct_lbl.setStyleSheet("font-family: Consolas; font-size: 9.2pt; font-weight: 700;")
        self.btn_stop = QPushButton("Stop")
        self.btn_stop.setObjectName("StopBtn")
        self.btn_stop.setFixedHeight(24)
        self.btn_stop.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_stop.setToolTip("Stop the current operation immediately")
        self.btn_stop.clicked.connect(self.stop_active_operations)
        self.btn_stop.setVisible(False)
        top_st.addWidget(self.status_lbl, 1)
        top_st.addWidget(self.btn_stop)
        top_st.addWidget(self.pct_lbl)
        pgl.addLayout(top_st)
        self.prog_bar = SmoothProgressBar(height=10)
        pgl.addWidget(self.prog_bar)
        self.body_layout.addWidget(self.prog_card)

        self.console_card = RoundedCardWidget(radius=12, use_console_bg=True)
        self.console_card.setMinimumHeight(180)
        cl = QVBoxLayout(self.console_card)
        cl.setContentsMargins(12, 8, 8, 8)
        cl.setSpacing(4)

        c_top = QHBoxLayout()
        c_title = QLabel("Live Log")
        c_title.setStyleSheet("color: #64748b; font-size: 8.2pt; font-weight: 700;")
        c_top.addWidget(c_title)
        c_top.addStretch(1)
        b_clr = QPushButton("Clear")
        b_clr.setCursor(Qt.CursorShape.PointingHandCursor)
        b_clr.setStyleSheet(
            "QPushButton { color: #94a3b8; font-size: 8pt; border: none; padding: 2px 6px; }"
            "QPushButton:hover { color: #f8fafc; }"
        )
        b_clr.clicked.connect(lambda: self.log_edit.clear())
        c_top.addWidget(b_clr)
        cl.addLayout(c_top)

        self.log_edit = QTextEdit()
        self.log_edit.setReadOnly(True)
        cl.addWidget(self.log_edit)
        self.console_card.setVisible(False)
        self.body_layout.addWidget(self.console_card, 1)

        self._refresh_selected_project_labels()

    # ---------------- Window Chrome, Drag & Edge Resize ----------------

    def _hit_resize_edges(self, pos: QPoint):
        if self._is_maximized:
            return Qt.Edge(0)
        m = self.EDGE_MARGIN + SoftWindowFrame.SHADOW_PAD
        w, h = self.width(), self.height()
        edges = Qt.Edge(0)
        if pos.x() <= m:
            edges |= Qt.Edge.LeftEdge
        elif pos.x() >= w - m:
            edges |= Qt.Edge.RightEdge
        if pos.y() <= m:
            edges |= Qt.Edge.TopEdge
        elif pos.y() >= h - m:
            edges |= Qt.Edge.BottomEdge
        return edges

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and not self._is_maximized:
            edges = self._hit_resize_edges(event.position().toPoint())
            if edges and self.windowHandle():
                self.windowHandle().startSystemResize(edges)
                event.accept()
                return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if not self._is_maximized:
            edges = self._hit_resize_edges(event.position().toPoint())
            if (edges & (Qt.Edge.LeftEdge | Qt.Edge.TopEdge)) == (Qt.Edge.LeftEdge | Qt.Edge.TopEdge) or (
                edges & (Qt.Edge.RightEdge | Qt.Edge.BottomEdge)
            ) == (Qt.Edge.RightEdge | Qt.Edge.BottomEdge):
                self.setCursor(Qt.CursorShape.SizeFDiagCursor)
            elif (edges & (Qt.Edge.RightEdge | Qt.Edge.TopEdge)) == (Qt.Edge.RightEdge | Qt.Edge.TopEdge) or (
                edges & (Qt.Edge.LeftEdge | Qt.Edge.BottomEdge)
            ) == (Qt.Edge.LeftEdge | Qt.Edge.BottomEdge):
                self.setCursor(Qt.CursorShape.SizeBDiagCursor)
            elif edges & (Qt.Edge.LeftEdge | Qt.Edge.RightEdge):
                self.setCursor(Qt.CursorShape.SizeHorCursor)
            elif edges & (Qt.Edge.TopEdge | Qt.Edge.BottomEdge):
                self.setCursor(Qt.CursorShape.SizeVerCursor)
            else:
                self.unsetCursor()
        super().mouseMoveEvent(event)

    def eventFilter(self, obj, event):
        if obj is self.title_bar:
            if event.type() == QEvent.Type.MouseButtonPress and event.button() == Qt.MouseButton.LeftButton:
                if not self._is_maximized:
                    self._drag_offset = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
                return True
            if event.type() == QEvent.Type.MouseMove and self._drag_offset is not None and not self._is_maximized:
                self.move(event.globalPosition().toPoint() - self._drag_offset)
                return True
            if event.type() == QEvent.Type.MouseButtonRelease:
                self._drag_offset = None
                return True
            if event.type() == QEvent.Type.MouseButtonDblClick:
                self.toggle_maximize()
                return True
        return super().eventFilter(obj, event)

    def _fit_window_height(self, center: bool = False):
        if self._is_maximized:
            return
        pad = SoftWindowFrame.SHADOW_PAD * 2
        self.body_layout.invalidate()
        self.layout().activate()
        target_w = max(self.APP_WIDTH, self.width())
        if not self._console_visible:
            target_h = max(295, self.body_layout.sizeHint().height() + self.title_bar.height() + pad)
            self.setMinimumHeight(target_h)
            self.setMaximumHeight(16777215)
            self.resize(target_w, target_h)
        else:
            target_h = max(560, self.sizeHint().height())
            self.setMinimumHeight(480)
            self.setMaximumHeight(16777215)
            self.resize(target_w, target_h)

        if center:
            screen = QApplication.primaryScreen().availableGeometry()
            x = screen.x() + (screen.width() - self.width()) // 2
            y = screen.y() + (screen.height() - self.height()) // 2
            self.move(max(screen.x() + 10, x), max(screen.y() + 10, y))

    def toggle_maximize(self):
        if not self._is_maximized:
            self._prev_geo = self.geometry()
            self._is_maximized = True
            self.win_frame.set_maximized_mode(True)
            self.title_bar.apply_theme(self.theme, True)
            self.setGeometry(QApplication.primaryScreen().availableGeometry())
        else:
            self._is_maximized = False
            self.win_frame.set_maximized_mode(False)
            self.title_bar.apply_theme(self.theme, False)
            if self._prev_geo:
                self.setGeometry(self._prev_geo)
            else:
                self._fit_window_height(center=True)

    def toggle_console(self):
        self._console_visible = not self._console_visible
        self.console_card.setVisible(self._console_visible)
        self.btn_console.setText("Hide Console" if self._console_visible else "Show Console")
        QTimer.singleShot(10, self._fit_window_height)

    # ---------------- Theme ----------------

    def apply_theme(self, name: str):
        self.theme_name = name
        t = THEMES[name]
        self.theme = t
        self.cache["theme"] = name
        save_cache(self.cache)

        self.setStyleSheet(build_qss(t))
        self.win_frame.apply_theme(t)
        self.title_bar.apply_theme(t, self._is_maximized)
        self.proj_card.apply_theme(t)
        self.prog_card.apply_theme(t)
        self.console_card.apply_theme(t)
        self.prog_bar.apply_theme(t)
        self.theme_btn.apply_theme(name, t)
        apply_placeholder_palette(self.dir_edit, t["placeholder"])

        self.title_lbl.setStyleSheet(f"font-size: 10pt; font-weight: 700; color: {t['text']};")
        self.email_lbl.setStyleSheet(f"font-size: 8.5pt; color: {t['muted']};")
        self.active_title_lbl.setStyleSheet(f"font-size: 9.6pt; font-weight: 700; color: {t['text']};")
        self.active_id_lbl.setStyleSheet(f"font-family: Consolas; font-size: 8.3pt; color: {t['muted']};")
        self.status_lbl.setStyleSheet(f"font-size: 9.2pt; font-weight: 700; color: {t['text']};")
        self.pct_lbl.setStyleSheet(f"font-family: Consolas; font-size: 9.2pt; font-weight: 700; color: {t['prog_fill']};")
        self.lbl_dir.setStyleSheet(f"font-size: 8.8pt; font-weight: 700; color: {t['muted']};")

        self.btn_about.setIcon(make_icon("guide", t["text"], 14))
        self.btn_api_setup.setIcon(make_icon("gear", t["text"], 14))
        self.btn_my_scripts.setIcon(make_icon("scripts", "#ffffff", 15))
        self.btn_script_id.setIcon(make_icon("key", t["text"], 15))
        self.btn_browse.setIcon(make_icon("folder", t["text"], 15))
        self.btn_export.setIcon(make_icon("download", "#ffffff", 15))
        self.btn_open.setIcon(make_icon("folder", t["text"], 15))
        self.btn_console.setIcon(make_icon("terminal", t["text"], 15))
        self.btn_stop.setIcon(make_icon("stop", "#ffffff", 11))
        self.update_auth_ui()

    def toggle_theme(self):
        self.apply_theme("light" if self.theme_name == "dark" else "dark")

    def update_auth_ui(self):
        mode_tag = "API" if get_active_auth_mode() == "native" else "clasp"
        if self.logged_in:
            self.btn_auth.setObjectName("DangerBtn")
            self.btn_auth.setText("Logout")
            self.btn_auth.setIcon(make_icon("logout", "#ffffff", 14))
            self.email_lbl.setText(f"({self.signed_in_email} • {mode_tag})" if self.signed_in_email else f"(Signed in • {mode_tag})")
        else:
            self.btn_auth.setObjectName("AuthBtn")
            self.btn_auth.setText("Sign In")
            self.btn_auth.setIcon(make_icon("login", "#ffffff", 14))
            self.email_lbl.setText(f"(Not signed in • {mode_tag})")
        self.btn_auth.style().unpolish(self.btn_auth)
        self.btn_auth.style().polish(self.btn_auth)

    def _clear_account_session_cache(self):
        """Clears account-specific bookmarks & cached files while keeping app preferences (theme, Save Directory, mode)."""
        self.cache["saved_scripts"] = {}
        self.cache["last_project_by_email"] = {}
        self.cache["last_email"] = ""
        self.cache.pop("last_script_id", None)
        self.cache.pop("last_script_name", None)
        save_cache(self.cache)
        self.signed_in_email = ""
        self.selected_script_id = ""
        self.selected_script_name = ""
        self._cached_script_id = ""
        self._cached_files = []
        self._per_file_rules = {}
        self._cleared_scripts_stack = {}
        self._drive_api_prompted = False
        self._refresh_selected_project_labels()

    def clear_all_app_data_and_sign_out(self):
        """Manually signs out and removes all local credentials, imported project lists, and app cache on disk."""
        # Remove all local files created by this app inside AppsScriptExporter
        app_dir = get_app_data_dir()
        for target_file in (
            get_oauth_token_file(),
            get_oauth_client_file(),
            get_cache_file(),
            get_ai_config_file(),
            get_guide_override_file(),
            app_dir / "apps-script-projects.json",
        ):
            try:
                target_file.unlink(missing_ok=True)
            except Exception:
                pass

        # Also sign out and remove ~/.clasprc.json if clasp session exists
        clasprc = Path.home() / ".clasprc.json"
        if clasprc.exists():
            try:
                clasp_cmd = resolve_clasp()
                subprocess.run(
                    _clasp_subprocess_args(clasp_cmd, "logout"),
                    capture_output=True,
                    text=True,
                    creationflags=_no_window_flags(),
                    timeout=5,
                )
            except Exception:
                pass
            try:
                clasprc.unlink(missing_ok=True)
            except Exception:
                pass

        # Reset in-memory session & cache cleanly (do not recreate session_cache.json on disk)
        self.logged_in = False
        self.signed_in_email = ""
        self.selected_script_id = ""
        self.selected_script_name = ""
        self._cached_script_id = ""
        self._cached_files = []
        self._per_file_rules = {}
        self._cleared_scripts_stack = {}
        self._drive_api_prompted = False
        self.cache = {
            "theme": self.theme_name,
            "out_dir": DEFAULT_OUT_DIR,
            "last_email": "",
            "last_project_by_email": {},
            "saved_scripts": {},
            "single_window_mode": bool(self.cache.get("single_window_mode", True)),
            "sort_order": "Latest Updated",
            "enable_drive_scope": False,
            "use_clasp_mode": False,
            "export_mode": "folder",
            "export_format": "Original (.js/.html/.json)",
        }
        self._refresh_selected_project_labels()
        self.update_auth_ui()
        self.set_progress(0, "All app data cleared & signed out")
        self.append_log("[CLEAN] Signed out and cleared all credentials, imported project lists, and local cache.")

    def switch_auth_mode(self, use_clasp: bool):
        """Switches between Native Google API Mode and clasp CLI Mode with automatic sign-out & credential/cache cleanup."""
        was_clasp = bool(self.cache.get("use_clasp_mode", False))
        self.cache["use_clasp_mode"] = bool(use_clasp)
        save_cache(self.cache)

        if was_clasp != bool(use_clasp):
            # Cleanly wipe previous mode's tokens, credentials.json, and account cache so accounts never collide
            try:
                get_oauth_token_file().unlink(missing_ok=True)
            except Exception:
                pass
            try:
                get_oauth_client_file().unlink(missing_ok=True)
            except Exception:
                pass
            clasprc = Path.home() / ".clasprc.json"
            if clasprc.exists():
                try:
                    clasprc.unlink(missing_ok=True)
                except Exception:
                    pass
            self.logged_in = False
            self._clear_account_session_cache()
        self.on_auth_mode_changed()

    def on_auth_mode_changed(self):
        mode = get_active_auth_mode()
        self.logged_in = has_local_creds()
        if not self.logged_in:
            self.signed_in_email = ""
            self.selected_script_id = ""
            self.selected_script_name = ""
            self._cached_script_id = ""
            self._cached_files = []
        elif mode == "native":
            tok = load_native_token() or {}
            self.signed_in_email = str(tok.get("email") or self.cache.get("last_email") or "")
        self._refresh_selected_project_labels()
        self.update_auth_ui()
        mode_name = "Native Google API Mode" if mode == "native" else "clasp CLI Mode"
        self.set_progress(0, f"Switched to {mode_name}")

    # ---------------- Account-Scoped State Helpers ----------------

    def set_active_email(self, email: str):
        prev = self.signed_in_email
        self.signed_in_email = email
        self.cache["last_email"] = email
        if email != prev:
            # Always start clean on account change/startup; only show a project after explicit selection
            self.selected_script_id = ""
            self.selected_script_name = ""
            self._cached_script_id = ""
            self._cached_files = []
            self._refresh_selected_project_labels()
        save_cache(self.cache)
        self.update_auth_ui()

    def set_progress(self, pct: int, status: str):
        self.prog_bar.setValue(pct)
        self.pct_lbl.setText(f"{pct}%")
        self.status_lbl.setText(status)

    def append_log(self, msg: str):
        clean = sanitize_log_line(msg)
        if clean:
            self.log_edit.append(clean)

    def _refresh_selected_project_labels(self):
        if self.selected_script_id:
            self.active_title_lbl.setText(self.selected_script_name or "Selected Apps Script Project")
            self.active_id_lbl.setText(f"ID: {self.selected_script_id}")
        else:
            self.active_title_lbl.setText("No project selected")
            self.active_id_lbl.setText("Choose a project from 'My Scripts' or enter a 'Script ID'")

    def browse_dir(self):
        chosen = QFileDialog.getExistingDirectory(self, "Select Output Folder", self.dir_edit.text() or DEFAULT_OUT_DIR)
        if chosen:
            self.dir_edit.setText(chosen)
            self.cache["out_dir"] = chosen
            save_cache(self.cache)

    def open_folder(self):
        target = Path(self.dir_edit.text().strip() or DEFAULT_OUT_DIR)
        target.mkdir(parents=True, exist_ok=True)
        if os.name == "nt":
            os.startfile(str(target))
        else:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(target)))

    # ---------------- Auth Actions ----------------

    def _on_session_checked(self, ok: bool, email: str):
        self.logged_in = ok
        if ok:
            self.set_active_email(email)
            self.set_progress(0, f"Ready (cached session{': ' + email if email else ''})")
            self.append_log(f"[SESSION] Restored cached Google login{': ' + email if email else ''}")
        else:
            self.signed_in_email = ""
            self.selected_script_id = ""
            self.selected_script_name = ""
            self._refresh_selected_project_labels()
            self.update_auth_ui()
            self.set_progress(0, "Not signed in — click Sign In or Settings")

    def toggle_auth(self):
        if self._auth_busy or self._modal_stack:
            return
        if self.logged_in:
            self._auth_busy = True
            self.btn_auth.setEnabled(False)
            self.btn_auth.setText("Signing out...")
            w = LogoutWorker()
            self.track_thread(w)
            self._begin_operation(w, "Signing out...", pct=20, busy=True)
            w.log_msg.connect(self.append_log)
            w.progress.connect(self.set_progress)
            w.done.connect(lambda _ok, worker=w: self._on_logout_done(worker))
            w.start()
        else:
            self._start_login(None)

    def _on_logout_done(self, worker: QThread | None = None):
        self._auth_busy = False
        self.btn_auth.setEnabled(True)
        self._end_operation(worker)
        self.logged_in = False
        self._clear_account_session_cache()
        self.update_auth_ui()
        self.set_progress(0, "Signed out — credentials & local cache cleared automatically")

    def _ensure_signed_in(self, after_success=None):
        if self.logged_in and has_local_creds():
            if callable(after_success):
                after_success()
            return
        if self._auth_busy or self._modal_stack:
            return
        self.append_log("[AUTH] Sign-in required before continuing...")
        self._start_login(after_success)

    def _start_login(self, after_success=None):
        if self._auth_busy or self._modal_stack:
            return
        # In Native Google API Mode, ALWAYS verify credentials.json BEFORE starting browser sign-in
        if get_active_auth_mode() == "native" and load_oauth_client() is None:
            self.set_progress(0, "Add credentials.json first, then click Sign In")
            proceed = ask_confirm(
                self,
                "Credentials JSON Required",
                "No credentials.json file is added yet.\n\n"
                "Please add your Google Cloud Desktop OAuth credentials.json first, and then Sign In.",
                yes_text="Add credentials.json",
                no_text="Cancel",
            )
            if not proceed:
                return
            dlg = SetupGuideDialog(self, show_load_button=True)
            dlg.exec()
            if load_oauth_client() is None:
                self.set_progress(0, "Add credentials.json first, then click Sign In")
                return

        # Reassure user before Chrome opens about Google's Developer/Testing Mode unverified-app screen
        if get_active_auth_mode() == "native":
            if GoogleSignInNoticeDialog(self).exec() != QDialog.DialogCode.Accepted:
                self.set_progress(0, "Sign-in cancelled.")
                return

        self._auth_busy = True
        self.btn_auth.setEnabled(False)
        self.btn_auth.setText("Signing in...")
        w = LoginWorker(enable_drive_scope=True, app_hwnd=int(self.winId()))
        self.track_thread(w)
        self._begin_operation(w, "Opening browser for Google Sign-In...", pct=15, busy=True)
        w.log_msg.connect(self.append_log)
        w.progress.connect(self.set_progress)
        w.done.connect(lambda ok, email, reason, worker=w: self._on_login_done(ok, email, reason, after_success, worker))
        w.start()

    def _on_login_done(self, ok: bool, email: str, reason: str = "", after_success=None, worker: QThread | None = None):
        self._auth_busy = False
        self.btn_auth.setEnabled(True)
        self._end_operation(worker)
        if ok:
            self.logged_in = True
            self.set_active_email(email)
            if not self._modal_stack:
                self.raise_()
                self.activateWindow()
                _win32_activate_hwnd(int(self.winId()))
            self.set_progress(100, f"Signed in{': ' + email if email else ''}")
            if callable(after_success):
                QTimer.singleShot(220, after_success)
        else:
            self.update_auth_ui()
            self.set_progress(0, reason or "Sign-in cancelled or failed")

    # ---------------- Project Actions ----------------

    def handle_about(self):
        if self._modal_stack:
            return
        AboutDialog(self).exec()

    def handle_settings(self):
        if self._modal_stack:
            return
        ApiSetupDialog(self).exec()

    def handle_my_scripts(self):
        if self._modal_stack:
            return
        self._ensure_signed_in(lambda: ProjectsDialog(self).exec())

    def handle_script_id(self):
        if self._modal_stack:
            return
        self._ensure_signed_in(lambda: ScriptIdDialog(self, self.selected_script_id).exec())

    def handle_export(self):
        if self._modal_stack:
            return
        self._ensure_signed_in(self.open_export_dialog)

    def bulk_save_scripts(self, items: list[dict]) -> int:
        acct = self.signed_in_email or "_default"
        saved = self.cache.setdefault("saved_scripts", {}).setdefault(acct, [])
        existing_ids = {x.get("id") for x in saved}
        added = 0
        for p in items:
            if is_corrupted_oauth_script_entry(p) or is_container_link_entry(p):
                continue
            sid = p.get("id")
            if not sid:
                continue
            if sid not in existing_ids:
                saved.insert(0, {"id": sid, "name": p.get("name", f"Imported ({sid[:8]}…)"), "source": p.get("source", "Imported"), "saved_at": datetime.now().isoformat(timespec="seconds")})
                existing_ids.add(sid)
                added += 1
        save_cache(self.cache)
        return added

    def select_project_id(self, script_id: str, name: str = "", save_to_history: bool = False):
        acct = self.signed_in_email or "_default"
        existing_known = ""
        if not name:
            for item in self.cache.get("saved_scripts", {}).get(acct, []):
                if item.get("id") == script_id and not is_placeholder_project_name(item.get("name", "")):
                    existing_known = item.get("name", "")
                    break

        self.selected_script_id = script_id
        self.selected_script_name = (
            name
            or existing_known
            or (self.selected_script_name if script_id == self._cached_script_id else "")
        )
        if script_id != self._cached_script_id:
            self._cached_script_id = ""
            self._cached_files = []
        self.cache.setdefault("last_project_by_email", {})[acct] = {
            "id": script_id,
            "name": self.selected_script_name,
        }
        if save_to_history:
            saved = self.cache.setdefault("saved_scripts", {}).setdefault(acct, [])
            ex = next((x for x in saved if x.get("id") == script_id), None)
            if ex:
                if name:
                    ex["name"] = name
            else:
                saved.insert(0, {"id": script_id, "name": name or f"Saved ({script_id[:8]}…)", "source": "Saved", "saved_at": datetime.now().isoformat(timespec="seconds")})
        save_cache(self.cache)
        self._refresh_selected_project_labels()
        self.set_progress(0, f"Project ready: {self.selected_script_name or script_id[:16]}")
        self.append_log(f"[SELECT] {self.selected_script_name or 'Project'} ({script_id})")

        if not name:
            tw = FetchTitleWorker(script_id)
            self.track_thread(tw)
            tw.done.connect(self._on_title_fetched)
            tw.start()

    def _on_title_fetched(self, script_id: str, title: str):
        if self.selected_script_id != script_id:
            return
        self.selected_script_name = title
        acct = self.signed_in_email or "_default"
        self.cache.setdefault("last_project_by_email", {})[acct] = {"id": script_id, "name": title}
        for item in self.cache.setdefault("saved_scripts", {}).get(acct, []):
            if item.get("id") == script_id:
                item["name"] = title
        save_cache(self.cache)
        self._refresh_selected_project_labels()

    def set_per_file_rules(self, script_id: str, files: list[tuple[str, str]], rules: dict):
        self._cached_script_id = script_id
        self._cached_files = files
        self._per_file_rules[script_id] = rules
        split_cnt = sum(1 for r in rules.values() if r.get("include") and r.get("parts", 1) > 1)
        inc_cnt = sum(1 for r in rules.values() if r.get("include"))
        self.set_progress(0, f"Custom rules saved: {inc_cnt} files ({split_cnt} split)")

    # ---------------- Inspect & Export ----------------

    def open_export_dialog(self):
        if not self.selected_script_id:
            ScriptIdDialog(self, on_selected=lambda _: self.open_export_dialog()).exec()
            return
        self.btn_export.setEnabled(False)
        w = LoadFilesWorker(self.selected_script_id)
        self.track_thread(w)
        self._begin_operation(w, "Loading project files (JS / HTML / JSON)...", pct=25, busy=True)
        w.log_msg.connect(self.append_log)
        w.done.connect(lambda sid, fls, err, worker=w: self._on_files_loaded_for_export(sid, fls, err, worker))
        w.start()

    def _on_files_loaded_for_export(self, script_id: str, files: list, err: str, worker: QThread | None = None):
        self.btn_export.setEnabled(True)
        self._end_operation(worker)
        if err == "CANCELLED":
            self.set_progress(0, "File loading stopped.")
            return
        if err:
            self.set_progress(0, f"Load failed: {err}")
            self.append_log(f"[ERROR] {err}")
            return
        self._cached_script_id = script_id
        self._cached_files = files
        existing = self._per_file_rules.get(script_id, {})
        self.set_progress(100, f"Loaded {len(files)} files — configure export options")
        FileSplitDialog(self, script_id, self.selected_script_name, files, existing).exec()

    def start_export(self, mode: str = "folder", ext_mode: str = "Original (.js/.html/.json)", use_cached: bool = True):
        if not self.selected_script_id:
            ScriptIdDialog(self, on_selected=lambda _: self.open_export_dialog()).exec()
            return
        out_dir = Path(self.dir_edit.text().strip() or DEFAULT_OUT_DIR)
        self.cache["out_dir"] = str(out_dir)
        save_cache(self.cache)
        cached = self._cached_files if (use_cached and self._cached_script_id == self.selected_script_id) else None
        rules = self._per_file_rules.get(self.selected_script_id)

        self.btn_export.setEnabled(False)
        w = ExportWorker(
            self.selected_script_id,
            out_dir,
            "zip" if mode == "zip" else "folder",
            ext_mode,
            1,
            rules,
            cached,
            project_name=self.selected_script_name,
        )
        self.track_thread(w)
        self._begin_operation(w, "Starting export...", pct=10, busy=False)
        w.log_msg.connect(self.append_log)
        w.progress.connect(self.set_progress)
        w.done.connect(lambda ok, msg, fls, worker=w: self._on_export_done(ok, msg, fls, worker))
        w.start()

    def _on_export_done(self, ok: bool, msg: str, files: list, worker: QThread | None = None):
        self.btn_export.setEnabled(True)
        self._end_operation(worker)
        if ok and files:
            self._cached_files = files
            self._cached_script_id = self.selected_script_id
            self.set_progress(100, msg)
            out_dir = Path(self.dir_edit.text().strip() or DEFAULT_OUT_DIR)
            show_alert(
                self,
                "Export Successful",
                f"Export completed successfully!\n\n{msg}\nSaved to: {out_dir}",
                kind="success",
            )
        else:
            self.set_progress(0, msg)

    # ---------------- Multi-Project Batch Export ----------------

    def open_batch_export_dialog(self, projects: list[dict]):
        if not projects:
            return
        if len(projects) == 1:
            self.select_project_id(projects[0]["id"], projects[0].get("name", ""))
            self.open_export_dialog()
            return
        self.btn_export.setEnabled(False)
        w = BatchLoadFilesWorker(projects)
        self.track_thread(w)
        self._begin_operation(w, f"Loading {len(projects)} selected projects...", pct=10, busy=False)
        w.log_msg.connect(self.append_log)
        w.progress.connect(self.set_progress)
        w.done.connect(lambda res, cancelled, worker=w: self._on_batch_files_loaded(res, cancelled, worker))
        w.start()

    def _on_batch_files_loaded(self, results: list, cancelled: bool, worker: QThread | None = None):
        self.btn_export.setEnabled(True)
        self._end_operation(worker)
        if cancelled:
            self.set_progress(0, "Multi-project loading stopped.")
            return
        if not results:
            self.set_progress(0, "No projects loaded.")
            return
        ok_cnt = sum(1 for r in results if r.get("files") and not r.get("error"))
        if ok_cnt == 0:
            self.set_progress(0, "Failed to load selected projects.")
            show_alert(
                self,
                "Could Not Load Projects",
                "None of the selected projects could be loaded. Check the Live Console log for details.",
                kind="warn",
            )
            return
        self.set_progress(100, f"Loaded {ok_cnt}/{len(results)} projects — configure batch export")
        BatchExportDialog(self, results).exec()

    def start_batch_export(self, mode: str, project_jobs: list[dict]):
        if not project_jobs:
            return
        out_dir = Path(self.dir_edit.text().strip() or DEFAULT_OUT_DIR)
        self.cache["out_dir"] = str(out_dir)
        save_cache(self.cache)

        self.btn_export.setEnabled(False)
        w = BatchExportWorker(out_dir, "zip" if mode == "zip" else "folder", project_jobs)
        self.track_thread(w)
        self._begin_operation(w, f"Starting batch export ({len(project_jobs)} projects)...", pct=10, busy=False)
        w.log_msg.connect(self.append_log)
        w.progress.connect(self.set_progress)
        w.done.connect(lambda ok, msg, worker=w: self._on_batch_export_done(ok, msg, worker))
        w.start()

    def _on_batch_export_done(self, ok: bool, msg: str, worker: QThread | None = None):
        self.btn_export.setEnabled(True)
        self._end_operation(worker)
        if ok:
            self.set_progress(100, msg)
            out_dir = Path(self.dir_edit.text().strip() or DEFAULT_OUT_DIR)
            show_alert(
                self,
                "Batch Export Successful",
                f"Batch export completed successfully!\n\n{msg}\nSaved to: {out_dir}",
                kind="success",
            )
        else:
            self.set_progress(0, msg)


_INSTANCE_MUTEX_HANDLE = None


def _acquire_single_instance_lock() -> bool:
    """Ensures only one Apps Script Exporter instance runs on Windows; focuses the existing window if already open."""
    global _INSTANCE_MUTEX_HANDLE
    if os.name != "nt":
        return True
    try:
        kernel32 = ctypes.windll.kernel32
        user32 = ctypes.windll.user32
        mutex = kernel32.CreateMutexW(None, False, "Local\\AppsScriptExporter_SingleInstance_v1")
        if not mutex:
            return True
        _INSTANCE_MUTEX_HANDLE = mutex
        if kernel32.GetLastError() == 183:  # ERROR_ALREADY_EXISTS
            # Bring the already-running app window to front instead of opening a second window
            existing_titles = (
                APP_NAME,
                "Apps Script Exporter",
                "My Google Apps Script Projects",
                "Settings & Google API Setup",
                "Step-by-Step Guide — Free Google API Setup",
                "Google API Setup — Load credentials.json to Sign In",
                "Import Bound Scripts (Google Sheets, Docs & Forms)",
                "AI Setup Guide Updater (Gemini API)",
                "Enter Apps Script ID or URL",
                f"About {APP_NAME} {APP_VERSION}",
            )
            for t in existing_titles:
                hwnd = int(user32.FindWindowW(None, t) or 0)
                if hwnd and user32.IsWindowVisible(hwnd):
                    _win32_activate_hwnd(hwnd)
                    break
            return False
    except Exception:
        pass
    return True


def main():
    if not _acquire_single_instance_lock():
        return
    _configure_windows_taskbar_app_id()
    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setApplicationDisplayName(APP_NAME)
    app.setDesktopFileName("apps-script-exporter-gui")
    app.setStyle("Fusion")
    app_ic = load_app_icon()
    if not app_ic.isNull():
        app.setWindowIcon(app_ic)
    win = ExporterWindow()
    if not app_ic.isNull():
        win.setWindowIcon(app_ic)
    hide_dedicated_console_window()
    win.show()
    exit_code = app.exec()
    win.stop_active_operations()
    finalize_console_cleanup()
    try:
        sys.stdout.flush()
        sys.stderr.flush()
    except Exception:
        pass
    os._exit(exit_code)


if __name__ == "__main__":
    main()
