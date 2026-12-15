"""Local network interface information tab."""
import customtkinter as ctk
from . import theme

class InterfacesTab(ctk.CTkFrame):
    def __init__(self, master, on_refresh):
        super().__init__(master, fg_color="transparent")
        self.on_refresh = on_refresh
        self._build()

    def _build(self):
        top = ctk.CTkFrame(self, fg_color="transparent")
        top.pack(fill="x", padx=18, pady=(18, 10))
        ctk.CTkLabel(top, text="NETWORK INTERFACES", font=ctk.CTkFont(size=20, weight="bold"), text_color=theme.TEXT).pack(side="left")
        ctk.CTkButton(top, text="Refresh", command=self.on_refresh, width=100).pack(side="right")
        self.scroll = ctk.CTkScrollableFrame(self, fg_color="transparent")
        self.scroll.pack(fill="both", expand=True, padx=12, pady=(0, 12))

    def set_interfaces(self, interfaces):
        for child in self.scroll.winfo_children():
            child.destroy()
        if not interfaces:
            ctk.CTkLabel(self.scroll, text="No network interfaces were reported.", text_color=theme.MUTED).pack(pady=20)
            return
        for item in interfaces:
            card = ctk.CTkFrame(self.scroll, fg_color=theme.PANEL, corner_radius=12, border_width=1, border_color=theme.BORDER)
            card.pack(fill="x", padx=6, pady=6)
            first = ctk.CTkFrame(card, fg_color="transparent")
            first.pack(fill="x", padx=14, pady=(12, 5))
            ctk.CTkLabel(first, text=item["name"], font=ctk.CTkFont(size=14, weight="bold"), text_color=theme.TEXT).pack(side="left")
            state_color = theme.GREEN if item["status"] == "UP" else theme.RED
            ctk.CTkLabel(first, text=item["status"], text_color=state_color, font=ctk.CTkFont(weight="bold")).pack(side="right")
            details = (
                f"IPv4: {item['ipv4']}\nIPv6: {item['ipv6']}\nMAC: {item['mac']}\n"
                f"Link speed: {item['speed']}    MTU: {item['mtu']}"
            )
            ctk.CTkLabel(card, text=details, justify="left", anchor="w", text_color=theme.MUTED).pack(fill="x", padx=14, pady=(0, 12))
