"""Demo trực quan: Thử nghiệm đọc file Word và Excel thực tế bằng Ingestor thuần Python."""

import sys
from pathlib import Path
from src.ingestor import InputIngestor
from rich.console import Console
from rich.panel import Panel
from rich.markdown import Markdown

console = Console()

def run_demo(target_file: str):
    path = Path(target_file)
    if not path.exists():
        console.print(f"[bold red]❌ Lỗi: Không tìm thấy file {target_file}[/bold red]")
        return

    console.print(f"\n[bold cyan]🔍 Đang đọc file thực tế: {target_file}...[/bold cyan]")

    output_save_path = Path("output") / f"extracted_{path.stem}.md"
    
    # Gọi hàm Ingestor của Phase 1
    extracted_md = InputIngestor.ingest(path, save_path=output_save_path)

    # Hiển thị trực quan ra màn hình terminal
    console.print(Panel(
        Markdown(extracted_md),
        title=f"[bold green]✨ Kết quả Ingestor trích xuất từ {path.name}[/bold green]",
        border_style="green"
    ))

    console.print(f"[bold yellow]💾 Đã lưu bản đối soát ra file:[/bold yellow] [bold white]{output_save_path}[/bold white]\n")

if __name__ == "__main__":
    if len(sys.argv) > 1:
        run_demo(sys.argv[1])
    else:
        # Chạy demo cả 2 file mẫu
        run_demo("samples/yeu_cau_tinh_thue.docx")
        run_demo("samples/user_stories.xlsx")
