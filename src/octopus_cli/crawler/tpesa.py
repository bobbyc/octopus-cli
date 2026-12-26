import pandas as pd
import re

from bs4 import BeautifulSoup
from io import StringIO
import requests
from typing import List, Dict, Optional
import sys
from pathlib import Path
from octopus_cli.crawler.time import df_standardize_time_record
from octopus_cli.tool.schema import standardize_result_df


def tpesa_parse_event_title(event_title):

    # parse the event title as "項次", "歲級", "項目", "組數"
    r"第 \d+ 項 (\d+.*[歲|級][男|女]子組).+[式|接力]"
    re_event = re.compile(r"第 (\d+) 項 (\d+.*[歲|級][男|女]子組)(.+[式|接力])")

    # return as turple
    if matches := re_event.match(event_title):
        return matches.group(1), matches.group(2), matches.group(3)

    return None, None, None


def tpesa_convert_tour_data(tour_csv):

    # Read the CSV file into a list of DataFrames
    with open(tour_csv, "r", encoding="utf-8") as f_tour:
        tour_data = f_tour.read()

    # Find all matches including the delimiter
    splitter_title = r"第 \d+ 項 \d+.*[歲|級][男|女]子組.+[式|接力][,]+"
    titles = []
    for line in tour_data.splitlines():
        if match := re.findall(splitter_title, line):
            titles.append(match)

    # Split the content by the delimiter
    tables = re.split(splitter_title, tour_data)
    tables = tables[1:]

    if len(tables) != len(titles):
        print(f"len(tables): {len(tables)}, len(titles): {len(titles)}")
        return []

    # Read each table into a DataFrame and store in a list
    df_merge = pd.DataFrame()
    for idx, table in enumerate(tables):
        df_event = pd.read_csv(StringIO(table), header=0, engine="python")

        e_title = titles[idx]
        e_idx, e_level, e_event = tpesa_parse_event_title(e_title[0])
        # print(f"event_name: {e_title}, event_idx: {e_idx}, gender: {e_level} event: {e_event}")

        # add event information to the table
        df_event["項次"] = int(e_idx)
        df_event["歲級"] = e_level
        df_event["項目"] = e_event

        # Concatenate the list of DataFrames into a single DataFrame
        df_merge = pd.concat([df_merge, df_event], ignore_index=True)

    df_merge["姓名"] = df_merge.apply(lambda x: x["備註"] if "接力" in x["項目"] else x["姓名"], axis=1)
    df_merge["比賽成績"] = df_merge["比賽成績"].apply(lambda x: "" if x == "00:00.00" else x)

    return standardize_result_df(df_merge, normalize_time=True)


import logging
from urllib.parse import urljoin, urlparse

from octopus_cli.tool.url_safety import validate_identifier, validate_url

logger = logging.getLogger(__name__)

TPESA_ALLOWED_HOSTS = (
    "tpesa.org.tw",
    "www.tpesa.org.tw",
    "drive.google.com",
    "docs.google.com",
    "drive.usercontent.google.com",
)
DEFAULT_MAX_PDF_BYTES = 50 * 1024 * 1024  # 50 MiB


class TpesaPdfCrawler:
    BASE_URL = "https://tpesa.org.tw/new/"

    def __init__(self, timeout: int = 30, max_pdf_bytes: int = DEFAULT_MAX_PDF_BYTES):
        self.timeout = timeout
        self.max_pdf_bytes = max_pdf_bytes
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.114 Safari/537.36"
        })

    def fetch_results_page(self) -> str:
        """Fetch the main page content."""
        response = self.session.get(self.BASE_URL, timeout=self.timeout)
        response.raise_for_status()
        response.encoding = 'utf-8'
        return response.text

    def get_pdf_links(self) -> List[Dict[str, str]]:
        """Parse the page to extract PDF links."""
        html = self.fetch_results_page()
        soup = BeautifulSoup(html, "html.parser")
        
        links = []
        
        # Strategy 1: Find buttons with onclick="window.open('...')"
        # Example: <button ... onclick="window.open('http://www.tpesa.org.tw/result/114年中正盃成績.pdf')">114年中正盃成績</button>
        for btn in soup.find_all('button', onclick=True):
            text = btn.get_text(strip=True)
            onclick_val = btn['onclick']
            
            # Simple regex to extract URL from window.open('URL')
            # Handles single or double quotes
            match = re.search(r"window\.open\(['\"]([^'\"]+)['\"]\)", onclick_val)
            if match and ("成績" in text or "紀錄" in text):
                url = urljoin(self.BASE_URL, match.group(1))
                try:
                    safe_url = validate_url(url, allowed_hosts=TPESA_ALLOWED_HOSTS, allowed_schemes=("https", "http"))
                except ValueError:
                    continue
                links.append({
                    "title": text,
                    "url": safe_url
                })

        # Strategy 2: Find 'a' tags (fallback or for other docs)
        for a in soup.find_all('a', href=True):
            text = a.get_text(strip=True)
            href = a['href']
            
            if ("成績" in text or "紀錄" in text) and href not in ['#', '/']:
                url = urljoin(self.BASE_URL, href)
                try:
                    safe_url = validate_url(url, allowed_hosts=TPESA_ALLOWED_HOSTS, allowed_schemes=("https", "http"))
                except ValueError:
                    continue
                links.append({
                    "title": text,
                    "url": safe_url
                })
        
        # Dedup by url
        unique_links = []
        seen_urls = set()
        for link in links:
            if link['url'] not in seen_urls:
                unique_links.append(link)
                seen_urls.add(link['url'])
                
        return unique_links

    def download_pdf(self, url: str, output_path: Path):
        """Download a PDF file from an allowed URL to local path with size and header checks."""
        safe_url = validate_url(url, allowed_hosts=TPESA_ALLOWED_HOSTS, allowed_schemes=("https", "http"))
        parsed = urlparse(safe_url)
        hostname = (parsed.hostname or "").lower()

        if hostname in {"drive.google.com", "docs.google.com"} and "/view" in parsed.path:
            file_id_match = re.search(r"/d/([^/]+)", parsed.path)
            if file_id_match:
                file_id = validate_identifier(file_id_match.group(1), pattern=r"[A-Za-z0-9_-]+", name="Google Drive file ID")
                safe_url = f"https://drive.google.com/uc?export=download&id={file_id}"
                parsed = urlparse(safe_url)

        if parsed.scheme == "http":
            logger.warning("Downloading TPESA PDF over plaintext HTTP: %s", safe_url)

        response = self.session.get(safe_url, stream=True, timeout=self.timeout)
        response.raise_for_status()

        total_bytes = 0
        header_checked = False
        output_file = Path(output_path)
        try:
            with open(output_file, "wb") as f:
                for chunk in response.iter_content(chunk_size=8192):
                    if not chunk:
                        continue
                    if not header_checked:
                        header_checked = True
                        if not chunk.lstrip().startswith(b"%PDF-"):
                            raise ValueError(f"Downloaded content from {safe_url!r} is not a valid PDF file")
                    total_bytes += len(chunk)
                    if total_bytes > self.max_pdf_bytes:
                        raise ValueError(f"Downloaded PDF exceeds maximum allowed size ({self.max_pdf_bytes} bytes)")
                    f.write(chunk)
            if not header_checked:
                raise ValueError(f"Downloaded empty response from {safe_url!r}")
        except Exception:
            if output_file.exists():
                output_file.unlink()
            raise
