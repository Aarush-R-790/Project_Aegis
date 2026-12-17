import math
import os
import threading
import tkinter as tk
from datetime import datetime

import customtkinter as ctk

try:
    import psutil
except ImportError:
    psutil = None

try:
    from backend.core.startup import configure_windows_startup
except ImportError:
    configure_windows_startup = None

ctk.set_appearance_mode("Dark")
ctk.set_default_color_theme("dark-blue")

# Design tokens
C = {
    "bg": "#05040A",
    "panel": "#0B0918",
    "card": "#130F26",
    "card_hi": "#1B1536",
    "feed": "#090714",
    "border": "#2E1065",
    "border_hi": "#5B21B6",
    "track": "#1F183D",
    "accent": "#7C3AED",
    "accent_hi": "#9333EA",
    "glow": "#C084FC",
    "pink": "#EC4899",
    "text": "#FAF5FF",
    "text_dim": "#A78BFA",
    "text_mute": "#8B7BB8",
    "user_bg": "#3B0764",
    "user_bd": "#9333EA",
    "ai_bg": "#130F26",
    "ai_bd": "#3B1E78",
    "err_bg": "#3B0A1E",
    "err_bd": "#F43F5E",
    "ok": "#34D399",
    "busy": "#FBBF24",
}

TAG_STYLES = {
    "HARDWARE": ("#1E1B4B", "#A78BFA"),
    "PROCESS": ("#172554", "#60A5FA"),
    "APP": ("#064E3B", "#34D399"),
    "SECURITY": ("#4C0519", "#FB7185"),
    "ERROR": ("#4C0519", "#FDA4AF"),
    "CHAT": ("#2E1065", "#DDD6FE"),
    "USER": ("#581C87", "#F5D0FE"),
}

FONT = "Segoe UI"


def lerp_color(c1: str, c2: str, t: float) -> str:
    t = max(0.0, min(1.0, t))
    a = [int(c1[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(c2[i:i + 2], 16) for i in (1, 3, 5)]
    return "#%02x%02x%02x" % tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def font(size=13, weight="normal"):
    return ctk.CTkFont(family=FONT, size=size, weight=weight)


def infer_tag(sender: str, text: str, is_error: bool = False) -> str:
    if sender.lower() == "you":
        return "USER"
    if is_error:
        return "ERROR"
    t = text.lower()
    if any(k in t for k in ("blocked", "protected", "denied", "security", "approval", "zero-trust")):
        return "SECURITY"
    if any(k in t for k in ("volume", "brightness", "muted", "unmuted", "cpu", "ram", "disk")):
        return "HARDWARE"
    if any(k in t for k in ("process", "pid", "terminated", "killed")):
        return "PROCESS"
    if any(k in t for k in ("launched", "opened", "locked")):
        return "APP"
    return "CHAT"


# Donut Gauge
class DonutGauge(ctk.CTkFrame):
    def __init__(self, parent, title: str, color: str, size: int = 72):
        super().__init__(
            parent, fg_color=C["card"], corner_radius=18,
            border_width=1, border_color=C["border"],
        )
        self.color = color
        self._current = 0.0
        self._target = 0.0
        self._animating = False

        self.canvas = tk.Canvas(
            self, width=size, height=size, bg=C["card"], highlightthickness=0
        )
        self.canvas.pack(side="left", padx=(12, 6), pady=10)

        pad = 7
        box = (pad, pad, size - pad, size - pad)
        self.canvas.create_oval(*box, outline=C["track"], width=7)
        self.arc = self.canvas.create_arc(
            *box, start=90, extent=0, style="arc", outline=color, width=7
        )
        self.value_text = self.canvas.create_text(
            size / 2, size / 2, text="--", fill=C["text"],
            font=(FONT, 11, "bold"),
        )

        info = ctk.CTkFrame(self, fg_color="transparent")
        info.pack(side="left", fill="both", expand=True, padx=(0, 10))
        ctk.CTkLabel(
            info, text=title, font=font(12, "bold"), text_color="#DDD6FE", anchor="w"
        ).pack(anchor="w", pady=(16, 0))
        self.detail = ctk.CTkLabel(
            info, text="—", font=font(11), text_color=C["text_mute"], anchor="w"
        )
        self.detail.pack(anchor="w")

    def set(self, percent: float, detail: str = ""):
        self._target = max(0.0, min(100.0, percent))
        if detail:
            self.detail.configure(text=detail)
        if not self._animating:
            self._animating = True
            self._tick()

    def _tick(self):
        diff = self._target - self._current
        if abs(diff) < 0.3:
            self._current = self._target
            self._animating = False
        else:
            self._current += diff * 0.25
            self.after(30, self._tick)
        extent = -min(359.9, self._current * 3.6)
        self.canvas.itemconfigure(self.arc, extent=extent)
        self.canvas.itemconfigure(self.value_text, text=f"{self._current:.0f}%")


class AegisUI(ctk.CTk):
    def __init__(self, orchestrator=None):
        super().__init__()
        self.orchestrator = orchestrator

        self._phase = 0.0
        self._status_color = C["glow"]
        self._status_text = "Ready"
        self._typing_frame = None
        self._typing_label = None
        self._typing_step = 0
        self._hero = None
        self._orb = None
        self._orb_rings = []
        self._wrap_labels = []
        self._resize_job = None
        self._history = []
        self._hist_idx = 0
        self._cpu_history = [0.0] * 48
        self._muted = False
        self._vol_job = None
        self._bri_job = None

        self.title("Project Aegis — Cognitive OS Bridge")
        self.geometry("1280x810")
        self.minsize(1100, 720)
        self.configure(fg_color=C["bg"])

        self.grid_columnconfigure(0, weight=0)
        self.grid_columnconfigure(1, weight=1)
        self.grid_columnconfigure(2, weight=0)
        self.grid_rowconfigure(0, weight=1)

        self._build_left_sidebar()
        self._build_center_console()
        self._build_right_telemetry()

        self.bind("<Control-l>", lambda e: self._clear_chat())
        self.bind("<Control-k>", lambda e: self.command_entry.focus())

        self._poll_system_metrics()
        self._animate_ambient()

        self._show_hero()
        self.display_message(
            "Aegis",
            "Neural bridge initialized. Zero-trust security policies are active "
            "and ready for your command.",
        )
        self.after(300, self.command_entry.focus)

    # 1. LEFT SIDEBAR (Brand + Quick Actions + App Launcher Grid)
    def _build_left_sidebar(self):
        self.sidebar = ctk.CTkFrame(
            self, width=268, corner_radius=26, fg_color=C["panel"],
            border_width=1, border_color=C["border"],
        )
        self.sidebar.grid(row=0, column=0, padx=(16, 8), pady=16, sticky="nsew")
        self.sidebar.grid_propagate(False)
        self.sidebar.grid_columnconfigure(0, weight=1)
        self.sidebar.grid_rowconfigure(19, weight=1)

        # Brand card
        brand = ctk.CTkFrame(
            self.sidebar, fg_color=C["card"], corner_radius=20,
            border_width=1, border_color=C["border_hi"],
        )
        brand.grid(row=0, column=0, padx=16, pady=(18, 14), sticky="ew")

        row = ctk.CTkFrame(brand, fg_color="transparent")
        row.pack(fill="x", padx=14, pady=12)
        badge = ctk.CTkFrame(row, width=42, height=42, corner_radius=21, fg_color=C["accent"])
        badge.pack(side="left")
        badge.pack_propagate(False)
        ctk.CTkLabel(badge, text="✦", font=font(18, "bold"), text_color="#FFFFFF").pack(expand=True)

        txt = ctk.CTkFrame(row, fg_color="transparent")
        txt.pack(side="left", padx=12)
        ctk.CTkLabel(txt, text="AEGIS", font=font(19, "bold"), text_color="#F5F3FF").pack(anchor="w")
        ctk.CTkLabel(txt, text="Cognitive OS Bridge", font=font(11), text_color=C["text_dim"]).pack(anchor="w")

        # New session button
        ctk.CTkButton(
            self.sidebar, text="＋  New Session", height=40, corner_radius=20,
            fg_color=C["accent"], hover_color=C["accent_hi"], text_color="#FFFFFF",
            font=font(13, "bold"), command=self._clear_chat,
        ).grid(row=1, column=0, padx=16, pady=(0, 14), sticky="ew")

        ctk.CTkLabel(
            self.sidebar, text="QUICK ACTIONS", font=font(11, "bold"), text_color="#6D28D9"
        ).grid(row=2, column=0, padx=22, pady=(0, 4), sticky="w")

        directives = [
            ("⚡", "System Metrics", "Check CPU and RAM usage"),
            ("🔮", "Active Processes", "List top running processes"),
            ("🛡", "Test Security Block", "Close explorer"),
            ("🔒", "Lock Screen", "Lock system"),
        ]
        self._quick_buttons = []
        for idx, (icon, title, cmd) in enumerate(directives, start=3):
            self._make_quick_row(idx, icon, title, cmd)

        # Quick App Launcher Grid
        ctk.CTkLabel(
            self.sidebar, text="APP LAUNCHER", font=font(11, "bold"), text_color="#6D28D9"
        ).grid(row=10, column=0, padx=22, pady=(14, 6), sticky="w")

        grid_frame = ctk.CTkFrame(self.sidebar, fg_color="transparent")
        grid_frame.grid(row=11, column=0, padx=14, pady=(0, 8), sticky="ew")
        grid_frame.grid_columnconfigure((0, 1), weight=1)

        apps = [
            ("🌐 Chrome", "Open chrome"),
            ("💻 VS Code", "Open vscode"),
            ("📁 Explorer", "Open explorer"),
            ("🧮 Calc", "Open calculator"),
            ("⚙ Settings", "Open settings"),
            ("🎵 Spotify", "Open spotify"),
        ]
        for i, (label, cmd) in enumerate(apps):
            r, c = divmod(i, 2)
            ctk.CTkButton(
                grid_frame, text=label, height=34, corner_radius=12,
                fg_color=C["card"], hover_color=C["user_bg"],
                border_width=1, border_color=C["border"],
                text_color="#EDE9FE", font=font(12, "bold"),
                command=lambda command=cmd: self._trigger_quick_command(command),
            ).grid(row=r, column=c, padx=3, pady=3, sticky="ew")

        # Bottom controls
        controls = ctk.CTkFrame(
            self.sidebar, fg_color=C["card"], corner_radius=18,
            border_width=1, border_color=C["border"],
        )
        controls.grid(row=20, column=0, padx=16, pady=16, sticky="ew")

        self.startup_var = ctk.BooleanVar(value=False)
        self.startup_switch = ctk.CTkSwitch(
            controls, text="Launch on Startup", variable=self.startup_var,
            font=font(12, "bold"), text_color="#DDD6FE",
            button_color=C["glow"], button_hover_color="#E879F9",
            progress_color=C["accent"], command=self._toggle_startup,
        )
        self.startup_switch.pack(anchor="w", padx=16, pady=(14, 10))

        self.clear_btn = ctk.CTkButton(
            controls, text="Clear Feed   (Ctrl+L)", height=34, corner_radius=17,
            fg_color="#1E173B", hover_color="#4C1D95", text_color="#C4B5FD",
            font=font(12, "bold"), command=self._clear_chat,
        )
        self.clear_btn.pack(fill="x", padx=14, pady=(0, 14))

    def _make_quick_row(self, row_idx, icon, title, cmd):
        row = ctk.CTkFrame(
            self.sidebar, height=38, corner_radius=19, fg_color=C["card"],
            border_width=1, border_color=C["border"],
        )
        row.grid(row=row_idx, column=0, padx=16, pady=3, sticky="ew")
        row.pack_propagate(False)

        icon_lbl = ctk.CTkLabel(
            row, text=icon, width=28, anchor="center",
            font=ctk.CTkFont(family="Segoe UI Emoji", size=14), text_color="#E9D5FF",
        )
        icon_lbl.pack(side="left", padx=(14, 6))
        title_lbl = ctk.CTkLabel(
            row, text=title, anchor="w", font=font(12, "bold"), text_color="#EDE9FE"
        )
        title_lbl.pack(side="left", fill="x", expand=True)

        def on_enter(_e):
            row.configure(fg_color="#3B0764")

        def on_leave(_e):
            x, y = self.winfo_pointerxy()
            w = self.winfo_containing(x, y)
            while w is not None:
                if w is row:
                    return
                w = w.master
            row.configure(fg_color=C["card"])

        def on_click(_e):
            self._trigger_quick_command(cmd)

        for w in (row, icon_lbl, title_lbl):
            w.bind("<Enter>", on_enter, add="+")
            w.bind("<Leave>", on_leave, add="+")
            w.bind("<Button-1>", on_click, add="+")
        self._quick_buttons.append(row)

    # 2. CENTER: STATUS BAR, CHAT FEED, INPUT
    def _build_center_console(self):
        self.workspace = ctk.CTkFrame(self, fg_color="transparent")
        self.workspace.grid(row=0, column=1, padx=8, pady=16, sticky="nsew")
        self.workspace.grid_columnconfigure(0, weight=1)
        self.workspace.grid_rowconfigure(1, weight=1)
        self.workspace.bind("<Configure>", self._on_workspace_resize)

        # Top bar
        self.topbar = ctk.CTkFrame(
            self.workspace, height=58, corner_radius=24, fg_color=C["panel"],
            border_width=1, border_color=C["border"],
        )
        self.topbar.grid(row=0, column=0, pady=(0, 10), sticky="ew")
        self.topbar.grid_columnconfigure(1, weight=1)

        status_pill = ctk.CTkFrame(self.topbar, corner_radius=18, fg_color=C["card"])
        status_pill.grid(row=0, column=0, padx=(16, 8), pady=12, sticky="w")
        self.status_dot = ctk.CTkLabel(status_pill, text="●", font=font(14), text_color=C["glow"])
        self.status_dot.pack(side="left", padx=(14, 4), pady=4)
        self.status_label = ctk.CTkLabel(
            status_pill, text="Ready", font=font(12, "bold"), text_color="#E9D5FF"
        )
        self.status_label.pack(side="left", padx=(0, 16), pady=4)

        ctk.CTkLabel(
            self.topbar, text="Neural Bridge  ·  Zero-Trust Mode",
            font=font(12), text_color=C["text_mute"],
        ).grid(row=0, column=1, sticky="w", padx=8)

        clock_pill = ctk.CTkFrame(self.topbar, corner_radius=18, fg_color="#1A1336")
        clock_pill.grid(row=0, column=2, padx=16, pady=12, sticky="e")
        self.clock_label = ctk.CTkLabel(
            clock_pill, text="", font=font(12, "bold"), text_color="#DDD6FE"
        )
        self.clock_label.pack(padx=14, pady=4)

        # Chat feed
        self.chat_feed = ctk.CTkScrollableFrame(
            self.workspace, corner_radius=24, fg_color=C["feed"],
            border_width=1, border_color="#24124D",
            scrollbar_button_color="#2E1065", scrollbar_button_hover_color="#5B21B6",
        )
        self.chat_feed.grid(row=1, column=0, pady=4, sticky="nsew")
        self.chat_feed.grid_columnconfigure(0, weight=1)

        # Input bar
        self.input_container = ctk.CTkFrame(
            self.workspace, fg_color="#0E0B1F", corner_radius=28,
            border_width=2, border_color="#4C1D95",
        )
        self.input_container.grid(row=2, column=0, pady=(10, 0), sticky="ew")
        self.input_container.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(
            self.input_container, text="✦", font=font(18, "bold"), text_color=C["glow"]
        ).grid(row=0, column=0, padx=(20, 4), pady=8)

        self.command_entry = ctk.CTkEntry(
            self.input_container,
            placeholder_text="Ask Aegis anything or control Windows…   (↑/↓ history · Ctrl+K focus)",
            height=46, border_width=0, fg_color="transparent",
            text_color=C["text"], placeholder_text_color="#6B5B95", font=font(14),
        )
        self.command_entry.grid(row=0, column=1, padx=6, pady=6, sticky="ew")
        self.command_entry.bind("<Return>", self._on_send_event)
        self.command_entry.bind("<FocusIn>", self._on_input_focus)
        self.command_entry.bind("<FocusOut>", self._on_input_blur)
        self.command_entry.bind("<Up>", self._history_prev)
        self.command_entry.bind("<Down>", self._history_next)

        self.send_button = ctk.CTkButton(
            self.input_container, text="Send  ↗", width=108, height=40,
            corner_radius=20, fg_color=C["accent"], hover_color=C["accent_hi"],
            text_color="#FFFFFF", font=font(13, "bold"), command=self._handle_send,
        )
        self.send_button.grid(row=0, column=2, padx=(4, 10), pady=6)

    # 3. RIGHT: TELEMETRY + HARDWARE SLIDERS + PROCESS GUARD + SHIELD
    def _build_right_telemetry(self):
        self.hud = ctk.CTkScrollableFrame(
            self, width=294, corner_radius=26, fg_color=C["panel"],
            border_width=1, border_color=C["border"],
            scrollbar_button_color="#2E1065", scrollbar_button_hover_color="#5B21B6",
        )
        self.hud.grid(row=0, column=2, padx=(8, 16), pady=16, sticky="nsew")

        ctk.CTkLabel(
            self.hud, text="SYSTEM VITALS", font=font(11, "bold"), text_color=C["text_dim"]
        ).pack(anchor="w", padx=18, pady=(10, 6))

        self.cpu_gauge = DonutGauge(self.hud, "CPU Load", "#A855F7")
        self.cpu_gauge.pack(fill="x", padx=10, pady=4)
        self.ram_gauge = DonutGauge(self.hud, "Memory", C["pink"])
        self.ram_gauge.pack(fill="x", padx=10, pady=4)
        self.disk_gauge = DonutGauge(self.hud, "Storage", "#8B5CF6")
        self.disk_gauge.pack(fill="x", padx=10, pady=4)

        # CPU Sparkline
        spark_card = ctk.CTkFrame(
            self.hud, fg_color=C["card"], corner_radius=18,
            border_width=1, border_color=C["border"],
        )
        spark_card.pack(fill="x", padx=10, pady=4)
        ctk.CTkLabel(
            spark_card, text="CPU history", font=font(11, "bold"), text_color=C["text_dim"]
        ).pack(anchor="w", padx=14, pady=(8, 0))
        self.spark = tk.Canvas(spark_card, height=40, bg=C["card"], highlightthickness=0)
        self.spark.pack(fill="x", padx=12, pady=(2, 8))

        # Hardware Controls
        hw = ctk.CTkFrame(
            self.hud, fg_color=C["card"], corner_radius=18,
            border_width=1, border_color=C["border_hi"],
        )
        hw.pack(fill="x", padx=10, pady=(8, 4))
        ctk.CTkLabel(
            hw, text="HARDWARE CONTROLS", font=font(11, "bold"), text_color=C["text_dim"]
        ).pack(anchor="w", padx=14, pady=(10, 6))

        vol_hdr = ctk.CTkFrame(hw, fg_color="transparent")
        vol_hdr.pack(fill="x", padx=14)
        ctk.CTkLabel(vol_hdr, text="🔊 Volume", font=font(12, "bold"), text_color="#EDE9FE").pack(side="left")
        self.vol_val = ctk.CTkLabel(vol_hdr, text="50%", font=font(11, "bold"), text_color=C["glow"])
        self.vol_val.pack(side="right")

        self.vol_slider = ctk.CTkSlider(
            hw, from_=0, to=100, number_of_steps=100,
            button_color=C["glow"], progress_color=C["accent"],
            command=self._on_volume_slide,
        )
        self.vol_slider.set(50)
        self.vol_slider.pack(fill="x", padx=14, pady=(4, 6))

        self.mute_btn = ctk.CTkButton(
            hw, text="Mute Speakers", height=30, corner_radius=15,
            fg_color="#1E173B", hover_color="#4C1D95", text_color="#DDD6FE",
            font=font(11, "bold"), command=self._toggle_mute,
        )
        self.mute_btn.pack(fill="x", padx=14, pady=(0, 10))

        bri_hdr = ctk.CTkFrame(hw, fg_color="transparent")
        bri_hdr.pack(fill="x", padx=14)
        ctk.CTkLabel(bri_hdr, text="☀ Brightness", font=font(12, "bold"), text_color="#EDE9FE").pack(side="left")
        self.bri_val = ctk.CTkLabel(bri_hdr, text="70%", font=font(11, "bold"), text_color=C["pink"])
        self.bri_val.pack(side="right")

        self.bri_slider = ctk.CTkSlider(
            hw, from_=0, to=100, number_of_steps=100,
            button_color=C["pink"], progress_color="#BE185D",
            command=self._on_brightness_slide,
        )
        self.bri_slider.set(70)
        self.bri_slider.pack(fill="x", padx=14, pady=(4, 12))

        # Quick Process Terminator
        proc_card = ctk.CTkFrame(
            self.hud, fg_color=C["card"], corner_radius=18,
            border_width=1, border_color=C["border"],
        )
        proc_card.pack(fill="x", padx=10, pady=4)
        ctk.CTkLabel(
            proc_card, text="PROCESS GUARD", font=font(11, "bold"), text_color=C["text_dim"]
        ).pack(anchor="w", padx=14, pady=(10, 6))

        proc_row = ctk.CTkFrame(proc_card, fg_color="transparent")
        proc_row.pack(fill="x", padx=12, pady=(0, 12))
        self.kill_entry = ctk.CTkEntry(
            proc_row, placeholder_text="e.g. notepad.exe",
            height=32, corner_radius=12, fg_color=C["bg"],
            border_color=C["border"], text_color=C["text"], font=font(12),
        )
        self.kill_entry.pack(side="left", fill="x", expand=True, padx=(0, 6))
        self.kill_entry.bind("<Return>", lambda _e: self._on_kill_clicked())
        ctk.CTkButton(
            proc_row, text="Kill", width=54, height=32, corner_radius=12,
            fg_color="#881337", hover_color="#BE123C", text_color="#FFE4E6",
            font=font(12, "bold"), command=self._on_kill_clicked,
        ).pack(side="right")

        # Security Shield
        sec = ctk.CTkFrame(
            self.hud, fg_color=C["card"], corner_radius=18,
            border_width=1, border_color="#4C1D95",
        )
        sec.pack(fill="x", padx=10, pady=(6, 12))
        ctk.CTkLabel(
            sec, text="🛡️  Security Shield", font=font(12, "bold"), text_color="#F3E8FF"
        ).pack(anchor="w", padx=14, pady=(10, 6))

        policies = [
            ("Action Whitelist", "Active"),
            ("Process Guard", "9 Protected"),
            ("Bounds Filter", "0 – 100%"),
            ("Approval Gate", "Enabled"),
        ]
        for name, state in policies:
            r = ctk.CTkFrame(sec, fg_color="transparent")
            r.pack(fill="x", padx=14, pady=3)
            ctk.CTkLabel(r, text=name, font=font(11), text_color=C["text_dim"]).pack(side="left")
            pill = ctk.CTkFrame(r, corner_radius=10, fg_color=C["border"])
            pill.pack(side="right")
            ctk.CTkLabel(
                pill, text=state, font=font(10, "bold"), text_color="#E879F9"
            ).pack(padx=9, pady=1)
        ctk.CTkFrame(sec, height=8, fg_color="transparent").pack()

    # Hardware Slider & Process Guard Callbacks
    def _on_volume_slide(self, value):
        lvl = int(round(value))
        self.vol_val.configure(text=f"{lvl}%")
        if self._vol_job:
            self.after_cancel(self._vol_job)
        self._vol_job = self.after(180, lambda: self._trigger_quick_command(f"Set volume to {lvl}"))

    def _toggle_mute(self):
        self._muted = not self._muted
        if self._muted:
            self.mute_btn.configure(text="Unmute Speakers", fg_color="#7F1D1D")
            self._trigger_quick_command("Mute volume")
        else:
            self.mute_btn.configure(text="Mute Speakers", fg_color="#1E173B")
            self._trigger_quick_command("Unmute volume")

    def _on_brightness_slide(self, value):
        lvl = int(round(value))
        self.bri_val.configure(text=f"{lvl}%")
        if self._bri_job:
            self.after_cancel(self._bri_job)
        self._bri_job = self.after(180, lambda: self._trigger_quick_command(f"Set brightness to {lvl}"))

    def _on_kill_clicked(self):
        target = self.kill_entry.get().strip()
        if not target:
            return
        self.kill_entry.delete(0, "end")
        self._trigger_quick_command(f"Close {target}")

    # LIVE LOOPS: metrics polling + ambient animation
    def _poll_system_metrics(self):
        self.clock_label.configure(text=datetime.now().strftime("%a, %d %b  ·  %I:%M %p"))

        if psutil:
            try:
                cpu = psutil.cpu_percent(interval=None)
                vm = psutil.virtual_memory()
                root = os.path.abspath(os.sep)
                disk = psutil.disk_usage(root)
                gb = 1024 ** 3

                self.cpu_gauge.set(cpu, f"{psutil.cpu_count(logical=True)} logical cores")
                self.ram_gauge.set(vm.percent, f"{vm.used / gb:.1f} / {vm.total / gb:.1f} GB")
                self.disk_gauge.set(disk.percent, f"{disk.used / gb:.0f} / {disk.total / gb:.0f} GB")

                self._cpu_history.append(cpu)
                self._cpu_history = self._cpu_history[-48:]
                self._draw_sparkline()
            except Exception:
                pass
        self.after(1500, self._poll_system_metrics)

    def _draw_sparkline(self):
        c = self.spark
        c.delete("all")
        w = max(c.winfo_width(), 100)
        h = max(c.winfo_height(), 30)
        n = len(self._cpu_history)
        step = w / (n - 1)
        pts = []
        for i, v in enumerate(self._cpu_history):
            pts += [i * step, h - 3 - (v / 100.0) * (h - 8)]
        c.create_polygon([0, h] + pts + [w, h], fill="#2A1A55", outline="")
        c.create_line(*pts, fill="#C084FC", width=2, smooth=True)

    def _animate_ambient(self):
        self._phase += 0.12
        pulse = (math.sin(self._phase) + 1) / 2
        self.status_dot.configure(text_color=lerp_color(self._status_color, C["card"], pulse * 0.55))

        if self._orb is not None:
            try:
                for i, ring in enumerate(self._orb_rings):
                    base = 58 - i * 13
                    r = base + 3 * math.sin(self._phase + i * 0.8)
                    self._orb.coords(ring, 70 - r, 70 - r, 70 + r, 70 + r)
            except tk.TclError:
                self._orb = None

        self.after(60, self._animate_ambient)

    # 4. PUBLIC HOOKS FOR ORCHESTRATOR
    def display_message(self, sender: str, text: str, is_error: bool = False):
        self.after(0, self._render_message, sender, text, is_error)

    def update_status(self, status_text: str, color: str = "#C084FC"):
        def _apply():
            self._status_color = color
            self._status_text = status_text
            self.status_label.configure(text=status_text)
        self.after(0, _apply)

    def request_confirmation(self, action_description: str) -> bool:
        decision_event = threading.Event()
        result = {"approved": False}

        def _open_modal():
            dialog = ctk.CTkToplevel(self)
            dialog.title("Security Confirmation")
            dialog.geometry("480x270")
            dialog.resizable(False, False)
            dialog.configure(fg_color=C["panel"])
            dialog.attributes("-topmost", True)

            x = self.winfo_x() + (self.winfo_width() // 2) - 240
            y = self.winfo_y() + (self.winfo_height() // 2) - 135
            dialog.geometry(f"+{x}+{y}")
            dialog.after(80, dialog.grab_set)

            def finish(ok: bool):
                result["approved"] = ok
                try:
                    dialog.destroy()
                finally:
                    decision_event.set()

            dialog.protocol("WM_DELETE_WINDOW", lambda: finish(False))
            dialog.bind("<Escape>", lambda e: finish(False))
            dialog.bind("<Return>", lambda e: finish(True))

            banner = ctk.CTkFrame(
                dialog, fg_color="#3B0764", corner_radius=20,
                border_width=1, border_color=C["glow"],
            )
            banner.pack(fill="x", padx=22, pady=(22, 14))
            ctk.CTkLabel(
                banner, text="⚠️   Approval Required", font=font(15, "bold"), text_color="#F3E8FF"
            ).pack(pady=12)

            ctk.CTkLabel(
                dialog, text=action_description, font=font(14), text_color="#EDE9FE",
                wraplength=420, justify="center",
            ).pack(pady=(4, 8), padx=24, expand=True)

            ctk.CTkLabel(
                dialog, text="Enter = approve    Esc = cancel", font=font(10), text_color=C["text_mute"]
            ).pack(pady=(0, 6))

            btns = ctk.CTkFrame(dialog, fg_color="transparent")
            btns.pack(pady=(0, 20))
            ctk.CTkButton(
                btns, text="Approve", fg_color=C["accent"], hover_color=C["accent_hi"],
                width=150, height=42, corner_radius=21, font=font(13, "bold"),
                command=lambda: finish(True),
            ).pack(side="left", padx=10)
            ctk.CTkButton(
                btns, text="Cancel", fg_color="#271A45", hover_color="#4C1D95",
                width=150, height=42, corner_radius=21, font=font(13, "bold"),
                command=lambda: finish(False),
            ).pack(side="left", padx=10)

        self.after(0, _open_modal)
        decision_event.wait()
        return result["approved"]

    # 5. MESSAGE RENDERING
    def _current_wrap(self) -> int:
        return max(280, self.chat_feed.winfo_width() - 200)

    def _on_workspace_resize(self, _event=None):
        if self._resize_job:
            self.after_cancel(self._resize_job)
        self._resize_job = self.after(120, self._apply_wrap)

    def _apply_wrap(self):
        wrap = self._current_wrap()
        alive = []
        for lbl in self._wrap_labels:
            try:
                lbl.configure(wraplength=wrap)
                alive.append(lbl)
            except tk.TclError:
                pass
        self._wrap_labels = alive

    def _show_hero(self):
        self._hero = ctk.CTkFrame(self.chat_feed, fg_color="transparent")
        self._hero.pack(fill="x", pady=(26, 8))

        self._orb = tk.Canvas(self._hero, width=140, height=140, bg=C["feed"], highlightthickness=0)
        self._orb.pack()
        self._orb_rings = []
        shades = [lerp_color(C["feed"], "#4C1D95", 0.35), lerp_color(C["feed"], C["accent"], 0.55),
                  lerp_color(C["feed"], C["glow"], 0.75), "#F0ABFC"]
        for col in shades:
            self._orb_rings.append(self._orb.create_oval(0, 0, 0, 0, fill=col, outline=""))

        ctk.CTkLabel(
            self._hero, text="Hello, I'm Aegis", font=font(24, "bold"), text_color="#F5F3FF"
        ).pack(pady=(4, 2))
        ctk.CTkLabel(
            self._hero,
            text="Type a command below, use the hardware sliders, or launch an app.",
            font=font(13), text_color=C["text_mute"],
        ).pack()

    def _hide_hero(self):
        if self._hero is not None:
            self._orb = None
            self._hero.destroy()
            self._hero = None

    def _render_message(self, sender: str, text: str, is_error: bool):
        is_user = sender.lower() == "you"
        if is_user:
            self._hide_hero()

        timestamp = datetime.now().strftime("%I:%M %p")
        action_tag = infer_tag(sender, text, is_error)
        pill_bg, pill_fg = TAG_STYLES.get(action_tag, TAG_STYLES["CHAT"])

        if is_user:
            bg, bd, tag_col, avatar_bg, initial = C["user_bg"], C["user_bd"], "#E9D5FF", C["accent"], "Y"
        elif is_error:
            bg, bd, tag_col, avatar_bg, initial = C["err_bg"], C["err_bd"], "#FDA4AF", "#9F1239", "!"
        else:
            bg, bd, tag_col, avatar_bg, initial = C["ai_bg"], C["ai_bd"], C["glow"], "#4C1D95", sender[:1].upper() or "A"

        row = ctk.CTkFrame(self.chat_feed, fg_color="transparent")
        row.pack(fill="x", pady=6, padx=8)

        side = "right" if is_user else "left"

        avatar = ctk.CTkFrame(row, width=36, height=36, corner_radius=18, fg_color=avatar_bg)
        avatar.pack(side=side, anchor="n", padx=6)
        avatar.pack_propagate(False)
        ctk.CTkLabel(avatar, text=initial, font=font(13, "bold"), text_color="#FFFFFF").pack(expand=True)

        bubble = ctk.CTkFrame(
            row, fg_color=bg, border_width=1, border_color=bd, corner_radius=20
        )
        bubble.pack(side=side, anchor="n")

        header = ctk.CTkFrame(bubble, fg_color="transparent")
        header.pack(fill="x", padx=16, pady=(10, 0))
        ctk.CTkLabel(header, text=sender, font=font(12, "bold"), text_color=tag_col).pack(side="left")

        pill = ctk.CTkFrame(header, fg_color=pill_bg, corner_radius=8)
        pill.pack(side="left", padx=(8, 4))
        ctk.CTkLabel(pill, text=action_tag, font=font(9, "bold"), text_color=pill_fg).pack(padx=6, pady=1)

        ctk.CTkLabel(
            header, text=f"  {timestamp}", font=font(10), text_color=C["text_mute"]
        ).pack(side="left")

        copy_btn = ctk.CTkLabel(
            header, text="⧉", font=font(13), text_color=C["text_mute"], cursor="hand2"
        )
        copy_btn.pack(side="right", padx=(18, 0))
        copy_btn.bind("<Button-1>", lambda e, t=text, b=copy_btn: self._copy_text(t, b))
        copy_btn.bind("<Enter>", lambda e, b=copy_btn: b.configure(text_color=C["glow"]))
        copy_btn.bind("<Leave>", lambda e, b=copy_btn: b.configure(text_color=C["text_mute"]))

        body = ctk.CTkLabel(
            bubble, text=text, font=font(13), text_color=C["text"],
            wraplength=self._current_wrap(), justify="left", anchor="w",
        )
        body.pack(anchor="w", padx=16, pady=(4, 12))
        self._wrap_labels.append(body)

        if self._typing_frame is not None:
            self._typing_frame.pack_forget()
            self._typing_frame.pack(fill="x", pady=6, padx=8)

        self.after(60, lambda: self.chat_feed._parent_canvas.yview_moveto(1.0))

    def _copy_text(self, text: str, widget):
        self.clipboard_clear()
        self.clipboard_append(text)
        widget.configure(text="✓", text_color=C["ok"])
        self.after(1200, lambda: widget.configure(text="⧉", text_color=C["text_mute"]))

    def _show_typing(self):
        if self._typing_frame is not None:
            return
        self._typing_frame = ctk.CTkFrame(self.chat_feed, fg_color="transparent")
        self._typing_frame.pack(fill="x", pady=6, padx=8)
        avatar = ctk.CTkFrame(self._typing_frame, width=36, height=36, corner_radius=18, fg_color="#4C1D95")
        avatar.pack(side="left", padx=6)
        avatar.pack_propagate(False)
        ctk.CTkLabel(avatar, text="A", font=font(13, "bold"), text_color="#FFFFFF").pack(expand=True)
        pill = ctk.CTkFrame(
            self._typing_frame, fg_color=C["ai_bg"], corner_radius=18,
            border_width=1, border_color=C["ai_bd"],
        )
        pill.pack(side="left")
        self._typing_label = ctk.CTkLabel(
            pill, text="●  ○  ○", font=font(14, "bold"), text_color=C["glow"]
        )
        self._typing_label.pack(padx=18, pady=8)
        self._typing_step = 0
        self._tick_typing()
        self.after(60, lambda: self.chat_feed._parent_canvas.yview_moveto(1.0))

    def _tick_typing(self):
        if self._typing_frame is None:
            return
        frames = ["●  ○  ○", "○  ●  ○", "○  ○  ●", "○  ●  ○"]
        self._typing_label.configure(text=frames[self._typing_step % 4])
        self._typing_step += 1
        self.after(280, self._tick_typing)

    def _hide_typing(self):
        if self._typing_frame is not None:
            self._typing_frame.destroy()
            self._typing_frame = None
            self._typing_label = None

    # 6. INPUT FOCUS, HISTORY, ACTIONS
    def _on_input_focus(self, event):
        self.input_container.configure(border_color=C["glow"], fg_color="#140F2B")

    def _on_input_blur(self, event):
        self.input_container.configure(border_color="#4C1D95", fg_color="#0E0B1F")

    def _history_prev(self, event):
        if not self._history:
            return "break"
        self._hist_idx = max(0, self._hist_idx - 1)
        self._set_entry(self._history[self._hist_idx])
        return "break"

    def _history_next(self, event):
        if not self._history:
            return "break"
        self._hist_idx = min(len(self._history), self._hist_idx + 1)
        self._set_entry("" if self._hist_idx == len(self._history) else self._history[self._hist_idx])
        return "break"

    def _set_entry(self, text: str):
        self.command_entry.delete(0, "end")
        self.command_entry.insert(0, text)

    def _toggle_startup(self):
        if configure_windows_startup:
            msg = configure_windows_startup(self.startup_var.get())
            self.display_message("System", msg)
        else:
            self.display_message("System", "Startup module not connected.", is_error=True)

    def _clear_chat(self):
        if str(self.command_entry.cget("state")) == "disabled":
            return
        self._hide_typing()
        self._wrap_labels = []
        for widget in self.chat_feed.winfo_children():
            widget.destroy()
        self._hero = None
        self._show_hero()
        self.display_message("Aegis", "Feed cleared. Ready for new commands.")

    def _trigger_quick_command(self, cmd_text: str):
        if str(self.command_entry.cget("state")) == "disabled":
            return
        self._set_entry(cmd_text)
        self._handle_send()

    def _on_send_event(self, event):
        self._handle_send()

    def _handle_send(self):
        user_text = self.command_entry.get().strip()
        if not user_text:
            return

        if not self._history or self._history[-1] != user_text:
            self._history.append(user_text)
        self._hist_idx = len(self._history)

        self.command_entry.delete(0, "end")
        self.display_message("You", user_text)
        self._set_input_state("disabled")
        self.update_status("Processing", C["busy"])
        self.after(0, self._show_typing)

        threading.Thread(
            target=self._run_backend_task, args=(user_text,), daemon=True
        ).start()

    def _run_backend_task(self, user_text: str):
        try:
            if self.orchestrator:
                self.orchestrator.handle_command(user_text, self)
            else:
                self.display_message("System", "No orchestrator connected.", is_error=True)
        except Exception as e:
            self.display_message("Error", f"Unexpected error: {str(e)}", is_error=True)
        finally:
            self.update_status("Ready", C["glow"])
            self.after(0, self._hide_typing)
            self.after(0, lambda: self._set_input_state("normal"))

    def _set_input_state(self, state: str):
        self.command_entry.configure(state=state)
        self.send_button.configure(state=state)
        if state == "normal":
            self.command_entry.focus()


if __name__ == "__main__":
    AegisUI().mainloop()