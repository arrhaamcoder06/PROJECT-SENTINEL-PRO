"""DNS lookup helper using the operating system's configured resolver."""
import socket

def lookup_host(hostname):
    host = hostname.strip()
    if not host:
        raise ValueError("Enter a hostname or domain first.")
    try:
        results = socket.getaddrinfo(host, None)
    except socket.gaierror as exc:
        raise RuntimeError(f"Lookup failed: {exc}") from exc
    addresses = sorted({item[4][0] for item in results})
    return addresses
