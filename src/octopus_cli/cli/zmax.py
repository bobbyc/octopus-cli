import typer
from pathlib import Path
from rich.console import Console
from rich.table import Table
from typing import Optional
from octopus_cli.crawler.zmax import ZmaxDriveCrawler
from octopus_cli.tool.path_safety import safe_output_path, sanitize_filename
from octopus_cli.tool.zmax_pdf_converter import ZmaxPdfConverter

app = typer.Typer(name="zmax", help="ZMAX result collection tools")

console = Console()

@app.command("ls")
def list_files(
    folder_id: Optional[str] = typer.Option(None, "--folder-id", envvar="ZMAX_FOLDER_ID", help="Google Drive folder ID")
):
    """List available PDF files in the ZMAX Google Drive folder."""
    crawler = ZmaxDriveCrawler(folder_id=folder_id)
    try:
        files = crawler.fetch_file_list()
        
        if not files:
            console.print("[yellow]No PDF files found. The folder structure might have changed or is inaccessible.[/yellow]")
            return

        table = Table(title="ZMAX Result PDFs")
        table.add_column("Index", justify="right", style="cyan", no_wrap=True)
        table.add_column("Name", style="magenta")
        table.add_column("ID", style="green")

        for idx, f in enumerate(files):
            table.add_row(str(idx), f["name"], f["id"])

        console.print(table)
        
    except Exception as e:
        console.print(f"[red]Failed to list files: {e}[/red]")

@app.command("get")
def get_pdf(
    file_id_or_name: Optional[str] = typer.Argument(None, help="File ID or exact Name (if found in ls)"),
    all: bool = typer.Option(False, "--all", help="Download all files"),
    output_dir: Path = typer.Option(Path("."), help="Directory to save the PDF"),
    folder_id: Optional[str] = typer.Option(None, "--folder-id", envvar="ZMAX_FOLDER_ID", help="Google Drive folder ID")
):
    """Download a PDF file from ZMAX Drive."""
    crawler = ZmaxDriveCrawler(folder_id=folder_id)
    output_dir.mkdir(parents=True, exist_ok=True)
    
    if all:
        console.print("[dim]Fetching file list to download all...[/dim]")
        try:
            files = crawler.fetch_file_list()
            if not files:
                console.print("[yellow]No files found.[/yellow]")
                return
            
            for file in files:
                target_id = file['id']
                raw_name = sanitize_filename(file['name'] or f"{target_id}.pdf", fallback=f"{target_id}.pdf", strip_dirs=True)
                target_name = raw_name if raw_name.lower().endswith(".pdf") else f"{raw_name}.pdf"

                output_path = safe_output_path(output_dir, target_name, fallback=f"{target_id}.pdf", strip_dirs=True)
                console.print(f"Downloading [bold]{target_name}[/bold] (ID: {target_id})...")
                try:
                    crawler.download_file(target_id, output_path)
                except Exception as e:
                    console.print(f"[red]Failed to download {target_name}: {e}[/red]")
            
            console.print(f"[green]All downloads completed to: {output_dir}[/green]")
            return
            
        except Exception as e:
            console.print(f"[red]Failed to list/download files: {e}[/red]")
            raise typer.Exit(code=1)

    if not file_id_or_name:
         console.print("[red]Missing argument: FILE_ID_OR_NAME or --all option.[/red]")
         raise typer.Exit(code=1)

    target_id = file_id_or_name
    target_name = "downloaded_file.pdf"
    
    # Check if user provided a name instead of ID, we need to fetch list to resolve it
    if not (len(target_id) > 20 and " " not in target_id):
        # Heuristic: if it looks like a name (short, has spaces, .pdf), try to resolve ID
        console.print("[dim]Resolving filename to ID...[/dim]")
        files = crawler.fetch_file_list()
        found = next((f for f in files if f['name'] == file_id_or_name), None)
        if found:
            target_id = found['id']
            target_name = found['name']
        else:
            console.print(f"[red]Could not find file with name: {file_id_or_name}[/red]")
            # fallback: maybe it IS an ID but short? Unlikely for Drive.
            # Ask user to use ID
            console.print("[yellow]Tip: Try provide the File ID directly.[/yellow]")
            return
    else:
        # If ID is provided, try to resolve its name
        console.print("[dim]Resolving ID to filename...[/dim]")
        try:
            files = crawler.fetch_file_list()
            found = next((f for f in files if f['id'] == target_id), None)
            if found:
                target_name = found['name']
            else:
                # If not found in list (e.g. paginated or scraping fail), fallback to ID
                console.print(f"[yellow]Could not resolve name for ID {target_id}, using ID as filename.[/yellow]")
                target_name = f"{target_id}.pdf"
        except Exception as e:
            console.print(f"[yellow]Failed to fetch file list: {e}. Using ID as filename.[/yellow]")
            target_name = f"{target_id}.pdf"

    output_path = safe_output_path(output_dir, target_name, fallback="downloaded_file.pdf", strip_dirs=True)
    
    console.print(f"Downloading [bold]{target_id}[/bold] to {output_path}...")
    try:
        crawler.download_file(target_id, output_path)
        console.print(f"[green]Successfully downloaded to: {output_path}[/green]")
    except Exception as e:
        console.print(f"[red]Download failed: {e}[/red]")

@app.command("extract")
def extract_pdf(
    pdf_path: Optional[Path] = typer.Argument(None, help="Path to local PDF file"),
    index: Optional[int] = typer.Option(None, help="Index of file from 'ls' command to download and extract"),
    all: bool = typer.Option(False, "--all", help="Download and extract ALL files from the folder"),
    output: Optional[Path] = typer.Option(None, help="Output CSV path or destination directory"),
    folder_id: Optional[str] = typer.Option(None, "--folder-id", envvar="ZMAX_FOLDER_ID", help="Google Drive folder ID")
):
    """Extract data from a ZMAX PDF to CSV."""
    
    if all:
         console.print("[dim]Fetching file list to download and extract ALL...[/dim]")
         crawler = ZmaxDriveCrawler(folder_id=folder_id)
         try:
            files = crawler.fetch_file_list()
            if not files:
                console.print("[yellow]No files found.[/yellow]")
                return

            for file in files:
                target_id = file['id']
                raw_name = sanitize_filename(file['name'] or f"{target_id}.pdf", fallback=f"{target_id}.pdf", strip_dirs=True)
                target_name = raw_name if raw_name.lower().endswith(".pdf") else f"{raw_name}.pdf"

                pdf_path = safe_output_path(Path("."), target_name, fallback=f"{target_id}.pdf", strip_dirs=True)
                # Download
                console.print(f"[blue]Processing {target_name}...[/blue]")
                try:
                    if not pdf_path.exists():
                         crawler.download_file(target_id, pdf_path)
                except Exception as e:
                    console.print(f"[red]Failed to download {target_name}: {e}[/red]")
                    continue
                
                # Extract
                csv_filename = pdf_path.with_suffix(".csv").name
                csv_path = Path(csv_filename)
                
                if output:
                    # If output provided for --all, treat as directory
                    output.mkdir(parents=True, exist_ok=True)
                    csv_path = output / csv_filename
                
                try:
                    converter = ZmaxPdfConverter(pdf_path)
                    converter.to_csv(csv_path)
                    console.print(f"[green]Extracted {target_name} -> {csv_path}[/green]")
                except Exception as e:
                    console.print(f"[red]Failed to extract {target_name}: {e}[/red]")

            console.print("[green]Batch extraction completed.[/green]")
            return

         except Exception as e:
             console.print(f"[red]Failed to batch process: {e}[/red]")
             raise typer.Exit(code=1)

    if index is not None:
        console.print(f"[dim]Fetching file list to resolve index {index}...[/dim]")
        crawler = ZmaxDriveCrawler(folder_id=folder_id)
        try:
            files = crawler.fetch_file_list()
            if index < 0 or index >= len(files):
                console.print(f"[red]Index {index} out of range (0-{len(files)-1})[/red]")
                raise typer.Exit(code=1)
            
            target_file = files[index]
            raw_name = sanitize_filename(target_file['name'] or f"{target_file['id']}.pdf", fallback=f"{target_file['id']}.pdf", strip_dirs=True)
            target_name = raw_name if raw_name.lower().endswith(".pdf") else f"{raw_name}.pdf"
            target_id = target_file['id']

            pdf_path = safe_output_path(Path("."), target_name, fallback=f"{target_id}.pdf", strip_dirs=True)
            
            console.print(f"Downloading [bold]{target_name}[/bold] (ID: {target_id})...")
            crawler.download_file(target_id, pdf_path)
            console.print(f"[green]Downloaded to {pdf_path}[/green]")
            
        except Exception as e:
            console.print(f"[red]Failed to download by index: {e}[/red]")
            raise typer.Exit(code=1)

    if pdf_path is None:
        console.print("[red]Missing argument: PDF_PATH or --index or --all option.[/red]")
        raise typer.Exit(code=1)

    if not pdf_path.exists():
        console.print(f"[red]PDF file not found: {pdf_path}[/red]")
        raise typer.Exit(code=1)

    # Determine Output Path
    if output:
        # If output is existing dir or no extension provided (implied dir), use it as dir
        if output.is_dir() or not output.suffix:
             output.mkdir(parents=True, exist_ok=True)
             output = output / pdf_path.with_suffix(".csv").name
        # else use as file path
    else:
        output = pdf_path.with_suffix(".csv")

    console.print(f"Extracting data from [bold]{pdf_path}[/bold]...")
    try:
        converter = ZmaxPdfConverter(pdf_path)
        converter.to_csv(output)
        console.print(f"[green]Successfully extracted to: {output}[/green]")
    except Exception as e:
        console.print(f"[red]Extraction failed: {e}[/red]")
        raise typer.Exit(code=1)
