import re
import requests
import logging
from typing import List, Dict, Optional
from pathlib import Path

logger = logging.getLogger(__name__)

class ZmaxDriveCrawler:
    """
    Crawler for ZMAX Google Drive folder.
    This relies on scraping the public Drive folder interface, which is brittle.
    """
    # ZMAX Public Folder ID from spec
    FOLDER_ID = "1XgCEC46mqTEXf9sU0h4L-H_erh7A6c7U"
    BASE_URL = f"https://drive.google.com/drive/folders/{FOLDER_ID}"
    
    # Generic Google Drive Download URL
    DOWNLOAD_URL_TEMPLATE = "https://drive.google.com/uc?export=download&id={file_id}"

    def __init__(self, folder_id: Optional[str] = None):
        self.folder_id = folder_id or self.FOLDER_ID
        self.base_url = f"https://drive.google.com/drive/folders/{self.folder_id}"
        
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.114 Safari/537.36"
        })

    def fetch_file_list(self) -> List[Dict[str, str]]:
        """
        Fetch the list of files from the Drive folder.
        Returns [{'name': '...', 'id': '...'}, ...]
        """
        logger.info(f"Fetching Drive folder: {self.base_url}")
        response = self.session.get(self.base_url)
        response.raise_for_status()
        html = response.text
        
        # Unescape HTML entities (e.g. &quot; -> ")
        # Drive often escapes the JSON blob.
        html = html.replace("&quot;", '"').replace("\\u0026quot;", '"').replace("\\\"", '"')
        
        files = []
        
        # The structure observed:
        # [null,"FILE_ID"], ... ,["FILE_NAME",null,true]
        # We can try to split by the start of a file record pattern
        
        # Regex to find ID: `[null,"(ID)"]`
        # Regex to find Name: `["(Name.pdf)",null,true]`
        
        # Strategy: Find all file IDs, and for each, find the nearest name?
        # Since it's a list, they should be in sequence.
        
        # Let's try to capture chunks that start with an ID
        # Pattern: `\[null,"([a-zA-Z0-9_-]{25,})"\],.*?\["([^"]+\.pdf)",null,true\]`
        # We use non-greedy matching.
        
        # Note: The snippet showed `[null,"ID"],null,null,null,"application/pdf" ...`
        # and later `[[["Name",null,true]]`
        
        pattern = r'\[null,"([a-zA-Z0-9_-]{25,})"\],.*?\[\[\["([^"]+\.pdf)",null,true\]\]'
        
        matches = re.findall(pattern, html)
        
        for file_id, name in matches:
             files.append({'name': name, 'id': file_id})
        
        # Fallback: if the specific complex pattern fails, try simpler separated list
        if not files:
            logger.info("Complex regex failed, trying independent lists zip strategy")
            ids = re.findall(r'\[null,"([a-zA-Z0-9_-]{25,})"\]', html)
            names = re.findall(r'\["([^"]+\.pdf)",null,true\]', html)
            
            # Simple zip if lengths roughly match or we just take what we can
            # This is risky but "best effort"
            if ids and names:
                # We often have more name occurrences than IDs or vice versa
                # Let's just create a unique set and try to map?
                # Actually, blindly zipping is dangerous. 
                # Let's rely on the user providing ID if ls fails.
                pass

        # De-duplicate
        unique_files = []
        seen = set()
        for f in files:
            if f['id'] not in seen:
                unique_files.append(f)
                seen.add(f['id'])
        
        return unique_files

    def download_file(self, file_id: str, output_path: Path):
        """Download a file by ID."""
        url = self.DOWNLOAD_URL_TEMPLATE.format(file_id=file_id)
        
        # Drive large files need confirm token, but for small PDFs (<100MB) usually direct works or simple redirect.
        # We use a session.
        
        response = self.session.get(url, stream=True)
        response.raise_for_status()
        
        # Check for "virus scan warning" or intermediate page
        if "google.com/drive" in response.url and "confirm=" not in response.url:
            # We might have been redirected to a warning page?
            # Basic PDFs usually download directly.
            pass

        with open(output_path, 'wb') as f:
            for chunk in response.iter_content(chunk_size=8192):
                f.write(chunk)
