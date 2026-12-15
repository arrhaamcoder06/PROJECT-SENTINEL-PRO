"""DNS lookup tab."""
import customtkinter as ctk
from . import theme

class DNSTab(ctk.CTkFrame):
    def __init__(self, master, on_lookup):
        super().__init__(master, fg_color="transparent")
        self.on_lookup = on_lookup
        self._build()

    def _build(self):
        ctk.CTkLabel(self, text="DNS EXPLORER", font=ctk.CTkFont(size=20, weight="bold"), text_color=theme.TEXT).pack(anchor="w", padx=18, pady=(18, 4))
        ctk.CTkLabel(self, text="Resolve a hostname using your system's configured DNS resolver.", text_color=theme.MUTED).pack(anchor="w", padx=18, pady=(0, 18))
        panel = ctk.CTkFrame(self, fg_color=theme.PANEL, corner_radius=14, border_width=1, border_color=theme.BORDER)
        panel.pack(fill="x", padx=18, pady=4)
        self.entry = ctk.CTkEntry(panel, placeholder_text="Example: example.com", height=40)
        self.entry.pack(fill="x", padx=16, pady=(16, 10))
        self.entry.bind("<Return>", lambda _event: self.on_lookup())
        self.button = ctk.CTkButton(panel, text="Resolve hostname", command=self.on_lookup, fg_color=theme.GREEN, text_color="#062018", hover_color="#1DBB82")
        self.button.pack(anchor="w", padx=16, pady=(0, 16))
        self.result = ctk.CTkTextbox(self, height=260, fg_color=theme.PANEL, text_color=theme.TEXT, corner_radius=14)
        self.result.pack(fill="both", expand=True, padx=18, pady=14)
        self.show_result("Ready. Enter a hostname to begin.")

    def hostname(self):
        return self.entry.get().strip()

    def set_busy(self, busy):
        self.button.configure(state="disabled" if busy else "normal")

    def show_result(self, text):
        self.result.configure(state="normal")
        self.result.delete("1.0", "end")
        self.result.insert("end", text)
        self.result.configure(state="disabled")
