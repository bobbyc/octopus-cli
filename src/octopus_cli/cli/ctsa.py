import typer
from typing import Optional
from pathlib import Path
from octopus_cli.crawler.ctsa_api import (
    CTSAAPIHandler, ctsa_game_data_url, Meet, 
    ctsa_soup_parse_meet_events_table, ctsa_results_to_standard_schema,
    ctsa_team_results_to_standard_schema,
    download_meet_to_origin, combine_from_origin
)
from octopus_cli.tool.path_safety import safe_output_path, sanitize_filename
from octopus_cli.tool.schema import safe_to_csv
from rich.console import Console
from rich.table import Table
from rich import print as rprint
import pandas as pd
from bs4 import BeautifulSoup
import re

app = typer.Typer()
console = Console()

def _safe_filename(name: str) -> str:
    return sanitize_filename(name, fallback="ctsa_output")

def _list_logic(
    meet_id: Optional[str],
    year: Optional[int],
    html_file: Optional[Path],
    output_dir: Path,
    write_html: bool,
    debug: bool,
    cache_dir: Optional[Path],
    fixture_dir: Optional[Path],
    score_page_link: bool = False,
    origin_dir: Path = Path("origin"),
):
    """Core logic for listing meets or events."""
    if debug:
        rprint("[bold yellow]Debug mode enabled[/bold yellow]")

    # Offline mode (single file)
    if html_file:
        if not html_file.exists():
            rprint(f"[bold red]Error:[/bold red] File {html_file} not found.")
            raise typer.Exit(code=1)
        
        html_content = html_file.read_text(encoding="utf-8", errors="ignore")
        soup = BeautifulSoup(html_content, "lxml")
        df = ctsa_soup_parse_meet_events_table(soup)
        
        base_name = html_file.stem
        safe_name = _safe_filename(base_name)
        
        if output_dir:
            output_dir.mkdir(parents=True, exist_ok=True)
            out_path = safe_output_path(output_dir, f"{safe_name}.html.csv", fallback="ctsa_output.html.csv")
            safe_to_csv(df, out_path, index=False, sep="\t")
            rprint(f"[green]Wrote:[/green] {out_path}")
            
        _print_events_table(df)
        return

    # Network mode
    handler = CTSAAPIHandler(
        game_data_url=ctsa_game_data_url(year=year),
        cache_dir=str(cache_dir) if cache_dir else None,
        fixture_dir=str(fixture_dir) if fixture_dir else None,
    )

    # 2. List Events (Implied if meet_id is present)
    if meet_id:
        try:
            with console.status(f"[bold green]Fetching events for meet {meet_id}..."):
                meets = handler.get_meets()
                target_meet = next((m for m in meets if m.id == meet_id), None)
                if not target_meet:
                    rprint(f"[bold red]Error:[/bold red] Meet ID {meet_id} not found.")
                    raise typer.Exit(code=1)
                
                _process_meet(
                    handler, target_meet, output_dir, write_html,
                    score_page_link=score_page_link, origin_dir=origin_dir,
                )
        except Exception as e:
            console.print(f"[red]Error fetching events: {e}[/red]")
            raise typer.Exit(code=1)
        return

    # 1. List Meets (Default if no IDs)
    try:
        with console.status(f"[bold green]Fetching meets (Year: {year or 'Default'})..."):
            meets = handler.get_meets()
    except Exception as e:
        console.print(f"[red]Error fetching meets: {e}[/red]")
        raise typer.Exit(code=1)

    if not meets:
        console.print("[yellow]No meets found.[/yellow]")
        return

    table = Table(title=f"CTSA Meets (Year: {year or 'Default'})")
    table.add_column("ID", style="cyan", justify="right")
    table.add_column("Name", style="magenta")

    for meet in meets:
        table.add_row(meet.id, meet.name)

    console.print(table)


def _get_logic(
    meet_id: Optional[str],
    event_id: Optional[str],
    input_file: Optional[Path],
    output_dir: Path,
    origin_dir: Path,
    save_html: bool,
    html_file: Optional[Path],
    debug: bool,
    cache_dir: Optional[Path],
    fixture_dir: Optional[Path],
    year: Optional[int],
):
    """Core logic for fetching results."""
    handler = CTSAAPIHandler(
        game_data_url=ctsa_game_data_url(year=year),
        cache_dir=str(cache_dir) if cache_dir else None,
        fixture_dir=str(fixture_dir) if fixture_dir else None,
    )

    # Mode 1: Input file (Legacy/Batch) - Still useful if users have list of URLs
    # Assuming origin download is primarily for meet_id based flow
    if input_file:
        if not input_file.exists():
            rprint(f"[bold red]Error:[/bold red] Input file {input_file} not found.")
            raise typer.Exit(code=1)
            
        rprint("[yellow]Note: Input file mode skips 'origin' storage pattern currently.[/yellow]")
        
        df_events = pd.read_csv(input_file, sep="\t")
        urls = df_events.get("成績報告", pd.Series(dtype=str)).dropna().tolist()
        event_urls = [str(u).strip() for u in urls if str(u).strip()]
        
        meet_name = input_file.name.split(".")[0]
        
        if not event_urls:
             rprint("[yellow]No report URLs found.[/yellow]")
             return
             
        # Simple fetch
        raw_tables = []
        with console.status(f"[bold green]Fetching {len(event_urls)} reports...[/bold green]"):
            for url in event_urls:
                try:
                    report = handler.fetch_report_score_page(url)
                    raw_tables.append(report.get_dataframe())
                    rprint(f"  [green]✓[/green] Fetched {url}")
                except Exception as e:
                    rprint(f"  [red]✗[/red] Error {url}: {e}")
                    
        if raw_tables:
            raw_df = pd.concat(raw_tables, ignore_index=True)
            output_dir.mkdir(parents=True, exist_ok=True)
            safe_name = _safe_filename(meet_name)
            
            raw_output_file = safe_output_path(output_dir, f"{safe_name}.raw.csv", fallback="ctsa_output.raw.csv")
            safe_to_csv(raw_df, raw_output_file, index=False, encoding="utf-8")
            
            standard_df = ctsa_results_to_standard_schema(raw_df, meet_name=meet_name)
            standard_output_file = safe_output_path(output_dir, f"{safe_name}.csv", fallback="ctsa_output.csv")
            safe_to_csv(standard_df, standard_output_file, index=False, encoding="utf-8")
            rprint(f"[green]Saved:[/green] {standard_output_file}")
        return

    # Mode 2: Meet [+ Event] -> Uses Origin Flow
    if meet_id:
        rprint(f"[bold cyan]Processing Meet {meet_id}...[/bold cyan]")
        
        # 1. Download to Origin
        try:
            with console.status(f"[bold green]Downloading meet {meet_id} to origin..."):
                comp_origin_path = download_meet_to_origin(
                    handler=handler,
                    meet_id=meet_id,
                    output_dir=origin_dir,
                    event_id=event_id,
                    verbose=True
                )
        except Exception as e:
            rprint(f"[red]Error downloading meet {meet_id}: {e}[/red]")
            # If debug, raise
            if debug: raise e
            return

        rprint(f"[green]Downloaded to origin:[/green] {comp_origin_path}")

        # 2. Combine from Origin
        try:
            with console.status(f"[bold green]Combining results from origin..."):
                combined_df = combine_from_origin(comp_origin_path)
                
            if combined_df.empty:
                rprint(f"[yellow]No results found (or failed to parse) for meet {meet_id}[/yellow]")
                return

            # 3. Save Output
            output_dir.mkdir(parents=True, exist_ok=True)
            
            # Use name from the data
            meet_name = combined_df["賽事"].iloc[0] if "賽事" in combined_df.columns else f"Meet_{meet_id}"
            
            safe_name = _safe_filename(meet_name)
            output_file = safe_output_path(output_dir, f"{safe_name}.csv", fallback="ctsa_output.csv")
            
            safe_to_csv(combined_df, output_file, index=False, encoding="utf-8")
            rprint(f"[green]Saved Standard CSV:[/green] {output_file} ({len(combined_df)} records)")
            
            _print_results_table(combined_df.head(10))
            
        except Exception as e:
            rprint(f"[red]Error combining results: {e}[/red]")
            if debug: raise e

        return

    rprint("[yellow]Please provide --meet [ID] or --input-file.[/yellow]")


def _write_score_links(df: pd.DataFrame, meet: Meet, origin_dir: Path) -> Path:
    """Write origin/<meet>_<id>/score_links.csv with a Report_Score link per event.

    Links are built from rsid, so they exist even before results are published.
    """
    safe_id = sanitize_filename(str(meet.id), fallback="meet", strip_dirs=True)
    meet_dir = safe_output_path(origin_dir, f"{_safe_filename(meet.name)}_{safe_id}", fallback=f"meet_{safe_id}")
    meet_dir.mkdir(parents=True, exist_ok=True)
    cols = ["賽程編號", "開始時間", "競賽項目", "賽制", "rsid", "成績報告"]
    out = df.reindex(columns=cols).fillna("")
    out = out.rename(columns={"成績報告": "score_page_link"})
    path = meet_dir / "score_links.csv"
    safe_to_csv(out, path, index=False, encoding="utf-8")
    return path


def _process_meet(
    handler: CTSAAPIHandler,
    meet: Meet,
    output_dir: Path,
    write_html: bool,
    score_page_link: bool = False,
    origin_dir: Path = Path("origin"),
):
    rprint(f"Fetching events for: [bold]{meet.name}[/bold] (ID: {meet.id})")
    
    html = handler.get_meet_events_html(meet.id)
    soup = BeautifulSoup(html, "lxml")
    df = ctsa_soup_parse_meet_events_table(soup)
    
    # Filter columns for display/output
    cols = ["賽程編號", "開始時間", "競賽項目", "競賽項目url", "賽制", "rsid", "成績報告"]
    # Ensure columns exist
    for c in cols:
        if c not in df.columns:
            df[c] = ""
    df = df[cols]

    if output_dir:
        output_dir.mkdir(parents=True, exist_ok=True)
        safe_name = _safe_filename(meet.name)
        
        if write_html:
            html_path = safe_output_path(output_dir, f"{safe_name}.html", fallback="ctsa_output.html")
            html_path.write_text(html, encoding="utf-8")
            rprint(f"  Saved HTML: {html_path}")

        csv_path = safe_output_path(output_dir, f"{safe_name}.html.csv", fallback="ctsa_output.html.csv")
        safe_to_csv(df, csv_path, index=False, sep="\t")
        rprint(f"  Saved TSV: {csv_path}")

    if score_page_link:
        links_path = _write_score_links(df, meet, origin_dir)
        rprint(f"  Saved score links: {links_path} ({int((df['成績報告'] != '').sum())}/{len(df)})")

    _print_events_table(df)


def _print_events_table(df: pd.DataFrame):
    if df.empty:
        rprint("[yellow]No events found.[/yellow]")
        return

    table = Table(show_header=True, header_style="bold blue")
    table.add_column("#", justify="right")
    table.add_column("Time")
    table.add_column("Event")
    table.add_column("Type")
    table.add_column("Report?")

    for _, row in df.iterrows():
        has_report = "Yes" if row.get("成績報告") else "No"
        report_style = "green" if row.get("成績報告") else "red"
        table.add_row(
            str(row.get("賽程編號", "")),
            str(row.get("開始時間", "")),
            str(row.get("競賽項目", "")),
            str(row.get("賽制", "")),
            f"[{report_style}]{has_report}[/{report_style}]",
        )
    console.print(table)


def _print_results_table(df: pd.DataFrame):
    if df.empty:
        return
    table = Table(title="Results Preview (Top 10)")
    cols = ["名次", "級別", "項目", "單位名稱", "姓名", "比賽成績", "成績", "記錄", "備註"]
    for c in cols:
        if c in df.columns:
            table.add_column(c)
    
    for _, row in df.iterrows():
        table.add_row(*[str(row.get(c, "")) for c in cols if c in df.columns])
    
    console.print(table)


@app.command(name="ls")
def list_meets(
    meet_id: Optional[str] = typer.Option(None, "--meet", help="List events for specific meet ID"),
    year: Optional[int] = typer.Option(None, help="Filter by year (e.g. 113)"),
    html_file: Optional[Path] = typer.Option(None, "--html", help="Parse local HTML file"),
    output_dir: Path = typer.Option(Path("."), "--output-dir", "--output", "-o", help="Output directory"),
    write_html: bool = typer.Option(False, "--write-html", "--save-html", help="Save fetched HTML"),
    debug: bool = typer.Option(False, help="Enable debug logging"),
    cache_dir: Optional[Path] = typer.Option(None, help="Cache directory"),
    fixture_dir: Optional[Path] = typer.Option(None, help="Fixture directory"),
    score_page_link: bool = typer.Option(
        False, "--score-page-link",
        help="With --meet: write origin/<meet>_<id>/score_links.csv with a score report link for every event (even before results are published)",
    ),
    origin_dir: Path = typer.Option(Path("origin"), "--origin-dir", help="Directory for origin data storage"),
):
    """
    List meets or events.
    
    Implicit Logic:
    1. If no options provided: Lists all meets (optionally filtered by --year).
    2. If --meet [ID] provided: Lists all events for that meet.
    3. --html is for offline file parsing.
    4. --meet [ID] --score-page-link: also writes origin/<meet>_<id>/score_links.csv.
    """
    _list_logic(
        meet_id, year, html_file, output_dir, write_html, debug, cache_dir, fixture_dir,
        score_page_link=score_page_link, origin_dir=origin_dir,
    )


@app.command(name="get")
def get_results(
    meet_id: Optional[str] = typer.Option(None, "--meet", "-m", help="Meet ID"),
    event_id: Optional[str] = typer.Option(None, "--event", "-e", help="Event ID"),
    input_file: Optional[Path] = typer.Option(None, help="Input TSV file with event URLs"),
    output_dir: Path = typer.Option(Path("."), "--output-dir", "--output", "-o", help="Output directory"),
    origin_dir: Path = typer.Option(Path("origin"), "--origin-dir", help="Directory for origin data storage"),
    save_html: bool = typer.Option(False, "--save-html", "--write-html", help="Save HTML reports"),
    html_file: Optional[Path] = typer.Option(None, "--html", help="Parse local HTML file"),
    debug: bool = typer.Option(False, help="Enable debug logging"),
    cache_dir: Optional[Path] = typer.Option(None, help="Cache directory"),
    fixture_dir: Optional[Path] = typer.Option(None, help="Fixture directory"),
    year: Optional[int] = typer.Option(None, help="Filter by year (e.g. 113)"),
):
    """
    Get results or reports (uses origin pattern).
    
    Implicit Logic:
    1. --meet [ID]: Fetches ALL events for that meet, saves to origin/, and combines to CSV.
    2. --meet [ID] --event [ID]: Fetches ONLY that specific event.
    """
    _get_logic(meet_id, event_id, input_file, output_dir, origin_dir, save_html, html_file, debug, cache_dir, fixture_dir, year)


@app.command(name="program")
def program_command(
    meet_id: Optional[str] = typer.Argument(None, help="Meet ID (Activity_ID)"),
    output_dir: Path = typer.Option(Path("."), "--output-dir", "--output", "-o", help="Output directory"),
    year: Optional[int] = typer.Option(None, help="Filter by year (e.g. 115)"),
    cache_dir: Optional[Path] = typer.Option(None, help="Cache directory"),
):
    """
    Get program resource links (Staff List, Heat Sheet, Schedule, Stats).
    
    If no MEET_ID is provided, lists available meets with their IDs.
    If MEET_ID is provided, saves a text file with links to the resources.
    """
    handler = CTSAAPIHandler(
        year=year,
        cache_dir=str(cache_dir) if cache_dir else None,
    )
    
    if meet_id is None:
        try:
            with console.status(f"[bold green]Fetching available meets for programs..."):
                meets = handler.get_practice_meets()
        except Exception as e:
            console.print(f"[red]Error fetching meets: {e}[/red]")
            raise typer.Exit(code=1)

        if not meets:
            console.print("[yellow]No meets found.[/yellow]")
            return

        table = Table(title=f"CTSA Meets (for Programs)")
        table.add_column("ID", style="cyan", justify="right")
        table.add_column("Name", style="magenta")

        for meet in meets:
            table.add_row(meet.id, meet.name)

        console.print(table)
        return

    # Download mode
    try:
        rprint(f"[bold cyan]Fetching program links for meet {meet_id}...[/bold cyan]")
        output_file = handler.get_program_links(meet_id, output_dir)
        
        rprint(f"[green]Successfully saved program links to:[/green] {output_file}")
                
    except Exception as e:
        console.print(f"[red]Error fetching program links: {e}[/red]")
        raise typer.Exit(code=1)


@app.command(name="record")
def get_records(
    output_dir: Path = typer.Option(Path("."), "--output", "-o", help="Output directory"),
    meet: Optional[str] = typer.Option(None, "--meet", "-m", help="Specific Meet/Activity Name or ID (substring match allowed, default fetches all)"),
    year: Optional[int] = typer.Option(None, help="Filter by year (e.g. 115)"),
    cache_dir: Optional[Path] = typer.Option(None, help="Cache directory"),
    fixture_dir: Optional[Path] = typer.Option(None, help="Fixture directory"),
):
    """
    Get CTSA best records (National Records, Meet Records, etc.).
    
    If no Meet is provided, fetches all activities into separate CSV files.
    """
    handler = CTSAAPIHandler(
        year=year,
        cache_dir=str(cache_dir) if cache_dir else None,
        fixture_dir=str(fixture_dir) if fixture_dir else None,
    )
    
    try:
        with console.status("[bold green]Fetching available activities..."):
            activities = handler.get_best_record_activities()
    except Exception as e:
        console.print(f"[red]Error fetching activities: {e}[/red]")
        raise typer.Exit(code=1)

    if not activities:
        console.print("[yellow]No activities found.[/yellow]")
        return
        
    activities_to_fetch = {}
    if meet:
        if meet in activities:
            activities_to_fetch[meet] = activities[meet]
        else:
            found = False
            for k, v in activities.items():
                if k and meet.lower() in v.lower():
                    activities_to_fetch[k] = v
                    found = True
            
            if not found:
                available = ', '.join(f'{v}({k})' for k,v in activities.items() if k)
                console.print(f"[red]Meet '{meet}' not found. Available: {available}[/red]")
                return
    else:
        activities_to_fetch = {k: v for k, v in activities.items() if k} # Avoid empty key
        
    output_dir.mkdir(parents=True, exist_ok=True)
    
    for act_id, act_name in activities_to_fetch.items():
        rprint(f"\n[bold cyan]Processing Activity: {act_name} ({act_id})[/bold cyan]")
        
        try:
            level_info = handler.get_best_record_levels(act_id)
            levels = level_info["levels"]
            if not levels or sum(1 for k in levels.keys() if k) == 0:
                # No specific levels (e.g. National Records)
                levels = {"": "全國"} # Mock a single level to process
        except Exception as e:
            console.print(f"[red]Error fetching levels for {act_name}: {e}[/red]")
            continue
            
        all_dfs = []
        for level_id, level_name in levels.items():
            if not level_id and not level_name: 
                continue # Skip completely empty options if any
            if not level_name and level_id == "":
                level_name = "全國"
                
            rprint(f"  Fetching Level: {level_name}...")
            
            sexes_to_query = [("1", "男"), ("2", "女")] if level_info["has_gender_select"] else [(None, None)]
            
            for sex_id, sex_name in sexes_to_query:
                try:
                    df = handler.get_best_record_table(
                        base_form=level_info["base_form"],
                        activity_id=act_id,
                        activity_name=act_name,
                        level_select_name=level_info["level_select_name"],
                        level_id=level_id,
                        level_name=level_name,
                        has_gender_select=level_info["has_gender_select"],
                        sex_id=sex_id
                    )
                    if not df.empty:
                        # Append proper gender identifier to level name in output if applicable
                        if sex_name:
                            df["級別"] = df["級別"].astype(str) + f"({sex_name})"
                        all_dfs.append(df)
                except Exception as e:
                    sex_label = sex_name or level_name
                    console.print(f"    [red]Error fetching records for {sex_label}: {e}[/red]")
                    
        if all_dfs:
            final_df = pd.concat(all_dfs, ignore_index=True)
            safe_name = _safe_filename(act_name)
            out_file = safe_output_path(output_dir, f"{safe_name}.csv", fallback="ctsa_record.csv")
            safe_to_csv(final_df, out_file, index=False, encoding="utf-8")
            rprint(f"[green]Saved {len(final_df)} records to:[/green] {out_file}")
            _print_results_table(final_df.head(5))
        else:
            rprint(f"[yellow]No records found for {act_name}[/yellow]")


@app.command(name="team")
def get_team_results(
    meet: Optional[str] = typer.Option(None, "--meet", "-m", help="Specific Meet/Activity Name or ID (substring match allowed)"),
    team: Optional[str] = typer.Option(None, "--team", "-t", help="Team name substring to search for"),
    name: Optional[str] = typer.Option(None, "--name", "-n", help="Athlete name substring to search for"),
    output_dir: Path = typer.Option(Path("."), "--output-dir", "--output", "-o", help="Output directory"),
    max_pages: Optional[int] = typer.Option(None, "--max-pages", help="Max pages to fetch"),
    year: Optional[int] = typer.Option(None, help="Filter by year (e.g. 114)"),
    cache_dir: Optional[Path] = typer.Option(None, help="Cache directory"),
    fixture_dir: Optional[Path] = typer.Option(None, help="Fixture directory"),
):
    """
    Get CTSA team results.
    """
    handler = CTSAAPIHandler(
        game_data_url=ctsa_game_data_url(year=year),
        cache_dir=str(cache_dir) if cache_dir else None,
        fixture_dir=str(fixture_dir) if fixture_dir else None,
    )

    try:
        with console.status(f"[bold green]Fetching available meets for team inquiry..."):
            meets = handler.get_meets()
    except Exception as e:
        console.print(f"[red]Error fetching meets: {e}[/red]")
        raise typer.Exit(code=1)

    if not meets:
        console.print("[yellow]No meets found.[/yellow]")
        return
        
    if not meet:
        # list all meets
        table = Table(title=f"CTSA Meets (for Team Inquiries)")
        table.add_column("ID", style="cyan", justify="right")
        table.add_column("Name", style="magenta")
        for m in meets:
            table.add_row(m.id, m.name)
        console.print(table)
        return

    # find meeting id
    target_meet = None
    if any(m.id == meet for m in meets):
        target_meet = next(m for m in meets if m.id == meet)
    else:
        candidates = [m for m in meets if meet.lower() in m.name.lower()]
        if not candidates:
            available = ', '.join(f'{m.name}({m.id})' for m in meets)
            console.print(f"[red]Meet '{meet}' not found. Available: {available}[/red]")
            raise typer.Exit(code=1)
        target_meet = candidates[0]
        
    rprint(f"\n[bold cyan]Processing Team Results for: {target_meet.name} ({target_meet.id})[/bold cyan]")
    
    try:
        with console.status("[bold green]Fetching options..."):
            viewstate_info = handler.get_team_inquiry_viewstate(target_meet.id)
    except Exception as e:
        console.print(f"[red]Error fetching viewstate for {target_meet.name}: {e}[/red]")
        raise typer.Exit(code=1)
        
    form_data = viewstate_info["form_data"]
    options_map = viewstate_info["options_map"]
    
    # apply filters
    if team:
        team_dd_name = "ctl00$ContentPlaceHolder1$DD_Parent_Unit_Name"
        team_opts = options_map.get(team_dd_name, {})
        # try exact match or substring
        matched_val = ""
        matched_team = team
        for k, v in team_opts.items():
            if k == team or (k != "請選擇" and team.lower() in k.lower()):
                matched_val = v
                matched_team = k
                break
                
        if not matched_val:
            console.print(f"[red]Team '{team}' not found in available options for this meet.[/red]")
            raise typer.Exit(code=1)
            
        form_data[team_dd_name] = matched_val
        rprint(f"  [cyan]Matched Team:[/cyan] {matched_team}")
        
    if name:
        form_data["ctl00$ContentPlaceHolder1$TB_Search_Str"] = name
        rprint(f"  [cyan]Name Filter:[/cyan] {name}")
        
    try:
        with console.status("[bold green]Executing inquiry..."):
            df = handler.post_team_inquiry_results(viewstate_info["url"], form_data, max_pages=max_pages)
    except Exception as e:
        console.print(f"[red]Error fetching results for {target_meet.name}: {e}[/red]")
        raise typer.Exit(code=1)
        
    if df.empty:
        rprint("[yellow]No results found or published yet.[/yellow]")
        return
        
    std_df = ctsa_team_results_to_standard_schema(df, meet_name=target_meet.name)

    safe_name = _safe_filename(target_meet.name)
    suffix = ""
    if team: suffix += f"_{_safe_filename(team)}"
    if name: suffix += f"_{_safe_filename(name)}"
    
    output_dir.mkdir(parents=True, exist_ok=True)
    out_file = safe_output_path(output_dir, f"{safe_name}{suffix}.csv", fallback="ctsa_team.csv")
    safe_to_csv(std_df, out_file, index=False, encoding="utf-8-sig")
    
    rprint(f"[green]Saved {len(std_df)} records to:[/green] {out_file}")
    
    out_table = Table(title=f"Team Results Preview (Top 10)")
    cols = ["名次", "姓名", "項目", "單位名稱", "比賽成績", "賽制", "備註"]
    for c in cols:
        if c in std_df.columns:
            out_table.add_column(c)
            
    for _, row in std_df.head(10).iterrows():
        out_table.add_row(*[str(row.get(c, "")) for c in cols if c in std_df.columns])
        
    console.print(out_table)
