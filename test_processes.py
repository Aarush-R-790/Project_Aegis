from backend.system.processes import (
    ALLOWED_PROCESSES,
    find_processes_by_name,
    get_running_processes,
)

print("===== RUNNING PROCESSES =====")
processes = get_running_processes()
print("Total processes:", len(processes))

print("\n===== SAMPLE RUNNING PROCESSES =====")
for process in processes[:10]:
    print(process)

print("\n===== ALLOWED PROCESSES =====")
print(ALLOWED_PROCESSES)

print("\n===== FIND PROCESS TEST (notepad) =====")
print(find_processes_by_name("notepad"))