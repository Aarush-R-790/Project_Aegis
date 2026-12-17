from dotenv import load_dotenv

load_dotenv()

import builtins
import re
import threading

from backend.ai.llm import get_ai_response
from backend.core.executor import RealWindowsExecutor
from backend.core.orchestrator import AegisOrchestrator
from ui.interface import AegisUI


class Member1AIWrapper:
    """
    Wraps Member 1's backend/ai/llm.py without modifying any of his files.
    - Routes direct OS commands/Quick Actions to AegisOrchestrator's contract.
    - Falls back to get_ai_response() for general chat.
    - Intercepts console input() calls during process termination and routes
      them to AegisUI.request_confirmation(action_description) -> bool.
    """

    def __init__(self):
        self.ui_approval_callback = None
        self._worker_thread_id = None
        self._install_input_hook()

    def _install_input_hook(self):
        original_input = builtins.input

        def gui_safe_input(prompt: str = "") -> str:
            # Intercept input() calls originating from the AI background worker thread
            if threading.get_ident() == self._worker_thread_id and self.ui_approval_callback:
                prompt_lower = prompt.lower()
                if "continue" in prompt_lower or "yes/no" in prompt_lower:
                    approved = self.ui_approval_callback(
                        "Aegis wants to terminate the selected Windows process.\n\nDo you want to allow this action?"
                    )
                    return "yes" if approved else "no"
                # If multiple instances of the process exist, select the first match
                return "1"
            return original_input(prompt)

        builtins.input = gui_safe_input

    def parse_command(self, user_text: str) -> dict:
        text = user_text.strip()
        lower = text.lower()

        # System metrics
        if lower in (
            "system metrics",
            "check cpu and ram usage",
            "system usage",
            "get system usage",
        ):
            return {"action": "get_system_usage", "params": {}, "reply": ""}

        # Active processes
        if lower in (
            "active processes",
            "list processes",
            "list top running processes",
            "show processes",
        ):
            return {"action": "list_processes", "params": {}, "reply": ""}

        # Open application
        if lower.startswith("open "):
            app_name = text[5:].strip()
            return {"action": "open_app", "params": {"app_name": app_name}, "reply": ""}

        # Kill / close / terminate process (triggers SecurityValidator guard + confirmation modal)
        for prefix in ("kill ", "close ", "terminate "):
            if lower.startswith(prefix):
                target = text[len(prefix):].strip()
                return {"action": "kill_process", "params": {"target": target}, "reply": ""}

        # Lock system (triggers SecurityValidator confirmation modal)
        if lower in ("lock system", "lock screen", "lock pc", "lock workstation"):
            return {"action": "lock_system", "params": {}, "reply": ""}

        # Shutdown system (triggers SecurityValidator confirmation modal)
        if lower in ("shutdown system", "shut down", "shutdown pc", "shutdown"):
            return {"action": "shutdown_system", "params": {}, "reply": ""}

        # Volume control
        if "volume" in lower:
            match = re.search(r"(-?\d+)", lower)
            if match:
                return {
                    "action": "set_volume",
                    "params": {"level": int(match.group(1))},
                    "reply": "",
                }

        # Brightness control
        if "brightness" in lower:
            match = re.search(r"(-?\d+)", lower)
            if match:
                return {
                    "action": "set_brightness",
                    "params": {"level": int(match.group(1))},
                    "reply": "",
                }

        # Fall back to Member 1's AI for general chat
        self._worker_thread_id = threading.get_ident()
        try:
            reply_text = get_ai_response(user_text)
            return {
                "action": "chat",
                "params": {},
                "reply": reply_text,
            }
        except Exception as e:
            return {
                "action": "chat",
                "params": {},
                "reply": f"AI Error: {e}",
            }
        finally:
            self._worker_thread_id = None


def main():
    ai_provider = Member1AIWrapper()
    system_executor = RealWindowsExecutor()

    orchestrator = AegisOrchestrator(
        ai_provider=ai_provider,
        system_executor=system_executor,
    )

    app = AegisUI(orchestrator=orchestrator)
    ai_provider.ui_approval_callback = app.request_confirmation
    app.mainloop()


if __name__ == "__main__":
    main()