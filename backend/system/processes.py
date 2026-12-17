
import psutil


def list_processes():
    """Return information about currently running processes."""
    processes = []

    for process in psutil.process_iter(
        ["pid", "name", "status", "memory_percent", "cpu_percent"]
    ):
        try:
            info = process.info

            processes.append({
                "pid": info["pid"],
                "name": info["name"] or "Unknown",
                "status": info["status"],
                "memory_percent": round(info["memory_percent"] or 0, 2),
                "cpu_percent": round(info["cpu_percent"] or 0, 2)
            })

        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue

    return processes


def get_top_memory_processes(limit=10):
    """Return processes consuming the most RAM."""
    processes = list_processes()

    return sorted(
        processes,
        key=lambda process: process["memory_percent"],
        reverse=True
    )[:limit]


def get_process_details(pid):
    """Retrieve detailed information about a specific process."""
    try:
        pid = int(pid)

        if pid <= 0:
            return {"success": False, "message": "Invalid PID."}

        process = psutil.Process(pid)

        return {
            "success": True,
            "pid": process.pid,
            "name": process.name(),
            "status": process.status(),
            "cpu_percent": process.cpu_percent(interval=0.5),
            "memory_percent": round(process.memory_percent(), 2),
            "memory_mb": round(process.memory_info().rss / (1024 ** 2), 2)
        }

    except (ValueError, TypeError):
        return {"success": False, "message": "PID must be an integer."}

    except psutil.NoSuchProcess:
        return {"success": False, "message": "Process not found."}

    except psutil.AccessDenied:
        return {"success": False, "message": "Access denied."}


def terminate_process(pid):
    """Safely terminate a process using its PID."""
    try:
        pid = int(pid)

        if pid <= 0:
            return {"success": False, "message": "Invalid PID."}

        process = psutil.Process(pid)

        # Prevent terminating the current Python process
        if pid == psutil.Process().pid:
            return {
                "success": False,
                "message": "Cannot terminate the current process."
            }

        process.terminate()

        try:
            process.wait(timeout=5)
            return {
                "success": True,
                "message": f"Process {pid} terminated successfully."
            }
        except psutil.TimeoutExpired:
            return {
                "success": False,
                "message": "Process did not terminate within 5 seconds."
            }

    except (ValueError, TypeError):
        return {"success": False, "message": "PID must be an integer."}

    except psutil.NoSuchProcess:
        return {"success": False, "message": "Process not found."}

    except psutil.AccessDenied:
        return {"success": False, "message": "Access denied."}
