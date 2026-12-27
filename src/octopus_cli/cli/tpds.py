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
    TPBaseAPIHandler,
    TPDSportAPIHander,
    tp_convert_json_to_dataframe,
    tp_convert_to_standard_schema,
)
from octopus_cli.tool.path_safety import safe_output_path
from octopus_cli.tool.schema import safe_to_csv

app = typer.Typer(help="TP Division Sport (DSport) commands")
console = Console()


def _resolve_areas(area: str) -> list[str]:
    if area.lower() == "all":
        return ["1", "2", "3", "4"]
    if area not in TPBaseAPIHandler.area_map:
        valid = ", ".join(sorted(TPBaseAPIHandler.area_map))
        console.print(f"[red]Invalid area '{area}'. Expected one of: {valid}, or 'all'.[/red]")
        raise typer.Exit(code=1)
    return [area]


def _resolve_year(year: Optional[int]) -> int:
    return year if year is not None else get_current_roc_year()


def get_handler(
    year: int,
    area: str,
    cache_dir: Optional[str] = None,
    fixture_dir: Optional[str] = None,
) -> TPDSportAPIHander:
    return TPDSportAPIHander(year=year, area=area, cache_dir=cache_dir, fixture_dir=fixture_dir)


@app.command("ls")
def list_events(
    area: str = typer.Option("1", help="Area ID (1=East, 2=West, 3=South, 4=North) or 'all'"),
    year: Optional[int] = typer.Option(None, help="Academic Year (defaults to current ROC year)"),
    cache_dir: Optional[Path] = typer.Option(None, help="Cache directory"),
    fixture_dir: Optional[Path] = typer.Option(None, help="Fixture directory"),
):
    """List swimming events for DSport area(s)."""
    target_year = _resolve_year(year)
    areas = _resolve_areas(area)

    for area_id in areas:
        handler = get_handler(
            target_year,
            area_id,
            str(cache_dir) if cache_dir else None,
            str(fixture_dir) if fixture_dir else None,
        )
        comp = handler.get_competition()
        events = handler.get_events()

        if not events:
            console.print(f"[yellow]No events found for {comp.name}.[/yellow]")
            continue

        table = Table(title=f"DSport Events - {comp.name}")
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
    area: str = typer.Option(..., help="Area ID (1=East, 2=West, 3=South, 4=North) or 'all'"),
    year: Optional[int] = typer.Option(None, help="Academic Year (defaults to current ROC year)"),
    output_dir: Path = typer.Option(Path("."), help="Output directory"),
    cache_dir: Optional[Path] = typer.Option(None, help="Cache directory"),
    fixture_dir: Optional[Path] = typer.Option(None, help="Fixture directory"),
    debug: bool = typer.Option(False, help="Enable debug logging"),
):
    """Fetch current results (ScoreView). Iterate all events."""
    target_year = _resolve_year(year)
    areas = _resolve_areas(area)

    output_dir.mkdir(parents=True, exist_ok=True)
    grand_results = []
    errors = 0

    for area_id in areas:
        handler = get_handler(
            target_year,
            area_id,
            str(cache_dir) if cache_dir else None,
            str(fixture_dir) if fixture_dir else None,
        )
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
            console=console,
        ) as progress:
            task = progress.add_task(f"Fetching {len(events)} events...", total=len(events))

            for event in events:
                progress.update(task, description=f"Event: {event.name}")
                try:
                    df = handler.get_results(event.tm_id, event.id)
                    if not df.empty:
                        grand_results.append(df)
                except Exception as e:
                    errors += 1
                    if debug:
                        console.print(f"[red]Error fetching {event.name}: {e}[/red]")
                progress.advance(task)

    if errors and not debug:
        console.print(f"[yellow]Warning: {errors} event request(s) failed (re-run with --debug for details).[/yellow]")

    if not grand_results:
        console.print("[yellow]No results fetched.[/yellow]")
        return

    combined_df = pd.concat(grand_results, ignore_index=True)

    if area.lower() == "all":
        out_filename = f"{target_year}北市小分區.csv"
    else:
        comp_name = get_handler(target_year, areas[0]).get_competition().name
        out_filename = f"{comp_name}.csv"

    out_path = safe_output_path(output_dir, out_filename, fallback="tpds_results.csv")
    safe_to_csv(combined_df, out_path, index=False, encoding="utf-8-sig")
    console.print(f"[green]Saved {len(combined_df)} records to {out_path}[/green]")


@app.command("history")
def get_history(
    year: int = typer.Option(..., help="Academic Year"),
    area: str = typer.Option(..., help="Area ID (1=East, 2=West, 3=South, 4=North) or 'all'"),
    output_dir: Path = typer.Option(Path("."), help="Output directory"),
    cache_dir: Optional[Path] = typer.Option(None, help="Cache directory"),
    fixture_dir: Optional[Path] = typer.Option(None, help="Fixture directory"),
):
    """Fetch history (Top-8 archive) for specific year."""
    areas = _resolve_areas(area)
    output_dir.mkdir(parents=True, exist_ok=True)

    grand_tables = []

    for area_id in areas:
        handler = get_handler(
            year,
            area_id,
            str(cache_dir) if cache_dir else None,
            str(fixture_dir) if fixture_dir else None,
        )
        comp = handler.get_competition()

        console.print(f"[bold cyan]Fetching history for {comp.name} (Year: {year})...[/bold cyan]")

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
                    grand_tables.append(out)
            except Exception as e:
                console.print(f"[red]Error fetching gender {gender}: {e}[/red]")

    if not grand_tables:
        console.print("[yellow]No history found.[/yellow]")
        return

    combined_df = pd.concat(grand_tables, ignore_index=True)

    if area.lower() == "all":
        out_filename = f"{year}北市小分區_history.csv"
    else:
        comp_name = get_handler(year, areas[0]).get_competition().name
        out_filename = f"{comp_name}_history.csv"

    out_path = safe_output_path(output_dir, out_filename, fallback="tpds_history.csv")
    safe_to_csv(combined_df, out_path, index=False, encoding="utf-8-sig")
    console.print(f"[green]Saved {len(combined_df)} records to {out_path}[/green]")


@app.command("heats")
def get_heats(
    area: str = typer.Option(..., help="Area ID (1=East, 2=West, 3=South, 4=North) or 'all'"),
    year: Optional[int] = typer.Option(None, help="Academic Year (defaults to current ROC year)"),
    school: Optional[str] = typer.Option(None, help="Only this school (abbreviated name, uses SwteamQuery)"),
    output_dir: Path = typer.Option(Path("."), help="Output directory"),
    cache_dir: Optional[Path] = typer.Option(None, help="Cache directory"),
    fixture_dir: Optional[Path] = typer.Option(None, help="Fixture directory"),
):
    """Fetch heat/lane assignments (dvview) via the JSON API."""
    target_year = _resolve_year(year)
    areas = _resolve_areas(area)
    output_dir.mkdir(parents=True, exist_ok=True)

    tables = []
    for area_id in areas:
        handler = get_handler(
            target_year,
            area_id,
            str(cache_dir) if cache_dir else None,
            str(fixture_dir) if fixture_dir else None,
        )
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
    base = f"{target_year}北市小分區" if len(areas) > 1 else get_handler(target_year, areas[0]).get_competition().name
    suffix = f"_{school}" if school else ""
    out_path = safe_output_path(output_dir, f"{base}{suffix}_heats.csv", fallback="tpds_heats.csv")
    safe_to_csv(combined, out_path, index=False, encoding="utf-8-sig")
    console.print(f"[green]Saved {len(combined)} records to {out_path}[/green]")
