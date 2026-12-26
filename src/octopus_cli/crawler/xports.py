import re
import csv
import logging
from typing import List, Dict, Optional
import requests
import pandas as pd
from io import StringIO
from dataclasses import dataclass

from octopus_cli.tool.url_safety import validate_identifier

logger = logging.getLogger(__name__)

@dataclass
class XportsResult:
    event_id: str
    event_name: str
    age_group: str
    record_info: str
    swimmer_name: str
    team_name: str
    swim_style: str
    result_time: str
    rank: str
    note: str = ""

class XportsCrawler:
    BASE_URL = "https://docs.google.com/spreadsheets/d/{spreadsheet_id}/edit"
    EXPORT_URL = "https://docs.google.com/spreadsheets/d/{spreadsheet_id}/export?format=csv&gid={gid}"
    
    # Matches: "gid":"12345" ... "name":"Sheet1"
    # Note: The order in bootstrapData can vary, but usually name comes before or after gid nearby. 
    # A more robust regex might be needed or parsing the JSON data structure directly if possible.
    # For now, we'll try a regex that captures the array elements in bootstrapData.
    
    def __init__(self, spreadsheet_id: str, timeout: int = 30):
        self.spreadsheet_id = validate_identifier(
            spreadsheet_id,
            pattern=r"[A-Za-z0-9_-]+",
            name="spreadsheet_id",
        )
        self.timeout = timeout
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.114 Safari/537.36"
        })

    def fetch_sheets_info(self) -> List[Dict[str, str]]:
        """
        Fetches the main HTML and extracts sheet names and GIDs.
        Returns a list of dicts: [{'name': '...', 'gid': '...'}, ...]
        """
        url = self.BASE_URL.format(spreadsheet_id=self.spreadsheet_id)
        logger.info(f"Fetching Google Sheet metadata from {url}")
        
        response = self.session.get(url, timeout=self.timeout)
        response.raise_for_status()
        html = response.text

        # Extracting the bootstrap data which contains the sheet info
        # This is a bit hacky but standard for scraping public GSheets without API Key
        # We look for the JSON object that holds the sheet names and IDs
        
        sheets = []
        
        # Strategy:
        # 1. Extract Sheet Names from UI elements (docs-sheet-tab-caption). These appear in display order.
        # 2. Extract GIDs from bootstrapData. These appear in definition order, which usually matches display order.
        # 3. Zip them together.
        
        # 1. UI Names
        ui_name_matches = re.findall(r'docs-sheet-tab-caption[^>]*>([^<]+)</div>', html)
        logger.info(f"Found {len(ui_name_matches)} sheet names in UI.")
        
        # 2. GIDs from bootstrapData
        # Capture all GID-like strings in the order they appear in the data blob
        gid_matches = re.findall(r'\[\d+,\d+,\\\"(\d{8,})\\\"', html)
        
        # Filter duplicates but maintain order (using dict fromkeys trick or ordering set)
        ordered_gids = []
        seen = set()
        for gid in gid_matches:
            if gid not in seen:
                ordered_gids.append(gid)
                seen.add(gid)
        logger.info(f"Found {len(ordered_gids)} unique GIDs in bootstrap data.")
        
        # 3. Zip
        if len(ui_name_matches) == len(ordered_gids):
            for name, gid in zip(ui_name_matches, ordered_gids):
                 sheets.append({'name': name, 'gid': gid})
        else:
            logger.warning(f"Mismatch in sheet count: Names={len(ui_name_matches)}, GIDs={len(ordered_gids)}. Fallback to partial or alignment.")
            for name, gid in zip(ui_name_matches, ordered_gids):
                 sheets.append({'name': name, 'gid': gid})

        if not sheets:
            logger.warning("No sheets found in spreadsheet HTML.")
        
        logger.info(f"Found {len(sheets)} sheets: {[s['name'] for s in sheets]}")
        return sheets

    def download_csv(self, gid: str) -> str:
        """Downloads the CSV content for a specific GID."""
        safe_gid = validate_identifier(gid, pattern=r"\d+", name="gid")
        url = self.EXPORT_URL.format(spreadsheet_id=self.spreadsheet_id, gid=safe_gid)
        response = self.session.get(url, timeout=self.timeout)
        response.raise_for_status()
        return response.content.decode('utf-8')

    def parse_csv_content(self, csv_content: str, sheet_name: str) -> List[XportsResult]:
        """
        Parses the multi-table CSV content.
        
        Structure:
        Row X: "第N項 EventName RecordInfo" (Section Header)
        Row X+1: "Name", "Unit", "Event", ... (Headers)
        Row X+2...: Data
        ...
        Row Y: "第M項 ..."
        """
        results = []
        reader = csv.reader(StringIO(csv_content))
        rows = list(reader)
        
        current_event_info = None
        current_headers = None
        
        # Helper to detect section header
        # Pattern: Starts with "第" and contains "項" and usually "組" or event name.
        # Example: "第2項 學齡前男子組25公尺蝶式 大會紀錄: 23.58"
        
        # State: 0=Scanning, 1=ExpectHeader, 2=ReadingData
        state = 0
        
        for row in rows:
            if not row:
                continue
                
            first_cell = row[0].strip()
            
            # Check for Section Header
            if first_cell.startswith("第") and "項" in first_cell:
                # Parse Section Header
                # Expected format: "第{id}項 {EverythingElse}"
                # We can try to regex extract: "第(\d+)項\s*(.*)" (Allow optional space)
                match = re.match(r'第(\d+)項\s*(.*)', first_cell)
                if match:
                    event_id = f"第{match.group(1)}項"
                    rest = match.group(2)
                    
                    # Try to separate Record info if present
                    # "學齡前男子組25公尺蝶式 大會紀錄: 23.58"
                    record_split = rest.split("大會紀錄:")
                    event_name = record_split[0].strip()
                    record_info = f"大會紀錄:{record_split[1].strip()}" if len(record_split) > 1 else ""
                    
                    # Refine event_name to extract Age Group vs Item if possible, 
                    # but for now, we treat string as event_name + age_group combined unless we parse further.
                    # The spec says: "low grade boys 25m fly".
                    # Let's just keep the full string as event_name for safety, or try to split.
                    # In common columns, there is a "歲級" (Age Group) column, so we rely on that for precise grouping.
                    # We just use this for "Event Title".
                    
                    current_event_info = {
                        'id': event_id,
                        'name': event_name,
                        'record': record_info
                    }
                    state = 1 # Expect headers next
                    continue
            
            if state == 1:
                # This row should be headers
                # Clean headers: remove spaces
                current_headers = [h.strip() for h in row]
                state = 2
                continue
                
            if state == 2:
                # Reading Data
                # If we encounter a new Section Header (caught by the first if), we switch.
                # But inside the loop, we are here.
                
                # Check if it mimics a header or empty or just short
                if len(row) < 2:
                    continue
                    
                # Map row to headers
                row_dict = {}
                for i, cell in enumerate(row):
                    if i < len(current_headers):
                        header = current_headers[i]
                        # Handling Relay Empty Header for Team Name
                        if header == "" and i == 1:
                            header = "RELAY_TEAM"
                        row_dict[header] = cell.strip()
                
                # Extract fields based on expected headers
                # Individual Schema: 姓名, 單位, 項目, 歲級, 比賽成績, 名次, 備註
                # Relay Schema: 單位, (empty), 項目, ... (where 單位=Names, empty=Team)
                
                is_relay = "接力" in current_event_info['name'] or "接力" in sheet_name
                
                name = ""
                team = ""
                
                name = ""
                team = ""
                
                if '姓名' in row_dict:
                     name = row_dict['姓名']
                     team = row_dict.get('單位', '')
                elif is_relay:
                     # Heuristic for relay: Col 1 (header '單位') is Names, Col 2 (header empty) is Team
                     # Or check if '單位' is present
                     if '單位' in row_dict:
                         name = row_dict['單位'] # In relay CSV, '單位' column actually holds names
                     if 'RELAY_TEAM' in row_dict:
                         team = row_dict['RELAY_TEAM']
                     elif len(row) > 1:
                         # Fallback by index if dictionary logic failed
                         team = row[1].strip()
                
                if not name:
                    continue # Skip empty names

                # Rank Conversion
                raw_rank = row_dict.get('名次', '')
                clean_rank = raw_rank
                if isinstance(raw_rank, str):
                    cn_map = {
                        "第一名": "1", "第二名": "2", "第三名": "3", "第四名": "4", "第五名": "5",
                        "第六名": "6", "第七名": "7", "第八名": "8", "第九名": "9", "第十名": "10"
                    }
                    clean_rank = cn_map.get(raw_rank.strip(), raw_rank)
                    
                result = XportsResult(
                    event_id=current_event_info['id'],
                    event_name=row_dict.get('項目', current_event_info['name']),
                    age_group=row_dict.get('歲級', ''),
                    record_info=current_event_info['record'],
                    swimmer_name=name,
                    team_name=team,
                    swim_style=sheet_name,
                    result_time=row_dict.get('比賽成績', ''),
                    rank=clean_rank,
                    note=row_dict.get('備註', '')
                )
                results.append(result)
        
        return results

    def run(self) -> pd.DataFrame:
        sheets = self.fetch_sheets_info()
        all_results = []
        
        for sheet in sheets:
            logger.info(f"Processing sheet: {sheet['name']}")
            try:
                csv_content = self.download_csv(sheet['gid'])
                results = self.parse_csv_content(csv_content, sheet['name'])
                all_results.extend(results)
                logger.info(f"  Extracted {len(results)} records.")
            except Exception as e:
                logger.error(f"Failed to process sheet {sheet['name']}: {e}")
        
        # Convert to DataFrame
        df = pd.DataFrame([vars(r) for r in all_results])
        return df

