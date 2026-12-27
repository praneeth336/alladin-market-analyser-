"""
Shared thread-safe HTTP client & bounded TTL+LRU cache utilities for Alladin.
Prevents unbounded memory growth in long-running live deployments and ensures
thread-local HTTP session safety across concurrent ThreadPoolExecutor workers.
"""
import threading
import time
from collections import OrderedDict
from typing import Any, Dict, Optional, Tuple

import httpx
from app.config import settings

try:
    import curl_cffi.requests as curl_requests
    _HAS_CURL_CFFI = True
except Exception:
    curl_requests = None
    _HAS_CURL_CFFI = False

_THREAD_LOCAL = threading.local()

DEFAULT_HEADERS: Dict[str, str] = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
    )
}


class TTLCache:
    """Thread-safe bounded LRU cache with per-entry or default TTL expiration."""

    def __init__(self, default_ttl: int = 180, max_items: Optional[int] = None) -> None:
        self._default_ttl = default_ttl
        self._max_items = max_items or settings.CACHE_MAX_ITEMS
        self._store: OrderedDict[str, Tuple[float, Any]] = OrderedDict()
        self._lock = threading.Lock()

    def get(self, key: str, ttl: Optional[int] = None) -> Optional[Any]:
        effective_ttl = self._default_ttl if ttl is None else ttl
        now = time.monotonic()
        with self._lock:
            entry = self._store.get(key)
            if entry is None:
                return None
            inserted_at, value = entry
            if now - inserted_at >= effective_ttl:
                del self._store[key]
                return None
            self._store.move_to_end(key)
            return value

    def set(self, key: str, value: Any) -> None:
        now = time.monotonic()
        with self._lock:
            if key in self._store:
                self._store.move_to_end(key)
            self._store[key] = (now, value)
            while len(self._store) > self._max_items:
                self._store.popitem(last=False)

    def clear(self) -> None:
        with self._lock:
            self._store.clear()

    def __len__(self) -> int:
        with self._lock:
            return len(self._store)


def _get_thread_session():
    if not _HAS_CURL_CFFI:
        return None
    sess = getattr(_THREAD_LOCAL, "curl_session", None)
    if sess is None:
        sess = curl_requests.Session(verify=settings.SSL_VERIFY, headers=DEFAULT_HEADERS)
        _THREAD_LOCAL.curl_session = sess
    return sess


def http_get(
    url: str,
    timeout: float = 10.0,
    extra_headers: Optional[Dict[str, str]] = None,
) -> Tuple[int, str]:
    """
    Thread-safe HTTP GET returning (status_code, response_text).
    Uses thread-local curl_cffi session with httpx fallback, respecting SSL_VERIFY.
    """
    headers = {**DEFAULT_HEADERS, **(extra_headers or {})}
    sess = _get_thread_session()
    if sess is not None:
        try:
            resp = sess.get(url, timeout=timeout, headers=headers)
            return resp.status_code, resp.text
        except Exception:
            pass

    try:
        with httpx.Client(verify=settings.SSL_VERIFY, timeout=timeout) as client:
            resp = client.get(url, headers=headers)
            return resp.status_code, resp.text
    except Exception:
        return 0, ""
