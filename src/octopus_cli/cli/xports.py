import typer
from rich.console import Console
from rich.table import Table
from octopus_cli.crawler.xports import XportsCrawler
from octopus_cli.crawler.time import df_standardize_time_record
from octopus_cli.tool.schema import standardize_result_df

app = typer.Typer()
console = Console()

@app.command()
def get(
    spreadsheet_id: str = typer.Option(..., prompt=True, help="The Google Sheet ID to crawl"),
    output: str = typer.Option("xports_results.csv", help="Output CSV filename")
):
    """
    Crawl XPORTS results from Google Sheet and save to CSV.
    """
    console.print(f"[bold green]Starting crawl for spreadsheet: {spreadsheet_id}[/bold green]")
    
    crawler = XportsCrawler(spreadsheet_id=spreadsheet_id)
    
    try:
        df = crawler.run()
        if df.empty:
            console.print("[yellow]No records found.[/yellow]")
            return
            
        console.print(f"Extracted [bold]{len(df)}[/bold] records.")
        
        # Standardize Time
        if 'result_time' in df.columns:
            df = df_standardize_time_record(df, column_name='result_time')
            
        # Refinement: Export Event Metadata (Do this BEFORE modifying df for main output)
        event_cols = ["event_id", "age_group", "event_name", "record_info"]
        avail_event_cols = [c for c in event_cols if c in df.columns]
        
        if avail_event_cols:
            events_df = df[avail_event_cols].drop_duplicates()
            # Determine filename: insert _events before extension
            if output.lower().endswith(".csv"):
                events_output = output[:-4] + "_events.csv"
            else:
                events_output = output + "_events.csv"
                
            events_df.to_csv(events_output, index=False, encoding="utf_8_sig")
            console.print(f"[bold green]Saved event metadata to {events_output}[/bold green]")

        # Main Output: [名次,歲級,項目,姓名,單位名稱,比賽成績,備註]
        # Mapping:
        # rank -> 名次 (Value converted from "第一名" to "1")
        # age_group -> 歲級
        # event_name -> 項目 (Renamed from 項次)
        # swimmer_name -> 姓名
        # team_name -> 單位名稱
        # result_time -> 比賽成績
        # note -> 備註
        
        col_map = {
            "rank": "名次",
            "age_group": "歲級",
            "event_name": "項目",
            "swimmer_name": "姓名",
            "team_name": "單位名稱",
            "result_time": "比賽成績",
            "note": "備註",
        }

        out_df = standardize_result_df(
            df.rename(columns=col_map),
            normalize_time=False,
        )

        out_df.to_csv(output, index=False, encoding="utf_8_sig")
        console.print(f"[bold green]Saved results to {output}[/bold green]")
        
    except Exception as e:
        console.print(f"[bold red]Error:[/bold red] {e}")
