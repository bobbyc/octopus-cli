import pdfplumber
import pandas as pd
from pathlib import Path
import re
from typing import List
from octopus_cli.crawler.time import df_standardize_time_record

class ZmaxPdfConverter:
    """Converter for ZMAX competition result PDFs."""
    def __init__(self, pdf_path: Path):
        self.pdf_path = pdf_path

    def extract(self) -> pd.DataFrame:
        """Extract results from the PDF."""
        all_rows = []
        
        with pdfplumber.open(self.pdf_path) as pdf:
            for page in pdf.pages:
                tables = page.extract_tables()
                for table in tables:
                    if not table:
                        continue
                    
                    # Clean rows
                    for row in table:
                        if not any(row): 
                            continue
                        clean_row = [cell.strip().replace('\n', ' ') if cell else "" for cell in row]
                        
                        # Filtering Garbage Rows
                        row_text = "".join(clean_row)
                        
                        # Filter Championship Titles
                        if "錦標賽" in row_text:
                            continue
                            
                        # Filter Event IDs (e.g., N0.79)
                        # Check first non-empty cell usually
                        first_cell = next((c for c in clean_row if c), "").upper()
                        if first_cell.startswith("NO.") or first_cell.startswith("N0."):
                            continue
                            
                        # Filter Event Descriptions that might end up in CSV
                        # e.g., ",9-10歲男 50公尺自由式,,,,,"
                        if "歲" in row_text and "公尺" in row_text:
                            rank = clean_row[0]
                            # If rank is invalid/empty...
                            if not (rank.isdigit() or rank in ["棄權", "違規", "並列"]):
                                # Count non-empty cells.
                                # Event title rows usually have only 1 or 2 non-empty cells (the merged title).
                                # Valid empty-rank rows (e.g. just Name/Team/Event) should have more.
                                non_empty_count = sum(1 for c in clean_row if c)
                                if non_empty_count <= 4:
                                    continue
                            
                        # Filter Event Descriptions that might end up in CSV
                        # e.g., ",9-10歲男 50公尺自由式,,,,,"
                        if "歲" in row_text and "公尺" in row_text:
                            rank = clean_row[0]
                            # If rank is invalid/empty...
                            if not (rank.isdigit() or rank in ["棄權", "違規", "並列"]):
                                # Count non-empty cells.
                                # Event title rows usually have only 1 or 2 non-empty cells (the merged title).
                                # Valid empty-rank rows (e.g. just Name/Team/Event) should have more.
                                non_empty_count = sum(1 for c in clean_row if c)
                                if non_empty_count <= 4:
                                    continue

                        all_rows.append(clean_row)

        if not all_rows:
            return pd.DataFrame()

        # Schema Mapping
        # ZMAX PDF commonly has: 名次, 姓名, 單位, 組別, 競賽項目, 成績, 備註
        # We need to map to: 名次, 姓名, 單位名稱, 歲級, 項目, 比賽成績, 備註

        # Find header
        header_idx = -1
        # Look for a row that definitely looks like a header
        for idx, row in enumerate(all_rows):
            if "名次" in row and "姓名" in row:
                header_idx = idx
                break
        
        if header_idx == -1:
            # Fallback or empty
            return pd.DataFrame()

        header = all_rows[header_idx]
        data_rows = all_rows[header_idx+1:]
        
        clean_data = []
        for row in data_rows:
            # Skip if row is just a repeated header
            if row == header:
                continue
            # Skip empty or "Page x/y" rows if widely caught
            if not any(row):
                continue
            
            # Simple heuristic: A valid result row should have at least 5 columns 
            # (Rank, Name, Team, Group, Event, Time, Note) => usually 6-7 cols
            if len(row) < 5:
                continue
                
            clean_data.append(row)

        df = pd.DataFrame(clean_data, columns=header)
        
        # Bug fix: Sometimes "備註" duplicates "成績" (Time)
        if "成績" in df.columns and "備註" in df.columns:
            # If Content of Remark equals Content of Score, clear Remark
            # Use strict equality or contains? Strict seems safer if it's a full duplicate.
            mask = df["備註"] == df["成績"]
            df.loc[mask, "備註"] = ""
        
        # Rename columns to standard schema
        rename_map = {
            "單位": "單位名稱",
            "組別": "歲級",
            "競賽項目": "項目",
            "成績": "比賽成績",
            # "名次": "名次",
            # "姓名": "姓名",
            # "備註": "備註"
        }
        df.rename(columns=rename_map, inplace=True)
        
        # Ensure result specific columns exist
        expected_cols = ["名次", "姓名", "單位名稱", "歲級", "項目", "比賽成績", "備註"]
        for col in expected_cols:
            if col not in df.columns:
                df[col] = ""

        # Clean "姓名" (full-width spaces)
        if "姓名" in df.columns:
            df["姓名"] = df["姓名"].astype(str).str.replace("　", " ").str.strip()

        # Standardize time format
        if "比賽成績" in df.columns:
             df = df_standardize_time_record(df, "比賽成績")

        # Reorder
        df = df[expected_cols]
        return df

    def to_csv(self, output_path: Path):
        """Save extracted data to CSV."""
        df = self.extract()
        df.to_csv(output_path, index=False, encoding="utf-8")
