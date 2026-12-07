# Personal Fitness Connector

中文在下方 · [Downloads](https://github.com/FrogHarkness/personal-fitness-connector/releases/latest)

A desktop app and a local Codex plugin for your Garmin Connect history and your own Strava activity exports. Runs on macOS (Apple Silicon or Intel) and Windows (x64). The desktop interface is available in English, French, Japanese, Simplified Chinese and Korean.

## Install and connect

1. Download the ZIP for your computer and extract it. On macOS, move **Personal Fitness Connector.app** to Applications before opening it. On Windows, run **Personal Fitness Connector.exe** and keep its extracted folder together. These community builds do not have an Apple Developer ID or Windows publisher signature.
2. Create a [Garmin Connect Personal API key](https://connect.garmin.com/app/settings/personalApiToken). Paste the key in the app, select the Garmin Connect account region and save. The app tests the connection before replacing a saved key. Read your [Personal API terms](https://developer.garmin.com/gc-developer-program/personal/personal-faq/) when creating the key.
3. To bring in Strava history, [export your Strava account data](https://support.strava.com/en-us/articles/15401919-how-do-i-export-my-strava-data) with the export language set to English. Import the ZIP or its original `activities.csv` in the app. Reimporting the same archive updates or preserves each Strava activity ID.
4. Click **Install in Codex** and fully restart the desktop app. Start a local chat and select **Personal Fitness Connector** from the local plugin marketplace if it is not already active. If you move the app or Windows folder after installation, run the install action again.

## Available data

- Garmin activity history, heart rate, resting heart rate, HRV, sleep, steps and other datasets exposed by the [Garmin Connect Personal API](https://developer.garmin.com/gc-developer-program/personal/swagger-docs/). Codex can page through activity summaries or save a local file. Results are subject to Garmin coverage and device data.
- Garmin body composition history with weight in kilograms, BMI, body-fat and body-water percentages, bone and muscle mass, metabolic age and other recorded scale fields. Missing measurements stay missing.
- Garmin VO₂ max estimates in mL/kg/min, with the general, cycling or rowing category returned by Garmin. A general estimate is labelled as such when Garmin does not identify the sport. Fitness Age is the latest available estimate as of the requested end date.
- Strava activity summaries by date and sport, with distance, duration and average and maximum heart rate when present in the export. The importer does not read FIT/GPX files or ingest GPS routes, descriptions or second-by-second heart rate.

Example prompts for Codex:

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

## 中文

这是 Windows 和 macOS 桌面应用，也能把个人运动数据接入本机的 Codex。界面支持简体中文、英语、法语、日语和韩语。

1. 在 [GitHub Release](https://github.com/FrogHarkness/personal-fitness-connector/releases/latest) 下载并解压对应版本。macOS 先把应用移到「应用程序」。Windows 双击 `Personal Fitness Connector.exe`，保留解压目录内的文件。
2. 在 [Garmin Connect](https://connect.garmin.com/app/settings/personalApiToken) 创建 Personal API Key，在桌面应用里选择账号区域，粘贴并保存。密钥会存进 macOS 钥匙串或 Windows 凭据管理器。
3. 将 Strava 界面语言设为英语后，下载自己的账号数据。导入原始 ZIP 或里面的 `activities.csv`，随后可以按日期、运动类型在 Codex 中查询。
4. 点击「安装到 Codex」并重启桌面应用。在本地聊天中启用 **Personal Fitness Connector**。以后移动应用或解压目录，需要再点一次安装。

你可以查询 Garmin 运动和心率历史，以及体重、体脂率、BMI、体水分、肌肉量、骨量、VO₂ max 和 Fitness Age。具体指标取决于 Garmin 有没有对应记录，空值会保留。Strava 导入读取活动摘要和有记录的平均、最高心率。通过 Codex 查询时，所请求的数据会进入当前对话。
