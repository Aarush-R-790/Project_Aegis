from typing import Any, Dict, Protocol
from security.validator import SecurityValidator


class AIProvider(Protocol):
    def parse_command(self, user_text: str) -> Dict[str, Any]:
        """Expected return: {'action': str, 'params': dict, 'reply': str}"""
        ...


class SystemExecutor(Protocol):
    def execute(self, action: str, params: Dict[str, Any]) -> str:
        """Executes validated OS action and returns a human-readable result string."""
        ...


class AegisOrchestrator:
    """Central coordinator connecting UI, AI, Security Validator, and System Controls."""

    def __init__(self, ai_provider: AIProvider, system_executor: SystemExecutor):
        self.ai = ai_provider
        self.system = system_executor
        self.validator = SecurityValidator()

    def handle_command(self, user_text: str, ui: Any) -> None:
        # Step 1: Parse intent via Member 1 (AI)
        ui.update_status("Thinking (AI parsing command)...", "#FBBF24")
        ai_response = self.ai.parse_command(user_text)

        action = ai_response.get("action", "chat")
        params = ai_response.get("params", {})
        reply = ai_response.get("reply", "")

        # Step 2: Validate action & parameters via Security Layer
        ui.update_status("Validating security policy...", "#A78BFA")
        verdict = self.validator.validate({"action": action, "params": params})

        if not verdict.is_valid:
            ui.display_message("Security", verdict.reason, is_error=True)
            return

        # Step 3: Request explicit user approval if flagged as high-risk
        if verdict.requires_confirmation:
            ui.update_status("Waiting for user approval...", "#F87171")
            approved = ui.request_confirmation(verdict.confirmation_prompt)
            if not approved:
                ui.display_message("Aegis", "Action cancelled by user.", is_error=True)
                return

        # Step 4: Handle pure conversational replies without touching OS tools
        if action == "chat":
            ui.display_message("Aegis", reply or "I'm ready. How can I assist you?")
            return

        # Step 5: Execute validated command via Member 2 (Windows System Layer)
        ui.update_status(f"Executing {action}...", "#60A5FA")
        result_text = self.system.execute(action, params)

        final_output = f"{reply}\n{result_text}".strip() if reply else result_text
        ui.display_message("Aegis", final_output)


# --- TEMPORARY MOCK ADAPTERS (Replace once M1 & M2 push their modules) ---

class MockAIAdapter:
    """Simulates Member 1's LLM intent parser until ai/llm.py is ready."""

    def parse_command(self, user_text: str) -> Dict[str, Any]:
        text = user_text.lower().strip()

        if any(w in text for w in ("hi", "hello", "hey")):
            return {
                "action": "chat",
                "params": {},
                "reply": "Hello! Project Aegis is online. Ask me to check system stats, adjust volume, or manage apps.",
            }
        if "ram" in text or "cpu" in text or "usage" in text:
            return {
                "action": "get_system_usage",
                "params": {},
                "reply": "Checking current hardware metrics:",
            }
        if "volume" in text:
            digits = [int(s) for s in text.split() if s.isdigit()]
            level = digits[0] if digits else 50
            return {
                "action": "set_volume",
                "params": {"level": level},
                "reply": f"Adjusting system volume to {level}%.",
            }
        if "explorer" in text:
            return {
                "action": "kill_process",
                "params": {"target": "explorer.exe"},
                "reply": "Attempting to close Windows Explorer.",
            }
        if "close" in text or "kill" in text:
            target = text.split()[-1]
            if not target.endswith(".exe"):
                target += ".exe"
            return {
                "action": "kill_process",
                "params": {"target": target},
                "reply": f"Preparing to close {target}.",
            }
        if "lock" in text:
            return {
                "action": "lock_system",
                "params": {},
                "reply": "Locking Windows session.",
            }

        return {
            "action": "chat",
            "params": {},
            "reply": f"I understood '{user_text}', but no system tool was triggered (Mock AI mode).",
        }


class MockSystemAdapter:
    """Simulates Member 2's Windows execution layer until system/ modules are ready."""

    def execute(self, action: str, params: Dict[str, Any]) -> str:
        if action == "get_system_usage":
            return "[Mock System] CPU: 28% | RAM: 54% (8.6 GB / 16.0 GB)"
        if action == "set_volume":
            return f"[Mock System] Master volume set to {params.get('level')}%."
        if action == "kill_process":
            return f"[Mock System] Process '{params.get('target')}' terminated."
        if action == "lock_system":
            return "[Mock System] Workstation locked."
        return f"[Mock System] Executed '{action}' with params {params}."