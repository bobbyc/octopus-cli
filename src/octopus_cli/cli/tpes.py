import typer
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn, TaskProgressColumn
from rich.table import Table
import pandas as pd
from typing import Optional
from pathlib import Path

from octopus_cli.crawler.time import get_current_roc_year
from octopus_cli.crawler.tp import (
    HISTORY_GENDERS,
    TPESportAPIHander,
    tp_convert_json_to_dataframe,
    tp_convert_to_standard_schema,
)
from octopus_cli.tool.path_safety import safe_output_path
from octopus_cli.tool.schema import safe_to_csv

app = typer.Typer(help="TP Education Sport (ESport) commands")
console = Console()


def _resolve_year(year: Optional[int]) -> int:
    return year if year is not None else get_current_roc_year()


def get_handler(
    year: int,
    cache_dir: Optional[str] = None,
    fixture_dir: Optional[str] = None,
) -> TPESportAPIHander:
    return TPESportAPIHander(year=year, cache_dir=cache_dir, fixture_dir=fixture_dir)


@app.command("ls")
def list_events(
    year: Optional[int] = typer.Option(None, help="Academic Year (defaults to current ROC year)"),
    cache_dir: Optional[Path] = typer.Option(None, help="Cache directory"),
    fixture_dir: Optional[Path] = typer.Option(None, help="Fixture directory"),
):
    """List swimming events for ESport."""
    target_year = _resolve_year(year)
    handler = get_handler(
        target_year,
        str(cache_dir) if cache_dir else None,
        str(fixture_dir) if fixture_dir else None,
    )
    comp = handler.get_competition()
    events = handler.get_events()

    if not events:
        console.print(f"[yellow]No events found for {comp.name}.[/yellow]")
        return

    table = Table(title=f"ESport Events - {comp.name}")
    table.add_column("Group", style="cyan")
    table.add_column("Level", style="magenta")
    table.add_column("ItemId", style="green")
    table.add_column("Event", style="white")

    for ev in events:
        level_name = handler.gender_map.get(ev.tm_id, ev.tm_id)
        table.add_row(ev.tm_id, level_name, ev.id, ev.name)

    console.print(table)


@app.command("get")
def get_results(
    year: Optional[int] = typer.Option(None, help="Academic Year (defaults to current ROC year)"),
    output_dir: Path = typer.Option(Path("."), help="Output directory"),
    cache_dir: Optional[Path] = typer.Option(None, help="Cache directory"),
    fixture_dir: Optional[Path] = typer.Option(None, help="Fixture directory"),
    debug: bool = typer.Option(False, help="Enable debug logging"),
):
    """Fetch current results (ScoreView). Iterate all events."""
    target_year = _resolve_year(year)
    output_dir.mkdir(parents=True, exist_ok=True)

    handler = get_handler(
        target_year,
        str(cache_dir) if cache_dir else None,
        str(fixture_dir) if fixture_dir else None,
    )
    comp = handler.get_competition()

    console.print(f"[bold cyan]Processing {comp.name}...[/bold cyan]")

    events = handler.get_events()
    if not events:
        console.print("[yellow]No events found[/yellow]")
        return

    all_results = []
    errors = 0

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        TaskProgressColumn(),
        console=console,
    ) as progress:
        task = progress.add_task(f"Fetching {len(events)} events...", total=len(events))

        for event in events:
            progress.update(task, description=f"Event: {event.name}")
            try:
                df = handler.get_results(event.tm_id, event.id)
                if not df.empty:
                    all_results.append(df)
            except Exception as e:
                errors += 1
                if debug:
                    console.print(f"[red]Error fetching {event.name}: {e}[/red]")
            progress.advance(task)

    if errors and not debug:
        console.print(f"[yellow]Warning: {errors} event request(s) failed (re-run with --debug for details).[/yellow]")

    if not all_results:
        console.print(f"[yellow]No results fetched for {comp.name}[/yellow]")
        return

    combined_df = pd.concat(all_results, ignore_index=True)
    out_path = safe_output_path(output_dir, f"{comp.name}.csv", fallback="tpes_results.csv")
    safe_to_csv(combined_df, out_path, index=False, encoding="utf-8-sig")
    console.print(f"[green]Saved {len(combined_df)} records to {out_path}[/green]")


@app.command("history")
def get_history(
    year: int = typer.Option(..., help="Academic Year"),
    output_dir: Path = typer.Option(Path("."), help="Output directory"),
    cache_dir: Optional[Path] = typer.Option(None, help="Cache directory"),
    fixture_dir: Optional[Path] = typer.Option(None, help="Fixture directory"),
):
    """Fetch history (Top-8 archive) for specific year."""
    output_dir.mkdir(parents=True, exist_ok=True)

    handler = get_handler(
        year,
        str(cache_dir) if cache_dir else None,
        str(fixture_dir) if fixture_dir else None,
    )
    comp = handler.get_competition()

    console.print(f"[bold cyan]Fetching history for {comp.name} (Year: {year})...[/bold cyan]")

    tables = []
    for gender in HISTORY_GENDERS:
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
    out_path = safe_output_path(output_dir, f"{comp.name}_history.csv", fallback="tpes_history.csv")
    safe_to_csv(combined_df, out_path, index=False, encoding="utf-8-sig")
    console.print(f"[green]Saved {len(combined_df)} records to {out_path}[/green]")
