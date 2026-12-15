from dataclasses import dataclass
from typing import Any, Dict


@dataclass
class ValidationResult:
    is_valid: bool
    requires_confirmation: bool
    reason: str
    confirmation_prompt: str = ""


class SecurityValidator:
    """Gatekeeper that validates AI-generated action payloads before OS execution."""

    # Allowed actions and whether they require explicit user approval
    ACTION_POLICY: Dict[str, Dict[str, Any]] = {
        "chat": {"risk": "low", "confirm": False},
        "get_system_usage": {"risk": "low", "confirm": False},
        "list_processes": {"risk": "low", "confirm": False},
        "set_volume": {"risk": "low", "confirm": False},
        "set_brightness": {"risk": "low", "confirm": False},
        "open_app": {"risk": "medium", "confirm": False},
        "kill_process": {"risk": "high", "confirm": True},
        "lock_system": {"risk": "high", "confirm": True},
        "shutdown_system": {"risk": "high", "confirm": True},
    }

    # Critical Windows processes that must never be terminated
    PROTECTED_PROCESSES = {
        "explorer.exe",
        "svchost.exe",
        "csrss.exe",
        "wininit.exe",
        "winlogon.exe",
        "services.exe",
        "lsass.exe",
        "smss.exe",
        "system",
    }

    def validate(self, payload: Dict[str, Any]) -> ValidationResult:
        if not isinstance(payload, dict):
            return ValidationResult(False, False, "Malformed payload: expected JSON object.")

        action = str(payload.get("action", "")).strip().lower()
        params = payload.get("params") or {}

        if not isinstance(params, dict):
            return ValidationResult(False, False, "Malformed parameters: expected dictionary.")

        # 1. Whitelist check
        if action not in self.ACTION_POLICY:
            return ValidationResult(False, False, f"Blocked unauthorized action: '{action}'.")

        policy = self.ACTION_POLICY[action]

        # 2. Parameter & bounds validation per action
        if action in ("set_volume", "set_brightness"):
            level = params.get("level")
            if not isinstance(level, (int, float)) or not (0 <= level <= 100):
                return ValidationResult(
                    False, False, f"Invalid level '{level}' for {action}. Must be between 0 and 100."
                )

        elif action == "kill_process":
            target = str(params.get("target", "")).strip().lower()
            if not target:
                return ValidationResult(False, False, "Missing 'target' process name for kill_process.")
            if target in self.PROTECTED_PROCESSES:
                return ValidationResult(
                    False, False, f"Security block: '{target}' is a protected Windows system process."
                )
            return ValidationResult(
                is_valid=True,
                requires_confirmation=True,
                reason="High-risk process termination approved for user prompt.",
                confirmation_prompt=f"Terminate running process '{params.get('target')}'?",
            )

        elif action == "open_app":
            app_name = str(params.get("app_name", "")).strip()
            if not app_name:
                return ValidationResult(False, False, "Missing 'app_name' parameter for open_app.")

        elif action in ("lock_system", "shutdown_system"):
            label = "lock the workstation" if action == "lock_system" else "shut down the computer"
            return ValidationResult(
                is_valid=True,
                requires_confirmation=True,
                reason="High-risk power/session action requires user approval.",
                confirmation_prompt=f"Are you sure you want to {label}?",
            )

        return ValidationResult(
            is_valid=True,
            requires_confirmation=policy["confirm"],
            reason="Action passed security validation.",
        )