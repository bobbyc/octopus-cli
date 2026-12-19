import typer
from pathlib import Path
from rich.console import Console
from typing import Optional
from octopus_cli.tool.pdf_converter import LionHeatsheetConverter, LionPdfConverter

app = typer.Typer(name="lion", help="Lion Cup (幼獅盃) PDF parser")

console = Console()


@app.command("heatsheet")
def extract_heatsheet(
    pdf_path: Path = typer.Argument(..., help="Path to local heatsheet PDF file"),
    output: Optional[Path] = typer.Option(None, "--output", "-o", help="Output CSV path (default: PDF filename + .csv)")
):
    """Parse a Lion Cup heatsheet PDF into a CSV."""
    if not pdf_path.exists():
        console.print(f"[red]PDF file not found: {pdf_path}[/red]")
        raise typer.Exit(code=1)

    if output is None:
        output = pdf_path.with_suffix(".csv")

    console.print(f"Extracting heatsheet data from [bold]{pdf_path}[/bold]...")
    try:
        converter = LionHeatsheetConverter(pdf_path)
        converter.to_csv(output)
        console.print(f"[green]Successfully extracted heatsheet to: {output}[/green]")
    except Exception as e:
        console.print(f"[red]Extraction failed: {e}[/red]")
        raise typer.Exit(code=1)


@app.command("extract")
def extract_pdf(
    pdf_path: Path = typer.Argument(..., help="Path to local PDF file"),
    output: Optional[Path] = typer.Option(None, "--output", "-o", help="Output CSV path (default: PDF filename + .csv)")
):
    """Extract results data from a Lion Cup PDF to CSV."""
    if not pdf_path.exists():
        console.print(f"[red]PDF file not found: {pdf_path}[/red]")
        raise typer.Exit(code=1)

    if output is None:
        output = pdf_path.with_suffix(".csv")

    console.print(f"Extracting results data from [bold]{pdf_path}[/bold]...")
    try:
        converter = LionPdfConverter(pdf_path)
        converter.to_csv(output)
        console.print(f"[green]Successfully extracted results to: {output}[/green]")
    except Exception as e:
        console.print(f"[red]Extraction failed: {e}[/red]")
        raise typer.Exit(code=1)
