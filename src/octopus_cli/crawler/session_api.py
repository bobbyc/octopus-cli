"""
Session API Handler - Reusable Base Class for HTTP API Handlers

This module provides a base class for building HTTP API handlers with:
- Persistent session management with automatic cookie handling
- Optional session initialization via init_url
- GET/POST methods with session cookies
- JSON and HTML response handling
- Optional file-based caching for responses

The SessionAPIHandler can be subclassed to create specialized API handlers
for different data sources (KCSAT, TP, etc.).
"""

import requests
import os
import json
import time
from typing import Optional, Dict, Any

from octopus_cli.tool.path_safety import safe_cache_filename, safe_output_path


class SessionAPIHandler:
    """
    Base class for API handlers with session management and cookie propagation.

    Provides common functionality for HTTP session management, including:
    - Persistent session with automatic cookie handling
    - Session initialization with custom setup logic
    - GET/POST methods with session cookies
    - JSON and HTML response handling
    - Optional file-based caching for responses
    """

    def __init__(
        self,
        base_url: str,
        init_url: Optional[str] = None,
        cache_dir: Optional[str] = None,
        request_delay: float = 0.0,
    ):
        """
        Initialize the session API handler.

        Args:
            base_url: Base URL for the API (e.g., "https://swim8.kcsat.org")
            init_url: Optional URL to visit for session initialization.
                     If None, session is initialized on first API call.
            cache_dir: Optional cache directory for storing responses.
                      If None, caching is disabled.
            request_delay: Optional minimum delay in seconds between live HTTP requests.
        """
        self.base_url = base_url
        self.init_url = init_url
        self.cache_dir = cache_dir
        self.request_delay = max(0.0, float(request_delay))
        self.session = requests.Session()
        self._session_initialized = False
        self._has_made_live_request = False

    def _throttle(self):
        """Apply optional request rate limiting between live network calls."""
        if self._has_made_live_request and self.request_delay > 0:
            time.sleep(self.request_delay)
        self._has_made_live_request = True

    def _init_session(self):
        """
        Initialize session by visiting the init_url.

        Subclasses can override this method to customize session initialization
        (e.g., login, obtain specific cookies, set headers).
        """
        if self.init_url and not self._session_initialized:
            self._throttle()
            self.session.get(self.init_url, timeout=30)
            self._session_initialized = True

    def _ensure_session(self):
        """Ensure session is initialized before making API calls."""
        if not self._session_initialized:
            self._init_session()

    def _get_cache_path(self, url: str, extension: str = "") -> Optional[str]:
        """
        Get cache file path for a URL.

        Args:
            url: URL to cache
            extension: File extension (e.g., ".json", ".html")

        Returns:
            Cache file path or None if caching is disabled
        """
        if self.cache_dir is None:
            return None

        cache_filename = safe_cache_filename(url, extension=extension)
        return str(safe_output_path(self.cache_dir, cache_filename, fallback="cache_entry"))

    def _load_from_cache(self, cache_path: str, is_json: bool = False) -> Optional[Any]:
        """
        Load content from cache file.

        Args:
            cache_path: Path to cache file
            is_json: If True, parse as JSON; otherwise return as string

        Returns:
            Cached content or None if cache doesn't exist
        """
        if not cache_path or not os.path.exists(cache_path):
            return None

        try:
            if is_json:
                with open(cache_path, 'r', encoding='utf-8') as f:
                    return json.load(f)
            else:
                with open(cache_path, 'r', encoding='utf-8') as f:
                    return f.read()
        except (IOError, json.JSONDecodeError):
            return None

    def _save_to_cache(self, cache_path: str, content: Any, is_json: bool = False):
        """
        Save content to cache file.

        Args:
            cache_path: Path to cache file
            content: Content to save (dict for JSON, str for HTML)
            is_json: If True, save as JSON; otherwise save as text
        """
        if not cache_path:
            return

        try:
            os.makedirs(os.path.dirname(cache_path), exist_ok=True)
            if is_json:
                with open(cache_path, 'w', encoding='utf-8') as f:
                    json.dump(content, f, indent=2, ensure_ascii=False)
            else:
                with open(cache_path, 'w', encoding='utf-8') as f:
                    f.write(content)
        except IOError:
            pass  # Silently ignore cache write failures

    def fetch_json(
        self,
        url: str,
        timeout: int = 30,
        headers: Optional[Dict[str, str]] = None,
    ) -> Dict[str, Any]:
        """
        Fetch JSON data from URL using session with optional caching.

        Args:
            url: Full URL to fetch (can use self.base_url for building)
            timeout: Request timeout in seconds

        Returns:
            Parsed JSON response as dictionary. Returns {"result": False} if response is empty or not JSON.

        Raises:
            requests.RequestException: If request fails
        """
        # Check cache first
        cache_path = self._get_cache_path(url, extension=".json")
        if cache_path:
            cached_data = self._load_from_cache(cache_path, is_json=True)
            if cached_data is not None:
                return cached_data

        # Fetch from network
        self._ensure_session()
        self._throttle()
        response = self.session.get(url, timeout=timeout, headers=headers)
        response.raise_for_status()

        # Handle empty or non-JSON responses
        if not response.text or response.text.strip() == '':
            return {"result": False}

        try:
            data = response.json()
            # Save to cache
            if cache_path:
                self._save_to_cache(cache_path, data, is_json=True)
            return data
        except requests.exceptions.JSONDecodeError:
            # Return failure response if not valid JSON
            return {"result": False}

    def fetch_html(self, url: str, timeout: int = 30, headers: Optional[Dict[str, str]] = None) -> str:
        """
        Fetch HTML content from URL using session with optional caching.

        Args:
            url: Full URL to fetch
            timeout: Request timeout in seconds

        Returns:
            HTML content as string

        Raises:
            requests.RequestException: If request fails
        """
        # Check cache first
        cache_path = self._get_cache_path(url, extension=".html")
        if cache_path:
            cached_html = self._load_from_cache(cache_path, is_json=False)
            if cached_html is not None:
                return cached_html

        # Fetch from network
        self._ensure_session()
        self._throttle()
        response = self.session.get(url, timeout=timeout, headers=headers)
        response.raise_for_status()
        html = response.text

        # Save to cache
        if cache_path:
            self._save_to_cache(cache_path, html, is_json=False)

        return html

    def post_json(
        self,
        url: str,
        data: Optional[Dict] = None,
        json_data: Optional[Dict] = None,
        timeout: int = 30,
        headers: Optional[Dict[str, str]] = None,
    ) -> Dict[str, Any]:
        """
        POST data to URL and get JSON response using session.

        Args:
            url: Full URL to post to
            data: Form data to post (application/x-www-form-urlencoded)
            json_data: JSON data to post (application/json)
            timeout: Request timeout in seconds

        Returns:
            Parsed JSON response as dictionary

        Raises:
            requests.RequestException: If request fails
        """
        self._ensure_session()
        self._throttle()
        response = self.session.post(url, data=data, json=json_data, timeout=timeout, headers=headers)
        response.raise_for_status()
        return response.json()

    def post_form(
        self,
        url: str,
        data: Dict[str, str],
        timeout: int = 30,
        headers: Optional[Dict[str, str]] = None,
    ) -> Dict[str, Any]:
        """
        POST form data to URL and get JSON response using session.

        This is a convenience method for posting form-encoded data.

        Args:
            url: Full URL to post to
            data: Form data dictionary
            timeout: Request timeout in seconds

        Returns:
            Parsed JSON response as dictionary

        Raises:
            requests.RequestException: If request fails
        """
        return self.post_json(url, data=data, timeout=timeout, headers=headers)

    def post_form_html(
        self,
        url: str,
        data: Dict[str, str],
        timeout: int = 30,
        headers: Optional[Dict[str, str]] = None,
    ) -> str:
        """
        POST form data to URL and get HTML response using session.

        Args:
            url: Full URL to post to
            data: Form data dictionary
            timeout: Request timeout in seconds

        Returns:
            HTML content as string

        Raises:
            requests.RequestException: If request fails
        """
        self._ensure_session()
        self._throttle()
        response = self.session.post(url, data=data, timeout=timeout, headers=headers)
        response.raise_for_status()
        return response.text
