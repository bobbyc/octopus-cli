import pdfplumber
import pandas as pd
from pathlib import Path
from typing import List, Optional
import re

def parse_page_selection(pages_str: Optional[str], total_pages: int) -> List[int]:
    """Parse page specification like '1-2', '1,3,5', '2-' into 0-based page indices."""
    if not pages_str:
        return list(range(total_pages))
    indices = set()
    for part in pages_str.split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            start_s, end_s = part.split("-", 1)
            start = int(start_s) if start_s.strip().isdigit() else 1
            end = int(end_s) if end_s.strip().isdigit() else total_pages
            for p in range(start, end + 1):
                if 1 <= p <= total_pages:
                    indices.add(p - 1)
        elif part.isdigit():
            p = int(part)
            if 1 <= p <= total_pages:
                indices.add(p - 1)
    return sorted(list(indices))

class BasePdfConverter:
    """Base class for extracting tables from PDFs."""
    def __init__(self, pdf_path: Path):
        self.pdf_path = pdf_path

    def _extract_raw_rows(
        self, clean_newlines: bool = False, page_indices: Optional[List[int]] = None
    ) -> List[List[str]]:
        """Extract raw table rows from the PDF."""
        all_rows = []
        with pdfplumber.open(self.pdf_path) as pdf:
            pages_to_read = [pdf.pages[i] for i in page_indices] if page_indices is not None else pdf.pages
            for page in pages_to_read:
                tables = page.extract_tables()
                for table in tables:
                    if not table:
                        continue
                    for row in table:
                        if not any(row):
                            continue
                        if clean_newlines:
                            clean_row = [cell.strip().replace("\n", "") if cell else "" for cell in row]
                        else:
                            clean_row = [cell.strip() if cell else "" for cell in row]
                        all_rows.append(clean_row)
        return all_rows

class TpesaPdfConverter(BasePdfConverter):
    """Extract results out of TPESA CSV formats with auto-detection for heatsheets."""
    def extract(self) -> pd.DataFrame:
        """Extract events and results from the PDF."""
        with pdfplumber.open(self.pdf_path) as pdf:
            first_page_text = pdf.pages[0].extract_text() if len(pdf.pages) > 0 else ""

        if ("報名成績" in first_page_text or "水道" in first_page_text) and "名次" not in first_page_text:
            converter = TpesaHeatsheetConverter(self.pdf_path)
            return converter.extract()

        all_rows = self._extract_raw_rows(clean_newlines=False)
        
        # Convert to DataFrame
        if not all_rows:
            return pd.DataFrame()
            
        # Heuristic: Find the header row
        # We look for a row containing "名次" directly
        header_idx = -1
        for idx, row in enumerate(all_rows):
            if "名次" in row:
                header_idx = idx
                break
        
        if header_idx != -1:
            header = all_rows[header_idx]
            raw_data = all_rows[header_idx+1:]
        else:
            header = all_rows[0] if all_rows else []
            raw_data = all_rows[1:] if len(all_rows) > 1 else []

        # Filter logic:
        # 1. Remove rows starting with "第" (e.g. "第 1 項...")
        # 2. Remove rows that are identical to header
        # 3. Keep rows that look like data
        
        clean_data = []
        for row in raw_data:
            if not row:
                continue
            
            # Check first column for "第"
            if row[0].startswith("第") and "項" in row[0]:
                continue
                
            # Check for repeated header
            if row == header:
                continue
                
            clean_data.append(row)

        df = pd.DataFrame(clean_data, columns=header)
        
        # Rename "項次" to "項目" if present
        if "項次" in df.columns:
            df.rename(columns={"項次": "項目"}, inplace=True)
            
        # Clean "姓名": replace full-width space with regular space
        if "姓名" in df.columns:
            df["姓名"] = df["姓名"].astype(str).str.replace("　", " ")

        # Validation: Ensure required columns exist
        required_cols = ["名次", "姓名", "單位名稱", "比賽成績"]
        missing_cols = [col for col in required_cols if col not in df.columns]
        if missing_cols and not df.empty:
            # Maybe the header detection was wrong or PDF format is different?
            # For now, just warn or print.
            print(f"Warning: Missing columns {missing_cols}")

        return df

    def to_csv(self, output_path: Path):
        """Save extracted data to CSV."""
        df = self.extract()
        df.to_csv(output_path, index=False, encoding="utf-8")


class TpesaHeatsheetConverter(BasePdfConverter):
    """Extract and format heatsheet data out of TPESA format."""
    def extract(self) -> pd.DataFrame:
        """Extract raw heatsheet tables from the PDF and format them into structured columns."""
        header_regex = re.compile(r"第\s*(\d+)\s*項\s+(.*?)(\d+公尺.*?接力?|混合式接力?|自由式接力?|\d+公尺.*?)\s+第\s*(\d+)/(\d+)\s*組")

        all_rows = self._extract_raw_rows(clean_newlines=True)

        structured_rows = []
        current_item = ""
        current_age = ""
        current_event = ""
        current_heat = ""
        total_heats = ""

        for row in all_rows:
            col0 = row[0]

            # Parse section headers
            if col0.startswith("第") and "項" in col0:
                m = header_regex.search(col0)
                if m:
                    current_item = m.group(1)
                    current_age = re.sub(r"\s+", "", m.group(2))
                    current_event = re.sub(r"\s+", "", m.group(3))
                    current_heat = m.group(4)
                    total_heats = m.group(5)
                else:
                    m2 = re.search(r"第\s*(\d+)\s*項\s+(.*?)\s+第\s*(\d+)/(\d+)\s*組", col0)
                    if m2:
                        current_item = m2.group(1)
                        rem = m2.group(2)
                        digit_match = re.search(r'\d+', rem)
                        if digit_match:
                            idx = digit_match.start()
                            current_age = re.sub(r"\s+", "", rem[:idx])
                            current_event = re.sub(r"\s+", "", rem[idx:])
                        else:
                            current_age = re.sub(r"\s+", "", rem)
                            current_event = ""
                        current_heat = m2.group(3)
                        total_heats = m2.group(4)
                continue

            # Skip inner table header rows
            if "檢錄" in col0 or (len(row) > 1 and "水道" in row[1]):
                continue

            # Parse valid swimmer row (filter empty lanes where both name and team are blank)
            if len(row) > 3 and row[1].isdigit():
                lane = row[1]
                name = row[2]
                team = row[3]
                reg_score = row[4] if len(row) > 4 else ""
                score = row[5] if len(row) > 5 else ""
                note = row[6] if len(row) > 6 else ""

                if not name.strip() and not team.strip():
                    continue

                structured_rows.append([
                    current_item, current_age, current_event,
                    current_heat, total_heats, lane, name, team, reg_score, score, note
                ])

        output_header = ["項次", "歲級", "項目", "組次", "組數", "水道", "姓名", "單位名稱", "報名成績", "比賽成績", "備註"]
        if not structured_rows:
            return pd.DataFrame(columns=output_header)

        return pd.DataFrame(structured_rows, columns=output_header)

    def to_csv(self, output_path: Path):
        """Save extracted heatsheet data to CSV."""
        df = self.extract()
        df.to_csv(output_path, index=False, encoding="utf-8")


class LionHeatsheetConverter(BasePdfConverter):
    """Extract and format heatsheet data out of Lion Cup (幼獅盃) PDF format."""
    def extract(self) -> pd.DataFrame:
        """Extract raw heatsheet tables from the PDF and format them into structured columns."""
        header_regex = re.compile(
            r"第\s*(\d+)\s*項"
            r"(?:\s*[\(（][^()（）]*?合併[^()（）]*?[\)）])?"
            r"\s*(\d+(?:-\d+)?歲(?:以上)?\s*[\u4e00-\u9fa5、]+組)"
            r"\s*(\d+公尺(?:\s*(?:蝶式|仰式|蛙式|捷式|自由式|混合式|接力|混合式接力|自由式接力))?)"
            r"(?:\s*第\s*(\d+)\s*/\s*(\d+)\s*組)?"
        )

        all_rows = self._extract_raw_rows(clean_newlines=True)

        structured_rows = []
        current_item = ""
        current_age = ""
        current_event = ""
        current_heat = ""
        total_heats = ""

        for row in all_rows:
            col0 = row[0]

            # Parse section headers
            if col0.startswith("第") and "項" in col0:
                m = header_regex.search(col0)
                if m:
                    current_item, current_age, current_event, current_heat, total_heats = m.groups()
                    current_age = re.sub(r"\s+", "", current_age)
                    current_event = re.sub(r"\s+", "", current_event)
                    if current_event == "100公尺":
                        current_event = "100公尺捷式"
                    current_heat = current_heat or ""
                    total_heats = total_heats or ""
                else:
                    # Fallback pattern
                    m2 = re.search(r"第\s*(\d+)\s*項.*第\s*(\d+)/(\d+)\s*組", col0)
                    if m2:
                        current_item = m2.group(1)
                        current_heat = m2.group(2)
                        total_heats = m2.group(3)
                continue

            # Skip inner table header rows
            if "檢錄" in col0 or (len(row) > 1 and "水道" in row[1]):
                continue

            # Parse valid swimmer row (filter empty lanes where both name and team are blank)
            if len(row) > 3 and row[1].isdigit():
                lane = row[1]
                name = row[2]
                team = row[3]
                reg_score = row[4] if len(row) > 4 else ""
                score = row[5] if len(row) > 5 else ""
                note = row[6] if len(row) > 6 else ""

                if not name.strip() and not team.strip():
                    continue

                structured_rows.append([
                    current_item, current_age, current_event,
                    current_heat, total_heats, lane, name, team, reg_score, score, note
                ])

        output_header = ["項次", "歲級", "項目", "組次", "組數", "水道", "姓名", "單位名稱", "報名成績", "比賽成績", "備註"]
        if not structured_rows:
            return pd.DataFrame(columns=output_header)

        return pd.DataFrame(structured_rows, columns=output_header)

    def to_csv(self, output_path: Path):
        """Save extracted heatsheet data to CSV."""
        df = self.extract()
        df.to_csv(output_path, index=False, encoding="utf-8")


class LionPdfConverter(TpesaPdfConverter):
    """Extract results out of Lion Cup PDF format with auto-detection for heatsheets."""
    def extract(self) -> pd.DataFrame:
        # Auto-detect if this PDF is a heatsheet rather than a results sheet
        with pdfplumber.open(self.pdf_path) as pdf:
            first_page_text = pdf.pages[0].extract_text() if len(pdf.pages) > 0 else ""

        if ("報名成績" in first_page_text or "水道" in first_page_text) and "名次" not in first_page_text:
            # It is a heatsheet, delegate to LionHeatsheetConverter
            converter = LionHeatsheetConverter(self.pdf_path)
            return converter.extract()

        return super().extract()


