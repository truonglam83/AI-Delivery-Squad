"""Demo trực quan: Nạp Bộ Quy Chuẩn Toàn Diện Của AI Delivery Squad (PM -> Tech Lead -> Debate -> Dev -> QA -> Reviewer)."""

from config.settings import settings
from src.utils.rules_loader import RulesLoader
from rich.console import Console
from rich.panel import Panel
from rich.markdown import Markdown

console = Console()

def run_demo():
    langs_display = ", ".join([l.upper() for l in settings.TARGET_LANGUAGES])
    db_display = f"{settings.DATABASE_ENGINE.upper()} ({settings.MIGRATION_TOOL.upper()})"
    console.print(f"\n[bold cyan]🏛️ Đang nạp Toàn Diện Bộ Quy Chuẩn AI Delivery Squad (Multi-Stack: [bold yellow]{langs_display}[/bold yellow] | CSDL: [bold magenta]{db_display}[/bold magenta])...[/bold cyan]\n")

    # 0. Stack Header
    lang_header = RulesLoader.get_language_header()
    console.print(Panel(
        Markdown(lang_header),
        title=f"[bold cyan]🌐 Cấu Hình Stack Đa Ngôn Ngữ & CSDL[/bold cyan]",
        border_style="cyan"
    ))

    # 1. PM / BA Rules
    pm_rules = RulesLoader.get_pm_rules()
    console.print(Panel(
        Markdown(pm_rules[:650] + "\n\n*(... Xem tiếp trong rules/pm_rules.md ...)*"),
        title="[bold bright_magenta]1. Product Manager (PM/BA): User Stories, Scope In/Out & Business Rules[/bold bright_magenta]",
        border_style="bright_magenta"
    ))

    # 2. Tech Lead Draft Rules
    tech_lead_rules = RulesLoader.get_tech_lead_rules()
    console.print(Panel(
        Markdown(tech_lead_rules[:650] + "\n\n*(... Xem tiếp trong rules/tech_lead_rules.md ...)*"),
        title="[bold magenta]2. Tech Lead: Draft Architecture, BVA, Schema Spec & Task Distribution[/bold magenta]",
        border_style="magenta"
    ))

    # 3. Debate Room & Consensus Protocol
    debate_rules = RulesLoader.get_debate_rules()
    console.print(Panel(
        Markdown(debate_rules[:650] + "\n\n*(... Xem tiếp trong rules/debate_rules.md ...)*"),
        title="[bold bright_yellow]🔥 3. Phòng Tranh Luận (Debate Room): PM + Dev + Tech Lead RFC Consensus[/bold bright_yellow]",
        border_style="bright_yellow"
    ))

    # 4. Source Code Standards
    coding_standards = RulesLoader.get_coding_standards()
    console.print(Panel(
        Markdown(coding_standards[:650] + "\n\n*(... Xem tiếp trong rules/coding_standards.md ...)*"),
        title="[bold yellow]4. Developer: Thực Thi Nhiệm Vụ TASK-DB, Clean Code & Strict Types[/bold yellow]",
        border_style="yellow"
    ))

    # 5. Software Testing Standards
    testing_standards = RulesLoader.get_testing_standards()
    console.print(Panel(
        Markdown(testing_standards[:650] + "\n\n*(... Xem tiếp trong rules/testing_standards.md ...)*"),
        title="[bold blue]5. QA / Tester: Kiểm Thử Đa Tầng, ISTQB, BVA 3 Điểm & Bao Phủ AC-DB-XX[/bold blue]",
        border_style="blue"
    ))

    # 6. Database Standards
    database_standards = RulesLoader.get_database_standards()
    console.print(Panel(
        Markdown(database_standards[:650] + "\n\n*(... Xem tiếp trong rules/database_standards.md ...)*"),
        title="[bold red]6. Database Architect: Schema Design, DDL Constraints & Reversible Migrations (V... & U...)[/bold red]",
        border_style="red"
    ))

    # 7. Review Checklist
    review_checklist = RulesLoader.get_review_checklist()
    console.print(Panel(
        Markdown(review_checklist[:650] + "\n\n*(... Xem tiếp trong rules/review_checklist.md ...)*"),
        title="[bold green]7. Reviewer: 100-Point Quality Gate & BLOCKER/NIT Severity[/bold green]",
        border_style="green"
    ))

    console.print("[bold green]✅ Đã hoàn thiện toàn diện quy trình 7 bước: PM -> Tech Lead -> Debate -> Dev -> QA -> DB -> Reviewer![/bold green]\n")

if __name__ == "__main__":
    run_demo()
