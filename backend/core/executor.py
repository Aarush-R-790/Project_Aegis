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
            data = processes.get_running_processes()

            if not data:
                return "No processes found."

            try:
                data = sorted(
                    data,
                    key=lambda p: p.get("memory_percent", 0),
                    reverse=True,
                )
            except Exception:
                pass

            top_5 = data[:5]
            return "Top 5 Processes:\n" + "\n".join(
                f"- {p.get('name', 'Unknown')} (PID {p.get('pid', '?')})"
                + (
                    f" - {p['memory_percent']}% RAM"
                    if "memory_percent" in p
                    else ""
                )
                for p in top_5
            )

        if action == "get_process_details":
            pid = params.get("pid")
            all_procs = processes.get_running_processes()
            match = next(
                (p for p in all_procs if str(p.get("pid")) == str(pid)),
                None,
            )

            if not match:
                return f"No running process found with PID {pid}."

            return "\n".join(f"{k}: {v}" for k, v in match.items())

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

            matches = processes.find_processes_by_name(target)

            if not matches:
                return f"No running process named '{target}' was found."

            results = []
            for process in matches:
                result = processes.terminate_process(process["pid"])
                if isinstance(result, dict):
                    results.append(result.get("message", str(result)))
                else:
                    results.append(str(result))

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
            return str(hardware.set_brightness(params.get("level")))

        # Windows application controls
        if action == "open_app":
            app_name = str(params.get("app_name", "")).strip()

            if not app_name:
                return "Application name is required."

            app_aliases = {
                "notepad": "notepad",
                "calculator": "calc",
                "calc": "calc",
                "paint": "mspaint",
                "cmd": "cmd",
                "command prompt": "cmd",
                "powershell": "powershell",
                "explorer": "explorer",
                "file explorer": "explorer",
                "task manager": "taskmgr",
                "settings": "start ms-settings:",
                "chrome": "start chrome",
                "google chrome": "start chrome",
                "edge": "start msedge",
                "microsoft edge": "start msedge",
                "vs code": "code",
                "vscode": "code",
                "word": "start winword",
                "excel": "start excel",
                "powerpoint": "start powerpnt",
                "spotify": "start spotify:",
                "discord": "start discord:",
                "whatsapp": "start whatsapp:",
            }

            key = app_name.lower()
            cmd = app_aliases.get(key, f'start "" "{app_name}"')

            try:
                subprocess.Popen(cmd, shell=True)
                return f"Launched '{app_name}'."
            except Exception as e:
                return f"Failed to launch '{app_name}': {e}"

        if action == "lock_system":
            ctypes.windll.user32.LockWorkStation()
            return "Windows workstation locked."

        return f"Action '{action}' is not yet mapped in executor."