import os
import typer
from rich.console import Console
from rich.table import Table
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn, TaskProgressColumn
import pandas as pd
from typing import Optional

from octopus_cli.crawler.tsa import (
    TSAAPIHandler,
    Competition,
    Event,
)
from octopus_cli.tool.path_safety import safe_output_path, sanitize_filename
from octopus_cli.tool.schema import safe_to_csv

app = typer.Typer(help="TSA crawler commands")
console = Console()

def get_handler(cache_dir: Optional[str] = None) -> TSAAPIHandler:
    return TSAAPIHandler(cache_dir=cache_dir)

@app.command("ls")
def list_competitions(
    competition_id: Optional[str] = typer.Option(None, "--competition", help="Specific competition ID to list events for"),
    cache_dir: Optional[str] = typer.Option(None, help="Cache directory for API responses"),
):
    """List available competitions or events for a specific competition."""
    handler = get_handler(cache_dir)
    
    # Mode 1: List Competitions
    if not competition_id:
        try:
            with console.status(f"[bold green]Fetching competitions from TSA..."):
                competitions = handler.get_competitions()
        except Exception as e:
            console.print(f"[red]Error fetching competitions: {e}[/red]")
            raise typer.Exit(code=1)

        if not competitions:
            console.print("[yellow]No competitions found.[/yellow]")
            return

        table = Table(title="Competitions (TSA)")
        table.add_column("ID", style="cyan", justify="right")
        table.add_column("Name", style="white")

        for comp in competitions:
            table.add_row(comp.id, comp.name)

        console.print(table)
        return

    # Mode 2: List Events
    try:
        comp_name = f"Competition {competition_id}"
        # Typically we'd fetch comp name, but let's just use ID to be fast or fetch events directly
        # The events list doesn't strictly require competition name, just ID.
        
        with console.status(f"[bold green]Fetching events for {competition_id}..."):
            events = handler.get_events(competition_id)
        
        if not events:
            console.print(f"[yellow]No events found for competition {competition_id}.[/yellow]")
            return

        table = Table(title=f"Events for {competition_id}")
        table.add_column("Order", style="dim", justify="right")
        table.add_column("Level", style="cyan")
        table.add_column("Event", style="white")

        for event in events:
            table.add_row(str(event.order_id), event.level_name, event.name)
        
        console.print(table)

    except Exception as e:
        console.print(f"[red]Error fetching details: {e}[/red]")
        raise typer.Exit(code=1)


@app.command("get")
def get_results(
    competition_id: Optional[str] = typer.Option(None, "--competition", help="Specific competition ID"),
    fetch_all: bool = typer.Option(False, "--all", help="Fetch all available competitions"),
    fetch_latest: bool = typer.Option(True, "--latest", help="Fetch latest competition if no ID specified"),
    output_dir: str = typer.Option(".", help="Output directory for CSV files"),
    cache_dir: Optional[str] = typer.Option(None, help="Cache directory for API responses"),
):
    """Fetch results for competitions."""
    handler = get_handler(cache_dir)
    
    # 1. Fetch Competition List
    try:
        with console.status(f"[bold green]Fetching competition list from TSA..."):
            competitions = handler.get_competitions()
    except Exception as e:
        console.print(f"[red]Error fetching competitions: {e}[/red]")
        raise typer.Exit(code=1)

    if not competitions:
        console.print("[yellow]No competitions found.[/yellow]")
        return

    # 2. Determine targets
    target_competitions = []
    if fetch_all:
        target_competitions = competitions
        console.print(f"Fetching [bold]{len(competitions)}[/bold] competitions.")
    elif competition_id:
        found = next((c for c in competitions if c.id == competition_id), None)
        if not found:
            console.print(f"[red]Competition ID {competition_id} not found.[/red]")
            raise typer.Exit(code=1)
        target_competitions = [found]
    else:
        target_competitions = [competitions[0]]
        console.print(f"Fetching latest competition: [bold]{competitions[0].name}[/bold]")

    os.makedirs(output_dir, exist_ok=True)

    # 3. Fetch Data
    for comp in target_competitions:
        console.print(f"\n[bold cyan]Processing: {comp.name} (ID: {comp.id})[/bold cyan]")
        
        all_results = []
        
        try:
            events = handler.get_events(comp.id)
            if not events:
                console.print("[yellow]No events found.[/yellow]")
                continue

            with Progress(
                SpinnerColumn(),
                TextColumn("[progress.description]{task.description}"),
                BarColumn(),
                TaskProgressColumn(),
                console=console
            ) as progress:
                event_task = progress.add_task(f"Processing Events...", total=len(events))
                
                for event in events:
                    progress.update(event_task, description=f"Event: {event.level_name} - {event.name}")
                    
                    try:
                        results_df = handler.get_results(comp, event)
                        if results_df is not None and not results_df.empty:
                            all_results.append(results_df)
                    except Exception as e:
                        # Log error but continue
                        pass
                    
                    progress.advance(event_task)

            if not all_results:
                console.print(f"[yellow]No results found for {comp.name}[/yellow]")
                continue

            combined_df = pd.concat(all_results, ignore_index=True)
            safe_name = sanitize_filename(comp.name.replace("/", "-").replace(" ", ""), fallback=f"tsa_{comp.id}")
            output_file = str(safe_output_path(output_dir, f"{safe_name}.csv", fallback=f"tsa_{comp.id}.csv"))
            safe_to_csv(combined_df, output_file, index=False, encoding="utf-8")
            console.print(f"[green]Saved {len(combined_df)} results to: {output_file}[/green]")

        except Exception as e:
            console.print(f"[red]Error processing {comp.name}: {e}[/red]")
            continue
