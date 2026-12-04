
import json
import os
import platform
import shutil
import socket
import subprocess
import sys
import urllib.request
import psutil


# ==============================
# CPU INFORMATION
# ==============================

def get_cpu_info():

    usage = psutil.cpu_percent(interval=1)

    if usage < 30:
        assessment = "Low"
    elif usage < 70:
        assessment = "Moderate"
    else:
        assessment = "High"

    frequency = psutil.cpu_freq()

    return {
        "processor": platform.processor(),
        "architecture": platform.machine(),
        "cpu_usage_percent": usage,
        "cpu_usage_level": assessment,
        "logical_cores": psutil.cpu_count(logical=True),
        "physical_cores": psutil.cpu_count(logical=False),
        "current_frequency_mhz": (
            round(frequency.current, 2) if frequency else None
        ),
        "maximum_frequency_mhz": (
            round(frequency.max, 2) if frequency and frequency.max else None
        )
    }


# ==============================
# RAM INFORMATION
# ==============================

def get_ram_info():

    memory = psutil.virtual_memory()

    # Swap memory uses Windows performance counters, which may be disabled or restricted
    try:
        swap = psutil.swap_memory()
        swap_total = round(swap.total / (1024 ** 3), 2)
        swap_used = round(swap.used / (1024 ** 3), 2)
        swap_percent = swap.percent
    except (RuntimeError, OSError):
        swap_total = None
        swap_used = None
        swap_percent = None

    return {
        "total_ram_gb": round(memory.total / (1024 ** 3), 2),
        "used_ram_gb": round(memory.used / (1024 ** 3), 2),
        "available_ram_gb": round(memory.available / (1024 ** 3), 2),
        "memory_usage_percent": memory.percent,
        "free_ram_gb": round(memory.free / (1024 ** 3), 2),
        "swap_total_gb": swap_total,
        "swap_used_gb": swap_used,
        "swap_usage_percent": swap_percent
    }


# ==============================
# BATTERY INFORMATION
# ==============================

def get_battery_info():

    try:
        battery = psutil.sensors_battery()

        if battery is None:
            return {
                "available": False,
                "message": "No battery detected. This may be a desktop PC."
            }

        return {
            "available": True,
            "battery_percent": battery.percent,
            "power_plugged": battery.power_plugged,
            "charging": battery.power_plugged and battery.percent < 100,
            "time_left_minutes": (
                round(battery.secsleft / 60)
                if battery.secsleft >= 0
                else None
            )
        }

    except Exception as error:
        return {
            "available": False,
            "message": str(error)
        }


# ==============================
# RUNNING PROCESSES
# ==============================

def get_process_info(limit=10):

    processes = []

    for process in psutil.process_iter(
        ["pid", "name", "memory_percent", "status"]
    ):

        try:
            info = process.info

            processes.append({
                "pid": info["pid"],
                "name": info["name"] or "Unknown",
                "memory_usage_percent": round(
                    info["memory_percent"] or 0, 2
                ),
                "status": info["status"]
            })

        except (psutil.NoSuchProcess, psutil.AccessDenied,
                psutil.ZombieProcess):
            continue

    processes.sort(
        key=lambda process: process["memory_usage_percent"],
        reverse=True
    )

    return {
        "total_running_processes": len(processes),
        "top_processes_by_memory": processes[:limit]
    }


# ==============================
# STORAGE INFORMATION
# ==============================

def get_storage_info():

    drives = {}

    # Detect all mounted drives automatically instead of hardcoding C:\ and D:\
    for partition in psutil.disk_partitions(all=False):

        drive = partition.mountpoint

        # Skip drives with no filesystem (such as an empty CD/DVD drive)
        if not partition.fstype:
            continue

        try:
            total, used, free = shutil.disk_usage(drive)

            drives[drive] = {
                "total_gb": round(total / (1024 ** 3), 2),
                "used_gb": round(used / (1024 ** 3), 2),
                "free_gb": round(free / (1024 ** 3), 2)
            }

        except (PermissionError, OSError):
            # Ignore drives that are disconnected or not ready
            continue

    return drives


# ==============================
# NETWORK, WI-FI & IP INFORMATION
# ==============================

def _get_wifi_details():
    """Reads connected Wi-Fi SSID and signal strength on Windows via netsh."""
    try:
        output = subprocess.check_output(
            ["netsh", "wlan", "show", "interfaces"],
            text=True,
            stderr=subprocess.DEVNULL,
            timeout=5
        )
    except Exception:
        return {"connected": False, "details": "Unavailable"}

    wifi = {}
    for line in output.splitlines():
        if ":" not in line:
            continue
        key, value = line.split(":", 1)
        key = key.strip().lower()
        value = value.strip()
        if key == "state":
            wifi["state"] = value
        elif key == "ssid" and value:
            wifi["ssid"] = value
        elif key == "signal":
            wifi["signal"] = value
        elif key == "radio type":
            wifi["radio_type"] = value

    if not wifi:
        return {"connected": False, "details": "No active Wi-Fi interface"}
    return wifi


def get_network_info():
    """Collects hostname, active local IPv4 addresses, Wi-Fi status, and public IP."""
    local_ips = {}
    addrs = psutil.net_if_addrs()
    stats = psutil.net_if_stats()

    for iface, iface_addrs in addrs.items():
        if iface in stats and not stats[iface].isup:
            continue
        for addr in iface_addrs:
            if addr.family == socket.AF_INET and not addr.address.startswith("127."):
                local_ips[iface] = addr.address

    public_ip = "Offline or unreachable"
    internet_connected = False
    try:
        with urllib.request.urlopen("https://api.ipify.org?format=json", timeout=3) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            public_ip = data.get("ip", "Unknown")
            internet_connected = True
    except Exception:
        pass

    return {
        "hostname": socket.gethostname(),
        "internet_connected": internet_connected,
        "public_ip": public_ip,
        "local_ips": local_ips if local_ips else "No active network IP",
        "wifi": _get_wifi_details()
    }


# ==============================
# MAIN INFORMATION COLLECTOR
# ==============================

def get_system_info(section=None):

    if section in ("processor", "cpu"):
        return get_cpu_info()

    if section == "ram":
        return get_ram_info()

    if section == "battery":
        return get_battery_info()

    if section in ("processes", "running_processes"):
        return get_process_info()

    if section == "storage":
        return get_storage_info()

    if section in ("network", "wifi", "ip"):
        return get_network_info()

    if section == "os":
        return {
            "operating_system": platform.system(),
            "release": platform.release(),
            "version": platform.version()
        }

    if section == "python":
        return {
            "python_version": platform.python_version(),
            "python_location": sys.executable
        }

    if section is None or section == "full":

        return {
            "processor": get_cpu_info(),
            "ram": get_ram_info(),
            "battery": get_battery_info(),
            "processes": get_process_info(),
            "storage": get_storage_info(),
            "network": get_network_info(),
            "os": get_system_info("os"),
            "python": get_system_info("python")
        }

    return None


# ==============================
# INFORMATION FORMATTER
# ==============================

def format_info(title, data):

    lines = [
        "=" * 45,
        f"       NEXUS - {title.upper()}",
        "=" * 45
    ]

    if not data:
        return "\n".join(lines + ["Information unavailable."])

    def format_data(items, indentation=0):

        for key, value in items.items():

            label = key.replace("_", " ").title()
            prefix = " " * indentation

            if isinstance(value, dict):

                lines.append(f"{prefix}\n{label}:")

                format_data(value, indentation + 2)

            elif isinstance(value, list):

                lines.append(f"{prefix}{label}:")

                for index, item in enumerate(value, 1):

                    lines.append(f"{prefix}  [{index}]")

                    if isinstance(item, dict):
                        format_data(item, indentation + 4)
                    else:
                        lines.append(f"{prefix}    {item}")

            else:

                if isinstance(value, float):
                    value = round(value, 2)

                lines.append(
                    f"{prefix}{label:<30}: {value}"
                )

    format_data(data)

    lines.append("=" * 45)

    return "\n".join(lines)


# ==============================
# DISPLAY FUNCTIONS
# ==============================

def show_processor_info():
    print(format_info("CPU Information", get_cpu_info()))


def show_ram_info():
    print(format_info("RAM Information", get_ram_info()))


def show_battery_info():
    print(format_info("Battery Information", get_battery_info()))


def show_process_info():
    print(format_info("Running Processes", get_process_info()))


def show_os_info():
    print(format_info("Operating System", get_system_info("os")))


def show_python_info():
    print(format_info("Python Information", get_system_info("python")))


def show_storage_info():
    print(format_info("Storage Information", get_storage_info()))


def show_network_info():
    print(format_info("Network & Wi-Fi Information", get_network_info()))


def show_full_system_info():
    print(format_info("Full System Information", get_system_info("full")))
