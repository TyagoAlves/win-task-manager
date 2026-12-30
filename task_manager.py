#!/usr/bin/env python3
import configparser
import glob
import json
import os
import platform
import re
import shutil
import subprocess
import time
import tkinter as tk
from tkinter import ttk, messagebox, simpledialog
import psutil

CFG_DIR = os.path.expanduser("~/.config/win-task-manager")
CONF_PATH = os.path.join(CFG_DIR, "settings.json")
HIST_PATH = os.path.join(CFG_DIR, "app_history.json")

THEMES = {
    "dark": {
        "titlebar": "#202020",
        "root": "#191919",
        "side": "#1C1C1C",
        "card_active": "#2B2B2B",
        "card_hover": "#232323",
        "graph": "#161616",
        "grid": "#262626",
        "border": "#2F2F2F",
        "border_active": "#4CC2FF",
        "text_main": "#F3F3F3",
        "text_sub": "#A0A0A0",
        "text_muted": "#6B6B6B",
        "accent": "#4CC2FF",
        "cpu": "#4CC2FF",
        "ram": "#8B74E8",
        "disk": "#45D483",
        "net": "#E366A8",
        "gpu": "#D9822B",
        "select_bg": "#2A3946",
        "btn_bg": "#2A2A2A",
        "btn_hover": "#383838",
        "input_bg": "#242424",
        "heat_lo": "#191919",
        "heat_mid": "#3A3224",
        "heat_hi": "#5C2A24",
    },
    "light": {
        "titlebar": "#F3F3F3",
        "root": "#FFFFFF",
        "side": "#F7F7F7",
        "card_active": "#E5F1FB",
        "card_hover": "#F0F4F8",
        "graph": "#FFFFFF",
        "grid": "#D9E6F2",
        "border": "#C8D6E5",
        "border_active": "#1177BB",
        "text_main": "#1A1A1A",
        "text_sub": "#5A6572",
        "text_muted": "#9AA5B1",
        "accent": "#1177BB",
        "cpu": "#1177BB",
        "ram": "#6B4EFF",
        "disk": "#1E8E5A",
        "net": "#B83280",
        "gpu": "#C05621",
        "select_bg": "#D8ECFA",
        "btn_bg": "#EAECEF",
        "btn_hover": "#DCE4EC",
        "input_bg": "#FFFFFF",
        "heat_lo": "#FFFFFF",
        "heat_mid": "#F8EBD2",
        "heat_hi": "#F4D0CC",
    },
}


def load_settings() -> dict:
    defaults = {"theme": "light", "interval_ms": 1000, "cpu_per_core": True, "sidebar_expanded": False}
    try:
        with open(CONF_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
            if isinstance(data, dict):
                defaults.update(data)
    except Exception:
        pass
    if defaults["theme"] not in THEMES:
        defaults["theme"] = "light"
    return defaults


def save_settings(data: dict):
    try:
        os.makedirs(CFG_DIR, exist_ok=True)
        with open(CONF_PATH, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
    except Exception:
        pass


def load_app_history() -> dict:
    try:
        with open(HIST_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
            if isinstance(data, dict):
                return data
    except Exception:
        pass
    return {}


def save_app_history(data: dict):
    try:
        os.makedirs(CFG_DIR, exist_ok=True)
        with open(HIST_PATH, "w", encoding="utf-8") as f:
            json.dump(data, f)
    except Exception:
        pass


def hex_to_rgb(h: str):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def rgb_to_hex(rgb):
    return "#{:02x}{:02x}{:02x}".format(*[max(0, min(255, int(c))) for c in rgb])


def blend_hex(fg: str, bg: str, alpha: float) -> str:
    r1, g1, b1 = hex_to_rgb(fg)
    r2, g2, b2 = hex_to_rgb(bg)
    return rgb_to_hex((r1 * alpha + r2 * (1 - alpha), g1 * alpha + g2 * (1 - alpha), b1 * alpha + b2 * (1 - alpha)))


def format_uptime(boot_time: float) -> str:
    secs = max(0, int(time.time() - boot_time))
    days, rem = divmod(secs, 86400)
    hours, rem = divmod(rem, 3600)
    mins, secs = divmod(rem, 60)
    return f"{days:02d}:{hours:02d}:{mins:02d}:{secs:02d}"


def get_cpu_info() -> dict:
    info = {
        "model": platform.processor() or "Processador",
        "vendor": "Desconhecido",
        "sockets": "1",
        "cores": str(psutil.cpu_count(logical=False) or 1),
        "logical": str(psutil.cpu_count(logical=True) or 1),
        "base_ghz": "--",
        "virt": "N/D",
        "l1": "N/D",
        "l2": "N/D",
        "l3": "N/D",
    }
    try:
        with open("/proc/cpuinfo", "r", encoding="utf-8", errors="ignore") as f:
            raw = f.read()
        phys_ids = set()
        for line in raw.splitlines():
            if ":" not in line:
                continue
            k, v = [x.strip() for x in line.split(":", 1)]
            if k == "model name":
                info["model"] = v
            elif k == "vendor_id":
                info["vendor"] = v
            elif k == "physical id":
                phys_ids.add(v)
            elif k == "flags" and any(fl in v.split() for fl in ("vmx", "svm")):
                info["virt"] = "Habilitado"
        if phys_ids:
            info["sockets"] = str(len(phys_ids))
    except Exception:
        pass
    try:
        out = subprocess.check_output(["lscpu"], stderr=subprocess.DEVNULL, text=True, timeout=2)
        l1d = l1i = 0.0
        for line in out.splitlines():
            if ":" not in line:
                continue
            k, v = [x.strip() for x in line.split(":", 1)]
            kl = k.lower()
            if "model name" in kl:
                info["model"] = v
            elif "sockets" in kl:
                info["sockets"] = v
            elif "core(s) per socket" in kl or "núcleo(s) por soquete" in kl:
                info["cores"] = v
            elif "cpu(s):" in kl and "numa" not in kl:
                info["logical"] = v
            elif "virtualization" in kl or "virtualização" in kl:
                info["virt"] = v
            elif "l1d cache" in kl:
                m = re.search(r"([0-9.]+)\s*(KiB|MiB|KB|MB)", v, re.I)
                if m:
                    l1d = float(m.group(1)) * (1024 if "M" in m.group(2).upper() else 1)
            elif "l1i cache" in kl:
                m = re.search(r"([0-9.]+)\s*(KiB|MiB|KB|MB)", v, re.I)
                if m:
                    l1i = float(m.group(1)) * (1024 if "M" in m.group(2).upper() else 1)
            elif "l2 cache" in kl:
                info["l2"] = v
            elif "l3 cache" in kl:
                info["l3"] = v
        if l1d or l1i:
            tot = l1d + l1i
            info["l1"] = f"{tot / 1024:.1f} MB" if tot >= 1024 else f"{tot:.0f} KB"
    except Exception:
        pass
    try:
        base_paths = glob.glob("/sys/devices/system/cpu/cpu0/cpufreq/base_frequency")
        if base_paths:
            with open(base_paths[0], "r", encoding="utf-8") as f:
                info["base_ghz"] = f"{float(f.read().strip()) / 1e6:.2f} GHz"
    except Exception:
        pass
    return info


def get_cpu_temp() -> str:
    try:
        temps = psutil.sensors_temperatures()
        for key in ("k10temp", "coretemp", "zenpower", "acpitz"):
            if key in temps and temps[key]:
                return f"{temps[key][0].current:.1f} °C"
    except Exception:
        pass
    return "N/D"


def get_gpu_telemetry() -> dict:
    out = {}
    if shutil.which("nvidia-smi"):
        try:
            raw = subprocess.check_output(
                ["nvidia-smi", "--query-gpu=index,utilization.gpu,memory.used,memory.total,temperature.gpu", "--format=csv,noheader,nounits"],
                stderr=subprocess.DEVNULL, text=True, timeout=1.5
            )
            for line in raw.splitlines():
                parts = [x.strip() for x in line.split(",")]
                if len(parts) >= 4:
                    idx = f"gpu{parts[0]}"
                    util = float(parts[1] or 0.0)
                    mem_u = float(parts[2] or 0.0)
                    mem_t = float(parts[3] or 1.0)
                    temp = parts[4] if len(parts) > 4 else "N/D"
                    out[idx] = {"util": util, "mem_pct": (mem_u / max(1.0, mem_t)) * 100.0, "mem_txt": f"{mem_u:.0f}/{mem_t:.0f} MB", "temp": f"{temp} °C"}
        except Exception:
            pass
    for drm_path in sorted(glob.glob("/sys/class/drm/card[0-9]/device")):
        m = re.search(r"card([0-9]+)", drm_path)
        if not m:
            continue
        key = f"gpu{m.group(1)}"
        if key in out:
            continue
        busy_file = os.path.join(drm_path, "gpu_busy_percent")
        if os.path.exists(busy_file):
            try:
                val = float(Path(busy_file).read_text(encoding="utf-8").strip())
                out[key] = {"util": val, "mem_pct": 0.0, "mem_txt": "N/D", "temp": "N/D"}
            except Exception:
                pass
    return out


def open_file_location(path: str):
    if not path or not os.path.exists(path):
        return False
    folder = path if os.path.isdir(path) else os.path.dirname(path)
    for opener in ("xdg-open", "thunar", "pcmanfm", "nautilus", "dolphin"):
        if shutil.which(opener):
            subprocess.Popen([opener, folder], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return True
    return False


def detect_gpus():
    gpus = []
    try:
        out = subprocess.check_output(["lspci"], stderr=subprocess.DEVNULL, text=True, timeout=2)
        idx = 0
        for line in out.splitlines():
            low = line.lower()
            if any(t in low for t in ("vga compatible controller", "3d controller", "display controller")):
                gpus.append((f"gpu{idx}", f"GPU {idx}", line.split(":", 2)[-1].strip()))
                idx += 1
    except Exception:
        pass
    return gpus


def draw_fluent_nav_icon(canvas: tk.Canvas, kind: str, color: str, size: int = 16):
    canvas.delete("all")
    s = float(size)
    pad = 2.0
    w = 1.45
    if kind == "menu":
        for y in (4.2, 8.0, 11.8):
            canvas.create_line(pad, y, s - pad, y, fill=color, width=w, capstyle="round")
    elif kind == "processes":
        mid = s / 2.0
        gap = 1.4
        canvas.create_rectangle(pad, pad, mid - gap, mid - gap, outline=color, width=w)
        canvas.create_rectangle(mid + gap, pad, s - pad, mid - gap, outline=color, width=w)
        canvas.create_rectangle(pad, mid + gap, mid - gap, s - pad, outline=color, width=w)
        canvas.create_rectangle(mid + gap, mid + gap, s - pad, s - pad, outline=color, width=w)
    elif kind == "performance":
        canvas.create_line(
            1.5, s * 0.62, s * 0.28, s * 0.62, s * 0.42, s * 0.24,
            s * 0.58, s * 0.80, s * 0.72, s * 0.48, s - 1.5, s * 0.48,
            fill=color, width=w, joinstyle="round", capstyle="round"
        )
    elif kind == "history":
        canvas.create_oval(pad, pad, s - pad, s - pad, outline=color, width=w)
        canvas.create_line(s / 2, s / 2, s / 2, pad + 2.2, fill=color, width=w, capstyle="round")
        canvas.create_line(s / 2, s / 2, s - pad - 1.8, s * 0.58, fill=color, width=w, capstyle="round")
    elif kind == "startup":
        canvas.create_arc(pad, pad + 1, s - pad, s - 1, start=-25, extent=230, style="arc", outline=color, width=w)
        canvas.create_line(s / 2, s * 0.58, s - pad - 1.2, pad + 2.6, fill=color, width=w, capstyle="round")
    elif kind == "users":
        canvas.create_oval(s * 0.33, 2.2, s * 0.67, s * 0.52, outline=color, width=w)
        canvas.create_arc(2.4, s * 0.54, s - 2.4, s + 4.5, start=0, extent=180, style="arc", outline=color, width=w)
    elif kind == "details":
        for y in (4.0, 8.0, 12.0):
            canvas.create_oval(2.2, y - 1.0, 4.2, y + 1.0, fill=color, outline=color)
            canvas.create_line(6.5, y, s - pad, y, fill=color, width=w, capstyle="round")
    elif kind in ("services", "settings"):
        cx, cy = s / 2.0, s / 2.0
        canvas.create_oval(cx - 3.6, cy - 3.6, cx + 3.6, cy + 3.6, outline=color, width=w)
        for ang in (0, 60, 120):
            rad = math.radians(ang)
            dx, dy = math.cos(rad) * 5.6, math.sin(rad) * 5.6
            canvas.create_line(cx - dx, cy - dy, cx + dx, cy + dy, fill=color, width=1.6)
        canvas.create_oval(cx - 2.1, cy - 2.1, cx + 2.1, cy + 2.1, fill=color, outline=color)
    elif kind == "run":
        canvas.create_rectangle(pad, pad, s - pad, s - pad, outline=color, width=1.3)
        canvas.create_polygon(s * 0.40, s * 0.32, s * 0.40, s * 0.68, s * 0.72, s * 0.50, fill=color, outline=color)


def draw_fluent_nav_icon(canvas: tk.Canvas, kind: str, color: str, size: int = 18):
    canvas.delete("all")
    s = float(size)
    w = 1.4
    if kind == "menu":
        for y in (4.5, 9.0, 13.5):
            canvas.create_line(2.5, y, s - 2.5, y, fill=color, width=w, capstyle="round")
    elif kind == "processes":
        # Grelha 2x2 limpa (sem cantos arredondados serrilhados)
        mid = s / 2.0
        g = 1.6
        for x0, y0, x1, y1 in (
            (2.5, 2.5, mid - g, mid - g),
            (mid + g, 2.5, s - 2.5, mid - g),
            (2.5, mid + g, mid - g, s - 2.5),
            (mid + g, mid + g, s - 2.5, s - 2.5),
        ):
            canvas.create_rectangle(x0, y0, x1, y1, outline=color, width=w)
    elif kind == "performance":
        canvas.create_line(
            2.0, 12.5, 5.2, 12.5, 7.6, 4.5, 10.4, 14.5, 13.0, 9.0, 16.0, 9.0,
            fill=color, width=w, joinstyle="round", capstyle="round"
        )
    elif kind == "history":
        canvas.create_oval(2.5, 2.5, s - 2.5, s - 2.5, outline=color, width=w)
        canvas.create_line(9.0, 9.0, 9.0, 5.2, fill=color, width=w, capstyle="round")
        canvas.create_line(9.0, 9.0, 12.8, 10.6, fill=color, width=w, capstyle="round")
    elif kind == "startup":
        canvas.create_arc(2.5, 3.5, s - 2.5, s - 1.5, start=-20, extent=220, style="arc", outline=color, width=w)
        canvas.create_line(9.0, 10.5, 13.6, 5.6, fill=color, width=w, capstyle="round")
    elif kind == "users":
        canvas.create_oval(6.0, 3.0, 12.0, 8.6, outline=color, width=w)
        canvas.create_arc(3.0, 10.2, 15.0, 18.5, start=0, extent=180, style="arc", outline=color, width=w)
    elif kind == "details":
        for y in (4.8, 9.0, 13.2):
            canvas.create_oval(2.6, y - 1.0, 4.6, y + 1.0, fill=color, outline=color)
            canvas.create_line(7.0, y, s - 2.5, y, fill=color, width=w, capstyle="round")
    elif kind in ("services", "settings"):
        cx, cy = s / 2.0, s / 2.0
        for deg in range(0, 180, 45):
            rad = math.radians(deg)
            dx, dy = math.cos(rad) * 6.2, math.sin(rad) * 6.2
            canvas.create_line(cx - dx, cy - dy, cx + dx, cy + dy, fill=color, width=1.8)
        canvas.create_oval(cx - 4.3, cy - 4.3, cx + 4.3, cy + 4.3, fill=color, outline=color)
        canvas.create_oval(cx - 2.1, cy - 2.1, cx + 2.1, cy + 2.1, fill=canvas.cget("bg"), outline=color, width=1.2)
    elif kind == "run":
        canvas.create_rectangle(2.2, 2.5, s - 2.2, s - 2.5, outline=color, width=1.3)
        canvas.create_polygon(7.2, 5.6, 7.2, 12.4, 12.8, 9.0, fill=color, outline=color)


class MiniSparkline(tk.Canvas):
    def __init__(self, parent, color, palette, max_points=40):
        super().__init__(parent, width=64, height=42, bg=palette["graph"], highlightthickness=1, highlightbackground=palette["border"], bd=0)
        self.color = color
        self.palette = palette
        self.max_points = max_points
        self.values = [0.0] * max_points

    def apply_palette(self, color, palette):
        self.color = color
        self.palette = palette
        self.configure(bg=palette["graph"], highlightbackground=palette["border"])
        self.redraw()

    def push(self, val: float):
        self.values.append(max(0.0, min(100.0, val)))
        if len(self.values) > self.max_points:
            self.values = self.values[-self.max_points:]
        self.redraw()

    def redraw(self):
        self.delete("all")
        w, h = 64, 42
        fill_band = blend_hex(self.color, self.palette["graph"], 0.22)
        step = w / max(1, self.max_points - 1)
        pts = [0, h]
        line_pts = []
        for i, v in enumerate(self.values):
            x = i * step
            y = h - 2 - (v / 100.0) * (h - 6)
            pts.extend([x, y])
            line_pts.extend([x, y])
        pts.extend([w, h])
        self.create_polygon(pts, fill=fill_band, outline="")
        if len(line_pts) >= 4:
            self.create_line(line_pts, fill=self.color, width=1.4)


class MainGraph(tk.Canvas):
    def __init__(self, parent, color, palette, max_points=60):
        super().__init__(parent, bg=palette["graph"], highlightthickness=1, highlightbackground=palette["border"], bd=0)
        self.color = color
        self.palette = palette
        self.max_points = max_points
        self.values = [0.0] * max_points
        self.bind("<Configure>", lambda e: self.redraw())

    def apply_palette(self, color, palette):
        self.color = color
        self.palette = palette
        self.configure(bg=palette["graph"], highlightbackground=palette["border"])
        self.redraw()

    def set_values(self, values):
        self.values = list(values[-self.max_points:])
        while len(self.values) < self.max_points:
            self.values.insert(0, 0.0)
        self.redraw()

    def redraw(self):
        self.delete("all")
        w = max(120, self.winfo_width())
        h = max(90, self.winfo_height())
        p = self.palette
        master = self.winfo_toplevel()

        if getattr(master, "active_metric", "") == "cpu" and getattr(master, "cpu_per_core", False):
            cores = getattr(master, "core_history", None)
            if cores:
                n = len(cores)
                cols = min(4, max(1, int(n ** 0.5 + 0.99)))
                rows = (n + cols - 1) // cols
                pad = 6
                cw = (w - pad * (cols + 1)) / cols
                ch = (h - pad * (rows + 1)) / rows
                for idx, hist in enumerate(cores):
                    r, c = divmod(idx, cols)
                    x0, y0 = pad + c * (cw + pad), pad + r * (ch + pad)
                    x1, y1 = x0 + cw, y0 + ch
                    self.create_rectangle(x0, y0, x1, y1, fill=p["graph"], outline=p["border"])
                    pts = [x0 + 1, y1 - 1]
                    line_pts = []
                    cnt = max(2, len(hist))
                    for i, v in enumerate(hist):
                        px = x0 + 1 + (i / (cnt - 1)) * (cw - 2)
                        py = y1 - 1 - (max(0.0, min(100.0, v)) / 100.0) * (ch - 14)
                        pts.extend([px, py])
                        line_pts.extend([px, py])
                    pts.extend([x1 - 1, y1 - 1])
                    self.create_polygon(pts, fill=blend_hex(self.color, p["graph"], 0.22), outline="")
                    if len(line_pts) >= 4:
                        self.create_line(line_pts, fill=self.color, width=1.3)
                    cur = hist[-1] if hist else 0.0
                    self.create_text(x0 + 6, y0 + 10, text=f"CPU {idx}  {cur:.0f}%", anchor="w", fill=p["text_sub"], font=("Inter", 7))
                return

        for i in range(1, 10):
            y = h * i / 10
            self.create_line(0, y, w, y, fill=p["grid"], width=1)
        for i in range(1, 12):
            x = w * i / 12
            self.create_line(x, 0, x, h, fill=p["grid"], width=1)

        bands = 5
        step = w / max(1, self.max_points - 1)
        ys = [h - 2 - (max(0.0, min(100.0, v)) / 100.0) * (h - 8) for v in self.values]
        for b in range(bands):
            alpha = 0.07 + (b / bands) * 0.24
            col = blend_hex(self.color, p["graph"], alpha)
            top_frac, bot_frac = b / bands, (b + 1) / bands
            poly = []
            for i, y in enumerate(ys):
                poly.extend([i * step, y + (h - y) * top_frac])
            for i in range(len(ys) - 1, -1, -1):
                poly.extend([i * step, ys[i] + (h - ys[i]) * bot_frac])
            if len(poly) >= 6:
                self.create_polygon(poly, fill=col, outline="")
        line_pts = []
        for i, y in enumerate(ys):
            line_pts.extend([i * step, y])
        if len(line_pts) >= 4:
            self.create_line(line_pts, fill=self.color, width=1.8)


class WinTaskManagerFull(tk.Tk):
    PAGES = [
        ("processes", "⊞", "Processos"),
        ("performance", "◿", "Desempenho"),
        ("history", "◷", "Histórico de aplicativos"),
        ("startup", "⚡", "Aplicativos de inicialização"),
        ("users", "☺", "Usuários"),
        ("details", "▤", "Detalhes"),
        ("services", "⚙", "Serviços"),
    ]

    def __init__(self):
        super().__init__()
        self.title("Gerenciador de Tarefas")
        self.geometry("1220x740")
        self.minsize(960, 580)

        self.settings = load_settings()
        self.theme_name = self.settings["theme"]
        self.palette = THEMES[self.theme_name]
        self.interval_ms = int(self.settings.get("interval_ms", 1000))
        self.cpu_per_core = bool(self.settings.get("cpu_per_core", True))
        self.sidebar_expanded = bool(self.settings.get("sidebar_expanded", False))
        self.font = "Inter"

        self.active_page = "processes"
        self.active_metric = "cpu"
        self.is_maximized = False
        self._drag_x = self._drag_y = 0
        self.search_var = tk.StringVar()
        self.search_var.trace_add("write", lambda *_: self._refresh_active_page() if getattr(self, "_ui_ready", False) else None)

        self.cpu_info = get_cpu_info()
        self.gpus = detect_gpus()
        self.boot_time = psutil.boot_time()
        self.prev_net = psutil.net_io_counters()
        self.prev_disk = psutil.disk_io_counters()
        self.prev_time = time.time()
        self.app_history = load_app_history()

        core_count = psutil.cpu_count(logical=True) or 1
        self.core_history = [[0.0] * 40 for _ in range(core_count)]
        psutil.cpu_percent(percpu=True)

        self.hist = {k: [0.0] * 60 for k in ("cpu", "mem", "disk", "net")}
        for key, *_ in self.gpus:
            self.hist[key] = [0.0] * 60

        self.pages = {}
        self._build_ui()
        self._apply_theme()
        self._switch_page("processes")
        self.after(200, self._tick)

    def _metric_color(self, key: str) -> str:
        p = self.palette
        if key in p:
            return p[key]
        if key.startswith("gpu"):
            return p["gpu"] if key.endswith("0") else p["ram"]
        return p["accent"]

    def _build_ui(self):
        self.overrideredirect(True)

        self.titlebar = tk.Frame(self, height=34)
        self.titlebar.pack(fill="x", side="top")
        self.titlebar.pack_propagate(False)

        self.icon_canvas = tk.Canvas(self.titlebar, width=18, height=18, highlightthickness=0)
        self.icon_canvas.pack(side="left", padx=(12, 8))
        self.title_lbl = tk.Label(self.titlebar, text="Gerenciador de Tarefas", font=(self.font, 9))
        self.title_lbl.pack(side="left")

        self.close_btn = tk.Label(self.titlebar, text="✕", width=5, font=(self.font, 9), cursor="hand2")
        self.close_btn.pack(side="right", fill="y")
        self.close_btn.bind("<Button-1>", lambda e: self.destroy())
        self.max_btn = tk.Label(self.titlebar, text="□", width=5, font=(self.font, 9), cursor="hand2")
        self.max_btn.pack(side="right", fill="y")
        self.max_btn.bind("<Button-1>", lambda e: self._toggle_maximize())
        self.min_btn = tk.Label(self.titlebar, text="—", width=5, font=(self.font, 9), cursor="hand2")
        self.min_btn.pack(side="right", fill="y")
        self.min_btn.bind("<Button-1>", lambda e: self._minimize())

        for w in (self.titlebar, self.title_lbl):
            w.bind("<ButtonPress-1>", self._start_drag)
            w.bind("<B1-Motion>", self._on_drag)
            w.bind("<Double-Button-1>", lambda e: self._toggle_maximize())

        self.body = tk.Frame(self, highlightthickness=1)
        self.body.pack(fill="both", expand=True)

        # Barra lateral expansível
        self.nav_rail = tk.Frame(self.body, width=220 if self.sidebar_expanded else 48)
        self.nav_rail.pack(side="left", fill="y")
        self.nav_rail.pack_propagate(False)

        toggle_row = tk.Frame(self.nav_rail, height=40)
        toggle_row.pack(fill="x", pady=(4, 2))
        toggle_row.pack_propagate(False)
        self.hamburger_btn = tk.Label(toggle_row, text="≡  Menu" if self.sidebar_expanded else "≡", anchor="w", padx=14, font=(self.font, 11), cursor="hand2")
        self.hamburger_btn.pack(fill="both", expand=True)
        self.hamburger_btn.bind("<Button-1>", lambda e: self._toggle_sidebar())

        self.nav_items_ui = []
        for key, icon, label in self.PAGES:
            row = tk.Frame(self.nav_rail, height=40)
            row.pack(fill="x", pady=1)
            row.pack_propagate(False)
            ind = tk.Frame(row, width=3)
            ind.pack(side="left", fill="y")
            text = f"{icon}   {label}" if self.sidebar_expanded else icon
            btn = tk.Label(row, text=text, anchor="w" if self.sidebar_expanded else "center", padx=12 if self.sidebar_expanded else 0, font=(self.font, 9), cursor="hand2")
            btn.pack(side="left", fill="both", expand=True)
            btn.bind("<Button-1>", lambda e, k=key: self._switch_page(k))
            self.nav_items_ui.append((key, icon, label, row, ind, btn))

        # Configurações fixas no rodapé da barra lateral
        cfg_row = tk.Frame(self.nav_rail, height=42)
        cfg_row.pack(side="bottom", fill="x", pady=6)
        cfg_row.pack_propagate(False)
        self.cfg_ind = tk.Frame(cfg_row, width=3)
        self.cfg_ind.pack(side="left", fill="y")
        self.cfg_btn = tk.Label(cfg_row, text="⚙   Configurações" if self.sidebar_expanded else "⚙", anchor="w" if self.sidebar_expanded else "center", padx=12 if self.sidebar_expanded else 0, font=(self.font, 9), cursor="hand2")
        self.cfg_btn.pack(side="left", fill="both", expand=True)
        self.cfg_btn.bind("<Button-1>", lambda e: self._switch_page("settings"))

        # Área principal
        self.main_area = tk.Frame(self.body)
        self.main_area.pack(side="left", fill="both", expand=True)

        self.header = tk.Frame(self.main_area, height=58)
        self.header.pack(fill="x", padx=22, pady=(10, 4))
        self.header.pack_propagate(False)

        self.page_title = tk.Label(self.header, text="Processos", font=(self.font, 15, "bold"))
        self.page_title.pack(side="left", pady=8)

        self.run_btn = tk.Button(self.header, text="⊞  Executar nova tarefa", relief="flat", bd=0, highlightthickness=1, padx=12, pady=6, font=(self.font, 9), cursor="hand2", command=self._run_new_task)
        self.run_btn.pack(side="right", pady=8)

        self.search_entry = tk.Entry(self.header, textvariable=self.search_var, width=34, relief="flat", highlightthickness=1, font=(self.font, 9))
        self.search_entry.pack(side="right", padx=(0, 12), pady=10, ipady=4)
        self.search_entry.insert(0, "Pesquisar por nome ou PID")
        self.search_entry.bind("<FocusIn>", lambda e: (self.search_entry.delete(0, "end") if self.search_var.get() == "Pesquisar por nome ou PID" else None))
        self.search_entry.bind("<FocusOut>", lambda e: (self.search_entry.insert(0, "Pesquisar por nome ou PID") if not self.search_var.get().strip() else None))


        self.content_stack = tk.Frame(self.main_area)
        self.content_stack.pack(fill="both", expand=True)

        for key, *_ in self.PAGES + [("settings", "", "")]:
            frame = tk.Frame(self.content_stack)
            self.pages[key] = frame

        self._build_processes_page()
        self._build_performance_page()
        self._build_history_page()
        self._build_startup_page()
        self._build_users_page()
        self._build_details_page()
        self._build_services_page()
        self._build_settings_page()
        self._ui_ready = True
        if hasattr(self, "search_entry") and not self.search_var.get():
            self.search_entry.insert(0, "Pesquisar por nome ou PID")

    def _build_processes_page(self):
        p = self.pages["processes"]
        bar = tk.Frame(p)
        bar.pack(fill="x", padx=22, pady=(2, 8))

        self.proc_summary = tk.Label(bar, text="CPU --%  |  Memória --%  |  Disco --%  |  Rede --%", font=(self.font, 9, "bold"))
        self.proc_summary.pack(side="left")

        tk.Button(bar, text="Modo de eficiência", bg="#2B6CB0", fg="#FFFFFF", relief="flat", padx=10, pady=4, font=(self.font, 8), cursor="hand2", command=self._efficiency_mode).pack(side="right", padx=(6, 0))
        tk.Button(bar, text="Finalizar tarefa", bg="#C42B1C", fg="#FFFFFF", relief="flat", padx=10, pady=4, font=(self.font, 8), cursor="hand2", command=self._kill_proc_tree).pack(side="right", padx=(6, 0))

        cols = ("pid", "name", "status", "cpu", "mem", "disk", "net")
        self.proc_tree = ttk.Treeview(p, columns=cols, show="headings")
        for col, title, w, anc in [
            ("pid", "PID", 70, "e"),
            ("name", "Nome", 310, "w"),
            ("status", "Status", 95, "w"),
            ("cpu", "CPU", 80, "e"),
            ("mem", "Memória", 105, "e"),
            ("disk", "Disco", 95, "e"),
            ("net", "Rede", 95, "e"),
        ]:
            self.proc_tree.heading(col, text=title, command=lambda c=col, n=(col in ("pid","cpu","mem","disk","net")): self._sort_tree(self.proc_tree, c, n))
            self.proc_tree.column(col, width=w, anchor=anc)
        sc = ttk.Scrollbar(p, orient="vertical", command=self.proc_tree.yview)
        self.proc_tree.configure(yscrollcommand=sc.set)
        self.proc_tree.pack(side="left", fill="both", expand=True, padx=(22, 0), pady=(0, 14))
        sc.pack(side="right", fill="y", padx=(0, 16), pady=(0, 14))

    def _build_performance_page(self):
        p = self.pages["performance"]
        self.left_list = tk.Frame(p, width=235)
        self.left_list.pack(side="left", fill="y", padx=(20, 14), pady=8)
        self.left_list.pack_propagate(False)

        self.hw_cards = {}
        specs = [("cpu", "CPU"), ("mem", "Memória"), ("disk", "Disco 0 (/)"), ("net", "Rede")]
        for key, label, _ in self.gpus:
            specs.append((key, label))
        for key, label in specs:
            card = tk.Frame(self.left_list, cursor="hand2", height=64, highlightthickness=1)
            card.pack(fill="x", pady=3)
            card.pack_propagate(False)
            spark = MiniSparkline(card, self._metric_color(key), self.palette)
            spark.pack(side="left", padx=(8, 10), pady=10)
            txt = tk.Frame(card)
            txt.pack(side="left", fill="both", expand=True, pady=10)
            lt = tk.Label(txt, text=label, font=(self.font, 9, "bold"), anchor="w")
            lt.pack(fill="x")
            ls = tk.Label(txt, text="--", font=(self.font, 8), anchor="w")
            ls.pack(fill="x")
            for w in (card, spark, txt, lt, ls):
                w.bind("<Button-1>", lambda e, k=key: self._select_metric(k))
            self.hw_cards[key] = (card, spark, txt, lt, ls)

        self.right = tk.Frame(p)
        self.right.pack(side="left", fill="both", expand=True, padx=(4, 22), pady=8)

        top = tk.Frame(self.right)
        top.pack(fill="x")
        self.detail_title = tk.Label(top, text="CPU", font=(self.font, 18, "bold"))
        self.detail_title.pack(side="left")
        self.detail_hw = tk.Label(top, text=self.cpu_info["model"], font=(self.font, 10))
        self.detail_hw.pack(side="right", pady=6)

        sub = tk.Frame(self.right)
        sub.pack(fill="x", pady=(6, 2))
        self.graph_sub = tk.Label(sub, text="% de Utilização", font=(self.font, 8))
        self.graph_sub.pack(side="left")
        self.core_btn = tk.Button(sub, text="Grade núcleos", relief="flat", font=(self.font, 8), cursor="hand2", command=self._toggle_core_mode)
        self.core_btn.pack(side="right", padx=(8, 0))
        self.graph_max = tk.Label(sub, text="100%", font=(self.font, 8))
        self.graph_max.pack(side="right")

        self.main_graph = MainGraph(self.right, self._metric_color("cpu"), self.palette)
        self.main_graph.pack(fill="both", expand=True)

        axis = tk.Frame(self.right)
        axis.pack(fill="x", pady=(2, 10))
        tk.Label(axis, text="60 segundos", font=(self.font, 8), bg=self.palette["root"], fg=self.palette["text_sub"]).pack(side="left")
        tk.Label(axis, text="0", font=(self.font, 8), bg=self.palette["root"], fg=self.palette["text_sub"]).pack(side="right")

        stats = tk.Frame(self.right)
        stats.pack(fill="x")
        self.perf_left_stats = tk.Frame(stats)
        self.perf_left_stats.pack(side="left", fill="both", expand=True)
        self.s1_l = tk.Label(self.perf_left_stats, text="Utilização", font=(self.font, 8))
        self.s1_l.grid(row=0, column=0, sticky="w", padx=(0, 28))
        self.s1_v = tk.Label(self.perf_left_stats, text="0%", font=(self.font, 16))
        self.s1_v.grid(row=1, column=0, sticky="w", padx=(0, 28))
        self.s2_l = tk.Label(self.perf_left_stats, text="Velocidade", font=(self.font, 8))
        self.s2_l.grid(row=0, column=1, sticky="w", padx=(0, 28))
        self.s2_v = tk.Label(self.perf_left_stats, text="--", font=(self.font, 16))
        self.s2_v.grid(row=1, column=1, sticky="w", padx=(0, 28))
        self.uptime_lbl = tk.Label(self.perf_left_stats, text="Tempo de atividade", font=(self.font, 8))
        self.uptime_lbl.grid(row=2, column=0, columnspan=2, sticky="w", pady=(8, 0))
        self.uptime_v = tk.Label(self.perf_left_stats, text="00:00:00:00", font=(self.font, 13))
        self.uptime_v.grid(row=3, column=0, columnspan=2, sticky="w")

        self.perf_tech = tk.Frame(stats)
        self.perf_tech.pack(side="right")
        self.tech_rows = []
        for r in range(6):
            k = tk.Label(self.perf_tech, text="", font=(self.font, 8), width=22, anchor="w")
            k.grid(row=r, column=0, sticky="w")
            v = tk.Label(self.perf_tech, text="", font=(self.font, 8, "bold"), anchor="w")
            v.grid(row=r, column=1, sticky="w")
            self.tech_rows.append((k, v))

    def _build_history_page(self):
        p = self.pages["history"]
        cols = ("app", "cpu_time", "net_mb", "disk_mb")
        self.hist_tree = ttk.Treeview(p, columns=cols, show="headings")
        for c, t, w in [("app", "Aplicativo", 360), ("cpu_time", "Tempo de CPU (s)", 140), ("net_mb", "Rede (MB)", 130), ("disk_mb", "Disco E/S (MB)", 130)]:
            self.hist_tree.heading(c, text=t)
            self.hist_tree.column(c, width=w, anchor="w" if c == "app" else "e")
        self.hist_tree.pack(fill="both", expand=True, padx=22, pady=12)

    def _build_startup_page(self):
        p = self.pages["startup"]
        bar = tk.Frame(p)
        bar.pack(fill="x", padx=22, pady=(0, 8))
        tk.Button(bar, text="Alternar Ativar/Desativar", relief="flat", padx=10, pady=4, font=(self.font, 8), cursor="hand2", command=self._toggle_startup_item).pack(side="right")
        cols = ("name", "status", "source", "cmd")
        self.startup_tree = ttk.Treeview(p, columns=cols, show="headings")
        for c, t, w in [("name", "Nome", 220), ("status", "Status", 110), ("source", "Origem", 160), ("cmd", "Comando", 420)]:
            self.startup_tree.heading(c, text=t)
            self.startup_tree.column(c, width=w, anchor="w")
        self.startup_tree.pack(fill="both", expand=True, padx=22, pady=(0, 12))

    def _build_users_page(self):
        p = self.pages["users"]
        cols = ("user", "uid", "state", "shell")
        self.users_tree = ttk.Treeview(p, columns=cols, show="headings")
        for c, t, w in [("user", "Usuário", 200), ("uid", "UID", 90), ("state", "Sessão", 140), ("shell", "Shell", 260)]:
            self.users_tree.heading(c, text=t)
            self.users_tree.column(c, width=w, anchor="w")
        self.users_tree.pack(fill="both", expand=True, padx=22, pady=12)

    def _build_details_page(self):
        p = self.pages["details"]
        bar = tk.Frame(p)
        bar.pack(fill="x", padx=22, pady=(0, 8))
        tk.Button(bar, text="Finalizar processo", bg="#C42B1C", fg="#FFFFFF", relief="flat", padx=10, pady=4, font=(self.font, 8), cursor="hand2", command=self._kill_detail_proc).pack(side="right")
        cols = ("pid", "name", "user", "nice", "threads", "cmd")
        self.details_tree = ttk.Treeview(p, columns=cols, show="headings")
        for c, t, w in [("pid", "PID", 75), ("name", "Nome", 200), ("user", "Usuário", 130), ("nice", "Prioridade", 90), ("threads", "Threads", 80), ("cmd", "Linha de comando", 420)]:
            self.details_tree.heading(c, text=t)
            self.details_tree.column(c, width=w, anchor="w")
        self.details_tree.pack(fill="both", expand=True, padx=22, pady=(0, 12))

    def _build_services_page(self):
        p = self.pages["services"]
        bar = tk.Frame(p)
        bar.pack(fill="x", padx=22, pady=(0, 8))
        tk.Button(bar, text="Reiniciar (usuário)", relief="flat", padx=10, pady=4, font=(self.font, 8), cursor="hand2", command=lambda: self._svc_action("restart")).pack(side="right", padx=(6, 0))
        tk.Button(bar, text="Parar (usuário)", relief="flat", padx=10, pady=4, font=(self.font, 8), cursor="hand2", command=lambda: self._svc_action("stop")).pack(side="right", padx=(6, 0))
        cols = ("unit", "load", "active", "sub", "desc")
        self.svc_tree = ttk.Treeview(p, columns=cols, show="headings")
        for c, t, w in [("unit", "Serviço", 280), ("load", "Carregado", 90), ("active", "Estado", 95), ("sub", "Subestado", 105), ("desc", "Descrição", 380)]:
            self.svc_tree.heading(c, text=t)
            self.svc_tree.column(c, width=w, anchor="w")
        self.svc_tree.pack(fill="both", expand=True, padx=22, pady=(0, 12))

    def _build_settings_page(self):
        p = self.pages["settings"]
        self.settings_box = tk.Frame(p, highlightthickness=1)
        self.settings_box.pack(anchor="nw", padx=28, pady=20, ipadx=18, ipady=16)

        self.settings_title_lbl = tk.Label(
            self.settings_box,
            text="Aparência e Atualização",
            font=(self.font, 13, "bold"),
            anchor="w",
        )
        self.settings_title_lbl.pack(anchor="w", pady=(0, 12))

        self.theme_toggle_btn = tk.Button(
            self.settings_box,
            text="Alternar Tema Claro / Escuro",
            relief="flat",
            bd=0,
            highlightthickness=1,
            padx=14,
            pady=8,
            font=(self.font, 9),
            cursor="hand2",
            command=self._toggle_theme,
        )
        self.theme_toggle_btn.pack(anchor="w", pady=(0, 14))

        self.interval_row = tk.Frame(self.settings_box)
        self.interval_row.pack(anchor="w")

        self.interval_lbl = tk.Label(
            self.interval_row,
            text="Intervalo de atualização (ms): ",
            font=(self.font, 9),
        )
        self.interval_lbl.pack(side="left")

        self.interval_var = tk.StringVar(value=str(self.interval_ms))
        self.interval_entry = tk.Entry(
            self.interval_row,
            textvariable=self.interval_var,
            width=8,
            relief="flat",
            highlightthickness=1,
            font=(self.font, 9),
        )
        self.interval_entry.pack(side="left", padx=(0, 8), ipady=3)

        self.interval_apply_btn = tk.Button(
            self.interval_row,
            text="Aplicar",
            relief="flat",
            bd=0,
            highlightthickness=1,
            padx=12,
            pady=4,
            font=(self.font, 9),
            cursor="hand2",
            command=self._apply_interval,
        )
        self.interval_apply_btn.pack(side="left")


    def _toggle_sidebar(self):
        self.sidebar_expanded = not self.sidebar_expanded
        self.settings["sidebar_expanded"] = self.sidebar_expanded
        save_settings(self.settings)
        self.nav_rail.configure(width=220 if self.sidebar_expanded else 48)
        self.hamburger_btn.configure(text="≡  Menu" if self.sidebar_expanded else "≡")
        for key, icon, label, _, _, btn in self.nav_items_ui:
            btn.configure(text=f"{icon}   {label}" if self.sidebar_expanded else icon, anchor="w" if self.sidebar_expanded else "center", padx=12 if self.sidebar_expanded else 0)
        self.cfg_btn.configure(text="⚙   Configurações" if self.sidebar_expanded else "⚙", anchor="w" if self.sidebar_expanded else "center", padx=12 if self.sidebar_expanded else 0)

    def _toggle_theme(self):
        self.theme_name = "light" if self.theme_name == "dark" else "dark"
        self.palette = THEMES[self.theme_name]
        self.settings["theme"] = self.theme_name
        save_settings(self.settings)
        self._apply_theme()

    def _apply_interval(self):
        try:
            val = max(500, min(10000, int(self.interval_var.get())))
            self.interval_ms = val
            self.settings["interval_ms"] = val
            save_settings(self.settings)
            messagebox.showinfo("Configurações", f"Intervalo ajustado para {val} ms.", parent=self)
        except ValueError:
            messagebox.showerror("Erro", "Digite um número válido em ms.", parent=self)

    def _toggle_core_mode(self):
        self.cpu_per_core = not self.cpu_per_core
        self.settings["cpu_per_core"] = self.cpu_per_core
        save_settings(self.settings)
        self.main_graph.redraw()

    def _apply_theme(self):
        p = self.palette
        self.configure(bg=p["root"])
        self.titlebar.configure(bg=p["titlebar"])
        self.icon_canvas.configure(bg=p["titlebar"])
        if "draw_win11_icon" in globals(): draw_fluent_nav_icon(self.icon_canvas, "performance", p["accent"], 16)
        self.title_lbl.configure(bg=p["titlebar"], fg=p["text_main"])
        for b in (self.min_btn, self.max_btn, self.close_btn):
            b.configure(bg=p["titlebar"], fg=p["text_sub"])

        self.body.configure(bg=p["root"], highlightbackground=p["border"])
        self.nav_rail.configure(bg=p["side"])
        self.main_area.configure(bg=p["root"])
        self.header.configure(bg=p["root"])
        self.page_title.configure(bg=p["root"], fg=p["text_main"])
        self.content_stack.configure(bg=p["root"])
        self.search_entry.configure(
            bg=p["input_bg"],
            fg=p["text_main"],
            insertbackground=p["text_main"],
            highlightbackground=p["border"],
            highlightcolor=p["accent"],
        )
        if hasattr(self, "run_icon") and hasattr(self, "run_lbl"):
            self.run_btn.configure(bg=p["btn_bg"], highlightbackground=p["border"])
            self.run_icon.configure(bg=p["btn_bg"])
            self.run_lbl.configure(bg=p["btn_bg"], fg=p["text_main"])
            if "draw_win11_icon" in globals():
                draw_fluent_nav_icon(self.run_icon, "run", p["text_main"], 15)
        else:
            self.run_btn.configure(
                bg=p["btn_bg"],
                fg=p["text_main"],
                activebackground=p["btn_hover"],
                activeforeground=p["text_main"],
                highlightbackground=p["border"],
            )

        for frame in self.pages.values():
            frame.configure(bg=p["root"])

        # Limpa todos os frames internos de Desempenho para eliminar caixas cinzentas
        perf = self.pages.get("performance")
        if perf is not None:
            def paint_tree(w):
                cls = w.winfo_class()
                if cls in ("Frame", "Labelframe", "Toplevel"):
                    try:
                        w.configure(bg=p["root"])
                    except Exception:
                        pass
                elif cls == "Label":
                    try:
                        fg = p["text_main"] if "bold" in str(w.cget("font")) else p["text_sub"]
                        w.configure(bg=p["root"], fg=fg)
                    except Exception:
                        pass
                elif cls == "Button":
                    try:
                        w.configure(
                            bg=p["btn_bg"],
                            fg=p["text_main"],
                            activebackground=p["btn_hover"],
                            activeforeground=p["text_main"],
                            relief="flat",
                            bd=0,
                            highlightthickness=1,
                            highlightbackground=p["border"],
                        )
                    except Exception:
                        pass
                for ch in w.winfo_children():
                    paint_tree(ch)
            paint_tree(perf)

        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure(
            "Treeview",
            background=p["root"],
            foreground=p["text_main"],
            fieldbackground=p["root"],
            borderwidth=0,
            rowheight=26,
            font=(self.font, 9),
        )
        style.configure(
            "Treeview.Heading",
            background=p["side"],
            foreground=p["text_sub"],
            borderwidth=0,
            font=(self.font, 9, "bold"),
        )
        style.map(
            "Treeview",
            background=[("selected", p["select_bg"])],
            foreground=[("selected", p["text_main"])],
        )

        for key, (card, spark, txt, lt, ls) in self.hw_cards.items():
            spark.apply_palette(self._metric_color(key), p)
            active = (key == self.active_metric)
            bg = p["card_active"] if active else p["root"]
            bd = p["border_active"] if active else p["root"]
            card.configure(bg=bg, highlightbackground=bd)
            txt.configure(bg=bg)
            lt.configure(bg=bg, fg=p["text_main"])
            ls.configure(bg=bg, fg=p["text_sub"])

        if hasattr(self, "detail_title"):
            self.detail_title.configure(bg=p["root"], fg=p["text_main"])
        if hasattr(self, "detail_hw"):
            self.detail_hw.configure(bg=p["root"], fg=p["text_sub"])
        if hasattr(self, "s1_v"):
            self.s1_v.configure(bg=p["root"], fg=p["text_main"])
        if hasattr(self, "s2_v"):
            self.s2_v.configure(bg=p["root"], fg=p["text_main"])
        if hasattr(self, "uptime_v"):
            self.uptime_v.configure(bg=p["root"], fg=p["text_main"])
        for lk, lv in getattr(self, "tech_rows", []):
            lk.configure(bg=p["root"], fg=p["text_sub"])
            lv.configure(bg=p["root"], fg=p["text_main"])

        if hasattr(self, "settings_box"):
            self.settings_box.configure(bg=p["side"], highlightbackground=p["border"])
            self.settings_title_lbl.configure(bg=p["side"], fg=p["text_main"])
            self.interval_row.configure(bg=p["side"])
            self.interval_lbl.configure(bg=p["side"], fg=p["text_main"])
            self.interval_entry.configure(
                bg=p["input_bg"],
                fg=p["text_main"],
                insertbackground=p["text_main"],
                highlightbackground=p["border"],
                highlightcolor=p["accent"],
            )
            for b in (self.theme_toggle_btn, self.interval_apply_btn):
                b.configure(
                    bg=p["btn_bg"],
                    fg=p["text_main"],
                    activebackground=p["btn_hover"],
                    activeforeground=p["text_main"],
                    highlightbackground=p["border"],
                )

        self.main_graph.apply_palette(self._metric_color(self.active_metric), p)
        proc_page = self.pages.get("processes")
        if proc_page is not None:
            def style_proc(w):
                cls = w.winfo_class()
                if cls == "Frame":
                    try:
                        w.configure(bg=p["root"])
                    except Exception:
                        pass
                elif cls == "Label":
                    try:
                        w.configure(bg=p["root"], fg=p["text_sub"] if w is not getattr(self, "proc_summary", None) else p["text_main"])
                    except Exception:
                        pass
                for ch in w.winfo_children():
                    style_proc(ch)
            style_proc(proc_page)
            if hasattr(self, "proc_summary"):
                self.proc_summary.configure(bg=p["root"], fg=p["text_sub"])
        style.configure(
            "Vertical.TScrollbar",
            background=p["side"],
            troughcolor=p["root"],
            bordercolor=p["root"],
            arrowcolor=p["text_sub"],
            relief="flat",
        )
        def style_subtree(root_w):
            for w in root_w.winfo_children():
                cls = w.winfo_class()
                if cls in ("Frame", "Labelframe"):
                    try:
                        w.configure(bg=p["root"])
                    except Exception:
                        pass
                elif cls == "Label":
                    try:
                        w.configure(bg=p["root"], fg=p["text_sub"])
                    except Exception:
                        pass
                elif cls == "Button":
                    cur_bg = str(w.cget("bg")).lower()
                    if cur_bg not in ("#c42b1c", "#2b6cb0"):
                        try:
                            w.configure(
                                bg=p["btn_bg"],
                                fg=p["text_main"],
                                activebackground=p["btn_hover"],
                                activeforeground=p["text_main"],
                                relief="flat",
                                bd=0,
                                highlightthickness=1,
                                highlightbackground=p["border"],
                            )
                        except Exception:
                            pass
                style_subtree(w)

        for tab_key in ("processes", "history", "startup", "users", "details", "services"):
            tab_frame = self.pages.get(tab_key)
            if tab_frame is not None:
                tab_frame.configure(bg=p["root"])
                style_subtree(tab_frame)

        if hasattr(self, "proc_summary"):
            self.proc_summary.configure(bg=p["root"], fg=p["text_main"])
        self._paint_nav()


    def _paint_nav(self):
        p = self.palette
        self.nav_rail.configure(bg=p["side"])
        for ch in self.nav_rail.winfo_children():
            if ch.winfo_class() == "Frame":
                ch.configure(bg=p["side"])
                for sub in ch.winfo_children():
                    if sub.winfo_class() == "Frame":
                        continue
                    try:
                        sub.configure(bg=p["side"])
                    except Exception:
                        pass
        if hasattr(self, "menu_icon"):
            self.menu_icon.configure(bg=p["side"])
            draw_fluent_nav_icon(self.menu_icon, "menu", p["text_main"], 18)
        if hasattr(self, "menu_lbl"):
            self.menu_lbl.configure(bg=p["side"], fg=p["text_main"])
        for item in getattr(self, "nav_items_ui", []):
            key = item[0]
            row, ind = item[3], item[4]
            active = (key == self.active_page)
            fg = p["text_main"] if active else p["text_sub"]
            row.configure(bg=p["side"])
            ind.configure(bg=p["accent"] if active else p["side"])
            if len(item) >= 7:
                ic, lbl = item[5], item[6]
                ic.configure(bg=p["side"])
                lbl.configure(bg=p["side"], fg=fg)
                draw_fluent_nav_icon(ic, key, fg, 18)
            else:
                btn = item[5]
                btn.configure(bg=p["side"], fg=fg)
        cfg_active = (self.active_page == "settings")
        cfg_fg = p["text_main"] if cfg_active else p["text_sub"]
        self.cfg_ind.configure(bg=p["accent"] if cfg_active else p["side"])
        if hasattr(self, "cfg_icon"):
            self.cfg_icon.configure(bg=p["side"])
            draw_fluent_nav_icon(self.cfg_icon, "settings", cfg_fg, 18)
        self.cfg_btn.configure(bg=p["side"], fg=cfg_fg)



    def _switch_page(self, page: str):
        self.active_page = page
        for f in self.pages.values():
            f.pack_forget()
        self.pages[page].pack(fill="both", expand=True)
        titles = {k: l for k, _, l in self.PAGES}
        titles["settings"] = "Configurações"
        self.page_title.configure(text=titles.get(page, page))
        self._paint_nav()
        self._refresh_active_page()

    def _select_metric(self, metric: str):
        self.active_metric = metric
        self._apply_theme()
        self.main_graph.set_values(self.hist[metric])

    def _start_drag(self, e):
        self._drag_x, self._drag_y = e.x_root - self.winfo_x(), e.y_root - self.winfo_y()

    def _on_drag(self, e):
        if not self.is_maximized:
            self.geometry(f"+{e.x_root - self._drag_x}+{e.y_root - self._drag_y}")

    def _minimize(self):
        self.overrideredirect(False)
        self.iconify()
        self.bind("", lambda e: (self.unbind(""), self.after(50, lambda: self.overrideredirect(True))))

    def _toggle_maximize(self):
        if not self.is_maximized:
            self._prev_geom = self.geometry()
            self.geometry(f"{self.winfo_screenwidth()}x{self.winfo_screenheight() - 34}+0+0")
            self.is_maximized = True
        else:
            self.geometry(getattr(self, "_prev_geom", "1220x740"))
            self.is_maximized = False

    def _run_new_task(self):
        cmd = simpledialog.askstring("Executar nova tarefa", "Digite o comando ou aplicativo:", parent=self)
        if cmd:
            try:
                subprocess.Popen(cmd, shell=True)
            except Exception as e:
                messagebox.showerror("Erro", str(e), parent=self)

    def _kill_proc_tree(self):
        sel = self.proc_tree.selection()
        if not sel:
            return
        pid = int(self.proc_tree.item(sel[0], "values")[0])
        try:
            p = psutil.Process(pid)
            for c in p.children(recursive=True):
                c.terminate()
            p.terminate()
            self.after(300, self._refresh_processes)
        except Exception as e:
            messagebox.showerror("Erro", str(e), parent=self)

    def _efficiency_mode(self):
        sel = self.proc_tree.selection()
        if not sel:
            return
        pid = int(self.proc_tree.item(sel[0], "values")[0])
        try:
            psutil.Process(pid).nice(15)
            messagebox.showinfo("Modo de eficiência", f"PID {pid} ajustado para baixa prioridade (nice 15).", parent=self)
        except Exception as e:
            messagebox.showerror("Modo de eficiência", str(e), parent=self)

    def _kill_detail_proc(self):
        sel = self.details_tree.selection()
        if not sel:
            return
        pid = int(self.details_tree.item(sel[0], "values")[0])
        try:
            psutil.Process(pid).terminate()
            self.after(300, self._refresh_details)
        except Exception as e:
            messagebox.showerror("Erro", str(e), parent=self)

    def _toggle_startup_item(self):
        sel = self.startup_tree.selection()
        if not sel:
            return
        vals = self.startup_tree.item(sel[0], "values")
        path = vals[3]
        if path.endswith(".desktop") and os.path.exists(path):
            cp = configparser.ConfigParser(interpolation=None)
            cp.optionxform = str
            cp.read(path, encoding="utf-8")
            sec = "Desktop Entry" if cp.has_section("Desktop Entry") else cp.sections()[0]
            hidden = cp.get(sec, "Hidden", fallback="false").lower() == "true"
            cp.set(sec, "Hidden", "false" if hidden else "true")
            with open(path, "w", encoding="utf-8") as f:
                cp.write(f)
            self._refresh_startup()

    def _svc_action(self, action: str):
        sel = self.svc_tree.selection()
        if not sel:
            return
        unit = self.svc_tree.item(sel[0], "values")[0]
        try:
            subprocess.check_call(["systemctl", "--user", action, unit], timeout=5)
            self._refresh_services()
        except Exception:
            if shutil.which("pkexec"):
                try:
                    subprocess.check_call(["pkexec", "systemctl", action, unit], timeout=10)
                    self._refresh_services()
                    return
                except Exception as e2:
                    messagebox.showerror("Serviços", str(e2), parent=self)
                    return
            messagebox.showerror("Serviços", f"Não foi possível executar {action} em {unit}.", parent=self)

    def _filter_match(self, *parts) -> bool:
        raw_q = self.search_var.get().strip()
        q = "" if raw_q == "Pesquisar por nome ou PID" else raw_q.lower()
        if not q:
            return True
        return any(q in str(x).lower() for x in parts)

    def _sort_tree(self, tree, col, numeric=False):
        items = [(tree.set(k, col), k) for k in tree.get_children("")]
        rev = getattr(self, f"_sort_rev_{col}", False)
        def key_fn(pair):
            txt = pair[0]
            if numeric:
                m = re.search(r"-?[0-9]+(?:\.[0-9]+)?", txt.replace(",", "."))
                return float(m.group(0)) if m else -1.0
            return txt.lower()
        items.sort(key=key_fn, reverse=rev)
        setattr(self, f"_sort_rev_{col}", not rev)
        for idx, (_, k) in enumerate(items):
            tree.move(k, "", idx)

    def _open_selected_proc_dir(self):
        sel = self.proc_tree.selection()
        if not sel:
            return
        pid = int(self.proc_tree.item(sel[0], "values")[0])
        try:
            exe = psutil.Process(pid).exe()
            if not open_file_location(exe):
                messagebox.showinfo("Local do arquivo", exe, parent=self)
        except Exception as e:
            messagebox.showerror("Local do arquivo", str(e), parent=self)

    def _refresh_processes(self):
        rows = []
        for p in psutil.process_iter(["pid", "name", "status", "cpu_percent", "memory_info", "io_counters"]):
            try:
                info = p.info
                name = info["name"] or "?"
                pid = info["pid"]
                if not self._filter_match(pid, name):
                    continue
                mem_mb = info["memory_info"].rss / (1024 * 1024) if info["memory_info"] else 0.0
                io = info["io_counters"]
                io_tot_mb = (io.read_bytes + io.write_bytes) / (1024 * 1024) if io else 0.0
                prev_io = getattr(self, "_prev_proc_io", {}).get(pid)
                if not hasattr(self, "_prev_proc_io"):
                    self._prev_proc_io = {}
                dt_s = max(0.2, self.interval_ms / 1000.0)
                if prev_io is not None and io is not None:
                    disk_rate_mbs = max(0.0, ((io.read_bytes + io.write_bytes) - prev_io) / (1024 * 1024) / dt_s)
                else:
                    disk_rate_mbs = 0.0
                if io is not None:
                    self._prev_proc_io[pid] = io.read_bytes + io.write_bytes
                rows.append((pid, name, info["status"] or "", info["cpu_percent"] or 0.0, mem_mb, disk_rate_mbs))
                h = self.app_history.setdefault(name, {"cpu": 0.0, "net": 0.0, "disk": 0.0})
                h["cpu"] = round(h["cpu"] + (info["cpu_percent"] or 0.0) * dt_s, 2)
                h["disk"] = round(io_tot_mb, 2)
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                continue
        rows.sort(key=lambda r: (r[4], r[3]), reverse=True)
        if not hasattr(self, 'proc_tree'):
            return
        self.proc_tree.delete(*self.proc_tree.get_children())
        for pid, name, st, cpu, mem_mb, io_mb in rows[:150]:
            self.proc_tree.insert("", "end", values=(pid, name, st, f"{cpu:.1f}%", f"{mem_mb:.1f} MB", f"{io_mb:.1f} MB/s", "0 Mbps"))

    def _refresh_history(self):
        if not hasattr(self, 'hist_tree'):
            return
        self.hist_tree.delete(*self.hist_tree.get_children())
        items = sorted(self.app_history.items(), key=lambda kv: kv[1].get("cpu", 0.0), reverse=True)
        for app, d in items[:150]:
            if self._filter_match(app):
                self.hist_tree.insert("", "end", values=(app, f"{d.get('cpu', 0.0):.1f}", f"{d.get('net', 0.0):.1f}", f"{d.get('disk', 0.0):.1f}"))

    def _refresh_startup(self):
        if not hasattr(self, 'startup_tree'):
            return
        self.startup_tree.delete(*self.startup_tree.get_children())
        auto_dir = os.path.expanduser("~/.config/autostart")
        for f in sorted(glob.glob(os.path.join(auto_dir, "*.desktop"))):
            cp = configparser.ConfigParser(interpolation=None)
            cp.optionxform = str
            cp.read(f, encoding="utf-8")
            sec = "Desktop Entry" if cp.has_section("Desktop Entry") else (cp.sections()[0] if cp.sections() else None)
            if not sec:
                continue
            name = cp.get(sec, "Name", fallback=os.path.basename(f))
            hidden = cp.get(sec, "Hidden", fallback="false").lower() == "true"
            if self._filter_match(name, f):
                self.startup_tree.insert("", "end", values=(name, "Desabilitado" if hidden else "Habilitado", "autostart", f))

    def _refresh_users(self):
        if not hasattr(self, 'users_tree'):
            return
        self.users_tree.delete(*self.users_tree.get_children())
        active = {u.name for u in psutil.users()}
        try:
            with open("/etc/passwd", "r", encoding="utf-8") as f:
                for line in f:
                    parts = line.strip().split(":")
                    if len(parts) < 7:
                        continue
                    user, uid, shell = parts[0], int(parts[2]), parts[6]
                    if uid >= 1000 or user == "root":
                        if self._filter_match(user, uid):
                            self.users_tree.insert("", "end", values=(user, uid, "Ativo" if user in active else "Desconectado", shell))
        except Exception:
            pass

    def _refresh_details(self):
        if not hasattr(self, 'details_tree'):
            return
        self.details_tree.delete(*self.details_tree.get_children())
        for p in psutil.process_iter(["pid", "name", "username", "nice", "num_threads", "cmdline"]):
            try:
                info = p.info
                cmd = " ".join(info["cmdline"] or []) or (info["name"] or "")
                if self._filter_match(info["pid"], info["name"], info["username"], cmd):
                    self.details_tree.insert("", "end", values=(info["pid"], info["name"], info["username"] or "", info["nice"], info["num_threads"], cmd[:120]))
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                continue

    def _refresh_services(self):
        if not hasattr(self, 'svc_tree'):
            return
        self.svc_tree.delete(*self.svc_tree.get_children())
        if not shutil.which("systemctl"):
            return
        try:
            out = subprocess.check_output(["systemctl", "--user", "list-units", "--type=service", "--no-legend", "--plain"], stderr=subprocess.DEVNULL, text=True, timeout=3)
            for line in out.splitlines():
                parts = line.split(None, 4)
                if len(parts) >= 4:
                    unit, load, active, sub = parts[:4]
                    desc = parts[4] if len(parts) > 4 else ""
                    if self._filter_match(unit, desc):
                        self.svc_tree.insert("", "end", values=(unit, load, active, sub, desc))
        except Exception:
            pass

    def _refresh_active_page(self):
        if not getattr(self, "_ui_ready", False):
            return
        m = {
            "processes": self._refresh_processes,
            "history": self._refresh_history,
            "startup": self._refresh_startup,
            "users": self._refresh_users,
            "details": self._refresh_details,
            "services": self._refresh_services,
        }.get(self.active_page)
        if m:
            m()


    def _tick(self):
        now = time.time()
        dt = max(0.2, now - self.prev_time)
        self.prev_time = now

        per_core = psutil.cpu_percent(percpu=True) or [0.0]
        for idx, val in enumerate(per_core):
            if idx >= len(self.core_history):
                self.core_history.append([0.0] * 40)
            self.core_history[idx].append(val)
            self.core_history[idx] = self.core_history[idx][-40:]

        cpu_pct = sum(per_core) / max(1, len(per_core))
        freq = psutil.cpu_freq()
        freq_ghz = (freq.current / 1000.0) if freq and freq.current else 0.0
        temp = get_cpu_temp()

        mem = psutil.virtual_memory()
        mem_used_gb = mem.used / (1024 ** 3)
        mem_tot_gb = mem.total / (1024 ** 3)
        swap = psutil.swap_memory()

        disk_io = psutil.disk_io_counters()
        if disk_io and self.prev_disk:
            disk_bps = max(0.0, ((disk_io.read_bytes + disk_io.write_bytes) - (self.prev_disk.read_bytes + self.prev_disk.write_bytes)) / dt)
        else:
            disk_bps = 0.0
        self.prev_disk = disk_io
        disk_pct = min(100.0, (disk_bps / (150 * 1024 * 1024)) * 100.0)
        du = psutil.disk_usage("/")

        net_io = psutil.net_io_counters()
        if net_io and self.prev_net:
            sent_kbps = max(0.0, ((net_io.bytes_sent - self.prev_net.bytes_sent) * 8 / 1000.0) / dt)
            recv_kbps = max(0.0, ((net_io.bytes_recv - self.prev_net.bytes_recv) * 8 / 1000.0) / dt)
        else:
            sent_kbps = recv_kbps = 0.0
        self.prev_net = net_io
        net_pct = min(100.0, ((sent_kbps + recv_kbps) / 10000.0) * 100.0)

        gpu_telem = get_gpu_telemetry() if "get_gpu_telemetry" in globals() else {}
        samples = {"cpu": cpu_pct, "mem": mem.percent, "disk": disk_pct, "net": net_pct}
        for key, *_ in self.gpus:
            samples[key] = float(gpu_telem.get(key, {}).get("util", 0.0))

        for k, v in samples.items():
            self.hist[k].append(v)
            self.hist[k] = self.hist[k][-60:]
            if k in self.hw_cards:
                self.hw_cards[k][1].push(v)

        if "cpu" in self.hw_cards:
            self.hw_cards["cpu"][4].configure(text=f"{cpu_pct:.0f}%  {freq_ghz:.2f} GHz")
        if "mem" in self.hw_cards:
            self.hw_cards["mem"][4].configure(text=f"{mem_used_gb:.1f}/{mem_tot_gb:.1f} GB ({mem.percent:.0f}%)")
        if "disk" in self.hw_cards:
            self.hw_cards["disk"][4].configure(text=f"SSD  {disk_pct:.0f}%")
        if "net" in self.hw_cards:
            self.hw_cards["net"][4].configure(text=f"E: {sent_kbps:.0f}  R: {recv_kbps:.0f} Kbps")
        for key, _, name in self.gpus:
            if key in self.hw_cards:
                short = name.split(" ")[0] if name else "GPU"
                self.hw_cards[key][4].configure(text=f"{short}  {samples.get(key, 0.0):.0f}%")

        if hasattr(self, "proc_summary"):
            self.proc_summary.configure(
                text=f"CPU {cpu_pct:.0f}%  |  Memória {mem.percent:.0f}%  |  Disco {disk_pct:.0f}%  |  Rede {net_pct:.0f}%"
            )

        m = self.active_metric
        self.main_graph.apply_palette(self._metric_color(m), self.palette)
        self.main_graph.set_values(self.hist.get(m, [0.0] * 60))
        self.uptime_v.configure(text=format_uptime(self.boot_time))

        ci = self.cpu_info
        if m == "mem":
            self.detail_title.configure(text="Memória")
            self.detail_hw.configure(text=f"{mem_tot_gb:.1f} GB RAM")
            self.graph_sub.configure(text="Uso de memória")
            self.graph_max.configure(text=f"{mem_tot_gb:.1f} GB")
            self.s1_l.configure(text="Em uso")
            self.s1_v.configure(text=f"{mem_used_gb:.1f} GB")
            self.s2_l.configure(text="Disponível")
            self.s2_v.configure(text=f"{mem.available / (1024**3):.1f} GB")
            rows = [
                ("Total:", f"{mem_tot_gb:.1f} GB"),
                ("Em uso:", f"{mem_used_gb:.1f} GB"),
                ("Livre:", f"{mem.free / (1024**3):.1f} GB"),
                ("Swap usada:", f"{swap.used / (1024**3):.1f} GB"),
                ("Swap total:", f"{swap.total / (1024**3):.1f} GB"),
                ("Ocupação:", f"{mem.percent:.0f}%"),
            ]
        elif m == "disk":
            self.detail_title.configure(text="Disco 0 (/)")
            self.detail_hw.configure(text="Armazenamento Principal (SSD / NVMe)")
            self.graph_sub.configure(text="Tempo de atividade")
            self.graph_max.configure(text="100%")
            self.s1_l.configure(text="Atividade")
            self.s1_v.configure(text=f"{disk_pct:.0f}%")
            self.s2_l.configure(text="Taxa E/S")
            self.s2_v.configure(text=f"{disk_bps / (1024**2):.1f} MB/s")
            rows = [
                ("Ponto de montagem:", "/"),
                ("Capacidade:", f"{du.total / (1024**3):.0f} GB"),
                ("Usado:", f"{du.used / (1024**3):.1f} GB"),
                ("Livre:", f"{du.free / (1024**3):.1f} GB"),
                ("Ocupação:", f"{du.percent:.1f}%"),
                ("Controlador:", "SATA / NVMe"),
            ]
        elif m == "net":
            self.detail_title.configure(text="Rede")
            self.detail_hw.configure(text="Interfaces de Rede")
            self.graph_sub.configure(text="Taxa de transferência")
            self.graph_max.configure(text="10 Mbps")
            self.s1_l.configure(text="Enviar")
            self.s1_v.configure(text=f"{sent_kbps:.0f} Kbps")
            self.s2_l.configure(text="Receber")
            self.s2_v.configure(text=f"{recv_kbps:.0f} Kbps")
            rows = [
                ("Enviado total:", f"{(net_io.bytes_sent if net_io else 0) / (1024**2):.1f} MB"),
                ("Recebido total:", f"{(net_io.bytes_recv if net_io else 0) / (1024**2):.1f} MB"),
                ("Pacotes env.:", str(net_io.packets_sent if net_io else 0)),
                ("Pacotes rec.:", str(net_io.packets_recv if net_io else 0)),
                ("", ""),
                ("", ""),
            ]
        elif m.startswith("gpu"):
            gpu_map = {k: (lbl, name) for k, lbl, name in self.gpus}
            lbl, name = gpu_map.get(m, ("GPU", "Controlador de Vídeo"))
            ginfo = gpu_telem.get(m, {})
            self.detail_title.configure(text=lbl)
            self.detail_hw.configure(text=name)
            self.graph_sub.configure(text="% de Utilização")
            self.graph_max.configure(text="100%")
            self.s1_l.configure(text="Utilização")
            self.s1_v.configure(text=f"{float(ginfo.get('util', 0.0)):.0f}%")
            self.s2_l.configure(text="Memória")
            self.s2_v.configure(text=str(ginfo.get("mem_txt", "N/D")))
            rows = [
                ("Dispositivo:", name[:36]),
                ("Temperatura:", str(ginfo.get("temp", "N/D"))),
                ("Barramento:", "PCIe"),
                ("Estado:", "Ativo"),
                ("", ""),
                ("", ""),
            ]
        else:
            self.detail_title.configure(text="CPU")
            self.detail_hw.configure(text=ci["model"])
            self.graph_sub.configure(text="Grade de núcleos lógicos" if self.cpu_per_core else "% de Utilização")
            self.graph_max.configure(text="100%")
            self.s1_l.configure(text="Utilização")
            self.s1_v.configure(text=f"{cpu_pct:.0f}%")
            self.s2_l.configure(text="Velocidade")
            self.s2_v.configure(text=f"{freq_ghz:.2f} GHz")
            rows = [
                ("Fabricante:", ci["vendor"]),
                ("Velocidade base:", ci["base_ghz"]),
                ("Soquetes:", ci["sockets"]),
                ("Núcleos físicos:", ci["cores"]),
                ("Processadores lógicos:", ci["logical"]),
                ("Temp. / Caches:", f"Temp: {temp}" if temp != "N/D" else f"{ci['l1']} / {ci['l2']} / {ci['l3']}"),
            ]

        for (lk, lv), (kt, vt) in zip(self.tech_rows, rows):
            lk.configure(text=kt)
            lv.configure(text=vt)

        if int(now) % 15 == 0:
            save_app_history(self.app_history)

        self._refresh_active_page()
        self.after(self.interval_ms, self._tick)



if __name__ == "__main__":
    app = WinTaskManagerFull()
    app.mainloop()
