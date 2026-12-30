#!/usr/bin/env python3
import json, os, subprocess, time, tkinter as tk

THEME = {
    "bg": "#1b1c1f", "surface": "#25272b", "border": "#34373d",
    "hover": "#2f3238", "active": "#3a3e46", "text": "#f3f4f6",
    "sub": "#a8adb8", "accent": "#4cc2ff",
}

def launch(cmd):
    try:
        subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    except Exception:
        pass

def show_desktop():
    launch(["i3-msg", "workspace", "desktop"])

def get_i3_windows():
    try:
        out = subprocess.check_output(["i3-msg", "-t", "get_tree"], stderr=subprocess.DEVNULL, text=True, timeout=1.5)
        root = json.loads(out)
    except Exception:
        return []
    wins = []
    def walk(node):
        if not isinstance(node, dict):
            return
        if node.get("type") in ("con", "floating_con") and node.get("name") and node.get("id"):
            if node.get("window") is not None or node.get("app_id") is not None or node.get("window_properties"):
                wins.append((node["id"], str(node["name"]), bool(node.get("focused"))))
        for k in ("nodes", "floating_nodes"):
            for ch in node.get(k, []):
                walk(ch)
    walk(root)
    return wins

class Win11Taskbar(tk.Tk):
    def __init__(self):
        super().__init__()
        self.height = 44
        self.screen_w = self.winfo_screenwidth()
        self.screen_h = self.winfo_screenheight()
        y_pos = max(0, self.screen_h - self.height - 28)
        self.overrideredirect(True)
        self.attributes("-topmost", False)
        self.configure(bg=THEME["bg"])
        self.geometry(f"{self.screen_w}x{self.height}+0+{y_pos}")
        tk.Frame(self, bg=THEME["border"], height=1).pack(fill="x", side="top")
        self.bar = tk.Frame(self, bg=THEME["bg"], height=self.height - 1)
        self.bar.pack(fill="both", expand=True)
        self.left = tk.Frame(self.bar, bg=THEME["bg"])
        self.left.pack(side="left", fill="both", expand=True, padx=(8, 8))
        tk.Label(self.left, text="i3 · X11", bg=THEME["bg"], fg=THEME["sub"], font=("Sans", 9, "bold")).pack(side="left", padx=(0, 8), pady=8)
        self.win_list_frame = tk.Frame(self.left, bg=THEME["bg"])
        self.win_list_frame.pack(side="left", fill="both", expand=True, pady=4)
        self.right = tk.Frame(self.bar, bg=THEME["bg"])
        self.right.pack(side="right", fill="y", padx=(0, 4))
        self.clock_frame = tk.Frame(self.right, bg=THEME["bg"], padx=6)
        self.clock_frame.pack(side="left", fill="y", pady=3)
        self.time_lbl = tk.Label(self.clock_frame, text="00:00", bg=THEME["bg"], fg=THEME["text"], font=("Sans", 9, "bold"))
        self.time_lbl.pack(anchor="e")
        self.date_lbl = tk.Label(self.clock_frame, text="01/01/2026", bg=THEME["bg"], fg=THEME["sub"], font=("Sans", 8))
        self.date_lbl.pack(anchor="e")
        self._last_win_sig = None
        self._update_clock()
        self._refresh_windows()

    def _focus_window(self, con_id):
        launch(["i3-msg", f"[con_id={con_id}]", "focus"])

    def _refresh_windows(self):
        wins = get_i3_windows()[:10]
        sig = tuple((w[0], w[1][:24], w[2]) for w in wins)
        if sig != self._last_win_sig:
            self._last_win_sig = sig
            for ch in self.win_list_frame.winfo_children():
                ch.destroy()
            for con_id, title, focused in wins:
                short = title if len(title) <= 22 else title[:20] + "…"
                btn = tk.Label(
                    self.win_list_frame, text=short,
                    bg=THEME["active"] if focused else THEME["surface"],
                    fg=THEME["accent"] if focused else THEME["text"],
                    font=("Sans", 8, "bold" if focused else "normal"),
                    padx=8, pady=4, cursor="hand2"
                )
                btn.pack(side="left", padx=2)
                btn.bind("<Button-1>", lambda _e, cid=con_id: self._focus_window(cid))
        self.after(1500, self._refresh_windows)

    def _update_clock(self):
        now = time.localtime()
        self.time_lbl.configure(text=time.strftime("%H:%M", now))
        self.date_lbl.configure(text=time.strftime("%d/%m/%Y", now))
        self.after(1000, self._update_clock)

if __name__ == "__main__":
    Win11Taskbar().mainloop()
