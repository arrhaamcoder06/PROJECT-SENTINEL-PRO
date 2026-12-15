"""Read-only monitoring of this computer's network counters and connections."""
import psutil
import socket
from datetime import datetime

def format_bytes(value):
    value = float(value)
    units = ["B", "KB", "MB", "GB", "TB"]
    for unit in units:
        if value < 1024 or unit == units[-1]:
            return f"{value:.1f} {unit}"
        value /= 1024
    return f"{value:.1f} TB"

class NetworkMonitor:
    def __init__(self):
        self.previous = None
        self.previous_time = None
        self.session_received = 0
        self.session_sent = 0
        self.started_at = datetime.now()

    def sample(self):
        counters = psutil.net_io_counters()
        now = datetime.now()
        if self.previous is None:
            down_rate = 0.0
            up_rate = 0.0
        else:
            elapsed = max((now - self.previous_time).total_seconds(), 0.001)
            down_rate = max(counters.bytes_recv - self.previous.bytes_recv, 0) / elapsed
            up_rate = max(counters.bytes_sent - self.previous.bytes_sent, 0) / elapsed
            self.session_received += max(counters.bytes_recv - self.previous.bytes_recv, 0)
            self.session_sent += max(counters.bytes_sent - self.previous.bytes_sent, 0)
        self.previous = counters
        self.previous_time = now
        return {
            "download_rate": down_rate,
            "upload_rate": up_rate,
            "total_received": counters.bytes_recv,
            "total_sent": counters.bytes_sent,
            "session_received": self.session_received,
            "session_sent": self.session_sent,
            "timestamp": now
        }

def get_connections():
    """Return connection records belonging to the local computer only."""
    records = []
    try:
        raw_connections = psutil.net_connections(kind="inet")
    except (psutil.AccessDenied, PermissionError):
        return [], "Access denied. Some connection details may require running SENTINEL as administrator."

    for item in raw_connections:
        local = _address_text(item.laddr)
        remote = _address_text(item.raddr)
        try:
            process_name = psutil.Process(item.pid).name() if item.pid else "—"
        except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
            process_name = "Unavailable"
        records.append({
            "protocol": "TCP" if item.type == socket.SOCK_STREAM else "UDP",
            "local": local,
            "remote": remote or "—",
            "status": item.status or "—",
            "pid": str(item.pid) if item.pid else "—",
            "process": process_name
        })
    records.sort(key=lambda row: (row["protocol"], row["status"], row["process"]))
    return records, None

def _address_text(address):
    if not address:
        return ""
    try:
        return f"{address.ip}:{address.port}"
    except AttributeError:
        try:
            return f"{address[0]}:{address[1]}"
        except (IndexError, TypeError):
            return str(address)

def get_interfaces():
    addresses = psutil.net_if_addrs()
    stats = psutil.net_if_stats()
    results = []
    for name, entries in addresses.items():
        state = stats.get(name)
        ipv4 = []
        ipv6 = []
        mac = []
        for entry in entries:
            if entry.family == socket.AF_INET:
                ipv4.append(entry.address)
            elif entry.family == socket.AF_INET6:
                ipv6.append(entry.address.split("%")[0])
            elif getattr(entry.family, "name", "") == "AF_LINK" or str(entry.family) == "AddressFamily.AF_PACKET":
                mac.append(entry.address)
        results.append({
            "name": name,
            "status": "UP" if state and state.isup else "DOWN",
            "speed": f"{state.speed} Mbps" if state and state.speed > 0 else "Unknown",
            "mtu": str(state.mtu) if state else "—",
            "ipv4": ", ".join(ipv4) or "—",
            "ipv6": ", ".join(ipv6) or "—",
            "mac": ", ".join(mac) or "—"
        })
    return results
