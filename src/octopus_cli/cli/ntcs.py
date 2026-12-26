import os
import typer
import pandas as pd
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn, TaskProgressColumn
from typing import Optional

from octopus_cli.crawler.ntcs import NTCSAPIHandler, ntcs_convert_to_standard_schema
from octopus_cli.tool.path_safety import safe_output_path
from octopus_cli.tool.schema import safe_to_csv

app = typer.Typer(help="New Taipei City Sports (NTCS) crawler commands")
console = Console()

@app.command("ls")
def list_competitions(
    years_back: int = typer.Option(10, help="Number of years to look back"),
):
    """
    List valid competition URLs. 
    Checks years in descending order starting from the current year.
    Stops searching when an invalid year is found.
    """
    from rich.table import Table
    from octopus_cli.crawler.time import get_current_roc_year

    current_roc = get_current_roc_year()
    # Assuming we might want to check next year too (e.g. at end of year for next year's meet)
    # But usually current year is the practical max. Let's start with current+1 just in case, or just current.
    # User requirement is 2026 -> 115. Let's start from current year.
    start_year = current_roc
    end_year = start_year - years_back

    table = Table(title="Available New Taipei City Sports Competitions")
    table.add_column("Year", style="cyan")
    table.add_column("URL", style="green")
    table.add_column("Status", style="bold")

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console
    ) as progress:
        task = progress.add_task("Checking years...", total=years_back)
        
        found_any = False
        # Check in reverse order (newest first)
        for year in range(start_year, end_year, -1):
            year_str = str(year)
            handler = NTCSAPIHandler(year=year_str)
            
            progress.update(task, description=f"Checking year {year}...")
            
            if handler.validate():
                status = "[green]Available[/green]"
                table.add_row(year_str, handler.base_url, status)
                found_any = True
                progress.advance(task)
            else:
                if found_any:
                    # We found a valid sequence, now we hit a gap/end.
                    progress.update(task, description=f"Year {year} not found. Stopping search.")
                    break
                else:
                    # We haven't found the latest year yet (maybe 115 is invalid but 114 is valid)
                    # Just skip this future/invalid year
                    progress.advance(task)
            
    console.print(table)


@app.command("get")
def get_results(
    year: str = typer.Option("114", help="Competition year (e.g. 114)"),
    output_dir: str = typer.Option(".", help="Output directory for CSV files"),
    cache_dir: Optional[str] = typer.Option(None, help="Cache directory for API responses"),
):
    """
    Fetch results for New Taipei City Sports competitions.
    
    Default year is 114 (corresponding to stutea114 URL).
    """
    handler = NTCSAPIHandler(year=year, cache_dir=cache_dir)
    competition_name = f"新北市{year}年小學運動會"
    
    console.print(f"[bold cyan]Target Competition:[/bold cyan] {competition_name}")
    console.print(f"[bold cyan]URL Base:[/bold cyan] {handler.base_url}")

    all_results = []
    groups = handler.get_groups()
    
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        TaskProgressColumn(),
        console=console
    ) as progress:
        
        main_task = progress.add_task("Processing Groups", total=len(groups))
        
        for group in groups:
            progress.update(main_task, description=f"Processing Group: {group}")
            
            # Fetch Events
            try:
                events = handler.get_events(group)
            except Exception as e:
                console.print(f"[red]Error fetching events for group {group}: {e}[/red]")
                progress.advance(main_task)
                continue
                
            if not events:
                console.print(f"[yellow]No events found for group {group}[/yellow]")
                progress.advance(main_task)
                continue
            
            # Fetch Results for associated events
            event_task = progress.add_task(f"Fetching Results for {group}", total=len(events))
            
            for event in events:
                try:
                    raw_df = handler.get_results(event.mitem)
                    if raw_df is not None and not raw_df.empty:
                        std_df = ntcs_convert_to_standard_schema(
                            raw_df, 
                            event, 
                            competition_name
                        )
                        all_results.append(std_df)
                except Exception as e:
                    # Log error but continue
                    # console.print(f"[red]Error fetching {event.name}: {e}[/red]")
                    pass
                
                progress.advance(event_task)
            
            progress.remove_task(event_task)
            progress.advance(main_task)

    if not all_results:
        console.print("[yellow]No results collected.[/yellow]")
        return

    # Combine and Save
    combined_df = pd.concat(all_results, ignore_index=True)
    os.makedirs(output_dir, exist_ok=True)
    output_filename = f"{competition_name}.csv"
    output_path = safe_output_path(output_dir, output_filename, fallback="ntcs_results.csv")
    
    safe_to_csv(combined_df, output_path, index=False, encoding="utf-8")
    console.print(f"\n[bold green]Successfully saved {len(combined_df)} rows to: {output_path}[/bold green]")
