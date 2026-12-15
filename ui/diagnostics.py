"""Installation and local database diagnostics panel."""
import customtkinter as ctk
from . import theme
from core.diagnostics import run_diagnostics

class DiagnosticsTab(ctk.CTkFrame):
    def __init__(self, master):
        super().__init__(master, fg_color="transparent")
        self._build()
        self.refresh()

    def _build(self):
        top = ctk.CTkFrame(self, fg_color="transparent")
        top.pack(fill="x", padx=18, pady=(18, 8))
        ctk.CTkLabel(top, text="APPLICATION DIAGNOSTICS", font=ctk.CTkFont(size=20, weight="bold"), text_color=theme.TEXT).pack(side="left")
        ctk.CTkButton(top, text="Run checks", width=110, command=self.refresh).pack(side="right")
        ctk.CTkLabel(self, text="Read-only checks of SENTINEL dependencies, local database integrity and basic host information.", text_color=theme.MUTED, wraplength=900).pack(anchor="w", padx=20, pady=(0, 10))
        panel = ctk.CTkFrame(self, fg_color=theme.PANEL, corner_radius=12, border_width=1, border_color=theme.BORDER)
        panel.pack(fill="both", expand=True, padx=18, pady=(0, 18))
        self.output = ctk.CTkTextbox(panel, fg_color=theme.PANEL_ALT, text_color=theme.TEXT, wrap="word")
        self.output.pack(fill="both", expand=True, padx=12, pady=12)

    def refresh(self):
        results = run_diagnostics()
        self.output.configure(state="normal")
        self.output.delete("1.0", "end")
        passed = sum(1 for _, _, status in results if status == "PASS")
        failed = sum(1 for _, _, status in results if status == "FAIL")
        self.output.insert("end", f"SENTINEL DIAGNOSTIC SUMMARY\n{passed} passed  |  {failed} failed  |  {len(results)} checks\n\n")
        for name, detail, status in results:
            self.output.insert("end", f"[{status}]  {name}\n        {detail}\n\n")
        self.output.insert("end", "Note: diagnostics report basic application readiness. They do not certify that a computer is secure.\n")
        self.output.configure(state="disabled")
