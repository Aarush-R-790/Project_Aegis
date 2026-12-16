import psutil
import json

from openai import OpenAI
from dotenv import load_dotenv

from backend.system.processes import (
    get_running_processes,
    terminate_process,
    find_processes_by_name
)
from backend.system.hardware import get_system_info

load_dotenv()

client = OpenAI()


# Python functions available to Aegis
available_functions = {
    "get_running_processes": get_running_processes,
    "get_system_info": get_system_info,
    "terminate_process": terminate_process
}


# Tools provided to the AI
tools = [
    {
        "type": "function",
        "name": "get_running_processes",
        "description": "Get a list of currently running processes on Windows.",
        "parameters": {
            "type": "object",
            "properties": {},
            "required": [],
            "additionalProperties": False
        },
        "strict": True
    },

    {
        "type": "function",
        "name": "get_system_info",
        "description": "Get current CPU, RAM, and disk usage information.",
        "parameters": {
            "type": "object",
            "properties": {},
            "required": [],
            "additionalProperties": False
        },
        "strict": True
    },

    {
        "type": "function",
        "name": "terminate_process",
        "description": "Find and terminate an application by its exact executable name, after user confirmation.",
        "parameters": {
            "type": "object",
            "properties": {
                "process_name": {
                    "type": "string",
                    "description": "Exact executable name, such as Spotify.exe."
                }
            },
            "required": ["process_name"],
            "additionalProperties": False
        },
        "strict": True
    }
]


# Execute a function requested by the AI





def execute_tool(tool_call):

    function_name = tool_call.name
    arguments = json.loads(tool_call.arguments)

    function = available_functions.get(function_name)

    if function is None:
        return {
            "success": False,
            "error": f"Unknown function: {function_name}"
        }

    # Special handling for process termination
    if function_name == "terminate_process":

        process_name = arguments["process_name"]

        # Find matching processes
        matches = find_processes_by_name(process_name)

        if not matches:
            return {
                "success": False,
                "error": f"No running process found with name {process_name}."
            }

        # Display matching processes
        print(f"\nFound {len(matches)} matching process(es):")

        for index, process in enumerate(matches):
            print(
                f"{index + 1}. {process['name']} "
                f"(PID: {process['pid']})"
            )

        # Select process if multiple instances exist
        if len(matches) > 1:
            try:
                choice = int(input("\nWhich process do you want to close? Enter number: "))

                if choice < 1 or choice > len(matches):
                    return {
                        "success": False,
                        "error": "Invalid selection."
                    }

            except ValueError:
                return {
                    "success": False,
                    "error": "Invalid input."
                }

        else:
            choice = 1

        selected = matches[choice - 1]

        print("\nAegis wants to terminate:")
        print(f"Process: {selected['name']}")
        print(f"PID: {selected['pid']}")

        confirmation = input("Do you want to continue? (yes/no): ")

        if confirmation.strip().lower() != "yes":
            return {
                "success": False,
                "error": "User cancelled the operation."
            }

        # Execute termination with verified identity
        result = terminate_process(
            pid=selected["pid"],
            expected_name=selected["name"],
            expected_creation_time=selected["creation_time"]
        )

        return result

    # Execute other functions normally
    try:
        result = function(**arguments)

        return {
            "success": True,
            "result": result
        }

    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }





# Get AI response
def get_ai_response(user_input):

    instructions = """
    You are Aegis, an AI assistant designed to help users
    control and manage their Windows operating system.

    Follow these rules:
    1. Be concise and easy to understand.
    2. Understand the user's requests carefully.
    3. Never claim that you performed an action unless
       it was actually executed.
    4. If you cannot perform an action, explain why.
    5. Do not invent system information.
    6. Use get_running_processes when the user asks
       about currently running processes.
    7. Use get_system_info when the user asks about CPU,
       RAM, memory, disk space, or system health.
    8. Never terminate a process without explicit user confirmation.
    9. When a tool executes, carefully examine its returned result.
    10. If success is true, clearly confirm that the action was completed.
    11. If success is false, explain the actual reason for failure.
    12. Never claim an action succeeded if the tool reports failure.
    13. Do not invent process names, PIDs, or system information.
    """

    input_items = [
        {"role": "user", "content": user_input}
    ]

    response = client.responses.create(
        model="gpt-6-luna",
        instructions=instructions,
        input=input_items,
        tools=tools
    )

    # Keep handling tool calls until the AI gives a final answer
    while True:

        tool_outputs = []

        for item in response.output:

            if item.type == "function_call":

                result = execute_tool(item)

                tool_outputs.append({
                    "type": "function_call_output",
                    "call_id": item.call_id,
                    "output": json.dumps(result)
                })

        # No more function calls: return the AI's final answer
        if not tool_outputs:
            return response.output_text

        # Send the function calls and their results back to the AI
        input_items.extend(response.output)
        input_items.extend(tool_outputs)

        response = client.responses.create(
            model="gpt-6-luna",
            instructions=instructions,
            input=input_items,
            tools=tools
        )
