"""Import Strava's personal activity export into a local SQLite database."""

from __future__ import annotations

from contextlib import closing, contextmanager
import csv
from datetime import date, datetime
import io
import math
from pathlib import Path, PurePosixPath
import re
import sqlite3
import zipfile
import zlib


MAX_CSV_BYTES = 128 * 1024 * 1024
MAX_ROWS = 250_000
MAX_PAGE_SIZE = 200
MONTHS = {
    name.lower(): index
    for index, name in enumerate(
        ('Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'),
        start=1,
    )
}
STRAVA_DATE = re.compile(
    r'([A-Za-z]{3})\s+(\d{1,2}),\s+(\d{4})(?:,?\s+'
    r'(\d{1,2}):(\d{2})(?::(\d{2}))?(?:\s*([AP]M))?)?', re.IGNORECASE
)

COLUMNS = (
    'activity_id', 'activity_date', 'date', 'activity_name', 'sport',
    'elapsed_seconds', 'moving_seconds', 'distance_m', 'average_heart_rate_bpm',
    'max_heart_rate_bpm', 'average_speed_m_s', 'elevation_gain_m',
)
SELECT_COLUMNS = ', '.join(COLUMNS)
INSERT_ACTIVITY = (
    f'INSERT INTO strava_activities ({SELECT_COLUMNS}) '
    f'VALUES ({", ".join("?" for _ in COLUMNS)}) '
    'ON CONFLICT(activity_id) DO UPDATE SET '
    + ', '.join(f'{column}=excluded.{column}' for column in COLUMNS[1:])
)


class StravaImportError(ValueError):
    """The selected file cannot be read as a Strava activity export."""


@contextmanager
def _activity_csv(path: Path):
    if path.suffix.lower() == '.csv':
        with path.open('rb') as source:
            # Reading only the capped amount also protects against a file growing during import.
            payload = source.read(MAX_CSV_BYTES + 1)
        if len(payload) > MAX_CSV_BYTES:
            raise StravaImportError('The activities.csv file is larger than 128 MiB.')
        with io.TextIOWrapper(io.BytesIO(payload), encoding='utf-8-sig', newline='') as source:
            yield source
        return
    if path.suffix.lower() != '.zip':
        raise StravaImportError('Choose the Strava export ZIP or its activities.csv file.')

    with zipfile.ZipFile(path) as archive:
        entries = [
            info for info in archive.infolist()
            if not info.is_dir() and PurePosixPath(info.filename).name.lower() == 'activities.csv'
        ]
        if len(entries) != 1:
            raise StravaImportError('The ZIP must contain exactly one activities.csv file.')
        entry = entries[0]
        if entry.file_size > MAX_CSV_BYTES:
            raise StravaImportError('The activities.csv file is larger than 128 MiB.')
        if entry.flag_bits & 1:
            raise StravaImportError('The activities.csv file in the ZIP is encrypted.')
        with archive.open(entry) as raw:
            with io.TextIOWrapper(raw, encoding='utf-8-sig', newline='') as source:
                yield source


def _parse_date(text: str) -> datetime:
    try:
        return datetime.fromisoformat(text)
    except ValueError:
        match = STRAVA_DATE.fullmatch(text)
        if match is None:
            raise ValueError('Unrecognized Strava activity date.') from None
    month, day, year, hour, minute, second, period = match.groups()
    month_number = MONTHS.get(month.lower())
    if month_number is None:
        raise ValueError('Unrecognized Strava activity month.')
    hour_number = int(hour or 0)
    if period:
        if not 1 <= hour_number <= 12:
            raise ValueError('Invalid 12-hour clock value.')
        hour_number = hour_number % 12 + (12 if period.upper() == 'PM' else 0)
    return datetime(int(year), month_number, int(day), hour_number, int(minute or 0), int(second or 0))


def _number(text: str, scale: float = 1.0, positive: bool = False) -> float | None:
    if not text:
        return None
    try:
        value = float(text) * scale
    except ValueError:
        return None
    if not math.isfinite(value) or value < 0 or (positive and value == 0):
        return None
    return value


def _duration(text: str) -> float | None:
    if re.fullmatch(r'\d{1,5}:\d{2}:\d{2}', text):
        hours, minutes, seconds = map(int, text.split(':'))
        if minutes < 60 and seconds < 60:
            return float(hours * 3600 + minutes * 60 + seconds)
    return _number(text)


def _column_positions(header: list[str]) -> dict[str, list[int]]:
    positions: dict[str, list[int]] = {}
    for index, label in enumerate(header):
        # Some CSV editors also suffix repeated export column names with '.1'.
        key = re.sub(r'\.\d+$', '', label.strip().lower())
        positions.setdefault(key, []).append(index)
    return positions


def _read_row(row: list[str], positions: dict[str, list[int]]) -> tuple | None:
    def field(name: str, occurrence: int = 0) -> str:
        indices = positions.get(name, ())
        if occurrence >= len(indices) or indices[occurrence] >= len(row):
            return ''
        return row[indices[occurrence]].strip()

    activity_id = field('activity id')
    if not re.fullmatch(r'[0-9]{1,20}', activity_id) or int(activity_id) == 0:
        return None
    try:
        started = _parse_date(field('activity date'))
    except ValueError:
        return None

    # Strava's first Distance is rounded kilometres. Its second Distance is metres.
    distance = _number(field('distance', 1))
    if distance is None:
        distance = _number(field('distance'), scale=1000)
    elapsed = _duration(field('elapsed time', 1))
    if elapsed is None:
        elapsed = _duration(field('elapsed time'))
    max_heart_rate = _number(field('max heart rate', 1), positive=True)
    if max_heart_rate is None:
        max_heart_rate = _number(field('max heart rate'), positive=True)

    return (
        str(int(activity_id)), started.isoformat(), started.date().isoformat(),
        field('activity name')[:256] or None, field('activity type')[:80] or None,
        elapsed, _duration(field('moving time')), distance,
        _number(field('average heart rate'), positive=True), max_heart_rate,
        _number(field('average speed')), _number(field('elevation gain')),
    )


def _open_store(db_path: Path, *, read_only: bool = False) -> sqlite3.Connection:
    location = db_path.resolve().as_uri() + '?mode=ro' if read_only else str(db_path)
    db = sqlite3.connect(location, uri=read_only, timeout=20)
    db.row_factory = sqlite3.Row
    return db


def _create_schema(db: sqlite3.Connection) -> None:
    db.execute('''
        CREATE TABLE IF NOT EXISTS strava_activities (
            activity_id TEXT PRIMARY KEY NOT NULL,
            activity_date TEXT NOT NULL,
            date TEXT NOT NULL,
            activity_name TEXT,
            sport TEXT,
            elapsed_seconds REAL,
            moving_seconds REAL,
            distance_m REAL,
            average_heart_rate_bpm REAL,
            max_heart_rate_bpm REAL,
            average_speed_m_s REAL,
            elevation_gain_m REAL
        )
    ''')
    db.execute('CREATE INDEX IF NOT EXISTS strava_activities_date ON strava_activities(date)')


def _status(db: sqlite3.Connection) -> dict:
    return dict(db.execute('''
        SELECT count(*) AS count, min(date) AS earliest_date, max(date) AS latest_date
        FROM strava_activities
    ''').fetchone())


def _has_activities_table(db: sqlite3.Connection) -> bool:
    return db.execute('''
        SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'strava_activities'
    ''').fetchone() is not None


def import_strava(path: str | Path, db_path: str | Path) -> dict:
    """Import an English Strava CSV or ZIP. A failed import leaves previous rows intact."""
    db_path = Path(db_path)
    counts = dict(added=0, updated=0, unchanged=0, skipped=0)
    try:
        with _activity_csv(Path(path)) as source:
            reader = csv.reader(source, strict=True)
            positions = _column_positions(next(reader, []))
            if not {'activity id', 'activity date', 'activity type'} <= positions.keys():
                raise StravaImportError('Export activities.csv again with Strava set to English.')
            db_path.parent.mkdir(parents=True, exist_ok=True)
            with closing(_open_store(db_path)) as db, db:
                db.execute('BEGIN IMMEDIATE')
                _create_schema(db)
                for row_number, row in enumerate(reader, start=1):
                    if row_number > MAX_ROWS:
                        raise StravaImportError('The activities.csv file exceeds 250,000 rows.')
                    if not row:
                        continue
                    activity = _read_row(row, positions)
                    if activity is None:
                        counts['skipped'] += 1
                        continue

                    prev = db.execute(
                        f'SELECT {SELECT_COLUMNS} FROM strava_activities WHERE activity_id = ?',
                        (activity[0],),
                    ).fetchone()
                    if prev is not None:
                        # Preserve measurements when subsequent archives omit their optional fields.
                        activity = tuple(new if new is not None else old for new, old in zip(activity, prev))
                        if activity == tuple(prev):
                            counts['unchanged'] += 1
                            continue
                    db.execute(INSERT_ACTIVITY, activity)
                    counts['added' if prev is None else 'updated'] += 1

                status = _status(db)
    except (csv.Error, UnicodeError, zipfile.BadZipFile, zlib.error, NotImplementedError, EOFError) as exc:
        raise StravaImportError('The Strava CSV or ZIP could not be read.') from exc
    return {
        **counts,
        'imported': counts['added'] + counts['updated'],
        'total': status['count'],
        'earliest_date': status['earliest_date'],
        'latest_date': status['latest_date'],
    }


def strava_status(db_path: str | Path) -> dict:
    db_path = Path(db_path)
    if db_path.is_file():
        with closing(_open_store(db_path, read_only=True)) as db:
            if _has_activities_table(db):
                return _status(db)
    return {'count': 0, 'earliest_date': None, 'latest_date': None}


def list_strava(
    db_path: str | Path, start_date: str | None = None, end_date: str | None = None,
    sport: str | None = None, limit: int = 50, offset: int = 0,
) -> dict:
    """List activity summaries newest first, with inclusive date filters."""
    if start_date is not None:
        start_date = date.fromisoformat(start_date).isoformat()
    if end_date is not None:
        end_date = date.fromisoformat(end_date).isoformat()
    if start_date and end_date and start_date > end_date:
        raise ValueError('start_date must be on or before end_date.')
    if type(limit) is not int or not 1 <= limit <= MAX_PAGE_SIZE:
        raise ValueError(f'limit must be an integer from 1 to {MAX_PAGE_SIZE}.')
    if type(offset) is not int or not 0 <= offset < 2**63:
        raise ValueError('offset must be a non-negative integer smaller than 2^63.')

    db_path = Path(db_path)
    filters, arguments = [], []
    for clause, value in (('date >= ?', start_date), ('date <= ?', end_date), ('sport COLLATE NOCASE = ?', sport)):
        if value is not None:
            filters.append(clause)
            arguments.append(value)
    where = ' WHERE ' + ' AND '.join(filters) if filters else ''
    total, rows = 0, []
    if db_path.is_file():
        with closing(_open_store(db_path, read_only=True)) as db:
            # The count and the corresponding page should come from the same SQLite snapshot.
            db.execute('BEGIN')
            if _has_activities_table(db):
                total = db.execute('SELECT count(*) FROM strava_activities' + where, arguments).fetchone()[0]
                rows = db.execute(
                    f'SELECT {SELECT_COLUMNS} FROM strava_activities{where} '
                    'ORDER BY activity_date DESC, activity_id DESC LIMIT ? OFFSET ?',
                    [*arguments, limit, offset],
                ).fetchall()
    return {
        'activities': [dict(row) for row in rows],
        'limit': limit,
        'offset': offset,
        'total': total,
        'next_offset': offset + len(rows) if offset + len(rows) < total else None,
    }


def clear_strava(db_path: str | Path) -> int:
    """Clear imported activity summaries and return the number removed."""
    db_path = Path(db_path)
    if not db_path.is_file():
        return 0
    with closing(_open_store(db_path)) as db, db:
        if not _has_activities_table(db):
            return 0
        db.execute('PRAGMA secure_delete = ON')
        return db.execute('DELETE FROM strava_activities').rowcount
