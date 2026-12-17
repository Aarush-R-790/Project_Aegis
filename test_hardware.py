from backend.system.processes import (
    list_processes,
    get_top_memory_processes,
    get_process_details,
)

print("===== RUNNING PROCESSES =====")

processes = list_processes()
print("Total processes:", len(processes))

print("\n===== TOP 10 RAM CONSUMERS =====")

for process in get_top_memory_processes():
    print(
        f'{process["name"]} | '
        f'PID: {process["pid"]} | '
        f'RAM: {process["memory_percent"]}%'
    )

print("\n===== PROCESS DETAILS =====")

print(get_process_details(0))
print(get_process_details("invalid"))