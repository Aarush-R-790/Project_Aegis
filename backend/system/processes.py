
import psutil


# Applications Aegis is allowed to terminate
ALLOWED_PROCESSES = [
    "notepad.exe",
    "spotify.exe",
    "chrome.exe",
    "msedge.exe",
    "code.exe"
]


def get_running_processes():

    processes = []

    for process in psutil.process_iter(["pid", "name"]):
        try:
            processes.append({
                "pid": process.info["pid"],
                "name": process.info["name"]
            })

        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue

    return processes


def find_processes_by_name(process_name):

    matches = []

    for process in psutil.process_iter(["pid", "name", "create_time"]):
        try:
            actual_name = process.info["name"]

            if actual_name and actual_name.lower() == process_name.lower():
                matches.append({
                    "pid": process.info["pid"],
                    "name": actual_name,
                    "creation_time": process.info["create_time"]
                })

        except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
            continue

    return matches


def terminate_process(pid, expected_name, expected_creation_time):

    try:
        process = psutil.Process(pid)

        # Verify process identity
        actual_name = process.name()
        actual_creation_time = process.create_time()

        if actual_name.lower() != expected_name.lower():
            return {
                "success": False,
                "message": "Process name mismatch. Operation cancelled."
            }

        if abs(actual_creation_time - expected_creation_time) > 0.001:
            return {
                "success": False,
                "message": "Process identity changed. Operation cancelled."
            }

        # Check allowlist
        if actual_name.lower() not in ALLOWED_PROCESSES:
            return {
                "success": False,
                "message": f"Termination not allowed for: {actual_name}"
            }

        # Protect critical Windows processes
        protected_processes = [
            "system",
            "system idle process",
            "csrss.exe",
            "wininit.exe",
            "winlogon.exe",
            "services.exe",
            "lsass.exe",
            "smss.exe",
            "registry",
            "memory compression"
        ]

        if actual_name.lower() in protected_processes:
            return {
                "success": False,
                "message": f"Cannot terminate protected process: {actual_name}"
            }

        # Check that the process is still running
        if not process.is_running():
            return {
                "success": False,
                "message": "Process is no longer running."
            }

        # Terminate process
        process.terminate()
        process.wait(timeout=5)

        return {
            "success": True,
            "message": f"Successfully terminated {actual_name} (PID: {pid})."
        }

    except psutil.NoSuchProcess:
        return {
            "success": False,
            "message": "Process no longer exists."
        }

    except psutil.AccessDenied:
        return {
            "success": False,
            "message": "Permission denied."
        }

    except psutil.TimeoutExpired:
        return {
            "success": False,
            "message": "Process did not terminate in time."
        }

    except psutil.ZombieProcess:
        return {
            "success": False,
            "message": "Process is already a zombie."
        }
