
import psutil
import screen_brightness_control as sbc

from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume
from comtypes import CLSCTX_ALL
from ctypes import cast, POINTER




def get_cpu_usage():
    """Return current CPU utilization."""
    return psutil.cpu_percent(interval=1)


def get_cpu_info():
    """Return CPU core and frequency information."""
    frequency = psutil.cpu_freq()

    return {
        "physical_cores": psutil.cpu_count(logical=False),
        "logical_cores": psutil.cpu_count(logical=True),
        "frequency_mhz": round(frequency.current, 2) if frequency else None
    }


def get_ram_info():
    """Return system RAM utilization."""
    ram = psutil.virtual_memory()

    return {
        "total_gb": round(ram.total / (1024 ** 3), 2),
        "available_gb": round(ram.available / (1024 ** 3), 2),
        "used_gb": round(ram.used / (1024 ** 3), 2),
        "usage_percent": ram.percent
    }


def get_system_usage():
    """Return combined system hardware information."""
    return {
        "cpu_percent": get_cpu_usage(),
        "cpu_info": get_cpu_info(),
        "ram": get_ram_info(),
        "disk": get_disk_info(),
        "battery": get_battery_info()
    }



def get_disk_info():
    """Return disk storage information."""
    disk = psutil.disk_usage("C:\\")

    return {
        "total_gb": round(disk.total / (1024 ** 3), 2),
        "used_gb": round(disk.used / (1024 ** 3), 2),
        "free_gb": round(disk.free / (1024 ** 3), 2),
        "usage_percent": disk.percent
    }



def get_battery_info():
    """Return battery status and remaining charge."""
    battery = psutil.sensors_battery()

    if battery is None:
        return {
            "available": False,
            "message": "Battery information unavailable."
        }

    remaining = battery.secsleft

    # Windows reports 4294967295 when time is unknown
    if remaining < 0 or remaining >= 4294967295:
        remaining = None

    return {
        "available": True,
        "percent": battery.percent,
        "plugged_in": battery.power_plugged,
        "time_left_seconds": remaining
    }

def get_audio_interface():
    """Get the Windows audio endpoint interface."""
    devices = AudioUtilities.GetSpeakers()
    return devices.EndpointVolume


def get_volume():
    """Return current system volume percentage."""
    volume = get_audio_interface()
    return round(volume.GetMasterVolumeLevelScalar() * 100, 2)


def set_volume(level):
    """Set system volume between 0 and 100."""
    try:
        level = float(level)

        if not 0 <= level <= 100:
            return {"success": False, "message": "Volume must be between 0 and 100."}

        volume = get_audio_interface()
        volume.SetMasterVolumeLevelScalar(level / 100, None)

        return {"success": True, "volume": level}

    except (ValueError, TypeError):
        return {"success": False, "message": "Volume must be a number."}


def mute_volume():
    """Mute system audio."""
    volume = get_audio_interface()
    volume.SetMute(1, None)
    return {"success": True, "muted": True}


def unmute_volume():
    """Unmute system audio."""
    volume = get_audio_interface()
    volume.SetMute(0, None)
    return {"success": True, "muted": False}

def get_brightness():
    """Return current screen brightness."""
    try:
        brightness = sbc.get_brightness()

        return {
            "success": True,
            "brightness": brightness[0] if isinstance(brightness, list) else brightness
        }

    except Exception as e:
        return {
            "success": False,
            "message": str(e)
        }


def set_brightness(level):
    """Set screen brightness between 0 and 100."""
    try:
        level = int(level)

        if not 0 <= level <= 100:
            return {
                "success": False,
                "message": "Brightness must be between 0 and 100."
            }

        sbc.set_brightness(level)

        return {
            "success": True,
            "brightness": level
        }

    except (ValueError, TypeError):
        return {
            "success": False,
            "message": "Brightness must be an integer between 0 and 100."
        }

    except Exception as e:
        return {
            "success": False,
            "message": str(e)
        }