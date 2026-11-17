"""Address validation helpers shared by hosts and network devices.

Destination safety rules (spec section 6): only private RFC1918 IPv4 unicast
addresses are accepted. Public, multicast, broadcast, unspecified, loopback and
link-local addresses are rejected. CIDR notation is never accepted where a
single address is expected.
"""

from __future__ import annotations

import ipaddress
import re

RFC1918 = (
    ipaddress.ip_network("10.0.0.0/8"),
    ipaddress.ip_network("172.16.0.0/12"),
    ipaddress.ip_network("192.168.0.0/16"),
)

_MAC_RE = re.compile(r"^[0-9A-Fa-f]{2}([:-])(?:[0-9A-Fa-f]{2}\1){4}[0-9A-Fa-f]{2}$")
_HOSTNAME_RE = re.compile(r"^[A-Za-z0-9]([A-Za-z0-9-]{0,61}[A-Za-z0-9])?$")


def validate_private_lab_ipv4(value: str) -> str:
    """Return the canonical string of a permitted private lab IPv4 address or raise ValueError."""
    raw = (value or "").strip()
    if not raw:
        raise ValueError("IP address is required")
    if "/" in raw:
        raise ValueError("CIDR ranges are not allowed; enter a single IPv4 address")
    try:
        ip = ipaddress.IPv4Address(raw)
    except ValueError:
        raise ValueError("Not a valid IPv4 address") from None
    if ip == ipaddress.IPv4Address("255.255.255.255"):
        raise ValueError("Broadcast addresses are not allowed")
    if ip.is_unspecified:
        raise ValueError("Unspecified address (0.0.0.0) is not allowed")
    if ip.is_multicast:
        raise ValueError("Multicast addresses are not allowed")
    if ip.is_loopback:
        raise ValueError("Loopback addresses are not allowed")
    if ip.is_link_local:
        raise ValueError("Link-local addresses are not allowed")
    if not any(ip in net for net in RFC1918):
        raise ValueError("Only private lab addresses (10.0.0.0/8, 172.16.0.0/12, 192.168.0.0/16) are allowed")
    return str(ip)


def validate_lab_subnet(value: str) -> str:
    """Validate a descriptive lab subnet (private, /16 or smaller). Returns canonical CIDR."""
    raw = (value or "").strip()
    try:
        net = ipaddress.IPv4Network(raw, strict=False)
    except ValueError:
        raise ValueError("Not a valid IPv4 subnet (example: 10.66.1.0/24)") from None
    if not any(net.subnet_of(p) for p in RFC1918):
        raise ValueError("Lab subnet must be inside a private range (RFC1918)")
    if net.prefixlen < 16:
        raise ValueError("Lab subnet is too broad; use /16 or smaller")
    return str(net)


def ip_in_subnet_checks(ip: str, subnet: str) -> None:
    """Raise ValueError if ``ip`` is outside ``subnet`` or is its network/broadcast address."""
    net = ipaddress.IPv4Network(subnet, strict=False)
    addr = ipaddress.IPv4Address(ip)
    if addr not in net:
        raise ValueError(f"IP address {ip} is not inside lab subnet {net}")
    if net.prefixlen <= 30 and addr in (net.network_address, net.broadcast_address):
        raise ValueError("IP address cannot be the network or broadcast address of the lab subnet")


def normalize_mac(value: str) -> str:
    raw = (value or "").strip()
    if not _MAC_RE.match(raw):
        raise ValueError("Invalid MAC address (expected AA:BB:CC:DD:EE:FF)")
    mac = raw.replace("-", ":").upper()
    first = int(mac[:2], 16)
    if first & 1:
        raise ValueError("Multicast MAC addresses are not allowed")
    if mac == "00:00:00:00:00:00":
        raise ValueError("Null MAC address is not allowed")
    return mac


def validate_hostname(value: str) -> str:
    raw = (value or "").strip()
    if not _HOSTNAME_RE.match(raw):
        raise ValueError("Hostname may contain letters, digits and hyphens only (max 63 chars)")
    return raw
