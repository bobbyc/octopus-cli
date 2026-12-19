import pandas as pd
import re

from bs4 import BeautifulSoup
from io import StringIO
import requests
from typing import List, Dict, Optional
import sys
from pathlib import Path
from octopus_cli.crawler.time import df_standardize_time_record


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

    # convert time string to "HH:MM:SS.ss" format
    df_merge = df_standardize_time_record(df_merge, "比賽成績")
    df_merge["姓名"] = df_merge.apply(lambda x: x["備註"] if "接力" in x["項目"] else x["姓名"], axis=1)
    df_merge["比賽成績"] = df_merge["比賽成績"].apply(lambda x: "" if x == "00:00.00" else x)

    # reorder columns
    df_merge = df_merge[["名次", "歲級", "項目", "姓名", "單位名稱", "比賽成績", "備註"]]
    return df_merge


class TpesaPdfCrawler:
    BASE_URL = "https://tpesa.org.tw/new/"

    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.114 Safari/537.36"
        })

    def fetch_results_page(self) -> str:
        """Fetch the main page content."""
        response = self.session.get(self.BASE_URL)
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
                url = match.group(1)
                links.append({
                    "title": text,
                    "url": url
                })

        # Strategy 2: Find 'a' tags (fallback or for other docs)
        for a in soup.find_all('a', href=True):
            text = a.get_text(strip=True)
            href = a['href']
            
            if ("成績" in text or "紀錄" in text) and href not in ['#', '/']:
                links.append({
                    "title": text,
                    "url": href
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
        """Download a file from URL to local path."""
        # Handle Google Drive links specifically if needed, 
        # but for now we try a direct GET. 
        # Often Drive links need 'drive.google.com/uc?export=download&id=...'
        
        if "drive.google.com" in url and "/view" in url:
            # Convert view link to download link if possible
            # e.g., https://drive.google.com/file/d/FILE_ID/view?usp=sharing
            # -> https://drive.google.com/uc?export=download&id=FILE_ID
            file_id_match = re.search(r'/d/([^/]+)', url)
            if file_id_match:
                file_id = file_id_match.group(1)
                url = f"https://drive.google.com/uc?export=download&id={file_id}"

        response = self.session.get(url, stream=True)
        response.raise_for_status()
        
        with open(output_path, 'wb') as f:
            for chunk in response.iter_content(chunk_size=8192):
                f.write(chunk)
