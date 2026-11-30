"""
Pre-filters run before any tool touches job input. Kept deliberately
conservative: this is a tripwire, not a comprehensive firewall — the real
isolation is the container boundary + non-root user + no host mounts
beyond the per-job /workspace.
"""
import ipaddress
import re
import socket
import urllib.parse

PRIVATE_NETS = [
    ipaddress.ip_network(net)
    for net in (
        "127.0.0.0/8",
        "10.0.0.0/8",
        "172.16.0.0/12",
        "192.168.0.0/16",
        "169.254.0.0/16",
        "::1/128",
        "fc00::/7",
    )
]


class GuardError(Exception):
    pass


def resolves_to_private_ip(host: str) -> bool:
    try:
        infos = socket.getaddrinfo(host, None)
    except socket.gaierror:
        return False
    for info in infos:
        ip = ipaddress.ip_address(info[4][0])
        if any(ip in net for net in PRIVATE_NETS):
            return True
    return False


def guard_remote_target(target: str) -> None:
    """
    Blocks obviously-wrong targets (loopback/RFC1918/link-local) so a
    pasted 'nc 127.0.0.1 1337' or internal IP can't turn this into a
    pivot against the host or its LAN. Does NOT replace scoping — the
    operator is still responsible for only running this against targets
    they're authorized on (retired CTF infra, their own labs, etc).
    """
    m = re.search(r"([A-Za-z0-9.\-]+)\s+(\d+)", target)
    if not m:
        raise GuardError(f"Could not parse host/port from target string: {target!r}")
    host = m.group(1)
    if resolves_to_private_ip(host):
        raise GuardError(f"Refusing to target private/loopback address: {host}")


def guard_repo_url(repo_url: str) -> None:
    parsed = urllib.parse.urlparse(repo_url)
    if parsed.scheme not in ("https", "http", "git"):
        raise GuardError(f"Unsupported repo URL scheme: {parsed.scheme!r}")
    if not parsed.netloc:
        raise GuardError("Repo URL missing a host")
    if resolves_to_private_ip(parsed.hostname or ""):
        raise GuardError("Refusing to clone from a private/loopback host")
