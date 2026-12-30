#!/usr/bin/env python3
import configparser
import hashlib
import os
import subprocess
import time
import tkinter as tk

THEME = {
    "bg": "#1b1c1f",
    "surface": "#25272b",
    "border": "#34373d",
    "hover": "#2f3238",
    "active": "#3a3e46",
    "text": "#f3f4f6",
    "sub": "#a8adb8",
    "accent": "#4cc2ff",
    "danger": "#f87171",
}

PREVIEW_DIR = "/tmp/wtb_previews"
ICON_CACHE_DIR = "/tmp/wtb_icons"


def launch(cmd):
    try:
        subprocess.Popen(
            cmd,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
    except Exception:
        pass


def resolve_icon_path(icon_val: str, name: str = ""):
    candidates = [v for v in (icon_val, name.lower().replace(" ", "-"), "brave-browser", "brave-desktop") if v]
    search_roots = [
        os.path.expanduser("~/.local/share/icons"),
        "/usr/share/icons",
        "/usr/share/pixmaps",
        "/opt/brave.com/brave",
    ]
    sizes = ["48x48", "64x64", "32x32", "128x128", "256x256", "24x24", "scalable"]
    exts = [".png", ".xpm", ".svg"]

    for raw in candidates:
        raw = raw.strip()
        if os.path.isabs(raw) and os.path.isfile(raw):
            return raw
        base = os.path.splitext(raw)[0]
        for root in search_roots:
            if not os.path.isdir(root):
                continue
            for ext in (".png", ".xpm"):
                direct = os.path.join(root, base + ext)
                if os.path.isfile(direct):
                    return direct
            for theme in ("hicolor", "Papirus", "Papirus-Dark", "Adwaita", "breeze", "Mint-Y", "gnome"):
                for sz in sizes:
                    for sub in ("apps", "applications", "mimetypes", "devices"):
                        for ext in exts:
                            cand = os.path.join(root, theme, sz, sub, os.path.basename(base) + ext)
                            if os.path.isfile(cand):
                                return cand
    return None


def _sanitize_desktop_apps(raw_apps):
    items = list(raw_apps.values()) if isinstance(raw_apps, dict) else list(raw_apps or [])
    cleaned = []
    brave_kept = False
    for entry in items:
        if isinstance(entry, (list, tuple)):
            name = entry[0] if len(entry) > 0 else ""
            cmd = entry[1] if len(entry) > 1 else []
            ico = entry[2] if len(entry) > 2 else ""
        else:
            name, cmd, ico = str(entry), [], ""
        cmd_s = " ".join(cmd) if isinstance(cmd, (list, tuple)) else str(cmd or "")
        blob = f"{name} {cmd_s} {ico or ''}".lower()
        name_l = str(name).strip().lower()

        if any(k in blob for k in (
            "app-id=", "--app=", "--profile-directory=", "crx_",
            "brave-origin", "brave_origin", "cmkncekebbebpfilplodngbpllndjkfo",
            "remote desktop", "área de trabalho remota",
        )):
            continue
        if "brave-browser" in blob or name_l == "brave web browser":
            if brave_kept:
                continue
            brave_kept = True
        cleaned.append(entry)

    cleaned.sort(
        key=lambda e: (e[0] if isinstance(e, (list, tuple)) and len(e) > 0 else str(e)).lower()
    )
    return cleaned

def load_desktop_apps():
    dirs = [
        "/usr/share/applications",
        os.path.expanduser("~/.local/share/applications"),
    ]
    apps = {}
    for d in dirs:
        if not os.path.isdir(d):
            continue
        for fname in sorted(os.listdir(d)):
            if not fname.endswith(".desktop"):
                continue
            path = os.path.join(d, fname)
            cp = configparser.RawConfigParser(interpolation=None)
            try:
                cp.read(path, encoding="utf-8")
            except Exception:
                continue
            if not cp.has_section("Desktop Entry"):
                continue
            sec = cp["Desktop Entry"]
            if sec.get("Type", "Application") != "Application":
                continue
            if sec.get("NoDisplay", "false").lower() == "true":
                continue
            name = sec.get("Name", "").strip()
            exec_cmd = sec.get("Exec", "").strip()
            icon_val = sec.get("Icon", "").strip()
            if not name or not exec_cmd:
                continue
            cleaned = [tok for tok in exec_cmd.split() if not tok.startswith("%")]
            if not cleaned:
                continue
            key = name.lower()
            if key not in apps:
                apps[key] = (name, cleaned, resolve_icon_path(icon_val, name))
    # Filtro final deterministico: remove PWAs/Origin/Remote Desktop e deixa no maximo 1 Brave
    raw_items = list(apps.values()) if isinstance(apps, dict) else list(apps)
    cleaned_items = []
    brave_kept = False
    for entry in raw_items:
        name = entry[0] if isinstance(entry, (list, tuple)) and len(entry) > 0 else str(entry)
        cmd = entry[1] if isinstance(entry, (list, tuple)) and len(entry) > 1 else []
        ico = entry[2] if isinstance(entry, (list, tuple)) and len(entry) > 2 else ""
        cmd_s = " ".join(cmd) if isinstance(cmd, (list, tuple)) else str(cmd or "")
        blob = f"{name} {cmd_s} {ico or ''}".lower()

        if any(k in blob for k in (
            "app-id=", "--app=", "--profile-directory=", "crx_",
            "brave-origin", "brave_origin", "cmkncekebbebpfilplodngbpllndjkfo",
            "remote desktop", "área de trabalho remota",
        )):
            continue
        if "brave" in blob or "chrome" in blob or "chromium" in blob:
            if brave_kept:
                continue
            brave_kept = True
        cleaned_items.append(entry)

    cleaned_items.sort(key=lambda e: (e[0] if isinstance(e, (list, tuple)) and len(e) > 0 else str(e)).lower())
    return _sanitize_desktop_apps(cleaned_items)
