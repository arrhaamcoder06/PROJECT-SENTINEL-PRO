"""Security intelligence tab: local resource health and connection-change feed."""
import customtkinter as ctk
from tkinter import ttk
from . import theme

class SecurityTab(ctk.CTkFrame):
    def __init__(self, master, on_refresh):
        super().__init__(master, fg_color="transparent")
        self.on_refresh = on_refresh
        self.values = {}
        self._build()

    def _build(self):
        top = ctk.CTkFrame(self, fg_color="transparent")
        top.pack(fill="x", padx=18, pady=(16, 8))
        ctk.CTkLabel(top, text="SECURITY INTELLIGENCE", font=ctk.CTkFont(size=20, weight="bold"), text_color=theme.TEXT).pack(side="left")
        ctk.CTkButton(top, text="Refresh health", command=self.on_refresh, width=120).pack(side="right")
        ctk.CTkLabel(self, text="Read-only analysis of this computer. Notices are observations, not proof of malicious activity.", text_color=theme.MUTED, wraplength=900, justify="left").pack(anchor="w", padx=20, pady=(0, 10))

        cards = ctk.CTkFrame(self, fg_color="transparent")
        cards.pack(fill="x", padx=12)
        for key, label, color in (("cpu","CPU LOAD",theme.CYAN),("memory","MEMORY USED",theme.GREEN),("disk","SYSTEM DISK",theme.ORANGE)):
            card = ctk.CTkFrame(cards, fg_color=theme.PANEL, corner_radius=12, border_width=1, border_color=theme.BORDER)
            card.pack(side="left", fill="both", expand=True, padx=6, pady=5)
            ctk.CTkLabel(card, text=label, text_color=theme.MUTED, font=ctk.CTkFont(size=10, weight="bold")).pack(anchor="w", padx=14, pady=(12, 3))
            value = ctk.CTkLabel(card, text="—", text_color=color, font=ctk.CTkFont(size=25, weight="bold"))
            value.pack(anchor="w", padx=14, pady=(0, 12))
            self.values[key] = value

        panel = ctk.CTkFrame(self, fg_color=theme.PANEL, corner_radius=12, border_width=1, border_color=theme.BORDER)
        panel.pack(fill="both", expand=True, padx=18, pady=12)
        ctk.CTkLabel(panel, text="LOCAL ACTIVITY NOTICES", font=ctk.CTkFont(size=13, weight="bold"), text_color=theme.TEXT).pack(anchor="w", padx=14, pady=(12, 5))
        self.note = ctk.CTkLabel(panel, text="Waiting for local connection observations…", text_color=theme.MUTED, justify="left", anchor="w")
        self.note.pack(fill="x", padx=14, pady=(0, 8))
        style = ttk.Style()
        style.theme_use("clam")
        tree_options = {
            "background": theme.PANEL,
            "foreground": theme.TEXT,
            "fieldbackground": theme.PANEL,
            "bordercolor": theme.BORDER,
            "lightcolor": theme.PANEL,
            "darkcolor": theme.PANEL,
            "rowheight": 30,
            "borderwidth": 0,
            "font": ("Segoe UI", 9),
        }
        if "stripedbackground" in (style.configure("Treeview") or {}):
            tree_options["stripedbackground"] = theme.PANEL
        style.configure("SentinelSecurity.Treeview", **tree_options)
        style.map(
            "SentinelSecurity.Treeview",
            background=[
                ("selected", "#245B55"),
                ("disabled", theme.PANEL),
                ("background", theme.PANEL),
            ],
            foreground=[
                ("selected", "#FFFFFF"),
                ("disabled", theme.MUTED),
                ("background", theme.TEXT),
            ],
        )
        style.configure(
            "SentinelSecurity.Treeview.Heading",
            background="#1A2A40",
            foreground=theme.TEXT,
            bordercolor=theme.BORDER,
            lightcolor="#1A2A40",
            darkcolor="#1A2A40",
            borderwidth=0,
            relief="flat",
            padding=(8, 6),
            font=("Segoe UI", 9, "bold"),
        )
        style.map(
            "SentinelSecurity.Treeview.Heading",
            background=[("pressed", "#223652"), ("active", "#223652")],
            foreground=[("pressed", "#FFFFFF"), ("active", "#FFFFFF")],
        )
        style.configure(
            "SentinelSecurity.Vertical.TScrollbar",
            background=theme.PANEL_ALT,
            troughcolor=theme.PANEL,
            bordercolor=theme.PANEL,
            lightcolor=theme.PANEL_ALT,
            darkcolor=theme.PANEL_ALT,
            arrowcolor=theme.MUTED,
            borderwidth=0,
        )
        style.map(
            "SentinelSecurity.Vertical.TScrollbar",
            background=[("pressed", theme.BORDER), ("active", theme.BORDER)],
            arrowcolor=[("active", theme.TEXT)],
        )

        table_frame = ctk.CTkFrame(panel, fg_color="transparent")
        table_frame.pack(fill="both", expand=True, padx=12, pady=(0, 12))
        self.tree = ttk.Treeview(table_frame, columns=("time","type","detail"), show="headings", height=8, style="SentinelSecurity.Treeview")
        for key, label, width in (("time","Time",150),("type","Observation",150),("detail","Details",600)):
            self.tree.heading(key, text=label)
            self.tree.column(key, width=width, minwidth=80, anchor="w")
        ybar = ttk.Scrollbar(table_frame, orient="vertical", command=self.tree.yview, style="SentinelSecurity.Vertical.TScrollbar")
        self.tree.configure(yscrollcommand=ybar.set)
        self.tree.pack(side="left", fill="both", expand=True)
        ybar.pack(side="right", fill="y", padx=(4, 0))

    def update_health(self, data):
        for key in ("cpu", "memory", "disk"):
            self.values[key].configure(text=f"{data[key]:.1f}%")

    def add_notice(self, timestamp, kind, detail):
        self.tree.insert("", 0, values=(timestamp, kind, detail))
        children = self.tree.get_children()
        for item in children[100:]:
            self.tree.delete(item)

    def set_status(self, text):
        self.note.configure(text=text)
