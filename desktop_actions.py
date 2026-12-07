"""Desktop actions shared with the macOS and Windows interface."""

from pathlib import Path
import sqlite3

import app_state
from app_state import DesktopError
from codex_install import InstallError, install_codex as install_plugin
from garmin_api import GarminError, parse_date
from health_metrics import read_health_metrics
from strava_store import (
    StravaImportError,
    clear_strava as delete_archive,
    import_strava,
    strava_status as archive_status,
)


def get_key_status() -> bool:
    return app_state.get_credentials() is not None


def get_region() -> str:
    credentials = app_state.get_credentials()
    return credentials[1] if credentials else "global"


def save_key(key: str, region: str = "global") -> None:
    app_state.save_credentials(key, region)


def clear_key() -> None:
    app_state.clear_credentials()


def test_connection() -> dict:
    try:
        return app_state.check_connection()
    except GarminError as error:
        raise DesktopError("garmin_error", str(error)) from None


def show_health(start_date: str, end_date: str) -> dict:
    try:
        if parse_date(start_date) > parse_date(end_date):
            raise GarminError("Start date must be on or before end date.")
    except GarminError as error:
        raise DesktopError("invalid_dates", str(error)) from None

    try:
        with app_state.open_garmin() as api:
            return read_health_metrics(api, start_date, end_date)
    except GarminError as error:
        raise DesktopError("garmin_error", str(error)) from None


def import_archive(path: str | Path) -> dict:
    try:
        return import_strava(path, app_state.strava_db())
    except StravaImportError as error:
        raise DesktopError("strava_error", str(error)) from None
    except (OSError, sqlite3.Error):
        raise DesktopError("storage_error", "Could not update the local Strava library.") from None


def strava_status() -> dict:
    try:
        return archive_status(app_state.strava_db())
    except (OSError, sqlite3.Error):
        raise DesktopError("storage_error", "Could not open the local Strava library.") from None


def clear_strava() -> None:
    try:
        delete_archive(app_state.strava_db())
    except (OSError, sqlite3.Error):
        raise DesktopError("storage_error", "Could not clear the local Strava library.") from None


def install_codex() -> Path:
    try:
        return install_plugin()
    except InstallError as error:
        raise DesktopError("codex_error", str(error)) from None
