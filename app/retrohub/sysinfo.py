"""Leitura leve de informações do sistema (bateria, rede, memória).

Tudo aqui é barato: lê arquivos do /sys e /proc no console. No simulador,
retorna valores neutros ou usa a API do Windows quando faz sentido.
"""
import ctypes
import os
import sys


def _read(path):
    try:
        with open(path, "r") as f:
            return f.read().strip()
    except OSError:
        return None


def battery():
    """Retorna (percentual:int|None, carregando:bool)."""
    base = "/sys/class/power_supply"
    if not os.path.isdir(base):
        return None, False
    for name in ("battery", "BAT0", "bat"):
        cap = _read(os.path.join(base, name, "capacity"))
        if cap is not None:
            status = _read(os.path.join(base, name, "status")) or ""
            try:
                return int(cap), status.lower() in ("charging", "full")
            except ValueError:
                return None, False
    return None, False


def network_up():
    """True se alguma interface Wi-Fi/Ethernet está ativa (Linux)."""
    base = "/sys/class/net"
    if not os.path.isdir(base):
        return None
    for iface in os.listdir(base):
        if iface == "lo":
            continue
        if _read(os.path.join(base, iface, "operstate")) == "up":
            return True
    return False


def process_rss_mb():
    if sys.platform.startswith("linux"):
        status = _read("/proc/self/status") or ""
        for line in status.splitlines():
            if line.startswith("VmRSS:"):
                return int(line.split()[1]) / 1024.0
        return None
    if sys.platform == "win32":
        from ctypes import wintypes

        class PMC(ctypes.Structure):
            _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD),
                        ("PeakWorkingSetSize", ctypes.c_size_t), ("WorkingSetSize", ctypes.c_size_t),
                        ("QuotaPeakPagedPoolUsage", ctypes.c_size_t), ("QuotaPagedPoolUsage", ctypes.c_size_t),
                        ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t), ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                        ("PagefileUsage", ctypes.c_size_t), ("PeakPagefileUsage", ctypes.c_size_t)]
        try:
            pmc = PMC()
            pmc.cb = ctypes.sizeof(PMC)
            k32 = ctypes.windll.kernel32
            k32.GetCurrentProcess.restype = wintypes.HANDLE
            psapi = ctypes.windll.psapi
            psapi.GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.POINTER(PMC), wintypes.DWORD]
            if psapi.GetProcessMemoryInfo(k32.GetCurrentProcess(), ctypes.byref(pmc), pmc.cb):
                return pmc.WorkingSetSize / (1024.0 * 1024.0)
        except Exception:
            return None
    return None


def mem_total_free_mb():
    info = _read("/proc/meminfo")
    if not info:
        return None, None
    vals = {}
    for line in info.splitlines():
        parts = line.split()
        if len(parts) >= 2:
            vals[parts[0].rstrip(":")] = int(parts[1]) / 1024.0
    return vals.get("MemTotal"), vals.get("MemAvailable", vals.get("MemFree"))
