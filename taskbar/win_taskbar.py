import re
import configparser
#!/usr/bin/env python3
import json, os, subprocess, time, tkinter as tk
THEME = {"bg": "#1b1c1f", "surface": "#25272b", "border": "#34373d", "hover": "#2f3238", "active": "#3a3e46", "text": "#f3f4f6", "sub": "#a8adb8", "accent": "#4cc2ff"}
def launch(cmd):
    try: subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    except Exception: pass
def show_desktop(): launch(["i3-msg", "workspace", "desktop"])
def get_i3_windows():
    try:
        out = subprocess.check_output(["i3-msg", "-t", "get_tree"], stderr=subprocess.DEVNULL, text=True, timeout=1.5)
        root = json.loads(out)
    except Exception: return []
    wins = []
    def walk(n):
        if not isinstance(n, dict): return
        if n.get("type") in ("con", "floating_con") and n.get("name") and n.get("id"):
            if n.get("window") is not None or n.get("app_id") is not None or n.get("window_properties"):
                wins.append((n["id"], str(n["name"]), bool(n.get("focused"))))
        for k in ("nodes", "floating_nodes"):
            for c in n.get(k, []): walk(c)
    walk(root)
    return wins

def resolve_icon_path(icon_val: str, name: str = ""):
    if not icon_val:
        return None
    raw = icon_val.strip()
    if os.path.isabs(raw) and os.path.isfile(raw):
        return raw
    base = os.path.splitext(raw)[0]
    search_roots = [
        os.path.expanduser("~/.local/share/icons"),
        "/usr/share/icons",
        "/usr/share/pixmaps",
    ]
    sizes = ["48x48", "64x64", "32x32", "128x128", "256x256", "24x24", "scalable"]
    exts = [".png", ".xpm", ".svg"]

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


def _is_brave_pwa(cleaned, name, fname):
    exec_s = " ".join(cleaned).lower()
    fn_l = fname.lower()
    nl = (name or "").lower()
    if any(k in fn_l for k in ("chrome-", "brave-", "crx_", "webapp", "pwa")):
        if fn_l not in ("brave-browser.desktop", "brave.desktop"):
            return True
    if any(k in exec_s for k in ("app-id=", "--app=", "--profile-directory=", "crx_")):
        return True
    if "brave" in nl and nl not in ("brave", "brave browser", "brave web browser"):
        return True
    return False


def _sanitize_desktop_apps(raw_apps):
    items = list(raw_apps.values()) if isinstance(raw_apps, dict) else list(raw_apps or [])
    cleaned, brave_kept = [], False
    for entry in items:
        if isinstance(entry, (list, tuple)):
            name = entry[0] if len(entry) > 0 else ""
            cmd = entry[1] if len(entry) > 1 else []
            ico = entry[2] if len(entry) > 2 else ""
        else:
            name, cmd, ico = str(entry), [], ""
        cmd_s = " ".join(cmd) if isinstance(cmd, (list, tuple)) else str(cmd or "")
        blob = f"{name} {cmd_s} {ico or ''}".lower()
        if any(k in blob for k in (
            "app-id=", "--app=", "--profile-directory=", "crx_",
            "brave-origin", "brave_origin", "cmkncekebbebpfilplodngbpllndjkfo",
            "remote desktop", "área de trabalho remota",
        )):
            continue
        if "brave-browser" in blob or str(name).strip().lower() == "brave web browser":
            if brave_kept:
                continue
            brave_kept = True
        cleaned.append(entry)
    cleaned.sort(key=lambda e: (e[0] if isinstance(e, (list, tuple)) and e else str(e)).lower())
    return cleaned

def load_desktop_apps():
    dirs = [
        "/usr/share/applications",
        os.path.expanduser("~/.local/share/applications"),
    ]
    apps = []
    seen_keys = set()
    brave_kept = 0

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
            if sec.get("Hidden", "false").lower() == "true":
                continue
            name = sec.get("Name", "").strip()
            exec_cmd = sec.get("Exec", "").strip()
            icon_val = sec.get("Icon", "").strip()
            if not name or not exec_cmd:
                continue

            cleaned = [tok for tok in exec_cmd.split() if not tok.startswith("%")]
            if not cleaned:
                continue

            if _is_brave_pwa(cleaned, name, fname):
                continue

            exe_base = os.path.basename(cleaned[0]).lower()
            if exe_base in ("brave", "brave-browser"):
                if brave_kept >= 1:
                    continue
                brave_kept += 1

            norm_name = re.sub(r"\s+", " ", name.lower()).strip()
            dedup_key = (norm_name, exe_base)
            if dedup_key in seen_keys:
                continue
            seen_keys.add(dedup_key)

            icon_path = resolve_icon_path(icon_val, name)
            apps.append((name, cleaned, icon_path))

    apps.sort(key=lambda item: item[0].lower())
    return _sanitize_desktop_apps(apps)



def _fallback_icon_photo(label: str, size: int = 20):
    import tkinter as tk
    ch = (label or "?").strip()[:1].upper() or "?"
    img = tk.PhotoImage(width=size, height=size)
    # Fundo azul discreto estilo Windows 11 + borda sutil
    img.put("#1e3a5f", to=(0, 0, size, size))
    img.put("#4da3ff", to=(0, 0, size, 1))
    img.put("#4da3ff", to=(0, size - 1, size, size))
    # Ponto central simples para diferenciar de slot vazio
    pad = max(4, size // 4)
    img.put("#dcebff", to=(pad, pad, size - pad, size - pad))
    return img

class Win11Taskbar(tk.Tk):
    def __init__(self):
        super().__init__()
        self.height = 48
        self.screen_w, self.screen_h = self.winfo_screenwidth(), self.winfo_screenheight()
        y_pos = max(0, self.screen_h - self.height)
        self.overrideredirect(True)
        self.attributes("-topmost", False)
        self.configure(bg=THEME["bg"])
        self.geometry(f"{self.screen_w}x{self.height}+0+{y_pos}")
        tk.Frame(self, bg=THEME["border"], height=1).pack(fill="x", side="top")
        self.bar = tk.Frame(self, bg=THEME["bg"], height=self.height - 1)
        self.bar.pack(fill="both", expand=True)
        self.left = tk.Frame(self.bar, bg=THEME["bg"])
        self.left.pack(side="left", fill="both", expand=True, padx=(10, 6))
        tk.Label(self.left, text="X11 · i3", bg=THEME["bg"], fg=THEME["sub"], font=("Sans", 9)).pack(side="left", padx=(0, 8), pady=10)
        self.win_list_frame = tk.Frame(self.left, bg=THEME["bg"])
        self.win_list_frame.pack(side="left", fill="both", expand=True, pady=6)
        self.right = tk.Frame(self.bar, bg=THEME["bg"])
        self.right.pack(side="right", fill="y", padx=(0, 4))
        self.tray = tk.Canvas(self.right, width=76, height=24, bg=THEME["bg"], highlightthickness=0, bd=0)
        self.tray.pack(side="left", padx=(0, 6), pady=10)
        self._draw_tray()
        self.clock_frame = tk.Frame(self.right, bg=THEME["bg"], padx=6)
        self.clock_frame.pack(side="left", fill="y", pady=4)
        self.time_lbl = tk.Label(self.clock_frame, text="00:00", bg=THEME["bg"], fg=THEME["text"], font=("Sans", 9, "bold"))
        self.time_lbl.pack(anchor="e")
        self.date_lbl = tk.Label(self.clock_frame, text="01/01/2026", bg=THEME["bg"], fg=THEME["sub"], font=("Sans", 8))
        self.date_lbl.pack(anchor="e")
        for cw in (self.clock_frame, self.time_lbl, self.date_lbl):
            cw.configure(cursor="hand2")
            cw.bind("<Button-1>", lambda _e: self._open_calendar_popup())
        self.show_desk = tk.Frame(self.right, bg=THEME["border"], width=4, cursor="hand2")
        self.show_desk.pack(side="left", fill="y", padx=(6, 0), pady=8)
        self.show_desk.bind("<Button-1>", lambda _e: show_desktop())
        self.center = tk.Frame(self.bar, bg=THEME["bg"])
        self.center.pack(side="right", fill="y", padx=(0, 8))
        self._make_icon_btn(self.center, "start", self._open_start_menu, width=38)
        self._make_search_pill(self.center)
        self._make_icon_btn(self.center, "taskview", show_desktop, width=36)
        self._make_icon_btn(self.center, "files", lambda: launch(["xdg-open", os.path.expanduser("~")]), width=38)
        self._make_icon_btn(self.center, "browser", lambda: launch(["brave-browser"]), width=38)
        self._make_icon_btn(self.center, "taskmgr", lambda: launch(["/home/tyago/.local/bin/win-task-manager"]), width=38)
        self._make_icon_btn(self.center, "term", lambda: launch(["x-terminal-emulator"]), width=38)
        self._last_win_sig = None
        self._update_clock()
        self._refresh_windows()

    def _make_icon_btn(self, parent, kind, cmd, width=38):
        wrap=tk.Frame(parent,bg=THEME["bg"],width=width,height=36,cursor="hand2"); wrap.pack(side="left",padx=2,pady=5); wrap.pack_propagate(False)
        c=tk.Canvas(wrap,width=22,height=22,bg=THEME["bg"],highlightthickness=0,bd=0,cursor="hand2"); c.place(relx=0.5,rely=0.5,anchor="center"); self._draw_icon(c,kind)
        for w in (wrap,c): w.bind("<Button-1>",lambda _e,fn=cmd:fn())
    def _draw_icon(self, c, kind):
        c.delete("all")
        fg = THEME["text"]
        acc = THEME["accent"]
        if kind == "start":
            for coords in ((2, 2, 10, 10), (12, 2, 20, 10), (2, 12, 10, 20), (12, 12, 20, 20)):
                c.create_rectangle(*coords, fill=acc, outline=acc)
        elif kind == "taskview":
            c.create_rectangle(3, 5, 11, 17, outline=fg, width=1.4)
            c.create_rectangle(13, 5, 19, 11, outline=acc, width=1.4)
            c.create_rectangle(13, 13, 19, 17, outline=fg, width=1.4)
        elif kind == "files":
            c.create_polygon(3, 6, 9, 6, 11, 8, 19, 8, 19, 18, 3, 18, outline=fg, fill=THEME["surface"], width=1.3)
        elif kind == "browser":
            c.create_oval(3, 3, 19, 19, outline=acc, width=1.6)
            c.create_oval(7, 7, 15, 15, outline=fg, width=1.3)
        elif kind == "taskmgr":
            c.create_rectangle(3, 4, 19, 18, outline=fg, width=1.3)
            c.create_line(5, 13, 9, 9, 13, 14, 17, 7, fill=acc, width=1.6)
        elif kind == "term":
            c.create_rectangle(3, 4, 19, 18, outline=fg, width=1.4)
            c.create_line(6, 9, 10, 12, 6, 15, fill=acc, width=1.6)
            c.create_line(12, 15, 17, 15, fill=fg, width=1.5)
        else:
            fb = _fallback_icon_photo(kind or "App", size=18)
            if not hasattr(self, "_icon_refs"):
                self._icon_refs = []
            self._icon_refs.append(fb)
            c.create_image(11, 11, image=fb)
    def _make_search_pill(self, parent):
        pill=tk.Frame(parent,bg=THEME["surface"],highlightbackground=THEME["border"],highlightthickness=1,height=30,cursor="hand2")
        pill.pack(side="left",padx=(4,6),pady=8)
        for w in (pill,): w.bind("<Button-1>",lambda _e:launch(["/home/tyago/.local/bin/win-task-manager"]))
    def _draw_tray(self):
        c=self.tray; c.delete("all")
        c.create_rectangle(60,9,72,16,outline=THEME["text"],width=1.3)
    def _win_kind(self, title):
        t = (title or '').lower()
        if any(k in t for k in ("brave", "chrome", "firefox", "browser")):
            return "browser"
        if any(k in t for k in ("term", "bash", "zsh", "alacritty", "kitty", "foot")):
            return "term"
        if any(k in t for k in ("task", "monitor", "gerenciador")):
            return "taskmgr"
        if any(k in t for k in ("files", "arquivos", "thunar", "nautilus", "dolphin")):
            return "files"
        return "taskview"

    def _open_win_menu(self, event, con_id):
        m = tk.Menu(
            self,
            tearoff=0,
            bg=THEME["surface"],
            fg=THEME["text"],
            activebackground=THEME["active"],
            activeforeground=THEME["text"],
            bd=1,
            relief="flat",
        )
        m.add_command(label="Focar janela", command=lambda: launch(["i3-msg", f"[con_id={con_id}]", "focus"]))
        m.add_command(label="Alternar flutuante", command=lambda: launch(["i3-msg", f"[con_id={con_id}]", "floating toggle"]))
        m.add_separator()
        m.add_command(label="Fechar janela", command=lambda: launch(["i3-msg", f"[con_id={con_id}]", "kill"]))
        m.tk_popup(event.x_root, max(0, event.y_root - 105))
    def _refresh_windows(self):
        wins = get_i3_windows()[:8]
        sig = tuple((w[0], w[1][:24], w[2]) for w in wins)
        if sig != self._last_win_sig:
            self._last_win_sig = sig
            for ch in self.win_list_frame.winfo_children(): ch.destroy()
            for con_id, title, focused in wins:
                bg = THEME["active"] if focused else THEME["surface"]
                fg = THEME["accent"] if focused else THEME["text"]
                item = tk.Frame(self.win_list_frame, bg=bg, cursor="hand2")
                item.pack(side="left", padx=2)
                ic = tk.Canvas(item, width=18, height=18, bg=bg, highlightthickness=0, bd=0)
                ic.pack(side="left", padx=(6, 4), pady=3)
                self._draw_icon(ic, self._win_kind(title))
                short = title if len(title) <= 18 else title[:16] + "…"
                lbl = tk.Label(item, text=short, bg=bg, fg=fg, font=("Sans", 8, "bold" if focused else "normal"), padx=4, pady=3)
                lbl.pack(side="left", padx=(0, 6))
                for w in (item, ic, lbl):
                    w.bind("<Button-1>", lambda _e, cid=con_id: launch(["i3-msg", f"[con_id={cid}]", "focus"]))
                    w.bind("<Button-3>", lambda e, cid=con_id: self._open_win_menu(e, cid))
        self.after(1500, self._refresh_windows)

    def _open_start_menu(self):
        print('[START_MENU] open', file=sys.stderr, flush=True)
        # Fecha instancia anterior se existir
        prev = getattr(self, "_start_popup", None)
        if prev is not None and prev.winfo_exists():
            prev.destroy()
            self._start_popup = None
            return

        pop = tk.Toplevel(self)
        self._start_popup = pop
        pop.overrideredirect(True)
        pop.attributes("-topmost", True)
        pop.configure(bg=THEME["border"])

        w, h = 540, 420
        x = max(8, (self.screen_w - w) // 2)
        y = max(8, self.winfo_y() - h - 6)
        pop.geometry(f"{w}x{h}+{x}+{y}")

        card = tk.Frame(pop, bg=THEME["surface"], padx=14, pady=12)
        card.pack(fill="both", expand=True, padx=1, pady=1)

        # Barra de pesquisa
        search_var = tk.StringVar()
        search_wrap = tk.Frame(card, bg=THEME["bg"], highlightbackground=THEME["border"], highlightthickness=1)
        search_wrap.pack(fill="x", pady=(0, 10))
        tk.Label(search_wrap, text="Pesquisar", bg=THEME["bg"], fg=THEME["sub"], font=("Sans", 8), padx=8).pack(side="left")
        entry = tk.Entry(search_wrap, textvariable=search_var, bg=THEME["bg"], fg=THEME["text"], insertbackground=THEME["text"], relief="flat", font=("Sans", 9))
        entry.pack(side="left", fill="x", expand=True, padx=(0, 8), pady=6)

        # Area rolavel para grelha de apps
        canvas = tk.Canvas(card, bg=THEME["surface"], highlightthickness=0, bd=0)
        sb = tk.Scrollbar(card, orient="vertical", command=canvas.yview)
        grid = tk.Frame(canvas, bg=THEME["surface"])
        grid.bind("<Configure>", lambda _e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.create_window((0, 0), window=grid, anchor="nw")
        canvas.configure(yscrollcommand=sb.set)
        canvas.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")

        apps = load_desktop_apps() if "load_desktop_apps" in globals() else []
        refs = []

        def _load_photo(icon_path, name):
            # Tenta Pillow para PNG/JPG/ICO, senao PhotoImage nativo, senao fallback
            if icon_path and os.path.isfile(icon_path):
                ext = os.path.splitext(icon_path)[1].lower()
                if ext in (".png", ".jpg", ".jpeg", ".gif"):
                    try:
                        from PIL import Image, ImageTk
                        im = Image.open(icon_path).resize((28, 28))
                        ph = ImageTk.PhotoImage(im)
                        refs.append(ph)
                        return ph
                    except Exception:
                        try:
                            ph = tk.PhotoImage(file=icon_path)
                            refs.append(ph)
                            return ph
                        except Exception:
                            pass
            fb = _fallback_icon_photo(name or "App", size=28)
            refs.append(fb)
            return fb

        def _render_grid(*_args):
            for ch in grid.winfo_children():
                ch.destroy()
            q = search_var.get().strip().lower()
            filtered = []
            for item in apps:
                if isinstance(item, (list, tuple)) and len(item) >= 2 and item[0] and item[1]:
                    name = str(item[0])
                    cmd = item[1]
                    ico = item[2] if len(item) > 2 else ""
                    if not q or q in name.lower():
                        filtered.append((name, cmd, ico))
            cols = 4
            for idx, (name, cmd, ico) in enumerate(filtered[:32]):
                r, c = divmod(idx, cols)
                cell = tk.Frame(grid, bg=THEME["bg"], width=116, height=76, cursor="hand2")
                cell.grid(row=r, column=c, padx=4, pady=4, sticky="nsew")
                cell.grid_propagate(False)
                ph = _load_photo(ico, name)
                lbl_i = tk.Label(cell, image=ph, bg=THEME["bg"])
                lbl_i.pack(pady=(8, 2))
                short = name if len(name) <= 15 else name[:13] + "…"
                lbl_t = tk.Label(cell, text=short, bg=THEME["bg"], fg=THEME["text"], font=("Sans", 8))
                lbl_t.pack()
                def _run(c_cmd=cmd):
                    pop.destroy()
                    launch(c_cmd)
                for w in (cell, lbl_i, lbl_t):
                    w.bind("<Button-1>", lambda _e, fn=_run: fn())

        search_var.trace_add("write", _render_grid)
        _render_grid()

        # Rodape com acoes rapidas
        foot = tk.Frame(card, bg=THEME["surface"])
        foot.pack(fill="x", pady=(8, 0))
        tk.Button(foot, text="Gerenciador", bg=THEME["active"], fg=THEME["text"], relief="flat", padx=8, pady=4,
                  command=lambda: (pop.destroy(), launch(["/home/tyago/.local/bin/win-task-manager"]))).pack(side="left", padx=(0, 6))
        tk.Button(foot, text="Terminal", bg=THEME["bg"], fg=THEME["text"], relief="flat", padx=8, pady=4,
                  command=lambda: (pop.destroy(), launch(["x-terminal-emulator"]))).pack(side="left", padx=(0, 6))
        tk.Button(foot, text="Fechar barra", bg=THEME["bg"], fg=THEME["sub"], relief="flat", padx=8, pady=4,
                  command=lambda: (pop.destroy(), self.destroy())).pack(side="right")

        pop._icon_refs = refs
        pop.bind("<Escape>", lambda _e: pop.destroy())
        entry.focus_set()
        pop.lift()

    def _which(self, cmd):
        return shutil_which(cmd)

    def _get_net_status(self):
        if self._which("nmcli"):
            try:
                out = subprocess.check_output(
                    ["nmcli", "-t", "-f", "ACTIVE,SSID,SIGNAL", "dev", "wifi"],
                    text=True,
                    stderr=subprocess.DEVNULL,
                    timeout=1.5,
                )
                for line in out.splitlines():
                    parts = line.split(":")
                    if len(parts) >= 2 and parts[0] in ("yes", "sim"):
                        ssid = parts[1] or "Wi-Fi"
                        sig = parts[2] if len(parts) > 2 else ""
                        return f"Conectado · {ssid}" + (f" ({sig}%)" if sig else "")
                dev = subprocess.check_output(
                    ["nmcli", "-t", "-f", "DEVICE,TYPE,STATE", "dev"],
                    text=True,
                    stderr=subprocess.DEVNULL,
                    timeout=1.5,
                )
                for line in dev.splitlines():
                    parts = line.split(":")
                    if len(parts) >= 3 and parts[1] == "ethernet" and parts[2] == "connected":
                        return f"Cabo · {parts[0]}"
                return "Desconectado"
            except Exception:
                pass
        return "Rede indisponível"

    def _toggle_wifi(self):
        if not self._which("nmcli"):
            return
        try:
            state = subprocess.check_output(["nmcli", "radio", "wifi"], text=True, stderr=subprocess.DEVNULL).strip()
            target = "off" if state == "enabled" else "on"
            launch(["nmcli", "radio", "wifi", target])
        except Exception:
            pass

    def _get_volume(self):
        if self._which("pactl"):
            try:
                mute_out = subprocess.check_output(
                    ["pactl", "get-sink-mute", "@DEFAULT_SINK@"],
                    text=True,
                    stderr=subprocess.DEVNULL,
                    timeout=1.5,
                ).lower()
                muted = "yes" in mute_out or "sim" in mute_out
                vol_out = subprocess.check_output(
                    ["pactl", "get-sink-volume", "@DEFAULT_SINK@"],
                    text=True,
                    stderr=subprocess.DEVNULL,
                    timeout=1.5,
                )
                for tok in vol_out.replace(",", " ").split():
                    if tok.endswith("%"):
                        return int(tok[:-1]), muted
            except Exception:
                pass
        if self._which("amixer"):
            try:
                out = subprocess.check_output(["amixer", "sget", "Master"], text=True, stderr=subprocess.DEVNULL, timeout=1.5)
                muted = "[off]" in out.lower()
                for tok in out.replace("[", " ").replace("]", " ").split():
                    if tok.endswith("%"):
                        return int(tok[:-1]), muted
            except Exception:
                pass
        return 50, False

    def _set_volume(self, val):
        val = max(0, min(100, int(float(val))))
        if self._which("pactl"):
            launch(["pactl", "set-sink-volume", "@DEFAULT_SINK@", f"{val}%"])
        elif self._which("amixer"):
            launch(["amixer", "-q", "sset", "Master", f"{val}%"])

    def _toggle_mute(self):
        if self._which("pactl"):
            launch(["pactl", "set-sink-mute", "@DEFAULT_SINK@", "toggle"])
        elif self._which("amixer"):
            launch(["amixer", "-q", "sset", "Master", "toggle"])

    def _get_battery_info(self):
        base = "/sys/class/power_supply"
        if not os.path.isdir(base):
            return "Sem bateria (Desktop / AC)"
        for name in sorted(os.listdir(base)):
            p_dir = os.path.join(base, name)
            type_p = os.path.join(p_dir, "type")
            try:
                if os.path.isfile(type_p) and open(type_p).read().strip() != "Battery":
                    continue
                cap = open(os.path.join(p_dir, "capacity")).read().strip() if os.path.isfile(os.path.join(p_dir, "capacity")) else "?"
                status = open(os.path.join(p_dir, "status")).read().strip() if os.path.isfile(os.path.join(p_dir, "status")) else ""
                return f"{name}: {cap}% ({status})"
            except Exception:
                continue
        return "Sem bateria (Desktop / AC)"

    def _open_tray_popup(self, section, x_anchor):
        self._close_popup("_tray_popup")
        w, h = 290, 210
        x = max(8, min(self.screen_w - w - 8, x_anchor - w // 2))
        y = max(8, self.screen_h - self.height - h - 8)

        pop = tk.Toplevel(self)
        self._tray_popup = pop
        pop.overrideredirect(True)
        pop.attributes("-topmost", True)
        pop.configure(bg=THEME["border"])
        pop.geometry(f"{w}x{h}+{x}+{y}")
        pop.update_idletasks()
        pop.lift()
        try:
            pop.attributes("-topmost", True)
        except Exception:
            pass

        card = tk.Frame(pop, bg=THEME["surface"])
        card.pack(fill="both", expand=True, padx=1, pady=1)

        if section == "hidden":
            tk.Label(card, text="Itens ocultos & utilitários", bg=THEME["surface"], fg=THEME["text"], font=("Sans", 10, "bold"), anchor="w").pack(fill="x", padx=14, pady=(12, 6))
            for label, cmd in (
                ("Gerenciador de Tarefas", ["/home/tyago/.local/bin/win-task-manager"]),
                ("Abrir Pasta Pessoal", ["xdg-open", os.path.expanduser("~")]),
                ("Terminal", ["x-terminal-emulator"]),
            ):
                b = tk.Button(card, text=label, command=lambda c=cmd: (self._close_popup("_tray_popup"), launch(c)), bg=THEME["bg"], fg=THEME["text"], relief="flat", bd=0, padx=12, pady=7, anchor="w", cursor="hand2")
                b.pack(fill="x", padx=14, pady=3)
        elif section == "net":
            tk.Label(card, text="Rede e Wi-Fi", bg=THEME["surface"], fg=THEME["text"], font=("Sans", 10, "bold"), anchor="w").pack(fill="x", padx=14, pady=(12, 4))
            tk.Label(card, text=self._get_net_status(), bg=THEME["surface"], fg=THEME["accent"], font=("Sans", 9), anchor="w").pack(fill="x", padx=14, pady=(0, 12))
            tk.Button(card, text="Alternar Wi-Fi", command=self._toggle_wifi, bg=THEME["hover"], fg=THEME["text"], relief="flat", bd=0, padx=12, pady=7, cursor="hand2").pack(fill="x", padx=14, pady=4)
        elif section == "audio":
            vol, muted = self._get_volume()
            tk.Label(card, text="Saída de áudio", bg=THEME["surface"], fg=THEME["text"], font=("Sans", 10, "bold"), anchor="w").pack(fill="x", padx=14, pady=(12, 4))
            scale = tk.Scale(card, from_=0, to=100, orient="horizontal", bg=THEME["surface"], fg=THEME["text"], highlightthickness=0, troughcolor=THEME["bg"], activebackground=THEME["accent"], command=self._set_volume)
            scale.set(vol)
            scale.pack(fill="x", padx=14, pady=6)
            tk.Button(card, text="Desmutar" if muted else "Mudo", command=self._toggle_mute, bg=THEME["hover"], fg=THEME["danger"] if not muted else THEME["accent"], relief="flat", bd=0, padx=12, pady=6, cursor="hand2").pack(fill="x", padx=14, pady=4)
        elif section == "power":
            tk.Label(card, text="Energia e bateria", bg=THEME["surface"], fg=THEME["text"], font=("Sans", 10, "bold"), anchor="w").pack(fill="x", padx=14, pady=(12, 6))
            tk.Label(card, text=self._get_battery_info(), bg=THEME["surface"], fg=THEME["text"], font=("Sans", 9), anchor="w", wraplength=250).pack(fill="x", padx=14, pady=6)

        tk.Button(card, text="Fechar", command=lambda: self._close_popup("_tray_popup"), bg=THEME["bg"], fg=THEME["sub"], relief="flat", bd=0, pady=5, cursor="hand2").pack(side="bottom", fill="x", padx=14, pady=10)
        pop.bind("<Escape>", lambda _e: self._close_popup("_tray_popup"))

    def _open_calendar_popup(self):
        import calendar
        self._close_popup("_tray_popup")
        now = time.localtime()
        w, h = 290, 250
        x = max(8, self.screen_w - w - 12)
        y = max(8, self.screen_h - self.height - h - 8)

        pop = tk.Toplevel(self)
        self._tray_popup = pop
        pop.overrideredirect(True)
        pop.attributes("-topmost", True)
        pop.configure(bg=THEME["border"])
        pop.geometry(f"{w}x{h}+{x}+{y}")
        pop.update_idletasks()
        pop.lift()
        try:
            pop.attributes("-topmost", True)
        except Exception:
            pass

        card = tk.Frame(pop, bg=THEME["surface"])
        card.pack(fill="both", expand=True, padx=1, pady=1)

        month_title = f"{calendar.month_name[now.tm_mon]} {now.tm_year}"
        tk.Label(card, text=month_title, bg=THEME["surface"], fg=THEME["text"], font=("Sans", 10, "bold")).pack(pady=(12, 6))

        cal_text = calendar.month(now.tm_year, now.tm_mon)
        lbl = tk.Label(card, text=cal_text, bg=THEME["surface"], fg=THEME["text"], font=("Monospace", 9), justify="left")
        lbl.pack(padx=12, pady=4)

        tk.Button(card, text="Fechar", command=lambda: self._close_popup("_tray_popup"), bg=THEME["bg"], fg=THEME["sub"], relief="flat", bd=0, pady=5, cursor="hand2").pack(side="bottom", fill="x", padx=14, pady=10)
        pop.bind("<Escape>", lambda _e: self._close_popup("_tray_popup"))

    def _update_clock(self):
        now = time.localtime()
        self.time_lbl.configure(text=time.strftime("%H:%M", now))
        self.date_lbl.configure(text=time.strftime("%d/%m/%Y", now))
        self.after(1000, self._update_clock)
if __name__ == "__main__":
    Win11Taskbar().mainloop()

    def _draw_tray(self):
        c=self.tray; c.delete("all")
        c.create_line(8,14,12,10,16,14,fill=THEME["sub"],width=1.4)
        c.create_arc(24,9,40,23,start=45,extent=90,style="arc",outline=THEME["text"],width=1.5)
        c.create_oval(31,17,33,19,fill=THEME["text"],outline=THEME["text"])
        c.create_polygon(46,10,50,10,54,7,54,17,50,14,46,14,fill=THEME["text"],outline=THEME["text"])
        c.create_rectangle(60,9,72,16,outline=THEME["text"],width=1.3)
        c.create_rectangle(62,11,70,14,fill=THEME["accent"],outline="")
        c.create_rectangle(72,11,74,14,fill=THEME["text"],outline="")
    def _make_icon_btn(self, parent, kind, cmd, width=38):
        wrap=tk.Frame(parent,bg=THEME["bg"],width=width,height=36,cursor="hand2"); wrap.pack(side="left",padx=2,pady=5); wrap.pack_propagate(False)
        c=tk.Canvas(wrap,width=22,height=22,bg=THEME["bg"],highlightthickness=0,bd=0,cursor="hand2"); c.place(relx=0.5,rely=0.5,anchor="center"); self._draw_icon(c,kind)
        for w in (wrap,c): w.bind("<Button-1>",lambda _e,fn=cmd:fn())
    def _draw_icon(self, c, kind):
        c.delete("all")
        if kind=="start":
            for coords in ((2,2,10,10),(12,2,20,10),(2,12,10,20),(12,12,20,20)): c.create_rectangle(*coords,fill=THEME["accent"],outline=THEME["accent"])
        else: c.create_rectangle(4,5,18,17,outline=THEME["text"],width=1.4)
    def _make_search_pill(self, parent):
        pill=tk.Frame(parent,bg=THEME["surface"],highlightbackground=THEME["border"],highlightthickness=1,height=30,cursor="hand2")
        pill.pack(side="left",padx=(4,6),pady=8)
        for w in (pill,): w.bind("<Button-1>",lambda _e:launch(["/home/tyago/.local/bin/win-task-manager"]))
    def _draw_tray(self):
        c=self.tray; c.delete("all")
        c.create_rectangle(60,9,72,16,outline=THEME["text"],width=1.3)
    def _refresh_windows(self):
        wins=get_i3_windows()[:8]
        sig=tuple((w[0],w[1][:24],w[2]) for w in wins)
        if sig!=self._last_win_sig:
            self._last_win_sig=sig
            for ch in self.win_list_frame.winfo_children(): ch.destroy()
            for con_id,title,focused in wins:
                short=title if len(title)<=20 else title[:18]+"…"
                btn=tk.Label(self.win_list_frame,text=short,bg=THEME["active"] if focused else THEME["surface"],fg=THEME["accent"] if focused else THEME["text"],font=("Sans",8,"bold" if focused else "normal"),padx=8,pady=4,cursor="hand2")
                btn.pack(side="left",padx=2); btn.bind("<Button-1>",lambda _e,cid=con_id:launch(["i3-msg",f"[con_id={cid}]","focus"]))
        self.after(1500,self._refresh_windows)
    def _open_start_menu(self):
        m=tk.Menu(self,tearoff=0,bg=THEME["surface"],fg=THEME["text"],activebackground=THEME["active"],activeforeground=THEME["text"],bd=1,relief="flat")
        m.add_command(label="Gerenciador de Tarefas",command=lambda:launch(["/home/tyago/.local/bin/win-task-manager"]))
        m.add_command(label="Arquivos",command=lambda:launch(["xdg-open",os.path.expanduser("~")]))
        m.add_command(label="Terminal",command=lambda:launch(["x-terminal-emulator"]))
        m.add_command(label="Brave Browser",command=lambda:launch(["brave-browser"]))
        m.add_separator(); m.add_command(label="Fechar barra",command=self.destroy)
        m.tk_popup(max(0,(self.screen_w//2)-110),max(0,self.winfo_y()-155))
    def _update_clock(self):
        now=time.localtime(); self.time_lbl.configure(text=time.strftime("%H:%M",now)); self.date_lbl.configure(text=time.strftime("%d/%m/%Y",now)); self.after(1000,self._update_clock)
    def _make_icon_btn(self, parent, kind, cmd, width=38):
        wrap = tk.Frame(parent, bg=THEME["bg"], width=width, height=36, cursor="hand2")
        wrap.pack(side="left", padx=2, pady=5)
        wrap.pack_propagate(False)
        c = tk.Canvas(wrap, width=22, height=22, bg=THEME["bg"], highlightthickness=0, bd=0, cursor="hand2")
        c.place(relx=0.5, rely=0.5, anchor="center")
        self._draw_icon(c, kind)
        for w in (wrap, c):
            w.bind("<Button-1>", lambda _e, fn=cmd: fn())

    def _draw_icon(self, c, kind):
        c.delete("all")
        fg = THEME["text"]
        acc = THEME["accent"]
        if kind == "start":
            for coords in ((2, 2, 10, 10), (12, 2, 20, 10), (2, 12, 10, 20), (12, 12, 20, 20)):
                c.create_rectangle(*coords, fill=acc, outline=acc)
        elif kind == "search":
            c.create_oval(4, 4, 14, 14, outline=fg, width=1.6)
            c.create_line(13, 13, 19, 19, fill=fg, width=1.8)
        elif kind == "taskview":
            c.create_rectangle(3, 5, 11, 17, outline=fg, width=1.4)
            c.create_rectangle(13, 5, 19, 11, outline=acc, width=1.4)
            c.create_rectangle(13, 13, 19, 17, outline=fg, width=1.4)
        elif kind == "files":
            c.create_polygon(3, 6, 9, 6, 11, 8, 19, 8, 19, 18, 3, 18, outline=fg, fill=THEME["surface"], width=1.3)
        elif kind == "term":
            c.create_rectangle(3, 4, 19, 18, outline=fg, width=1.4)
            c.create_line(6, 9, 10, 12, fill=acc, width=1.6)
            c.create_line(10, 12, 6, 15, fill=acc, width=1.6)
            c.create_line(12, 15, 17, 15, fill=fg, width=1.5)
        else:
            fb = _fallback_icon_photo(kind or "App", size=18)
            if not hasattr(self, "_icon_refs"):
                self._icon_refs = []
            self._icon_refs.append(fb)
            c.create_image(11, 11, image=fb)

    def _make_search_pill(self, parent):
        pill = tk.Frame(parent, bg=THEME["surface"], highlightbackground=THEME["border"], highlightthickness=1, height=30, cursor="hand2")
        pill.pack(side="left", padx=(4, 6), pady=8)
        lbl = tk.Label(pill, text="Buscar", bg=THEME["surface"], fg=THEME["text"], font=("Sans", 8), padx=8)
        lbl.pack(side="left")
        for w in (pill, lbl):
            w.bind("<Button-1>", lambda _e: self._open_start_menu())

    def _draw_tray(self):
        c = self.tray
        c.delete("all")
        fg = THEME["text"]
        acc = THEME["accent"]
        # Rede
        c.create_arc(6, 10, 22, 24, start=35, extent=110, style="arc", outline=fg, width=1.4)
        c.create_oval(13, 17, 15, 19, fill=fg, outline=fg)
        # Som
        c.create_polygon(32, 11, 36, 11, 40, 8, 40, 18, 36, 15, 32, 15, fill=fg, outline=fg)
        c.create_arc(38, 9, 46, 17, start=-60, extent=120, style="arc", outline=fg, width=1.3)
        # Bateria
        c.create_rectangle(56, 9, 72, 17, outline=fg, width=1.4)
        c.create_rectangle(58, 11, 69, 15, fill=acc, outline="")
        c.create_rectangle(72, 11, 75, 15, fill=fg, outline=fg)

    def _refresh_windows(self):
        wins = get_i3_windows()[:8]
        sig = tuple((w[0], w[1][:24], w[2]) for w in wins)
        if sig != self._last_win_sig:
            self._last_win_sig = sig
            for ch in self.win_list_frame.winfo_children():
                ch.destroy()
            for con_id, title, focused in wins:
                short = title if len(title) <= 20 else title[:18] + "…"
                btn = tk.Label(
                    self.win_list_frame,
                    text=short,
                    bg=THEME["active"] if focused else THEME["surface"],
                    fg=THEME["accent"] if focused else THEME["text"],
                    font=("Sans", 8, "bold" if focused else "normal"),
                    padx=8,
                    pady=4,
                    cursor="hand2",
                )
                btn.pack(side="left", padx=2)
                btn.bind("<Button-1>", lambda _e, cid=con_id: launch(["i3-msg", f"[con_id={cid}]", "focus"]))
        self.after(1500, self._refresh_windows)

    def _open_start_menu(self):
        m = tk.Menu(
            self,
            tearoff=0,
            bg=THEME["surface"],
            fg=THEME["text"],
            activebackground=THEME["active"],
            activeforeground=THEME["text"],
            bd=1,
            relief="flat",
        )
        apps = load_desktop_apps() if "load_desktop_apps" in globals() else []
        added = 0
        for item in apps[:16]:
            if isinstance(item, (list, tuple)) and len(item) >= 2:
                name, cmd = item[0], item[1]
                if name and cmd:
                    m.add_command(label=str(name), command=lambda c=cmd: launch(c))
                    added += 1
        if added:
            m.add_separator()
        m.add_command(label="Gerenciador de Tarefas", command=lambda: launch(["/home/tyago/.local/bin/win-task-manager"]))
        m.add_command(label="Arquivos", command=lambda: launch(["xdg-open", os.path.expanduser("~")]))
        m.add_command(label="Terminal", command=lambda: launch(["x-terminal-emulator"]))
        m.add_separator()
        m.add_command(label="Fechar barra", command=self.destroy)
        m.tk_popup(max(0, (self.screen_w // 2) - 130), max(0, self.winfo_y() - 320))

    def _update_clock(self):
        now = time.localtime()
        self.time_lbl.configure(text=time.strftime("%H:%M", now))
        self.date_lbl.configure(text=time.strftime("%d/%m/%Y", now))
        self.after(1000, self._update_clock)
