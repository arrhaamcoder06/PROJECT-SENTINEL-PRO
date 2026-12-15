"""Persistent event history tab."""
import customtkinter as ctk
from tkinter import ttk, filedialog, messagebox
from . import theme

class EventsTab(ctk.CTkFrame):
    def __init__(self, master, store):
        super().__init__(master, fg_color="transparent")
        self.store = store
        self.search_value = ctk.StringVar()
        self._build()

    def _build(self):
        top = ctk.CTkFrame(self, fg_color="transparent")
        top.pack(fill="x", padx=18, pady=(18, 8))
        ctk.CTkLabel(top, text="EVENT HISTORY", font=ctk.CTkFont(size=20, weight="bold"), text_color=theme.TEXT).pack(side="left")
        ctk.CTkButton(top, text="Export CSV", command=self.export_csv, width=110).pack(side="right")
        tools = ctk.CTkFrame(self, fg_color="transparent")
        tools.pack(fill="x", padx=18, pady=(0, 8))
        entry = ctk.CTkEntry(tools, textvariable=self.search_value, placeholder_text="Search event history")
        entry.pack(side="left", fill="x", expand=True, padx=(0, 8))
        entry.bind("<KeyRelease>", lambda _event: self.refresh())
        ctk.CTkButton(tools, text="Refresh", command=self.refresh, width=90).pack(side="left")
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
        style.configure("SentinelEvents.Treeview", **tree_options)
        style.map(
            "SentinelEvents.Treeview",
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
            "SentinelEvents.Treeview.Heading",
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
            "SentinelEvents.Treeview.Heading",
            background=[("pressed", "#223652"), ("active", "#223652")],
            foreground=[("pressed", "#FFFFFF"), ("active", "#FFFFFF")],
        )
        style.configure(
            "SentinelEvents.Vertical.TScrollbar",
            background=theme.PANEL_ALT,
            troughcolor=theme.PANEL,
            bordercolor=theme.PANEL,
            lightcolor=theme.PANEL_ALT,
            darkcolor=theme.PANEL_ALT,
            arrowcolor=theme.MUTED,
            borderwidth=0,
        )
        style.map(
            "SentinelEvents.Vertical.TScrollbar",
            background=[("pressed", theme.BORDER), ("active", theme.BORDER)],
            arrowcolor=[("active", theme.TEXT)],
        )

        frame = ctk.CTkFrame(
            self, fg_color=theme.PANEL, corner_radius=12,
            border_width=1, border_color=theme.BORDER
        )
        frame.pack(fill="both", expand=True, padx=18, pady=(0, 18))
        self.tree = ttk.Treeview(frame, columns=("time","category","severity","message"), show="headings", style="SentinelEvents.Treeview")
        for key, title, width in (("time","Timestamp",145),("category","Category",110),("severity","Severity",85),("message","Message",440)):
            self.tree.heading(key, text=title)
            self.tree.column(key, width=width, minwidth=70, anchor="w")
        ybar = ttk.Scrollbar(frame, orient="vertical", command=self.tree.yview, style="SentinelEvents.Vertical.TScrollbar")
        self.tree.configure(yscrollcommand=ybar.set)
        self.tree.pack(side="left", fill="both", expand=True, padx=(8, 0), pady=8)
        ybar.pack(side="right", fill="y", padx=(4, 8), pady=8)
        self.refresh()

    def refresh(self):
        rows = self.store.get_events(limit=500, search=self.search_value.get())
        for item in self.tree.get_children():
            self.tree.delete(item)
        for row in rows:
            self.tree.insert("", "end", values=row)

    def export_csv(self):
        destination = filedialog.asksaveasfilename(
            title="Export SENTINEL event history",
            defaultextension=".csv",
            filetypes=[("CSV files", "*.csv")]
        )
        if not destination:
            return
        try:
            count = self.store.export_csv(destination)
            messagebox.showinfo("Export complete", f"Exported {count} event(s).")
        except OSError as exc:
            messagebox.showerror("Export failed", str(exc))
