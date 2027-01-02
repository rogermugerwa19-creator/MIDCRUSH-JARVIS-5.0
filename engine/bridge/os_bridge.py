"""Safe Windows/OS capability & telemetry bridge wrapping preserved MIDCRUSH-JARVIS modules."""
from __future__ import annotations

import os
import platform
import shutil
import time
from pathlib import Path
from typing import Any

ENGINE_DIR = Path(__file__).resolve().parent.parent


def _discover_py_modules(subdir: str) -> list[str]:
    folder = ENGINE_DIR / subdir
    if not folder.exists():
        return []
    return sorted(
        p.stem for p in folder.glob("*.py") if not p.name.startswith("_") and p.stem != "__init__"
    )


def get_system_telemetry() -> dict[str, Any]:
    """Return live CPU, memory, disk, OS, and engine readiness metrics."""
    cpu_pct = 0.0
    ram_pct = 0.0
    ram_used_gb = 0.0
    ram_total_gb = 0.0
    disk_pct = 0.0
    have_psutil = False

    try:
        import psutil  # type: ignore

        have_psutil = True
        cpu_pct = float(psutil.cpu_percent(interval=None))
        vm = psutil.virtual_memory()
        ram_pct = float(vm.percent)
        ram_used_gb = round(vm.used / (1024 ** 3), 2)
        ram_total_gb = round(vm.total / (1024 ** 3), 2)
        du = psutil.disk_usage(str(ENGINE_DIR))
        disk_pct = float(du.percent)
    except Exception:
        # Lightweight stdlib fallback when psutil is not installed
        try:
            usage = shutil.disk_usage(str(ENGINE_DIR))
            disk_pct = round((usage.used / usage.total) * 100.0, 1)
        except Exception:
            pass
        if hasattr(os, "getloadavg"):
            try:
                load = os.getloadavg()[0]
                cores = max(1, os.cpu_count() or 1)
                cpu_pct = round(min(100.0, (load / cores) * 100.0), 1)
            except Exception:
                pass

    return {
        "os": platform.system(),
        "os_release": platform.release(),
        "machine": platform.machine(),
        "python": platform.python_version(),
        "cpu_percent": round(cpu_pct, 1),
        "ram_percent": round(ram_pct, 1),
        "ram_used_gb": ram_used_gb,
        "ram_total_gb": ram_total_gb,
        "disk_percent": round(disk_pct, 1),
        "psutil_available": have_psutil,
        "windows_native": platform.system() == "Windows",
        "timestamp": time.time(),
    }


def get_preserved_capabilities() -> dict[str, Any]:
    """Enumerate all preserved MIDCRUSH-JARVIS actions, plugins, providers, and security features."""
    actions = _discover_py_modules("actions")
    plugins = _discover_py_modules("plugins")
    providers = _discover_py_modules("providers")
    return {
        "actions_count": len(actions),
        "actions": actions,
        "plugins_count": len(plugins),
        "plugins": plugins,
        "providers": providers,
        "features": {
            "dpapi_secret_store": (ENGINE_DIR / "core" / "secretstore.py").exists(),
            "app_scoped_computer_use": (ENGINE_DIR / "core" / "computer_use.py").exists(),
            "uia_first_screen_agent": (ENGINE_DIR / "core" / "screen_agent.py").exists(),
            "window_control_by_name": (ENGINE_DIR / "actions" / "window_control.py").exists(),
            "playwright_browser_control": (ENGINE_DIR / "actions" / "browser_control.py").exists(),
            "local_wake_word": (ENGINE_DIR / "core" / "wake_word.py").exists(),
            "background_task_engine": (ENGINE_DIR / "core" / "tasks" / "engine.py").exists(),
            "routines_engine": (ENGINE_DIR / "core" / "routines" / "engine.py").exists(),
            "phone_companion_dashboard": (ENGINE_DIR / "dashboard" / "server.py").exists(),
            "legacy_pyqt_hud": (ENGINE_DIR / "ui.py").exists(),
        },
    }
