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

# ─────────────────────────────────────────────────────────────────────────────
# Design tokens: every colour lives here so the whole theme can be tweaked
# from one place.
# ─────────────────────────────────────────────────────────────────────────────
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

FONT = "Segoe UI"


def lerp_color(c1: str, c2: str, t: float) -> str:
    """Blend two hex colours. t=0 gives c1, t=1 gives c2 (used for glow/fade effects)."""
    t = max(0.0, min(1.0, t))
    a = [int(c1[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(c2[i:i + 2], 16) for i in (1, 3, 5)]
    return "#%02x%02x%02x" % tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def font(size=13, weight="normal"):
    return ctk.CTkFont(family=FONT, size=size, weight=weight)


# ─────────────────────────────────────────────────────────────────────────────
# Donut gauge: a ring-shaped meter drawn on a Canvas. The arc sweeps smoothly
# toward its target value (easing = moving a fraction of the remaining distance
# each frame, which makes motion decelerate naturally).
# ─────────────────────────────────────────────────────────────────────────────
class DonutGauge(ctk.CTkFrame):
    def __init__(self, parent, title: str, color: str, size: int = 78):
        super().__init__(
            parent, fg_color=C["card"], corner_radius=20,
            border_width=1, border_color=C["border"],
        )
        self.color = color
        self._current = 0.0
        self._target = 0.0
        self._animating = False

        self.canvas = tk.Canvas(
            self, width=size, height=size, bg=C["card"], highlightthickness=0
        )
        self.canvas.pack(side="left", padx=(14, 8), pady=12)

        pad = 8
        box = (pad, pad, size - pad, size - pad)
        self.canvas.create_oval(*box, outline=C["track"], width=8)
        self.arc = self.canvas.create_arc(
            *box, start=90, extent=0, style="arc", outline=color, width=8
        )
        self.value_text = self.canvas.create_text(
            size / 2, size / 2, text="--", fill=C["text"],
            font=(FONT, 12, "bold"),
        )

        info = ctk.CTkFrame(self, fg_color="transparent")
        info.pack(side="left", fill="both", expand=True, padx=(0, 12))
        ctk.CTkLabel(
            info, text=title, font=font(13, "bold"), text_color="#DDD6FE", anchor="w"
        ).pack(anchor="w", pady=(20, 0))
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

        self.title("Project Aegis — Cognitive OS Bridge")
        self.geometry("1260x790")
        self.minsize(1080, 700)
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

    # ═════════════════════════════════════════════════════════════════════════
    # 1. LEFT SIDEBAR
    # ═════════════════════════════════════════════════════════════════════════
    def _build_left_sidebar(self):
        self.sidebar = ctk.CTkFrame(
            self, width=262, corner_radius=26, fg_color=C["panel"],
            border_width=1, border_color=C["border"],
        )
        self.sidebar.grid(row=0, column=0, padx=(16, 8), pady=16, sticky="nsew")
        self.sidebar.grid_propagate(False)
        self.sidebar.grid_columnconfigure(0, weight=1)
        self.sidebar.grid_rowconfigure(20, weight=1)

        # Brand card
        brand = ctk.CTkFrame(
            self.sidebar, fg_color=C["card"], corner_radius=20,
            border_width=1, border_color=C["border_hi"],
        )
        brand.grid(row=0, column=0, padx=16, pady=(18, 16), sticky="ew")

        row = ctk.CTkFrame(brand, fg_color="transparent")
        row.pack(fill="x", padx=16, pady=14)
        badge = ctk.CTkFrame(row, width=44, height=44, corner_radius=22, fg_color=C["accent"])
        badge.pack(side="left")
        badge.pack_propagate(False)
        ctk.CTkLabel(badge, text="✦", font=font(20, "bold"), text_color="#FFFFFF").pack(expand=True)

        txt = ctk.CTkFrame(row, fg_color="transparent")
        txt.pack(side="left", padx=12)
        ctk.CTkLabel(txt, text="AEGIS", font=font(20, "bold"), text_color="#F5F3FF").pack(anchor="w")
        ctk.CTkLabel(txt, text="Cognitive OS Bridge", font=font(11), text_color=C["text_dim"]).pack(anchor="w")

        # New session button
        ctk.CTkButton(
            self.sidebar, text="＋  New Session", height=42, corner_radius=21,
            fg_color=C["accent"], hover_color=C["accent_hi"], text_color="#FFFFFF",
            font=font(13, "bold"), command=self._clear_chat,
        ).grid(row=1, column=0, padx=16, pady=(0, 16), sticky="ew")

        ctk.CTkLabel(
            self.sidebar, text="QUICK ACTIONS", font=font(11, "bold"), text_color="#6D28D9"
        ).grid(row=2, column=0, padx=24, pady=(0, 6), sticky="w")

        directives = [
            ("⚡", "System Metrics", "Check CPU and RAM usage"),
            ("🔮", "Active Processes", "List top running processes"),
            ("🎧", "Volume 50%", "Set volume to 50"),
            ("📝", "Open Notepad", "Open notepad"),
            ("🛡", "Test Security Block", "Close explorer"),
            ("🔒", "Lock Screen", "Lock system"),
        ]
        self._quick_buttons = []
        for idx, (icon, title, cmd) in enumerate(directives, start=3):
            self._make_quick_row(idx, icon, title, cmd)

        # Bottom controls
        controls = ctk.CTkFrame(
            self.sidebar, fg_color=C["card"], corner_radius=20,
            border_width=1, border_color=C["border"],
        )
        controls.grid(row=21, column=0, padx=16, pady=16, sticky="ew")

        self.startup_var = ctk.BooleanVar(value=False)
        self.startup_switch = ctk.CTkSwitch(
            controls, text="Launch on Startup", variable=self.startup_var,
            font=font(12, "bold"), text_color="#DDD6FE",
            button_color=C["glow"], button_hover_color="#E879F9",
            progress_color=C["accent"], command=self._toggle_startup,
        )
        self.startup_switch.pack(anchor="w", padx=16, pady=(16, 10))

        self.clear_btn = ctk.CTkButton(
            controls, text="Clear Feed   (Ctrl+L)", height=36, corner_radius=18,
            fg_color="#1E173B", hover_color="#4C1D95", text_color="#C4B5FD",
            font=font(12, "bold"), command=self._clear_chat,
        )
        self.clear_btn.pack(fill="x", padx=14, pady=(0, 14))

    def _make_quick_row(self, row_idx, icon, title, cmd):
        """Capsule row with a fixed-width icon column, so every label starts at
        the same x position no matter how wide the emoji is drawn."""
        row = ctk.CTkFrame(
            self.sidebar, height=42, corner_radius=21, fg_color=C["card"],
            border_width=1, border_color=C["border"],
        )
        row.grid(row=row_idx, column=0, padx=16, pady=4, sticky="ew")
        row.pack_propagate(False)

        icon_lbl = ctk.CTkLabel(
            row, text=icon, width=30, anchor="center",
            font=ctk.CTkFont(family="Segoe UI Emoji", size=15), text_color="#E9D5FF",
        )
        icon_lbl.pack(side="left", padx=(16, 6))
        title_lbl = ctk.CTkLabel(
            row, text=title, anchor="w", font=font(13, "bold"), text_color="#EDE9FE"
        )
        title_lbl.pack(side="left", fill="x", expand=True)

        def on_enter(_e):
            row.configure(fg_color="#3B0764")

        def on_leave(_e):
            # Ignore "leave" events caused by moving onto a child widget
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

    # ═════════════════════════════════════════════════════════════════════════
    # 2. CENTER: STATUS BAR, CHAT FEED, INPUT
    # ═════════════════════════════════════════════════════════════════════════
    def _build_center_console(self):
        self.workspace = ctk.CTkFrame(self, fg_color="transparent")
        self.workspace.grid(row=0, column=1, padx=8, pady=16, sticky="nsew")
        self.workspace.grid_columnconfigure(0, weight=1)
        self.workspace.grid_rowconfigure(1, weight=1)
        self.workspace.bind("<Configure>", self._on_workspace_resize)

        # Top bar
        self.topbar = ctk.CTkFrame(
            self.workspace, height=60, corner_radius=26, fg_color=C["panel"],
            border_width=1, border_color=C["border"],
        )
        self.topbar.grid(row=0, column=0, pady=(0, 10), sticky="ew")
        self.topbar.grid_columnconfigure(1, weight=1)

        status_pill = ctk.CTkFrame(self.topbar, corner_radius=18, fg_color=C["card"])
        status_pill.grid(row=0, column=0, padx=(16, 8), pady=12, sticky="w")
        self.status_dot = ctk.CTkLabel(status_pill, text="●", font=font(14), text_color=C["glow"])
        self.status_dot.pack(side="left", padx=(14, 4), pady=5)
        self.status_label = ctk.CTkLabel(
            status_pill, text="Ready", font=font(13, "bold"), text_color="#E9D5FF"
        )
        self.status_label.pack(side="left", padx=(0, 16), pady=5)

        ctk.CTkLabel(
            self.topbar, text="Neural Bridge  ·  Zero-Trust Mode",
            font=font(12), text_color=C["text_mute"],
        ).grid(row=0, column=1, sticky="w", padx=8)

        clock_pill = ctk.CTkFrame(self.topbar, corner_radius=18, fg_color="#1A1336")
        clock_pill.grid(row=0, column=2, padx=16, pady=12, sticky="e")
        self.clock_label = ctk.CTkLabel(
            clock_pill, text="", font=font(12, "bold"), text_color="#DDD6FE"
        )
        self.clock_label.pack(padx=16, pady=5)

        # Chat feed
        self.chat_feed = ctk.CTkScrollableFrame(
            self.workspace, corner_radius=26, fg_color=C["feed"],
            border_width=1, border_color="#24124D",
            scrollbar_button_color="#2E1065", scrollbar_button_hover_color="#5B21B6",
        )
        self.chat_feed.grid(row=1, column=0, pady=4, sticky="nsew")
        self.chat_feed.grid_columnconfigure(0, weight=1)

        # Input bar
        self.input_container = ctk.CTkFrame(
            self.workspace, fg_color="#0E0B1F", corner_radius=30,
            border_width=2, border_color="#4C1D95",
        )
        self.input_container.grid(row=2, column=0, pady=(10, 0), sticky="ew")
        self.input_container.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(
            self.input_container, text="✦", font=font(18, "bold"), text_color=C["glow"]
        ).grid(row=0, column=0, padx=(22, 4), pady=8)

        self.command_entry = ctk.CTkEntry(
            self.input_container,
            placeholder_text="Ask Aegis anything or control Windows…   (Ctrl+K to focus)",
            height=48, border_width=0, fg_color="transparent",
            text_color=C["text"], placeholder_text_color="#6B5B95", font=font(14),
        )
        self.command_entry.grid(row=0, column=1, padx=6, pady=6, sticky="ew")
        self.command_entry.bind("<Return>", self._on_send_event)
        self.command_entry.bind("<FocusIn>", self._on_input_focus)
        self.command_entry.bind("<FocusOut>", self._on_input_blur)
        self.command_entry.bind("<Up>", self._history_prev)
        self.command_entry.bind("<Down>", self._history_next)

        self.send_button = ctk.CTkButton(
            self.input_container, text="Send  ↗", width=110, height=42,
            corner_radius=21, fg_color=C["accent"], hover_color=C["accent_hi"],
            text_color="#FFFFFF", font=font(13, "bold"), command=self._handle_send,
        )
        self.send_button.grid(row=0, column=2, padx=(4, 10), pady=6)

    # ═════════════════════════════════════════════════════════════════════════
    # 3. RIGHT: TELEMETRY (live hardware stats) + SECURITY SHIELD
    # ═════════════════════════════════════════════════════════════════════════
    def _build_right_telemetry(self):
        self.hud = ctk.CTkFrame(
            self, width=290, corner_radius=26, fg_color=C["panel"],
            border_width=1, border_color=C["border"],
        )
        self.hud.grid(row=0, column=2, padx=(8, 16), pady=16, sticky="nsew")
        self.hud.grid_propagate(False)

        ctk.CTkLabel(
            self.hud, text="SYSTEM VITALS", font=font(11, "bold"), text_color=C["text_dim"]
        ).pack(anchor="w", padx=24, pady=(22, 8))

        self.cpu_gauge = DonutGauge(self.hud, "CPU Load", "#A855F7")
        self.cpu_gauge.pack(fill="x", padx=16, pady=5)
        self.ram_gauge = DonutGauge(self.hud, "Memory", C["pink"])
        self.ram_gauge.pack(fill="x", padx=16, pady=5)
        self.disk_gauge = DonutGauge(self.hud, "Storage", "#8B5CF6")
        self.disk_gauge.pack(fill="x", padx=16, pady=5)

        # CPU history sparkline (a tiny line chart without axes)
        spark_card = ctk.CTkFrame(
            self.hud, fg_color=C["card"], corner_radius=20,
            border_width=1, border_color=C["border"],
        )
        spark_card.pack(fill="x", padx=16, pady=5)
        ctk.CTkLabel(
            spark_card, text="CPU history", font=font(11, "bold"), text_color=C["text_dim"]
        ).pack(anchor="w", padx=16, pady=(10, 0))
        self.spark = tk.Canvas(spark_card, height=46, bg=C["card"], highlightthickness=0)
        self.spark.pack(fill="x", padx=14, pady=(2, 10))

        # Security shield
        sec = ctk.CTkFrame(
            self.hud, fg_color=C["card"], corner_radius=20,
            border_width=1, border_color="#4C1D95",
        )
        sec.pack(fill="x", padx=16, pady=(5, 14))
        ctk.CTkLabel(
            sec, text="🛡️  Security Shield", font=font(13, "bold"), text_color="#F3E8FF"
        ).pack(anchor="w", padx=16, pady=(12, 6))

        policies = [
            ("Action Whitelist", "Active"),
            ("Process Guard", "9 Protected"),
            ("Bounds Filter", "0 – 100%"),
            ("Approval Gate", "Enabled"),
        ]
        for name, state in policies:
            r = ctk.CTkFrame(sec, fg_color="transparent")
            r.pack(fill="x", padx=16, pady=3)
            ctk.CTkLabel(r, text=name, font=font(12), text_color=C["text_dim"]).pack(side="left")
            pill = ctk.CTkFrame(r, corner_radius=10, fg_color=C["border"])
            pill.pack(side="right")
            ctk.CTkLabel(
                pill, text=state, font=font(11, "bold"), text_color="#E879F9"
            ).pack(padx=9, pady=1)
        ctk.CTkFrame(sec, height=8, fg_color="transparent").pack()

    # ═════════════════════════════════════════════════════════════════════════
    # LIVE LOOPS: metrics polling + ambient animation
    # ═════════════════════════════════════════════════════════════════════════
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
        # Filled area under the line, then the line itself
        c.create_polygon([0, h] + pts + [w, h], fill="#2A1A55", outline="")
        c.create_line(*pts, fill="#C084FC", width=2, smooth=True)

    def _animate_ambient(self):
        """Pulses the status dot and the welcome orb (~16 fps)."""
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

    # ═════════════════════════════════════════════════════════════════════════
    # 4. PUBLIC HOOKS FOR ORCHESTRATOR (same names/signatures as before)
    # ═════════════════════════════════════════════════════════════════════════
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

    # ═════════════════════════════════════════════════════════════════════════
    # 5. MESSAGE RENDERING
    # ═════════════════════════════════════════════════════════════════════════
    def _current_wrap(self) -> int:
        return max(280, self.chat_feed.winfo_width() - 200)

    def _on_workspace_resize(self, _event=None):
        # Debounce: wait until the user stops dragging before re-wrapping text.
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
            text="Type a command below or pick a quick action from the sidebar.",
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

        if is_user:
            bg, bd, tag, avatar_bg, initial = C["user_bg"], C["user_bd"], "#E9D5FF", C["accent"], "Y"
        elif is_error:
            bg, bd, tag, avatar_bg, initial = C["err_bg"], C["err_bd"], "#FDA4AF", "#9F1239", "!"
        else:
            bg, bd, tag, avatar_bg, initial = C["ai_bg"], C["ai_bd"], C["glow"], "#4C1D95", sender[:1].upper() or "A"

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
        ctk.CTkLabel(header, text=sender, font=font(12, "bold"), text_color=tag).pack(side="left")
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

        # Keep the typing indicator (if visible) below the newest message
        if self._typing_frame is not None:
            self._typing_frame.pack_forget()
            self._typing_frame.pack(fill="x", pady=6, padx=8)

        self.after(60, lambda: self.chat_feed._parent_canvas.yview_moveto(1.0))

    def _copy_text(self, text: str, widget):
        self.clipboard_clear()
        self.clipboard_append(text)
        widget.configure(text="✓", text_color=C["ok"])
        self.after(1200, lambda: widget.configure(text="⧉", text_color=C["text_mute"]))

    # Typing indicator: three dots that light up in turn while the backend works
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

    # ═════════════════════════════════════════════════════════════════════════
    # 6. INPUT FOCUS, HISTORY, ACTIONS
    # ═════════════════════════════════════════════════════════════════════════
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
            return  # don't wipe the feed while a command is running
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