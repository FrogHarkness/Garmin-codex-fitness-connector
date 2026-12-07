"""Local application directories and native Garmin credential storage."""

from __future__ import annotations

import atexit
import json
import os
import sys
from contextlib import contextmanager
from pathlib import Path
from threading import Lock

from keyring.errors import PasswordDeleteError

from garmin_api import HOSTS, GarminAPI, GarminError

ACCOUNT = "Garmin Personal API"
SERVICE = "Personal Fitness Connector"


class DesktopError(Exception):
    """A user-facing error with a stable code for translation."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


def data_dir() -> Path:
    if sys.platform == "win32":
        root = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local")
    else:
        root = Path.home() / "Library" / "Application Support"
    folder = root / SERVICE
    folder.mkdir(parents=True, exist_ok=True, mode=0o700)
    return folder


def strava_db() -> Path:
    return data_dir() / "strava.sqlite3"


def _vault():
    if sys.platform == "darwin":
        from keyring.backends.macOS import Keyring

        return Keyring()
    if sys.platform == "win32":
        from keyring.backends.Windows import WinVaultKeyring

        return WinVaultKeyring()
    raise DesktopError("key_store", "A macOS or Windows credential store is required.")


def get_credentials() -> tuple[str, str] | None:
    try:
        secret = _vault().get_password(SERVICE, ACCOUNT)
        if secret is None:
            return None
        record = json.loads(secret)
        key, region = record["key"], record["region"]
        if not isinstance(key, str) or not key or region not in HOSTS:
            raise ValueError
        return key, region
    except DesktopError:
        raise
    except Exception:
        raise DesktopError("key_store", "Could not read the system credential store.") from None


def _check_activities(api: GarminAPI) -> dict:
    result = api.read("activities", {"start": 0, "limit": 1})
    if result is not None and not isinstance(result, list):
        raise GarminError("Garmin did not return an activity list.")
    return {"activity_found": bool(result)}


def save_credentials(key: str, region: str) -> None:
    key = key.strip()
    if (
        region not in HOSTS or not key.startswith("GCDC_")
        or not 21 <= len(key) <= 512
        or not all(33 <= ord(character) <= 126 for character in key)
    ):
        raise DesktopError("key_format", "Paste a Garmin Connect Personal API key and select your region.")
    api = GarminAPI(region, read_key=lambda: key)
    try:
        _check_activities(api)
    except GarminError as error:
        code = "key_rejected" if any(status in str(error) for status in ("HTTP 401", "HTTP 403")) else "garmin_error"
        raise DesktopError(code, str(error)) from None
    finally:
        api.client.close()
    try:
        _vault().set_password(SERVICE, ACCOUNT, json.dumps({"key": key, "region": region}))
    except DesktopError:
        raise
    except Exception:
        raise DesktopError("key_store", "Could not save the key to the system credential store.") from None


def clear_credentials() -> None:
    try:
        vault = _vault()
        if vault.get_password(SERVICE, ACCOUNT) is not None:
            try:
                vault.delete_password(SERVICE, ACCOUNT)
            except PasswordDeleteError:
                if vault.get_password(SERVICE, ACCOUNT) is not None:
                    raise
    except DesktopError:
        raise
    except Exception:
        raise DesktopError("key_store", "Could not remove the key from the system credential store.") from None


_api_lock = Lock()
_cached_api: GarminAPI | None = None
_cached_credentials: tuple[str, str] | None = None


def _close_client() -> None:
    global _cached_api, _cached_credentials
    if _cached_api is not None:
        _cached_api.client.close()
    _cached_api = None
    _cached_credentials = None


atexit.register(_close_client)


@contextmanager
def open_garmin():
    """Reuse the short-lived token and refresh the client if the stored key changes."""
    global _cached_api, _cached_credentials
    with _api_lock:
        credentials = get_credentials()
        if credentials != _cached_credentials:
            _close_client()
            if credentials is not None:
                key, region = credentials
                _cached_api = GarminAPI(region, read_key=lambda: key)
                _cached_credentials = credentials
        if _cached_api is None:
            raise DesktopError("key_missing", "Paste your Garmin Personal API key in the desktop app.")
        yield _cached_api


def check_connection() -> dict:
    with open_garmin() as api:
        return _check_activities(api)
