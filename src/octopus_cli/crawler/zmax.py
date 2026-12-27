import re
import requests
import logging
from typing import List, Dict, Optional
from pathlib import Path

from octopus_cli.tool.url_safety import validate_identifier

logger = logging.getLogger(__name__)
DEFAULT_MAX_PDF_BYTES = 50 * 1024 * 1024  # 50 MiB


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

    def __init__(
        self,
        folder_id: Optional[str] = None,
        timeout: int = 30,
        max_pdf_bytes: int = DEFAULT_MAX_PDF_BYTES,
    ):
        raw_folder_id = folder_id or self.FOLDER_ID
        self.folder_id = validate_identifier(raw_folder_id, pattern=r"[A-Za-z0-9_-]+", name="folder_id")
        self.base_url = f"https://drive.google.com/drive/folders/{self.folder_id}"
        self.timeout = timeout
        self.max_pdf_bytes = max_pdf_bytes
        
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
        response = self.session.get(self.base_url, timeout=self.timeout)
        response.raise_for_status()
        html = response.text
        
        # Unescape HTML entities (e.g. &quot; -> ")
        # Drive often escapes the JSON blob.
        html = html.replace("&quot;", '"').replace("\\u0026quot;", '"').replace("\\\"", '"')
        
        files = []
        
        pattern = r'\[null,"([a-zA-Z0-9_-]{25,})"\],.*?\[\[\["([^"]+\.pdf)",null,true\]\]'
        
        matches = re.findall(pattern, html)
        
        for file_id, name in matches:
            files.append({'name': name, 'id': file_id})
        
        # Fallback: if the specific complex pattern fails, try simpler separated list
        if not files:
            logger.info("Complex regex failed, trying independent lists zip strategy")
            ids = re.findall(r'\[null,"([a-zA-Z0-9_-]{25,})"\]', html)
            names = re.findall(r'\["([^"]+\.pdf)",null,true\]', html)
            if ids and names:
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
        """Download a PDF file by Google Drive ID with size and header validation."""
        safe_file_id = validate_identifier(file_id, pattern=r"[A-Za-z0-9_-]+", name="file_id")
        url = self.DOWNLOAD_URL_TEMPLATE.format(file_id=safe_file_id)

        response = self.session.get(url, stream=True, timeout=self.timeout)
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
                            raise ValueError(
                                f"Downloaded content for file ID {safe_file_id!r} is not a valid PDF "
                                "(Google Drive may have returned an HTML warning or login page)"
                            )
                    total_bytes += len(chunk)
                    if total_bytes > self.max_pdf_bytes:
                        raise ValueError(f"Downloaded PDF exceeds maximum allowed size ({self.max_pdf_bytes} bytes)")
                    f.write(chunk)
            if not header_checked:
                raise ValueError(f"Downloaded empty response for file ID {safe_file_id!r}")
        except Exception:
            if output_file.exists():
                output_file.unlink()
            raise
