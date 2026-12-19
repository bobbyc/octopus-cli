import typer
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn, TaskProgressColumn
import pandas as pd
from typing import Optional
from pathlib import Path
import os

from octopus_cli.crawler.tp import (
    TPDSportAPIHander,
    tp_convert_json_to_dataframe,
    tp_convert_to_standard_schema,
)

app = typer.Typer(help="TP Division Sport (DSport) commands")
console = Console()

def get_handler(year: int, area: str, cache_dir: Optional[str] = None) -> TPDSportAPIHander:
    # TPDSportAPIHander requires year in init, though some methods might override it
    return TPDSportAPIHander(year=year, area=area, cache_dir=cache_dir)

@app.command("get")
def get_results(
    area: str = typer.Option(..., help="Area ID (1=East, 2=West, 3=South, 4=North) or 'all'"),
    year: int = typer.Option(113, help="Academic Year (default 113)"), # Default to current year if not specified, needed for init
    output_dir: Path = typer.Option(Path("."), help="Output directory"),
    cache_dir: Optional[Path] = typer.Option(None, help="Cache directory"),
    debug: bool = typer.Option(False, help="Enable debug logging"),
):
    """Fetch current results (ScoreView). Iterate all events."""
    
    areas = []
    if area.lower() == "all":
        areas = ["1", "2", "3", "4"]
    else:
        areas = [area]

    output_dir.mkdir(parents=True, exist_ok=True)
    
    grand_results = []

    for area_id in areas:
        handler = get_handler(year, area_id, str(cache_dir) if cache_dir else None)
        comp = handler.get_competition()
        
        console.print(f"[bold cyan]Processing {comp.name} (Area: {area_id})...[/bold cyan]")
        
        events = handler.get_events()
        if not events:
            console.print(f"[yellow]No events found for area {area_id}[/yellow]")
            continue
            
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
                        grand_results.append(df)
                except Exception as e:
                    if debug:
                        console.print(f"[red]Error fetching {event.name}: {e}[/red]")
                progress.advance(task)

    if not grand_results:
            console.print(f"[yellow]No results fetched.[/yellow]")
            return

    combined_df = pd.concat(grand_results, ignore_index=True)
    
    # Determine filename
    if area.lower() == "all":
        out_filename = f"{year}北市小分區.csv"
    else:
        # If single area, use the competition name (e.g. 113北市小東區)
        # Re-get handler for the single area to get correct name
        handler = get_handler(year, areas[0], None)
        out_filename = f"{handler.get_competition().name}.csv"

    out_path = output_dir / out_filename
    
    combined_df.to_csv(out_path, index=False, encoding="utf-8")
    console.print(f"[green]Saved {len(combined_df)} records to {out_path}[/green]")


@app.command("history")
def get_history(
    year: int = typer.Option(..., help="Academic Year"),
    area: str = typer.Option(..., help="Area ID (1=East, 2=West, 3=South, 4=North) or 'all'"),
    output_dir: Path = typer.Option(Path("."), help="Output directory"),
    cache_dir: Optional[Path] = typer.Option(None, help="Cache directory"),
):
    """Fetch history (Top-8 archive) for specific year."""
    
    areas = []
    if area.lower() == "all":
        areas = ["1", "2", "3", "4"]
    else:
        areas = [area]

    output_dir.mkdir(parents=True, exist_ok=True)
    genders = ["M", "F"]

    grand_tables = []

    for area_id in areas:
        handler = get_handler(year, area_id, str(cache_dir) if cache_dir else None)
        comp = handler.get_competition()
        
        console.print(f"[bold cyan]Fetching history for {comp.name} (Year: {year})...[/bold cyan]")
        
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
                    grand_tables.append(out)
            except Exception as e:
                console.print(f"[red]Error fetching gender {gender}: {e}[/red]")

    if not grand_tables:
            console.print(f"[yellow]No history found.[/yellow]")
            return

    combined_df = pd.concat(grand_tables, ignore_index=True)
    
    if area.lower() == "all":
        out_filename = f"{year}北市小分區_history.csv"
    else:
        handler = get_handler(year, areas[0], None)
        out_filename = f"{handler.get_competition().name}_history.csv"

    out_path = output_dir / out_filename
    
    combined_df.to_csv(out_path, index=False, encoding="utf-8")
    console.print(f"[green]Saved {len(combined_df)} records to {out_path}[/green]")


@app.command("heats")
def get_heats(
    area: str = typer.Option(..., help="Area ID (1=East, 2=West, 3=South, 4=North) or 'all'"),
    year: int = typer.Option(115, help="Academic Year"),
    school: Optional[str] = typer.Option(None, help="Only this school (abbreviated name, uses SwteamQuery)"),
    output_dir: Path = typer.Option(Path("."), help="Output directory"),
    cache_dir: Optional[Path] = typer.Option(None, help="Cache directory"),
):
    """Fetch heat/lane assignments (dvview) via the JSON API."""
    areas = ["1", "2", "3", "4"] if area.lower() == "all" else [area]
    output_dir.mkdir(parents=True, exist_ok=True)

    tables = []
    for area_id in areas:
        handler = get_handler(year, area_id, str(cache_dir) if cache_dir else None)
        comp = handler.get_competition()
        console.print(f"[bold cyan]Fetching heats for {comp.name}...[/bold cyan]")
        try:
            if not handler.api_check_heats_published():
                console.print(f"[yellow]Heat sheet not published yet for area {area_id}[/yellow]")
                continue
            df = handler.get_heats(school=school)
        except Exception as e:
            console.print(f"[red]Error fetching area {area_id}: {e}[/red]")
            continue
        if df.empty:
            console.print(f"[yellow]No heats found for area {area_id}[/yellow]")
            continue
        tables.append(df)

    if not tables:
        console.print("[yellow]No heats fetched.[/yellow]")
        return

    combined = pd.concat(tables, ignore_index=True)
    base = f"{year}北市小分區" if len(areas) > 1 else get_handler(year, areas[0]).get_competition().name
    suffix = f"_{school}" if school else ""
    out_path = output_dir / f"{base}{suffix}_heats.csv"
    combined.to_csv(out_path, index=False, encoding="utf-8")
    console.print(f"[green]Saved {len(combined)} records to {out_path}[/green]")
