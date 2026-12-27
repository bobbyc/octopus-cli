import os
import typer
from rich.console import Console
from rich.table import Table
import pandas as pd
from typing import Optional
from pathlib import Path

from octopus_cli.crawler.kcsat import (
    KCSATTaichungAPIHandler,
    KCSATKaohsiungAPIHandler,
    KCSATDreamSportsSchoolAPIHandler,
    KCSATTaichungSchoolSportsAPIHandler,
    KCSATKaohsiungSchoolSportsAPIHandler,
    KCSATAPIHandler,
    download_meet_to_origin,
    combine_from_origin,
)
from octopus_cli.tool.path_safety import safe_output_path, sanitize_filename
from octopus_cli.tool.schema import safe_to_csv

console = Console()

SOURCES = {
    "taichung": (KCSATTaichungAPIHandler, "https://swim8.kcsat.org"),
    "kaohsiung": (KCSATKaohsiungAPIHandler, "https://swim.kcsat.org"),
    "dream": (KCSATDreamSportsSchoolAPIHandler, "https://swim4.kcsat.org"),
    "tcs": (KCSATTaichungSchoolSportsAPIHandler, "https://swim6.kcsat.org"),
    "khs": (KCSATKaohsiungSchoolSportsAPIHandler, "https://swim7.kcsat.org"),
}


def get_handler(source: str, cache_dir: Optional[str] = None) -> KCSATAPIHandler:
    if source not in SOURCES:
        console.print(f"[red]Error: Unknown source '{source}'. Available sources: {', '.join(SOURCES.keys())}[/red]")
        raise typer.Exit(code=1)
    
    handler_cls, _ = SOURCES[source]
    return handler_cls(cache_dir=cache_dir)



def _list_meets_logic(
    source: str,
    meet_id: Optional[str],
    level_id: Optional[str],
    cache_dir: Optional[str],
):
    """Core logic for listing meets/levels/events."""
    handler = get_handler(source, cache_dir)
    
    # 3. List Events (Implied if meet and level are present)
    if meet_id and level_id:
        try:
            with console.status(f"[bold green]Fetching events for meet {meet_id}, level {level_id}..."):
                events = handler.get_events(meet_id, level_id)
        except Exception as e:
            console.print(f"[red]Error fetching events: {e}[/red]")
            raise typer.Exit(code=1)
            
        if not events:
             console.print("[yellow]No events found.[/yellow]")
             return

        table = Table(title=f"Events for Meet {meet_id} / Level {level_id}")
        table.add_column("ID", style="cyan", justify="right")
        table.add_column("Name", style="white")
        
        for event in events:
            table.add_row(event.id, event.name)
            
        console.print(table)
        return

    # 2. List Levels (Implied if meet is present but no level)
    if meet_id:
        try:
            with console.status(f"[bold green]Fetching levels for meet {meet_id}..."):
                levels = handler.get_levels(meet_id)
        except Exception as e:
            console.print(f"[red]Error fetching levels: {e}[/red]")
            raise typer.Exit(code=1)

        if not levels:
             console.print("[yellow]No levels found.[/yellow]")
             return
             
        table = Table(title=f"Levels for Meet {meet_id}")
        table.add_column("ID", style="cyan", justify="right")
        table.add_column("Name", style="white")
        
        for level in levels:
            table.add_row(level.id, level.name)
            
        console.print(table)
        return

    # 1. List Meets (Default if no IDs)
    try:
        with console.status(f"[bold green]Fetching meets from {source}..."):
            competitions = handler.get_competitions()
    except Exception as e:
        console.print(f"[red]Error fetching meets: {e}[/red]")
        raise typer.Exit(code=1)

    if not competitions:
        console.print("[yellow]No meets found.[/yellow]")
        return

    table = Table(title=f"Meets ({source})")
    table.add_column("ID", style="cyan", justify="right")
    table.add_column("Name", style="white")

    for comp in competitions:
        table.add_row(comp.id, comp.name)

    console.print(table)


def _get_results_logic(
    source: str,
    meet_id: Optional[str],
    level_id: Optional[str],
    event_id: Optional[str],
    output_dir: str,
    cache_dir: Optional[str],
    origin_dir: Path
):
    """Core logic for fetching results."""
    handler = get_handler(source, cache_dir)
    
    # 1. Fetch Meet List
    try:
        with console.status(f"[bold green]Fetching meet list from {source}..."):
            competitions = handler.get_competitions()
    except Exception as e:
        console.print(f"[red]Error fetching meets: {e}[/red]")
        raise typer.Exit(code=1)

    if not competitions:
        console.print("[yellow]No meets found.[/yellow]")
        return

    # 2. Determine which meets to fetch
    target_competitions = []
    
    if meet_id:
        found = next((c for c in competitions if c.id == meet_id), None)
        if not found:
            console.print(f"[red]Meet ID {meet_id} not found.[/red]")
            raise typer.Exit(code=1)
        target_competitions = [found]
    else:
        # Default behavior: Fetch ALL meets if no specific meet ID is provided
        target_competitions = competitions
        console.print(f"Fetching [bold]{len(competitions)}[/bold] meets.")

    os.makedirs(output_dir, exist_ok=True)

    # 3. Fetch Data using Origin Workflow
    for comp in target_competitions:
        console.print(f"\n[bold cyan]Processing: {comp.name} (ID: {comp.id})[/bold cyan]")
        
        try:
            # Download to origin with filters
            comp_origin_path = download_meet_to_origin(
                handler=handler,
                meet=comp,
                output_dir=origin_dir,
                level_filter=level_id,
                event_filter=event_id,
                verbose=True
            )
            
            # Combine from origin
            combined_df = combine_from_origin(comp_origin_path)
            
            if combined_df.empty:
                console.print(f"[yellow]No results found for {comp.name}[/yellow]")
                continue
                
            # Save final output
            safe_name = sanitize_filename(comp.name.replace("/", "-").replace(" ", ""), fallback=f"meet_{comp.id}")
            output_file = str(safe_output_path(output_dir, f"{safe_name}.csv", fallback=f"meet_{comp.id}.csv"))
            safe_to_csv(combined_df, output_file, index=False, encoding="utf-8")
            console.print(f"[green]Saved {len(combined_df)} results to: {output_file}[/green]")
            
        except Exception as e:
            console.print(f"[red]Error processing {comp.name}: {e}[/red]")
            continue


def make_kcsat_app(source_key: str, help_text: str = "KCSAT crawler commands") -> typer.Typer:
    app = typer.Typer(help=help_text)
    
    # Simple state handling for callback option
    state = {"origin_dir": Path("origin")}

    @app.callback()
    def main(origin: Path = typer.Option(Path("origin"), help="Directory for origin data storage")):
        state["origin_dir"] = origin

    @app.command("ls")
    def list_meets(
        meet_id: Optional[str] = typer.Option(None, "--meet", help="Specific meet ID"),
        level_id: Optional[str] = typer.Option(None, "--level", help="Specific level ID"),
        cache_dir: Optional[str] = typer.Option(None, "--cache-dir", help="Cache directory for API responses"),
    ):
        _list_meets_logic(source_key, meet_id, level_id, cache_dir)

    @app.command("get")
    def get_results(
        meet_id: Optional[str] = typer.Option(None, "--meet", help="Specific meet (competition) ID"),
        level_id: Optional[str] = typer.Option(None, "--level", help="Specific level ID within the meet"),
        event_id: Optional[str] = typer.Option(None, "--event", help="Specific event ID within the level"),
        output_dir: str = typer.Option(".", "--output-dir", help="Output directory for CSV files"),
        cache_dir: Optional[str] = typer.Option(None, "--cache-dir", help="Cache directory for API responses"),
    ):
        _get_results_logic(source_key, meet_id, level_id, event_id, output_dir, cache_dir, state["origin_dir"])

    return app


# Pre-configured App Instances
app_kcsat = make_kcsat_app("kaohsiung", "Kaohsiung Water Sports (Default)")
app_das = make_kcsat_app("dream", "Dream Academy of Sports")
app_tcmss = make_kcsat_app("tcs", "Taichung Middle School Sports")
app_khmss = make_kcsat_app("khs", "Kaohsiung Middle School Sports")
app_tcsa = make_kcsat_app("taichung", "Taichung Sports Association")
