"""Script kiểm tra thực tế kết nối Gemini API Key với Google AI Studio."""

import sys
from config.settings import settings
from config.llm_router import get_worker_model
from rich.console import Console
from rich.panel import Panel

console = Console()

def test_connection():
    console.print("\n[bold cyan]📡 Đang kiểm tra kết nối tới Google GenAI...[/bold cyan]")

    if not settings.GEMINI_API_KEY or settings.GEMINI_API_KEY.startswith("AIzaSy..."):
        console.print("[bold red]❌ Bạn chưa điền GEMINI_API_KEY vào file .env![/bold red]")
        console.print("[yellow]Vui lòng mở file .env, dán key vào dòng GEMINI_API_KEY='...' và lưu lại.[/yellow]\n")
        sys.exit(1)

    try:
        # Lấy model worker (gemini-3.8-flash hoặc 2.5)
        model = get_worker_model()
        
        console.print(f"[bold yellow]⏳ Đang gửi request test tới model: {model.model}...[/bold yellow]")
        
        response = model.invoke("Hãy trả lời đúng 1 câu ngắn: 'AI Delivery Squad đã kết nối thành công!'")
        
        console.print(Panel(
            f"[bold green]Phản hồi từ Google Gemini:[/bold green]\n\n{response.content}",
            title="[bold green]🎉 KẾT NỐI THÀNH CÔNG RỰC RỠ![/bold green]",
            border_style="green"
        ))
        console.print("[bold cyan]👉 Giờ bạn đã có thể cho Tech Lead, Developer và Reviewer hoạt động 100%! [/bold cyan]\n")

    except Exception as e:
        console.print(f"[bold red]❌ Lỗi kết nối Google API:[/bold red] {e}\n")
        console.print("[yellow]Gợi ý: Kiểm tra lại xem key copy có bị thừa khoảng trắng không nhé.[/yellow]\n")

if __name__ == "__main__":
    test_connection()
