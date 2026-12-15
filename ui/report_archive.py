"""Browse locally archived SENTINEL reports."""
from datetime import datetime
import os
import sys
import subprocess
import customtkinter as ctk
from tkinter import ttk, messagebox
from . import theme
from core.reports import list_reports, REPORT_DIR

class ReportArchiveTab(ctk.CTkFrame):
    def __init__(self, master):
        super().__init__(master, fg_color="transparent")
        self._build()
        self.refresh()

    def _build(self):
        top = ctk.CTkFrame(self, fg_color="transparent")
        top.pack(fill="x", padx=18, pady=(18, 8))
        ctk.CTkLabel(top, text="REPORT ARCHIVE", font=ctk.CTkFont(size=20, weight="bold"), text_color=theme.TEXT).pack(side="left")
        ctk.CTkButton(top, text="Refresh", width=100, command=self.refresh).pack(side="right")
        ctk.CTkLabel(self, text=f"Reports are stored locally in: {REPORT_DIR}", text_color=theme.MUTED, wraplength=900).pack(anchor="w", padx=20, pady=(0, 6))
        self.status = ctk.CTkLabel(self, text="", text_color=theme.MUTED)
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
        style.configure("SentinelArchive.Treeview", **tree_options)
        style.map(
            "SentinelArchive.Treeview",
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
            "SentinelArchive.Treeview.Heading",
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
            "SentinelArchive.Treeview.Heading",
            background=[("pressed", "#223652"), ("active", "#223652")],
            foreground=[("pressed", "#FFFFFF"), ("active", "#FFFFFF")],
        )
        style.configure(
            "SentinelArchive.Vertical.TScrollbar",
            background=theme.PANEL_ALT,
            troughcolor=theme.PANEL,
            bordercolor=theme.PANEL,
            lightcolor=theme.PANEL_ALT,
            darkcolor=theme.PANEL_ALT,
            arrowcolor=theme.MUTED,
            borderwidth=0,
        )
        style.map(
            "SentinelArchive.Vertical.TScrollbar",
            background=[("pressed", theme.BORDER), ("active", theme.BORDER)],
            arrowcolor=[("active", theme.TEXT)],
        )

        panel = ctk.CTkFrame(self, fg_color=theme.PANEL, corner_radius=12, border_width=1, border_color=theme.BORDER)
        panel.pack(fill="both", expand=True, padx=18, pady=(0, 12))
        self.tree = ttk.Treeview(
            panel, columns=("name", "modified"), show="headings",
            selectmode="browse", style="SentinelArchive.Treeview"
        )
        self.tree.heading("name", text="Report file")
        self.tree.heading("modified", text="Modified")
        self.tree.column("name", width=520, minwidth=220, anchor="w")
        self.tree.column("modified", width=180, minwidth=140, anchor="w")
        ybar = ttk.Scrollbar(panel, orient="vertical", command=self.tree.yview, style="SentinelArchive.Vertical.TScrollbar")
        self.tree.configure(yscrollcommand=ybar.set)
        self.tree.pack(side="left", fill="both", expand=True, padx=(8, 0), pady=8)
        ybar.pack(side="right", fill="y", padx=(4, 8), pady=8)
        self.tree.bind("<Double-1>", lambda _event: self.open_selected())

        buttons = ctk.CTkFrame(self, fg_color="transparent")
        buttons.pack(fill="x", padx=18, pady=(0, 12))
        ctk.CTkButton(buttons, text="Open selected report", command=self.open_selected).pack(side="left")
        ctk.CTkButton(buttons, text="Open archive folder", command=self.open_folder, fg_color=theme.PANEL_ALT).pack(side="left", padx=8)
        self.paths = []

    def refresh(self):
        self.paths = list_reports()
        for item in self.tree.get_children():
            self.tree.delete(item)
        if not self.paths:
            self.status.configure(text="No archived reports yet. Generate a report from the Command Centre.")
            return
        for index, path in enumerate(self.paths):
            modified = datetime.fromtimestamp(path.stat().st_mtime).strftime("%Y-%m-%d %H:%M:%S")
            self.tree.insert("", "end", iid=str(index), values=(path.name, modified))
        self.status.configure(text=f"{len(self.paths)} archived report(s) available.")

    def _selected_index(self):
        selection = self.tree.selection()
        if not selection:
            return None
        try:
            index = int(selection[0])
            return index if 0 <= index < len(self.paths) else None
        except (TypeError, ValueError):
            return None

    def open_selected(self):
        index = self._selected_index()
        if index is None:
            messagebox.showinfo("Report archive", "Select a report entry first.")
            return
        path = self.paths[index]
        try:
            if os.name == "nt":
                os.startfile(str(path))
            elif sys.platform == "darwin":
                subprocess.Popen(["open", str(path)])
            else:
                subprocess.Popen(["xdg-open", str(path)])
        except Exception as exc:
            messagebox.showerror("Could not open report", str(exc))

    def open_folder(self):
        REPORT_DIR.mkdir(parents=True, exist_ok=True)
        try:
            if os.name == "nt":
                os.startfile(str(REPORT_DIR))
            elif sys.platform == "darwin":
                subprocess.Popen(["open", str(REPORT_DIR)])
            else:
                subprocess.Popen(["xdg-open", str(REPORT_DIR)])
        except Exception as exc:
            messagebox.showerror("Could not open folder", str(exc))
