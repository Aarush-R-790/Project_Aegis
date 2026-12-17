import psutil


def get_system_info():
    # CPU usage
    cpu_usage = psutil.cpu_percent(interval=1)

    # RAM usage
    memory = psutil.virtual_memory()

    # Disk usage
    disk = psutil.disk_usage("C:\\")

    return {
        "cpu_usage_percent": cpu_usage,
        "ram_total_gb": round(memory.total / (1024 ** 3), 2),
        "ram_used_gb": round(memory.used / (1024 ** 3), 2),
        "ram_usage_percent": memory.percent,
        "disk_total_gb": round(disk.total / (1024 ** 3), 2),
        "disk_used_gb": round(disk.used / (1024 ** 3), 2),
        "disk_free_gb": round(disk.free / (1024 ** 3), 2),
        "disk_usage_percent": disk.percent,
    }


def get_system_usage():
    """Wrapper matching RealWindowsExecutor's expected nested format."""
    info = get_system_info()
    return {
        "cpu_percent": info["cpu_usage_percent"],
        "ram": {
            "total_gb": info["ram_total_gb"],
            "used_gb": info["ram_used_gb"],
            "usage_percent": info["ram_usage_percent"],
        },
        "disk": {
            "total_gb": info["disk_total_gb"],
            "used_gb": info["disk_used_gb"],
            "free_gb": info["disk_free_gb"],
            "usage_percent": info["disk_usage_percent"],
        },
    }

def _get_volume_interface():
    import comtypes
    from pycaw.pycaw import AudioUtilities

    comtypes.CoInitialize()
    devices = AudioUtilities.GetSpeakers()
    if hasattr(devices, "EndpointVolume"):
        return devices.EndpointVolume

    # Fallback for older pycaw versions
    from ctypes import cast, POINTER
    from comtypes import CLSCTX_ALL
    from pycaw.pycaw import IAudioEndpointVolume

    interface = devices.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
    return cast(interface, POINTER(IAudioEndpointVolume))

def get_volume():
    try:
        volume = _get_volume_interface()
        return round(volume.GetMasterVolumeLevelScalar() * 100)
    except Exception as e:
        return f"Error reading volume: {e}"


def set_volume(level):
    try:
        level = max(0, min(100, int(level)))
        volume = _get_volume_interface()
        volume.SetMasterVolumeLevelScalar(level / 100.0, None)
        return f"Volume set to {level}%."
    except ImportError:
        return "Volume control requires 'pycaw' and 'comtypes'. Run: pip install pycaw comtypes"
    except Exception as e:
        return f"Error setting volume: {e}"


def mute_volume():
    try:
        volume = _get_volume_interface()
        volume.SetMute(1, None)
        return "Volume muted."
    except ImportError:
        return "Volume control requires 'pycaw' and 'comtypes'. Run: pip install pycaw comtypes"
    except Exception as e:
        return f"Error muting volume: {e}"


def unmute_volume():
    try:
        volume = _get_volume_interface()
        volume.SetMute(0, None)
        return "Volume unmuted."
    except ImportError:
        return "Volume control requires 'pycaw' and 'comtypes'. Run: pip install pycaw comtypes"
    except Exception as e:
        return f"Error unmuting volume: {e}"


def get_brightness():
    try:
        import screen_brightness_control as sbc

        current = sbc.get_brightness(display=0)
        value = current[0] if isinstance(current, list) else current
        return {"success": True, "brightness": value}
    except ImportError:
        return {
            "success": False,
            "message": "Brightness control requires 'screen-brightness-control'. Run: pip install screen-brightness-control",
        }
    except Exception as e:
        return {"success": False, "message": f"Error reading brightness: {e}"}


def set_brightness(level):
    try:
        import screen_brightness_control as sbc

        level = max(0, min(100, int(level)))
        sbc.set_brightness(level, display=0)
        return f"Brightness set to {level}%."
    except ImportError:
        return "Brightness control requires 'screen-brightness-control'. Run: pip install screen-brightness-control"
    except Exception as e:
        return f"Error setting brightness: {e}"