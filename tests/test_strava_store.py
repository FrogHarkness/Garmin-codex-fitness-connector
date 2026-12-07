import csv
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile, ZIP_DEFLATED

from strava_store import clear_strava, import_strava, list_strava, StravaImportError, strava_status


HEADER = [
    'Activity ID', 'Activity Date', 'Activity Name', 'Activity Type',
    'Elapsed Time', 'Distance', 'Max Heart Rate', 'Activity Private Note',
    'Filename', 'Elapsed Time', 'Moving Time', 'Distance', 'Max Heart Rate',
    'Average Heart Rate', 'Average Speed', 'Elevation Gain',
]


def make_csv(rows, header=HEADER):
    stream = StringIO(newline='')
    writer = csv.writer(stream)
    writer.writerow(header)
    writer.writerows(rows)
    return stream.getvalue()


class StravaStoreTests(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.path = self.root / 'strava.sqlite3'

    def write_csv(self, contents):
        path = self.root / 'activities.csv'
        path.write_text(contents, encoding='utf-8-sig')
        return path

    def test_zip_import_preferred_columns_and_privacy(self):
        path = self.root / 'export.zip'
        row = [
            '1', 'Nov 12, 2026, 5:30:00 AM', 'Indoor, 5 km', 'Run', '1800',
            '5.01', '190', 'private', 'activities/1.fit.gz', '1810.0', '1790.0',
            '5009.3', '183', '159', '2.78', '0',
        ]
        with ZipFile(path, 'w', ZIP_DEFLATED) as archive:
            archive.writestr('export/activities.csv', make_csv([row]))
            archive.writestr('../../track.gpx', 'do not extract')

        self.assertEqual(import_strava(path, self.path)['added'], 1)
        self.assertEqual(import_strava(path, self.path)['unchanged'], 1)
        activity = list_strava(self.path)['activities'][0]
        self.assertEqual(activity['activity_name'], 'Indoor, 5 km')
        self.assertEqual(activity['activity_date'], '2026-11-12T05:30:00')
        self.assertAlmostEqual(activity['distance_m'], 5009.3)
        self.assertEqual(activity['elapsed_seconds'], 1810)
        self.assertEqual(activity['moving_seconds'], 1790)
        self.assertEqual(activity['average_heart_rate_bpm'], 159)
        self.assertEqual(activity['max_heart_rate_bpm'], 183)
        self.assertNotIn('private', repr(activity))
        self.assertNotIn('.fit', repr(activity))
        self.assertFalse((self.root / 'export').exists())

    def test_csv_fallback_filters_and_distinct_ids(self):
        header = HEADER[:7]
        rows = [
            ('1', 'Nov 12, 2026, 12:01:00 AM', '晨跑', 'Run', '00:30:00', '5.5', '0'),
            ('2', 'Nov 12, 2026, 12:01:00 AM', '晨跑', 'Run', '00:30:00', '5.5', ''),
            ('3', 'Nov 13, 2026, 12:20:00 PM', 'Swim', 'Swim', '90', '0.05', 'NaN'),
            ('4', 'Nov 31, 2026, 12:20:00 PM', 'Bad date', 'Run', '', '', ''),
        ]
        result = import_strava(self.write_csv(make_csv(rows, header)), self.path)
        self.assertEqual((result['total'], result['skipped']), (3, 1))
        self.assertEqual(strava_status(self.path), {
            'count': 3, 'earliest_date': '2026-11-12', 'latest_date': '2026-11-13',
        })
        page = list_strava(self.path, '2026-11-12', '2026-11-12', 'run', limit=1)
        self.assertEqual(page['total'], 2)
        self.assertEqual(page['next_offset'], 1)
        self.assertEqual(page['activities'][0]['activity_id'], '2')
        self.assertEqual(page['activities'][0]['elapsed_seconds'], 1800)
        self.assertEqual(page['activities'][0]['distance_m'], 5500)
        self.assertIsNone(page['activities'][0]['max_heart_rate_bpm'])
        second = list_strava(self.path, sport='Run', offset=1)
        self.assertEqual(second['activities'][0]['activity_id'], '1')
        self.assertIsNone(second['next_offset'])

    def test_updates_preserve_missing_fields_and_clear(self):
        first = ('1', '2026-11-12T00:00:00+00:00', 'Gym', 'Run', '1200', '3', '170')
        import_strava(self.write_csv(make_csv([first], HEADER[:7])), self.path)
        update = ('1', '2026-11-12T00:00:00+00:00', 'Treadmill', 'Run', '', '3.1', '')
        result = import_strava(self.write_csv(make_csv([update], HEADER[:7])), self.path)
        self.assertEqual((result['added'], result['updated']), (0, 1))
        activity = list_strava(self.path)['activities'][0]
        self.assertEqual(activity['activity_name'], 'Treadmill')
        self.assertEqual(activity['distance_m'], 3100)
        self.assertEqual(activity['max_heart_rate_bpm'], 170)
        self.assertEqual(clear_strava(self.path), 1)
        self.assertEqual(clear_strava(self.path), 0)
        self.assertEqual(list_strava(self.path)['activities'], [])

    def test_bad_csv_rolls_back_prior_rows(self):
        row = ('1', '2026-11-12', 'Gym', 'Run', '1200', '3', '170')
        import_strava(self.write_csv(make_csv([row], HEADER[:7])), self.path)
        new_row = ('2', '2026-11-13', 'Gym', 'Run', '1200', '3', '170')
        bad_csv = make_csv([new_row], HEADER[:7]) + '3,"unterminated\n'
        with self.assertRaises(StravaImportError):
            import_strava(self.write_csv(bad_csv), self.path)
        self.assertEqual(strava_status(self.path)['count'], 1)

    def test_rejects_unknown_headers_ambiguous_zip_and_invalid_filters(self):
        with self.assertRaisesRegex(StravaImportError, 'English'):
            import_strava(self.write_csv('Identifiant,Date\n1,2026-11-12\n'), self.path)
        path = self.root / 'export.zip'
        with ZipFile(path, 'w') as archive:
            archive.writestr('first/activities.csv', make_csv([]))
            archive.writestr('second/activities.csv', make_csv([]))
        with self.assertRaisesRegex(StravaImportError, 'exactly one'):
            import_strava(path, self.path)
        with self.assertRaises(ValueError):
            list_strava(self.path, start_date='2026-12-01', end_date='2026-11-01')
        with self.assertRaises(ValueError):
            list_strava(self.path, limit=201)


if __name__ == '__main__':
    unittest.main()
