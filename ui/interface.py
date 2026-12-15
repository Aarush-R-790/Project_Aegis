import threading
import time
import customtkinter as ctk

# Configure modern dark theme
ctk.set_appearance_mode("Dark")
ctk.set_default_color_theme("dark-blue")


class AegisUI(ctk.CTk):
    def __init__(self, orchestrator=None):
        super().__init__()
        self.orchestrator = orchestrator

        # Window Setup
        self.title("Project Aegis — Cognitive OS Bridge")
        self.geometry("750x580")
        self.minsize(600, 450)

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        # 1. Top Header Bar
        self.header_frame = ctk.CTkFrame(self, corner_radius=0, height=50)
        self.header_frame.grid(row=0, column=0, sticky="ew")
        self.header_label = ctk.CTkLabel(
            self.header_frame,
            text="🛡️ PROJECT AEGIS",
            font=ctk.CTkFont(size=18, weight="bold"),
        )
        self.header_label.pack(side="left", padx=20, pady=12)

        # 2. Scrollable Chat / Activity Feed
        self.chat_feed = ctk.CTkScrollableFrame(self, corner_radius=10)
        self.chat_feed.grid(row=1, column=0, padx=15, pady=(15, 10), sticky="nsew")
        self.chat_feed.grid_columnconfigure(0, weight=1)

        # 3. Bottom Input Bar
        self.input_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.input_frame.grid(row=2, column=0, padx=15, pady=(0, 10), sticky="ew")
        self.input_frame.grid_columnconfigure(0, weight=1)

        self.command_entry = ctk.CTkEntry(
            self.input_frame,
            placeholder_text="Enter a command (e.g., 'Check RAM usage' or 'Close Chrome')...",
            height=42,
            font=ctk.CTkFont(size=14),
        )
        self.command_entry.grid(row=0, column=0, padx=(0, 10), sticky="ew")
        self.command_entry.bind("<Return>", self._on_send_event)

        self.send_button = ctk.CTkButton(
            self.input_frame,
            text="Send",
            width=90,
            height=42,
            font=ctk.CTkFont(size=14, weight="bold"),
            command=self._handle_send,
        )
        self.send_button.grid(row=0, column=1)

        # 4. Status Bar
        self.status_label = ctk.CTkLabel(
            self,
            text="● Ready",
            text_color="#4ADE80",
            font=ctk.CTkFont(size=12),
            anchor="w",
        )
        self.status_label.grid(row=3, column=0, padx=20, pady=(0, 10), sticky="ew")

        # Welcome message
        self.display_message(
            "Aegis",
            "System initialized. Type a command below to control Windows or check system metrics.",
        )

    # PUBLIC HOOKS FOR ORCHESTRATOR INTEGRATION

    def display_message(self, sender: str, text: str, is_error: bool = False):
        """Thread-safe method to append a message bubble to the chat feed."""
        self.after(0, self._render_message, sender, text, is_error)

    def update_status(self, status_text: str, color: str = "#60A5FA"):
        """Thread-safe method to update the bottom status indicator."""
        self.after(0, lambda: self.status_label.configure(text=f"● {status_text}", text_color=color))

    def request_confirmation(self, action_description: str) -> bool:
        """
        Thread-safe blocking confirmation modal.
        Called from a background worker thread; pauses execution until user clicks Approve or Cancel.
        """
        decision_event = threading.Event()
        result = {"approved": False}

        def _open_modal():
            dialog = ctk.CTkToplevel(self)
            dialog.title("Security Confirmation Required")
            dialog.geometry("420x200")
            dialog.resizable(False, False)
            dialog.grab_set()  # Force focus on modal
            dialog.attributes("-topmost", True)

            label = ctk.CTkLabel(
                dialog,
                text=f"⚠️ Action Requires Approval:\n\n{action_description}",
                font=ctk.CTkFont(size=14),
                wraplength=360,
                justify="center",
            )
            label.pack(pady=(25, 20), padx=20)

            btn_frame = ctk.CTkFrame(dialog, fg_color="transparent")
            btn_frame.pack(pady=10)

            def on_approve():
                result["approved"] = True
                dialog.destroy()
                decision_event.set()

            def on_cancel():
                result["approved"] = False
                dialog.destroy()
                decision_event.set()

            dialog.protocol("WM_DELETE_WINDOW", on_cancel)

            ctk.CTkButton(
                btn_frame, text="Approve", fg_color="#16A34A", hover_color="#15803D", width=110, command=on_approve
            ).pack(side="left", padx=10)
            ctk.CTkButton(
                btn_frame, text="Cancel", fg_color="#DC2626", hover_color="#B91C1C", width=110, command=on_cancel
            ).pack(side="left", padx=10)

        self.after(0, _open_modal)
        decision_event.wait()  # Wait safely in worker thread until user clicks a button
        return result["approved"]

    # INTERNAL UI LOGIC 

    def _render_message(self, sender: str, text: str, is_error: bool):
        is_user = sender.lower() == "you"
        bubble_color = "#1E3A8A" if is_user else ("#7F1D1D" if is_error else "#27272A")
        align = "e" if is_user else "w"

        msg_frame = ctk.CTkFrame(self.chat_feed, fg_color=bubble_color, corner_radius=12)
        msg_frame.pack(anchor=align, pady=6, padx=10, fill="x" if not is_user else None)

        sender_lbl = ctk.CTkLabel(
            msg_frame,
            text=sender,
            font=ctk.CTkFont(size=11, weight="bold"),
            text_color="#9CA3AF",
        )
        sender_lbl.pack(anchor="w", padx=12, pady=(6, 0))

        body_lbl = ctk.CTkLabel(
            msg_frame,
            text=text,
            font=ctk.CTkFont(size=13),
            wraplength=520,
            justify="left",
        )
        body_lbl.pack(anchor="w", padx=12, pady=(2, 8))

        # Auto-scroll to bottom
        self.after(50, lambda: self.chat_feed._parent_canvas.yview_moveto(1.0))

    def _on_send_event(self, event):
        self._handle_send()

    def _handle_send(self):
        user_text = self.command_entry.get().strip()
        if not user_text:
            return

        self.command_entry.delete(0, "end")
        self.display_message("You", user_text)
        self._set_input_state("disabled")

        # Run backend processing in a daemon thread so GUI never freezes
        threading.Thread(
            target=self._run_backend_task,
            args=(user_text,),
            daemon=True,
        ).start()

    def _run_backend_task(self, user_text: str):
        try:
            if self.orchestrator:
                self.orchestrator.handle_command(user_text, self)
            else:
                self.display_message("System", "No orchestrator connected.", is_error=True)
        except Exception as e:
            self.display_message("Error", f"Unexpected error: {str(e)}", is_error=True)
        finally:
            self.update_status("Ready", "#4ADE80")
            self.after(0, lambda: self._set_input_state("normal"))

    def _set_input_state(self, state: str):
        self.command_entry.configure(state=state)
        self.send_button.configure(state=state)
        if state == "normal":
            self.command_entry.focus()


# TEMPORARY MOCK FOR STANDALONE UI TESTING 
class DummyOrchestrator:
    """Simulates M1 (AI), Security Validator, and M2 (Windows) so you can test the UI alone."""

    def handle_command(self, user_text: str, ui: AegisUI):
        ui.update_status("Thinking (AI parsing command)...", "#FBBF24")
        time.sleep(1.2)  # Simulates LLM processing time

        cmd = user_text.lower()
        if "close" in cmd or "kill" in cmd:
            ui.update_status("Waiting for security approval...", "#F87171")
            approved = ui.request_confirmation(f"Terminate application requested by: '{user_text}'?")
            if approved:
                ui.update_status("Executing system action...", "#60A5FA")
                time.sleep(0.8)
                ui.display_message("Aegis", "Action approved and executed successfully.")
            else:
                ui.display_message("Aegis", "Action cancelled by user.", is_error=True)
        elif "error" in cmd:
            ui.display_message("Aegis", "Simulated Windows API AccessDenied error.", is_error=True)
        else:
            ui.update_status("Executing system action...", "#60A5FA")
            time.sleep(0.8)
            ui.display_message("Aegis", f"Simulated response for: '{user_text}' (CPU: 34%, RAM: 61%)")


if __name__ == "__main__":
    mock_backend = DummyOrchestrator()
    app = AegisUI(orchestrator=mock_backend)
    app.mainloop()