import typer
import pandas as pd
from typing import Optional
from pathlib import Path
from octopus_cli.crawler.tycs import TycsAPIHandler, tycs_convert_to_standard_schema

app = typer.Typer()

TYCS_YEAR_MAP = {
    "115": "1150129mds",
    "114": "1140103mds",
    "113": "1130126mds",
    "112": "1120209mds",
    "111": "1110217mds"
}

@app.command()
def get(
    year: str = typer.Option("115", help="Competition year (e.g. 115)"),
    competition_id: Optional[str] = typer.Option(None, help="Competition ID (optional if year is known)"),
    output: Optional[Path] = typer.Option(None, help="Output CSV file path"),
    group_filter: Optional[str] = typer.Option(None, help="Filter by group name (partial match)")
):
    """
    Collect swimming results for Taoyuan City Sports.
    """
    if not competition_id:
        if year in TYCS_YEAR_MAP:
             competition_id = TYCS_YEAR_MAP[year]
        else:
            print(f"Error: Unknown competition ID for year {year}. Please specify --competition-id.")
            raise typer.Exit(code=1)
            
    crawler = TycsAPIHandler(year=year, competition_id=competition_id)
    
    print(f"Fetching groups for {year}/{competition_id}...")
    groups = crawler.get_groups()
    
    if group_filter:
        groups = [g for g in groups if group_filter in g.name]
        
    if not groups:
        print("No groups found.")
        return

    print(f"Found {len(groups)} groups.")
    all_dfs = []
    
    for group in groups:
        print(f"Processing Group: {group.name}...")
        events = crawler.get_events(group)
        print(f"  Found {len(events)} events.")
        
        with typer.progressbar(events, label=f"  Fetching {group.name}") as progress:
            for event in progress:
                # Add a small delay if needed to avoid DOS, but usually sequential is slow enough
                df = crawler.get_results(event)
                if df is not None and not df.empty:
                    # Provide a default competition name, user can rename later
                    # "115" usually implies specific year event
                    comp_name = f"桃園市{year}中小運"
                    std_df = tycs_convert_to_standard_schema(df, event, group, competition_name=comp_name)
                    all_dfs.append(std_df)
    
    if all_dfs:
        final_df = pd.concat(all_dfs, ignore_index=True)
        if not output:
             output = Path(f"tycs_{year}_{competition_id}.csv")
        
        final_df.to_csv(output, index=False, encoding="utf-8-sig")
        print(f"Saved {len(final_df)} records to {output}")
    else:
        print("No results found.")
