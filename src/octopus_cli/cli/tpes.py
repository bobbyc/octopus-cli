import typer
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn, TaskProgressColumn
import pandas as pd
from typing import Optional
from pathlib import Path
import os

from octopus_cli.crawler.tp import (
    TPESportAPIHander,
    tp_convert_json_to_dataframe,
    tp_convert_to_standard_schema,
)

app = typer.Typer(help="TP Education Sport (ESport) commands")
console = Console()

def get_handler(year: int, cache_dir: Optional[str] = None) -> TPESportAPIHander:
    return TPESportAPIHander(year=year, cache_dir=cache_dir)

@app.command("get")
def get_results(
    year: int = typer.Option(113, help="Academic Year (default 113)"),
    output_dir: Path = typer.Option(Path("."), help="Output directory"),
    cache_dir: Optional[Path] = typer.Option(None, help="Cache directory"),
    debug: bool = typer.Option(False, help="Enable debug logging"),
):
    """Fetch current results (ScoreView). Iterate all events."""
    
    output_dir.mkdir(parents=True, exist_ok=True)
    
    handler = get_handler(year, str(cache_dir) if cache_dir else None)
    comp = handler.get_competition()
    
    console.print(f"[bold cyan]Processing {comp.name}...[/bold cyan]")
    
    events = handler.get_events()
    if not events:
        console.print(f"[yellow]No events found[/yellow]")
        return
        
    all_results = []
    
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        TaskProgressColumn(),
        console=console
    ) as progress:
        task = progress.add_task(f"Fetching {len(events)} events...", total=len(events))
        
        for event in events:
            progress.update(task, description=f"Event: {event.name}")
            try:
                df = handler.get_results(event.tm_id, event.id)
                if not df.empty:
                    all_results.append(df)
            except Exception as e:
                if debug:
                    console.print(f"[red]Error fetching {event.name}: {e}[/red]")
            progress.advance(task)

    if not all_results:
            console.print(f"[yellow]No results fetched for {comp.name}[/yellow]")
            return

    combined_df = pd.concat(all_results, ignore_index=True)
    out_filename = f"{comp.name}.csv" 
    out_path = output_dir / out_filename
    
    combined_df.to_csv(out_path, index=False, encoding="utf-8")
    console.print(f"[green]Saved {len(combined_df)} records to {out_path}[/green]")


@app.command("history")
def get_history(
    year: int = typer.Option(..., help="Academic Year"),
    output_dir: Path = typer.Option(Path("."), help="Output directory"),
    cache_dir: Optional[Path] = typer.Option(None, help="Cache directory"),
):
    """Fetch history (Top-8 archive) for specific year."""
    
    output_dir.mkdir(parents=True, exist_ok=True)
    genders = ["M", "F"]

    handler = get_handler(year, str(cache_dir) if cache_dir else None)
    comp = handler.get_competition()
    
    console.print(f"[bold cyan]Fetching history for {comp.name} (Year: {year})...[/bold cyan]")
    
    tables = []
    for gender in genders:
        try:
            raw = handler.api_final_history(gender)
            df = tp_convert_json_to_dataframe(raw)
            if not df.empty:
                out = tp_convert_to_standard_schema(
                    df,
                    level_name=handler.get_gender_string(gender),
                    event_name="",
                    competition_name=comp.name,
                )
                tables.append(out)
        except Exception as e:
            console.print(f"[red]Error fetching gender {gender}: {e}[/red]")

    if not tables:
            console.print(f"[yellow]No history found for {comp.name}[/yellow]")
            return

    combined_df = pd.concat(tables, ignore_index=True)
    out_filename = f"{comp.name}_history.csv"
    out_path = output_dir / out_filename
    
    combined_df.to_csv(out_path, index=False, encoding="utf-8")
    console.print(f"[green]Saved {len(combined_df)} records to {out_path}[/green]")
