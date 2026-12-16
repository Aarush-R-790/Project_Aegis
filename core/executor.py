import ctypes
import subprocess
from typing import Any, Dict
import psutil


class RealWindowsExecutor:
    """Executes real Windows system actions for supported commands."""

    def execute(self, action: str, params: Dict[str, Any]) -> str:
        if action == "get_system_usage":
            cpu = psutil.cpu_percent(interval=0.4)
            ram = psutil.virtual_memory()
            used_gb = ram.used / (1024 ** 3)
            total_gb = ram.total / (1024 ** 3)
            return f"CPU Load: {cpu}%  |  RAM Usage: {ram.percent}% ({used_gb:.1f} GB / {total_gb:.1f} GB)"

        if action == "list_processes":
            procs = sorted(
                psutil.process_iter(["pid", "name", "memory_percent"]),
                key=lambda p: p.info["memory_percent"] or 0,
                reverse=True,
            )[:5]
            lines = [
                f"• {p.info['name']} (PID {p.info['pid']}) — {p.info['memory_percent']:.1f}% RAM"
                for p in procs
            ]
            return "Top 5 Memory-Consuming Processes:\n" + "\n".join(lines)

        if action == "kill_process":
            target = str(params.get("target", "")).lower()
            killed = 0
            for proc in psutil.process_iter(["name"]):
                if proc.info["name"] and proc.info["name"].lower() == target:
                    proc.terminate()
                    killed += 1
            if killed:
                return f"Terminated {killed} instance(s) of '{target}'."
            return f"No running process named '{target}' was found."

        if action == "open_app":
            app_name = str(params.get("app_name", "")).strip()
            subprocess.Popen(app_name, shell=True)
            return f"Launched '{app_name}'."

        if action == "lock_system":
            ctypes.windll.user32.LockWorkStation()
            return "Windows workstation locked."

        if action == "set_volume":
            return f"Volume target validated at {params.get('level')}% (awaiting M2 pycaw module)."

        return f"Action '{action}' is not yet mapped in executor."