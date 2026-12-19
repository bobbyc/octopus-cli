import typer
from pathlib import Path
from rich.console import Console
from rich.table import Table
from octopus_cli.crawler.tpesa import TpesaPdfCrawler
from octopus_cli.tool.path_safety import safe_output_path, sanitize_filename
from octopus_cli.tool.pdf_converter import TpesaPdfConverter, TpesaHeatsheetConverter
from typing import Optional

app = typer.Typer(name="tpesa", help="TPESA PDF downloader")
pdf_app = typer.Typer(name="pdf", help="Manage TPESA result PDFs")
app.add_typer(pdf_app, name="pdf")

console = Console()

@pdf_app.command("ls")
def list_pdfs():
    """List available result PDFs from TPESA website."""
    crawler = TpesaPdfCrawler()
    links = crawler.get_pdf_links()
    
    if not links:
        console.print("[yellow]No PDF links found.[/yellow]")
        return

    table = Table(title="TPESA Result PDFs")
    table.add_column("Index", justify="right", style="cyan", no_wrap=True)
    table.add_column("Title", style="magenta")
    table.add_column("URL", style="green")

    for idx, link in enumerate(links):
        table.add_row(str(idx), link["title"], link["url"])

    console.print(table)


@pdf_app.command("get")
def get_pdf(
    keyword_or_index: str = typer.Argument(..., help="Index number from 'ls' or keyword in title"),
    output_dir: Path = typer.Option(Path("."), help="Directory to save the PDF")
):
    """Download a PDF file."""
    crawler = TpesaPdfCrawler()
    links = crawler.get_pdf_links()
    
    target_link = None
    
    # Try to parse as index
    if keyword_or_index.isdigit():
        idx = int(keyword_or_index)
        if 0 <= idx < len(links):
            target_link = links[idx]
    
    # If not found by index, search by keyword
    if not target_link:
        for link in links:
            if keyword_or_index in link["title"]:
                target_link = link
                break
    
    if not target_link:
        console.print(f"[red]PDF not found for: {keyword_or_index}[/red]")
        return

    output_dir.mkdir(parents=True, exist_ok=True)
    safe_title = sanitize_filename(target_link["title"], fallback="tpesa_result")
    filename = safe_title if safe_title.lower().endswith(".pdf") else f"{safe_title}.pdf"
    output_path = safe_output_path(output_dir, filename, fallback="tpesa_result.pdf")
    
    console.print(f"Downloading [bold]{target_link['title']}[/bold] to {output_path}...")
    try:
        crawler.download_pdf(target_link["url"], output_path)
        console.print(f"[green]Successfully downloaded to: {output_path}[/green]")
    except Exception as e:
        console.print(f"[red]Download failed: {e}[/red]")


@app.command("extract")
@pdf_app.command("extract")
def extract_pdf(
    pdf_path: Path = typer.Argument(..., help="Path to local PDF file"),
    output: Optional[Path] = typer.Option(None, "--output", "-o", help="Output CSV path (default: PDF filename + .csv)")
):
    """Extract data from PDF to CSV."""
    if not pdf_path.exists():
        console.print(f"[red]PDF file not found: {pdf_path}[/red]")
        raise typer.Exit(code=1)

    if output is None:
        output = pdf_path.with_suffix(".csv")

    console.print(f"Extracting data from [bold]{pdf_path}[/bold]...")
    try:
        converter = TpesaPdfConverter(pdf_path)
        converter.to_csv(output)
        console.print(f"[green]Successfully extracted to: {output}[/green]")
    except Exception as e:
        console.print(f"[red]Extraction failed: {e}[/red]")
        raise typer.Exit(code=1)


@app.command("heatsheet")
@pdf_app.command("heatsheet")
def extract_heatsheet(
    pdf_path: Path = typer.Argument(..., help="Path to local heatsheet PDF file"),
    output: Optional[Path] = typer.Option(None, "--output", "-o", help="Output CSV path (default: PDF filename + .csv)")
):
    """Parse a heatsheet PDF into a CSV."""
    if not pdf_path.exists():
        console.print(f"[red]PDF file not found: {pdf_path}[/red]")
        raise typer.Exit(code=1)

    if output is None:
        output = pdf_path.with_suffix(".csv")

    console.print(f"Extracting heatsheet data from [bold]{pdf_path}[/bold]...")
    try:
        converter = TpesaHeatsheetConverter(pdf_path)
        converter.to_csv(output)
        console.print(f"[green]Successfully extracted heatsheet to: {output}[/green]")
    except Exception as e:
        console.print(f"[red]Extraction failed: {e}[/red]")
        raise typer.Exit(code=1)
