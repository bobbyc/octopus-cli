import typer
from typing import Optional
from pathlib import Path
from rich.console import Console
from rich.table import Table
from rich import print as rprint
import pandas as pd
from bs4 import BeautifulSoup
import re

from octopus_cli.crawler.tp_sport_api import (
    TPSportAPIHandler, 
    tpsport_game_data_url, 
    Race, 
    tpsport_results_to_standard_schema,
    tpsport_soup_parse_tournament_events_table
)
from octopus_cli.tool.path_safety import safe_output_path, sanitize_filename
from octopus_cli.tool.schema import safe_to_csv

app = typer.Typer()
console = Console()

def _safe_filename(name: str) -> str:
    return sanitize_filename(name, fallback="tps_output")

@app.command(name="ls")
def list_resources(
    year: Optional[int] = typer.Option(None, help="Filter by year (e.g. 113)"),
    competition_id: Optional[str] = typer.Option(None, "--competition", help="List events for specific competition ID"),
    date: Optional[str] = typer.Option(None, "--date", help="Filter events by game date (e.g. 113/05/26)"),
    show_races: bool = typer.Option(False, "--races", help="List all available races/sports"),
    all_competitions: bool = typer.Option(False, "--all", help="Fetch events for ALL available sports"),
    html_file: Optional[Path] = typer.Option(None, "--html", help="Parse local HTML file"),
    write_html: bool = typer.Option(False, help="Save fetched HTML"),
    output_dir: Path = typer.Option(Path("."), help="Output directory"),
    name: Optional[str] = typer.Option(None, help="Override output basename"),
    debug: bool = typer.Option(False, help="Enable debug logging"),
    cache_dir: Optional[Path] = typer.Option(None, help="Cache directory"),
    fixture_dir: Optional[Path] = typer.Option(None, help="Fixture directory"),
):
    """List tournaments or events."""
    if debug:
        rprint("[bold yellow]Debug mode enabled[/bold yellow]")

    # Offline mode (single file)
    if html_file:
        if not html_file.exists():
            rprint(f"[bold red]Error:[/bold red] File {html_file} not found.")
            raise typer.Exit(code=1)
        
        html_content = html_file.read_text(encoding="utf-8", errors="ignore")
        soup = BeautifulSoup(html_content, "lxml")
        
        df = tpsport_soup_parse_tournament_events_table(soup, base_url="https://sport-tp.utk.com.tw")
        
        base_name = name or html_file.stem
        safe_name = _safe_filename(base_name)
        
        if output_dir:
            output_dir.mkdir(parents=True, exist_ok=True)
            out_path = safe_output_path(output_dir, f"{safe_name}.html.csv", fallback="tps_output.html.csv")
            safe_to_csv(df, out_path, index=False, sep="\t")
            rprint(f"[green]Wrote:[/green] {out_path}")
            
        _print_events_table(df)
        return

    # Network mode
    handler = TPSportAPIHandler(
        game_data_url=tpsport_game_data_url(year=year),
        cache_dir=str(cache_dir) if cache_dir else None,
        fixture_dir=str(fixture_dir) if fixture_dir else None,
    )

    races = handler.get_races()

    # 1. List Races/Sports
    if show_races:
        table = Table(title=f"TP Sport Races (Year: {year or 'Default'})")
        table.add_column("ID", style="cyan", justify="right")
        table.add_column("Name", style="magenta")

        for r in races:
            table.add_row(r.id, r.name)

        console.print(table)
        return

    # 2. List Events for Specific Competition OR All Competitions OR Default (0B: Swimming)
    target_ids = []
    
    if all_competitions:
        target_ids = [r.id for r in races]
    elif competition_id:
        target_ids = [competition_id]
    else:
        # Default to "0B" (Swimming) if it exists, otherwise warn or show list?
        # Requirement says: "List events/sessions for default competition 0B (Swimming)."
        default_id = "0B"
        # Check if 0B exists? Or just try it.
        target_ids = [default_id]

    # Validate IDs
    valid_map = {r.id: r.name for r in races}
    
    # If explicitly requested ID not found, maybe error? 
    # But for --all we iterate what we found.
    
    # Fetch title prefix from main page (cached)
    title_prefix = ""
    try:
        gh = handler.get_game_data_html()
        gs = BeautifulSoup(gh, "lxml")
        if gs.title:
            title_prefix = gs.title.get_text(strip=True)
    except Exception:
        pass

    for tid in target_ids:
        tname = valid_map.get(tid, f"Unknown ({tid})")
        
        # Special check for 0B if it was a default and not found in list?
        if tid == "0B" and "0B" not in valid_map:
             # It might be possible that for some years 0B is not valid or ID changed?
             # But assuming it's standard for now.
             pass

        _process_competition(handler, tid, tname, output_dir, write_html, date, title_prefix=title_prefix)


def _process_competition(
    handler: TPSportAPIHandler, 
    comp_id: str, 
    comp_name: str, 
    output_dir: Path, 
    write_html: bool,
    game_date: Optional[str],
    title_prefix: str = ""
):
    rprint(f"Fetching events for: [bold]{comp_name}[/bold] (ID: {comp_id})")
    if game_date:
        rprint(f"  Date Filter: [cyan]{game_date}[/cyan]")
    
    # For TP Sport, `get_tournament_events_html` handles the default "all dates" if game_date is None.
    html = handler.get_tournament_events_html(comp_id, game_date=game_date)
    soup = BeautifulSoup(html, "lxml")
    df = tpsport_soup_parse_tournament_events_table(soup, base_url=handler.game_data_url)
    
    # Filter columns for display/output
    cols = ["賽程編號", "開始時間", "競賽項目", "競賽項目url", "賽制", "檢錄單", "成績報告"]
    # Ensure columns exist
    for c in cols:
        if c not in df.columns:
            df[c] = ""
            
    df_out = df[cols].copy()

    if output_dir:
        output_dir.mkdir(parents=True, exist_ok=True)
        safe_name = _safe_filename(comp_name)
        
        # Prepend title if available (User requested <title>-<sport>)
        if title_prefix:
            safe_prefix = _safe_filename(title_prefix)
            safe_name = f"{safe_prefix}-{safe_name}"
        
        # If filtering by date, maybe append date to filename?
        # Existing logic in `tp_sport_get_tour.py` used prefix from title.
        # Here we use race name. 
        # If we have a date, let's append it to distinguish.
        if game_date:
            safe_name += f"_date_{_safe_filename(game_date)}"

        if write_html:
            html_path = safe_output_path(output_dir, f"{safe_name}.html", fallback="tps_output.html")
            html_path.write_text(html, encoding="utf-8")
            rprint(f"  Saved HTML: {html_path}")

        csv_path = safe_output_path(output_dir, f"{safe_name}.html.csv", fallback="tps_output.html.csv")
        safe_to_csv(df_out, csv_path, index=False, sep="\t")
        rprint(f"  Saved TSV: {csv_path}")

    _print_events_table(df_out)


def _print_events_table(df: pd.DataFrame):
    if df.empty:
        rprint("[yellow]No events found.[/yellow]")
        return

    table = Table(show_header=True, header_style="bold blue")
    table.add_column("#", justify="right")
    table.add_column("Time")
    table.add_column("Event")
    table.add_column("Report?")

    for _, row in df.iterrows():
        has_report = "Yes" if row.get("成績報告") else "No"
        report_style = "green" if row.get("成績報告") else "red"
        table.add_row(
            str(row.get("賽程編號", "")),
            str(row.get("開始時間", "")),
            str(row.get("競賽項目", "")),
            f"[{report_style}]{has_report}[/{report_style}]"
        )
    console.print(table)


@app.command(name="get")
def get_results(
    competition_id: Optional[str] = typer.Option(None, "--competition", help="Competition ID"),
    event_id: Optional[str] = typer.Option(None, "--event", help="Event ID"),
    all_events: bool = typer.Option(False, help="Fetch all events"),
    input_file: Optional[Path] = typer.Option(None, help="Input TSV file with event URLs"),
    output_dir: Path = typer.Option(Path("."), help="Output directory"),
    name: Optional[str] = typer.Option(None, "--name", "--tournament-name", help="Override tournament name"),
    debug: bool = typer.Option(False, help="Enable debug logging"),
    cache_dir: Optional[Path] = typer.Option(None, help="Cache directory"),
    fixture_dir: Optional[Path] = typer.Option(None, help="Fixture directory"),
    year: Optional[int] = typer.Option(None, help="Filter by year (e.g. 113)"),
):
    """Get results or reports."""
    
    handler = TPSportAPIHandler(
        game_data_url=tpsport_game_data_url(year=year),
        cache_dir=str(cache_dir) if cache_dir else None,
        fixture_dir=str(fixture_dir) if fixture_dir else None,
    )

    event_urls = []
    tournament_name = name or "unknown"

    # Default to Swimming (0B) if no competition/input specified
    if not competition_id and not input_file:
        competition_id = "0B"

    # Mode 1: Input file (batch from ls output)
    if input_file:
        if not input_file.exists():
            rprint(f"[bold red]Error:[/bold red] Input file {input_file} not found.")
            raise typer.Exit(code=1)
        
        df_events = pd.read_csv(input_file, sep="\t")
        urls = df_events.get("成績報告", pd.Series(dtype=str)).dropna().tolist()
        event_urls = [str(u).strip() for u in urls if str(u).strip()]
        
        if not name:
            tournament_name = input_file.name.split(".")[0]

    # Mode 2: Competition + All Events (re-fetch event list then scrape all)
    elif competition_id and all_events:
        rprint(f"Fetching event list for competition {competition_id}...")
        html = handler.get_tournament_events_html(competition_id)
        soup = BeautifulSoup(html, "lxml")
        df_events = tpsport_soup_parse_tournament_events_table(soup, base_url=handler.game_data_url)
        
        # Try to guess tournament name if not provided
        if not name:
             races = handler.get_races()
             t_obj = next((r for r in races if r.id == competition_id), None)
             if t_obj:
                 tournament_name = t_obj.name

        urls = df_events.get("成績報告", pd.Series(dtype=str)).dropna().tolist()
        event_urls = [str(u).strip() for u in urls if str(u).strip()]

    # Mode 3: Specific Event
    elif competition_id and event_id:
        rprint(f"Finding report for Event {event_id} in Competition {competition_id}...")
        html = handler.get_tournament_events_html(competition_id)
        soup = BeautifulSoup(html, "lxml")
        df_events = tpsport_soup_parse_tournament_events_table(soup, base_url=handler.game_data_url)
        
        if not name:
             races = handler.get_races()
             t_obj = next((r for r in races if r.id == competition_id), None)
             if t_obj:
                 tournament_name = t_obj.name
        
        # Look for the event
        # tpsport event ID is usually in "賽程編號"
        target_row = df_events[df_events['賽程編號'].astype(str) == str(event_id)]
        
        if target_row.empty:
             rprint(f"[red]Event {event_id} not found in competition {competition_id}[/red]")
             raise typer.Exit(code=1)
             
        url = target_row.iloc[0].get("成績報告")
        if not url:
            rprint(f"[red]No report URL for Event {event_id}[/red]")
            raise typer.Exit(code=1)
            
        event_urls = [url]
    
    if not event_urls:
        rprint("[yellow]No report URLs found to process.[/yellow]")
        return

    # Process URLs
    raw_tables = []
    total_urls = len(event_urls)
    with console.status(f"[bold green]Fetching 0/{total_urls} reports...[/bold green]") as status:
        for i, url in enumerate(event_urls, 1):
            status.update(f"[bold green]Fetching {i}/{total_urls} reports...[/bold green]")
            try:
                report = handler.fetch_report_score_page(url)
                df_event = report.get_dataframe()
                raw_tables.append(df_event)
                
                meta = report.get_metadata()
                info = f"{meta.event_name} ({meta.age_level})" if meta else "Event"
                rprint(f"  [green]✓[/green] {info}")
            except Exception as e:
                rprint(f"  [red]✗[/red] Error fetching {url}: {e}")

    if not raw_tables:
        rprint("[red]No data successfully parsed.[/red]")
        return

    raw_df = pd.concat(raw_tables, ignore_index=True)

    # Save outputs
    if output_dir:
        output_dir.mkdir(parents=True, exist_ok=True)
        safe_name = _safe_filename(tournament_name)
        
        # Raw CSV
        raw_output_file = safe_output_path(output_dir, f"{safe_name}.raw.csv", fallback="tps_output.raw.csv")
        safe_to_csv(raw_df, raw_output_file, index=False, encoding="utf-8-sig")
        rprint(f"[green]Saved Raw CSV:[/green] {raw_output_file} ({len(raw_df)} records)")
        
        # Standard CSV
        standard_df = tpsport_results_to_standard_schema(raw_df, tournament_name=tournament_name)
        standard_output_file = safe_output_path(output_dir, f"{safe_name}.csv", fallback="tps_output.csv")
        safe_to_csv(standard_df, standard_output_file, index=False, encoding="utf-8-sig")
        rprint(f"[green]Saved Standard CSV:[/green] {standard_output_file}")
    
    # Print preview
    _print_results_table(raw_df.head(10))

def _print_results_table(df: pd.DataFrame):
    if df.empty:
        return
    table = Table(title="Results Preview (Top 10)")
    cols = ["名次", "單位名稱", "id", "姓名", "比賽成績", "備註"]
    for c in cols:
        if c in df.columns:
            table.add_column(c)
    
    for _, row in df.iterrows():
        table.add_row(*[str(row.get(c, "")) for c in cols if c in df.columns])
    
    console.print(table)
