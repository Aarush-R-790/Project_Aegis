from core.executor import RealWindowsExecutor
from core.orchestrator import AegisOrchestrator, MockAIAdapter
from ui.interface import AegisUI

if __name__ == "__main__":
    ai_module = MockAIAdapter()
    system_module = RealWindowsExecutor()

    orchestrator = AegisOrchestrator(
        ai_provider=ai_module,
        system_executor=system_module,
    )

    app = AegisUI(orchestrator=orchestrator)
    app.mainloop()