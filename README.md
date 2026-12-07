# Personal Fitness Connector

<a name="中文"></a>

**English** · [Français](docs/README.fr.md) · [简体中文](docs/README.zh-CN.md) · [日本語](docs/README.ja.md) · [한국어](docs/README.ko.md)

[Download for Windows or macOS](https://github.com/FrogHarkness/personal-fitness-connector/releases/latest)

A desktop app and a local Codex plugin for your Garmin Connect history and your own Strava activity exports. Runs on macOS (Apple Silicon or Intel) and Windows (x64). The desktop interface is available in English, French, Simplified Chinese, Japanese and Korean.

## Install and connect

1. Download the ZIP for your computer and extract it. On macOS, move **Personal Fitness Connector.app** to Applications before opening it. On Windows, run **Personal Fitness Connector.exe** and keep its extracted folder together. These community builds do not have an Apple Developer ID or Windows publisher signature.
2. Create a [Garmin Connect Personal API key](https://connect.garmin.com/app/settings/personalApiToken). Paste the key in the app, select the Garmin Connect account region and save. The app tests the connection before replacing a saved key. Read your [Personal API terms](https://developer.garmin.com/gc-developer-program/personal/personal-faq/) when creating the key.
3. Set Strava to English, then [export your Strava account data](https://support.strava.com/en-us/articles/15401919-how-do-i-export-my-strava-data). Import the ZIP or its original `activities.csv` in the app. Reimporting the same archive updates or preserves each Strava activity ID.
4. Click **Install in Codex** and fully restart Codex. Start a local chat and select **Personal Fitness Connector** from the local plugin marketplace if it is not already active. If you move the app or Windows folder after installation, run the install action again.

## Available data

- Garmin activity history, heart rate, resting heart rate, HRV, sleep, steps and other datasets exposed by the [Garmin Connect Personal API](https://developer.garmin.com/gc-developer-program/personal/swagger-docs/). Codex can page through activity summaries or save a local file. Results are subject to Garmin coverage and device data.
- Garmin body composition history with weight in kilograms, BMI, body-fat and body-water percentages, bone and muscle mass, metabolic age and other recorded scale fields. Missing measurements stay missing.
- Garmin VO₂ max estimates in mL/kg/min, with the general, cycling or rowing category returned by Garmin. A general estimate is labelled as such when Garmin does not identify the sport. Fitness Age is the latest available estimate as of the requested end date.
- Strava activity summaries by date and sport, with distance, duration and average and maximum heart rate when present in the export. The importer does not read FIT/GPX files or ingest GPS routes, descriptions or second-by-second heart rate.

### Example prompts for Codex

- “Compare my recorded Garmin weight and body-fat percentage over the last six months.”
- “Show my latest VO₂ max, which category it came from, and how it changed in the last 90 days.”
- “List the runs in my Strava import this month and include available average heart rate.”

## Data and credentials

Each person runs their own copy and uses their own Garmin key. The key stays in macOS Keychain or Windows Credential Manager and is sent to Garmin to obtain an access token. Imported Strava summaries stay in a local SQLite database. Requested data can be sent to Codex when you use the plugin. The project operates no hosted service. It is independently developed and uses Garmin and Strava as sources. The desktop app can remove the saved key and clear its imported Strava library. To revoke the Garmin key itself, delete it in Garmin Connect.

## Build from source

Use Python 3.12 with Tk on Windows or macOS. Open a shell in this repository, activate a virtual environment, and run:

```sh
python -m pip install -r requirements.txt
python desktop_ui.py
```

Run tests with `python -m unittest discover -s tests`. To build a ZIP for the current platform, install `requirements-build.txt` and run `python scripts/build_desktop.py`. GitHub Actions builds and checks the three archives.
