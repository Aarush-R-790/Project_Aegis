
from system.hardware import get_system_usage

data = get_system_usage()

print("===== AEGIS SYSTEM MONITOR =====")
print("CPU Usage:", data["cpu_percent"], "%")
print("CPU Information:", data["cpu_info"])

print("\nRAM Information:")
for key, value in data["ram"].items():
    print(f"{key}: {value}")
