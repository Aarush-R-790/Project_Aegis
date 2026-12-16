from typing import Any, Dict, Protocol
from backend.security.validator import SecurityValidator


class AIProvider(Protocol):
    def parse_command(self, user_text: str) -> Dict[str, Any]:
        ...


class SystemExecutor(Protocol):
    def execute(self, action: str, params: Dict[str, Any]) -> str:
        ...


class AegisOrchestrator:
    """Central coordinator connecting UI, AI, Security Validator, and System Controls."""

    def __init__(self, ai_provider: AIProvider, system_executor: SystemExecutor):
        self.ai = ai_provider
        self.system = system_executor
        self.validator = SecurityValidator()

    def handle_command(self, user_text: str, ui: Any) -> None:
        ui.update_status("AI Parsing Command...", "#FBBF24")
        ai_response = self.ai.parse_command(user_text)

        action = ai_response.get("action", "chat")
        params = ai_response.get("params", {})
        reply = ai_response.get("reply", "")

        ui.update_status("Validating Security Policy...", "#A78BFA")
        verdict = self.validator.validate({"action": action, "params": params})

        if not verdict.is_valid:
            ui.display_message("Security Guard", verdict.reason, is_error=True)
            return

        if verdict.requires_confirmation:
            ui.update_status("Awaiting User Authorization...", "#F87171")
            approved = ui.request_confirmation(verdict.confirmation_prompt)
            if not approved:
                ui.display_message("Aegis", "Action denied by user.", is_error=True)
                return

        if action == "chat":
            ui.display_message("Aegis", reply or "Standing by.")
            return

        ui.update_status(f"Executing {action}...", "#38BDF8")
        result_text = self.system.execute(action, params)

        final_output = f"{reply}\n{result_text}".strip() if reply else result_text
        ui.display_message("Aegis", final_output)


class MockAIAdapter:
    """Local intent parser until Member 1 pushes ai/llm.py."""

    def parse_command(self, user_text: str) -> Dict[str, Any]:
        text = user_text.lower().strip()

        if any(w in text for w in ("hi", "hello", "hey")):
            return {
                "action": "chat",
                "params": {},
                "reply": "Hello! Project Aegis is online and monitoring Windows.",
            }
        if "process" in text or "running" in text:
            return {
                "action": "list_processes",
                "params": {},
                "reply": "Scanning active system processes:",
            }
        if "ram" in text or "cpu" in text or "usage" in text:
            return {
                "action": "get_system_usage",
                "params": {},
                "reply": "Telemetry snapshot:",
            }
        if "volume" in text:
            digits = [int(s) for s in text.split() if s.isdigit()]
            level = digits[0] if digits else 50
            return {
                "action": "set_volume",
                "params": {"level": level},
                "reply": f"Requested volume adjustment to {level}%.",
            }
        if text.startswith("open "):
            app_name = text.replace("open ", "", 1).strip()
            return {
                "action": "open_app",
                "params": {"app_name": app_name},
                "reply": f"Starting application: {app_name}",
            }
        if "explorer" in text:
            return {
                "action": "kill_process",
                "params": {"target": "explorer.exe"},
                "reply": "Attempting to terminate Windows Explorer.",
            }
        if "close" in text or "kill" in text:
            target = text.split()[-1]
            if not target.endswith(".exe"):
                target += ".exe"
            return {
                "action": "kill_process",
                "params": {"target": target},
                "reply": f"Preparing to terminate {target}.",
            }
        if "lock" in text:
            return {
                "action": "lock_system",
                "params": {},
                "reply": "Initiating workstation lock.",
            }

        return {
            "action": "chat",
            "params": {},
            "reply": f"Received '{user_text}'. Connect Member 1's LLM module for full natural-language chat.",
        }