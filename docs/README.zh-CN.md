# Personal Fitness Connector

[English](../README.md) · [Français](README.fr.md) · **简体中文** · [日本語](README.ja.md) · [한국어](README.ko.md)

[下载 Windows 或 macOS 版本](https://github.com/FrogHarkness/personal-fitness-connector/releases/latest)

通过这个桌面应用和本地 Codex 插件，可以查询自己的 Garmin Connect 历史和 Strava 导出记录。支持 macOS（Apple Silicon 和 Intel）及 Windows（x64）。桌面界面提供英语、法语、简体中文、日语和韩语。

## 安装和连接

1. 下载并解压对应设备的 ZIP。macOS 请先将 **Personal Fitness Connector.app** 移到「应用程序」。Windows 请打开 **Personal Fitness Connector.exe**，并保留解压目录中的其他文件。这些社区构建未采用 Apple Developer ID 或 Windows 发布者签名。
2. 在 Garmin Connect 中创建 [Personal API Key](https://connect.garmin.com/app/settings/personalApiToken)，并阅读 [Personal API 使用条款](https://developer.garmin.com/gc-developer-program/personal/personal-faq/)。在桌面应用中粘贴密钥、选择账号地区，然后点击 **保存并验证**。应用会先验证连接，再替换已保存的密钥。
3. 导入 Strava 历史前，先将 Strava 的语言设为英语，再[导出自己的账号数据](https://support.strava.com/en-us/articles/15401919-how-do-i-export-my-strava-data)。在应用中选择原始 ZIP 或里面的 `activities.csv`。重新导入时，应用按 Strava 活动 ID 更新或保留记录。
4. 点击 **安装到 Codex**，然后彻底退出并重新打开 Codex。在本地聊天中，如果插件尚未启用，可在本地插件市场选择 **Personal Fitness Connector**。移动 Mac 应用或 Windows 解压目录后，请重新点击安装。

## 可查询的数据

- Garmin 活动历史、心率、静息心率、心率变异性（HRV）、睡眠、步数等，以 [Garmin Connect Personal API](https://developer.garmin.com/gc-developer-program/personal/swagger-docs/) 实际提供的记录为准。Codex 可以分页查询活动摘要，也可以导出到本地文件。覆盖范围取决于 Garmin 的接口和设备记录。
- Garmin 身体成分历史，包括体重（公斤）、BMI、体脂率、体水分率、骨量、肌肉量、代谢年龄和其他已记录的体重秤指标。缺失值保持为空。
- Garmin 的 VO₂ max 估算，单位为 mL/kg/min，按 Garmin 返回的通用、骑行或划船类别显示。Garmin 未标注具体运动时会显示为通用估算。体能年龄显示截至所选结束日期的最新可用估算。
- Strava 活动摘要支持按日期和运动类型查询，可读取距离、时长及导出中有记录的平均和最高心率。导入范围为活动摘要，FIT/GPX 文件、GPS 路线、活动描述和逐秒心率不在其中。

### Codex 提问示例

- 「比较我过去半年的 Garmin 体重和体脂率变化。」
- 「我的最新 VO₂ max 是多少，属于哪个类别，过去 90 天怎么变的？」
- 「列出我本月导入的 Strava 跑步记录，并附上有记录的平均心率。」

## 数据与凭据

每位用户在本机运行应用，并使用自己的 Garmin 密钥。密钥保存在 macOS 钥匙串或 Windows 凭据管理器中，仅在向 Garmin 换取访问令牌时发送给 Garmin。导入的 Strava 活动摘要保存在本地 SQLite 数据库中。通过插件查询时，所请求的数据可以发送给 Codex。项目由独立开发者维护，以 Garmin 和 Strava 为数据来源，应用在本机运行。你可以在桌面应用中移除已保存的密钥、清空导入的 Strava 活动。要撤销 Garmin 密钥，请在 Garmin Connect 中删除它。

## 从源码构建

在 Windows 或 macOS 上使用带 Tk 的 Python 3.12。打开终端，进入仓库目录，激活虚拟环境后运行以下命令。

```sh
python -m pip install -r requirements.txt
python desktop_ui.py
```

用 `python -m unittest discover -s tests` 运行测试。要为当前系统打包 ZIP，先安装 `requirements-build.txt` 中的依赖，再运行 `python scripts/build_desktop.py`。GitHub Actions 会构建并检查三个安装包。
