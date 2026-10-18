"""Demo trực quan: Kiểm tra trạng thái LLM Router và cơ chế Fallback."""

from config.settings import settings
from config.llm_router import get_model_info
from rich.console import Console
from rich.table import Table
from rich.panel import Panel

console = Console()

def run_demo():
    info = get_model_info()

    table = Table(title="🤖 Trạng Thái Cấu Hình LLM Router & Fallback Strategy", border_style="cyan")
    table.add_column("Vai Trò (Role)", style="bold cyan")
    table.add_column("Model Được Cấp Phát", style="bold yellow")
    table.add_column("Nhiệt Độ (Temp)", style="green")
    table.add_column("Trạng Thái Key", style="white")

    # Orchestrator
    anthropic_status = (
        "[bold green]✅ Đã cấu hình[/bold green]"
        if info["has_anthropic_key"]
        else "[bold yellow]⚠️ Trống (Đang dùng Fallback)[/bold yellow]"
    )
    table.add_row(
        "Orchestrator (Tech Lead & Reviewer)",
        info["orchestrator_model"],
        str(settings.TEMPERATURE_PLANNER),
        anthropic_status
    )

    # Worker
    gemini_status = (
        "[bold green]✅ Đã cấu hình[/bold green]"
        if info["has_gemini_key"]
        else "[bold red]❌ Chưa có key Gemini[/bold red]"
    )
    table.add_row(
        "Worker (Developer & Tester)",
        info["worker_model"],
        str(settings.TEMPERATURE_DEVELOPER),
        gemini_status
    )

    console.print("\n")
    console.print(table)

    summary_text = (
        f"- **Fallback Mode:** {'BẬT (Khuyên dùng)' if settings.ENABLE_FALLBACK else 'TẮT'}\n"
        f"- **Số lần Retry tối đa khi Review Fail:** {settings.MAX_REVIEW_RETRIES} lần\n"
        f"- **Ghi chú:** Khi thiếu key Claude, Tech Lead sẽ tự động nhận `gemini-2.5-pro` để làm việc!"
    )
    console.print(Panel(summary_text, title="[bold green]💡 Tóm tắt vận hành[/bold green]", border_style="green"))
    console.print("\n")

if __name__ == "__main__":
    run_demo()
