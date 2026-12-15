"""Searchable table of this computer's current network connection records."""
import customtkinter as ctk
from tkinter import ttk
from . import theme

class ConnectionsTab(ctk.CTkFrame):
    def __init__(self, master, on_refresh):
        super().__init__(master, fg_color="transparent")
        self.on_refresh = on_refresh
        self.search_value = ctk.StringVar()
        self.status = None
        self._build()

    def _build(self):
        top = ctk.CTkFrame(self, fg_color="transparent")
        top.pack(fill="x", padx=18, pady=(18, 10))
        ctk.CTkLabel(top, text="CONNECTION INTELLIGENCE", font=ctk.CTkFont(size=20, weight="bold"), text_color=theme.TEXT).pack(anchor="w")
        ctk.CTkLabel(top, text="Records reported by your own operating system", text_color=theme.MUTED).pack(anchor="w", pady=(3, 10))
        tools = ctk.CTkFrame(self, fg_color="transparent")
        tools.pack(fill="x", padx=18, pady=(0, 8))
        search = ctk.CTkEntry(tools, textvariable=self.search_value, placeholder_text="Filter by process, address, protocol or status", width=360)
        search.pack(side="left", padx=(0, 8))
        search.bind("<KeyRelease>", lambda _event: self.apply_filter())
        ctk.CTkButton(tools, text="Refresh connections", command=self.on_refresh, fg_color=theme.GREEN, text_color="#062018", hover_color="#1DBB82").pack(side="left")
        self.status = ctk.CTkLabel(self, text="Press Refresh connections to load records.", text_color=theme.MUTED)
        self.status.pack(anchor="w", padx=20, pady=(0, 6))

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
        style.configure("Sentinel.Treeview", **tree_options)
        style.map(
            "Sentinel.Treeview",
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
            "Sentinel.Treeview.Heading",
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
            "Sentinel.Treeview.Heading",
            background=[("pressed", "#223652"), ("active", "#223652")],
            foreground=[("pressed", "#FFFFFF"), ("active", "#FFFFFF")],
        )
        for orientation in ("Vertical", "Horizontal"):
            sb_style = f"Sentinel.{orientation}.TScrollbar"
            style.configure(
                sb_style,
                background=theme.PANEL_ALT,
                troughcolor=theme.PANEL,
                bordercolor=theme.PANEL,
                lightcolor=theme.PANEL_ALT,
                darkcolor=theme.PANEL_ALT,
                arrowcolor=theme.MUTED,
                borderwidth=0,
            )
            style.map(
                sb_style,
                background=[("pressed", theme.BORDER), ("active", theme.BORDER)],
                arrowcolor=[("active", theme.TEXT)],
            )

        frame = ctk.CTkFrame(
            self, fg_color=theme.PANEL, corner_radius=12,
            border_width=1, border_color=theme.BORDER
        )
        frame.pack(fill="both", expand=True, padx=18, pady=(0, 18))
        frame.grid_rowconfigure(0, weight=1)
        frame.grid_columnconfigure(0, weight=1)
        columns = ("protocol", "local", "remote", "status", "pid", "process")
        self.tree = ttk.Treeview(frame, columns=columns, show="headings", style="Sentinel.Treeview")
        headings = {"protocol":"Protocol", "local":"Local address", "remote":"Remote address", "status":"State", "pid":"PID", "process":"Process"}
        widths = {"protocol":75, "local":160, "remote":180, "status":100, "pid":65, "process":150}
        for col in columns:
            self.tree.heading(col, text=headings[col])
            self.tree.column(col, width=widths[col], minwidth=65, anchor="w")
        ybar = ttk.Scrollbar(frame, orient="vertical", command=self.tree.yview, style="Sentinel.Vertical.TScrollbar")
        xbar = ttk.Scrollbar(frame, orient="horizontal", command=self.tree.xview, style="Sentinel.Horizontal.TScrollbar")
        self.tree.configure(yscrollcommand=ybar.set, xscrollcommand=xbar.set)
        self.tree.grid(row=0, column=0, sticky="nsew", padx=(8, 0), pady=(8, 0))
        ybar.grid(row=0, column=1, sticky="ns", padx=(4, 8), pady=(8, 0))
        xbar.grid(row=1, column=0, sticky="ew", padx=(8, 0), pady=(4, 8))

        self.records = []

    def set_records(self, records, warning=None):
        self.records = records
        self.apply_filter()
        message = warning or f"{len(records)} local connection record(s) loaded."
        self.status.configure(text=message)

    def apply_filter(self):
        query = self.search_value.get().lower().strip()
        for item in self.tree.get_children():
            self.tree.delete(item)
        shown = 0
        for row in self.records:
            text = " ".join(str(value) for value in row.values()).lower()
            if query and query not in text:
                continue
            self.tree.insert("", "end", values=tuple(row[key] for key in ("protocol","local","remote","status","pid","process")))
            shown += 1
        if self.records:
            self.status.configure(text=f"Showing {shown} of {len(self.records)} connection record(s).")
