
import ctypes
import subprocess
from typing import Any, Dict

from backend.system import hardware, processes


class RealWindowsExecutor:
    """Executes Windows system actions through Aegis modules."""

    def execute(self, action: str, params: Dict[str, Any]) -> str:

        # Hardware monitoring
        if action == "get_system_usage":
            data = hardware.get_system_usage()

            return (
                f"CPU Usage: {data['cpu_percent']}%\n"
                f"RAM Usage: {data['ram']['usage_percent']}%\n"
                f"RAM Used: {data['ram']['used_gb']} GB / "
                f"{data['ram']['total_gb']} GB\n"
                f"Disk Usage: {data['disk']['usage_percent']}%\n"
                f"Disk Free: {data['disk']['free_gb']} GB"
            )

        # Process monitoring
        if action == "list_processes":
            data = processes.get_top_memory_processes(5)

            if not data:
                return "No processes found."

            return "Top 5 Memory-Consuming Processes:\n" + "\n".join(
                f"- {p['name']} (PID {p['pid']}) - "
                f"{p['memory_percent']}% RAM"
                for p in data
            )

        if action == "get_process_details":
            result = processes.get_process_details(params.get("pid"))

            if not result["success"]:
                return result["message"]

            return (
                f"Process: {result['name']}\n"
                f"PID: {result['pid']}\n"
                f"Status: {result['status']}\n"
                f"CPU: {result['cpu_percent']}%\n"
                f"Memory: {result['memory_mb']} MB"
            )

        if action == "kill_process":
            target = str(params.get("target", "")).lower()

            protected = {
                "system",
                "system idle process",
                "registry",
                "csrss.exe",
                "wininit.exe",
                "services.exe",
                "lsass.exe",
                "smss.exe",
                "winlogon.exe",
            }

            if not target or target in protected:
                return "Invalid or protected process."

            matches = [
                p for p in processes.list_processes()
                if p["name"].lower() == target
            ]

            if not matches:
                return f"No running process named '{target}' was found."

            results = []

            for process in matches:
                result = processes.terminate_process(process["pid"])
                results.append(result["message"])

            return "\n".join(results)

        # Volume controls
        if action == "get_volume":
            return f"Current volume: {hardware.get_volume()}%"

        if action == "set_volume":
            result = hardware.set_volume(params.get("level"))
            return str(result)

        if action == "mute_volume":
            return str(hardware.mute_volume())

        if action == "unmute_volume":
            return str(hardware.unmute_volume())

        # Brightness controls
        if action == "get_brightness":
            result = hardware.get_brightness()

            if not result["success"]:
                return result["message"]

            return f"Current brightness: {result['brightness']}%"

        if action == "set_brightness":
            return str(
                hardware.set_brightness(params.get("level"))
            )

        # Windows application controls
        if action == "open_app":
            app_name = str(params.get("app_name", "")).strip()

            if not app_name:
                return "Application name is required."

            subprocess.Popen(app_name, shell=True)
            return f"Launched '{app_name}'."

        if action == "lock_system":
            ctypes.windll.user32.LockWorkStation()
            return "Windows workstation locked."

        return f"Action '{action}' is not yet mapped in executor."
