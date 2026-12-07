# Personal Fitness Connector

[English](../README.md) · [Français](README.fr.md) · [简体中文](README.zh-CN.md) · **日本語** · [한국어](README.ko.md)

[最新版をダウンロード](https://github.com/FrogHarkness/personal-fitness-connector/releases/latest)

Garmin Connect の履歴と、自分の Strava からエクスポートしたアクティビティを利用できるデスクトップアプリです。ローカルの Codex プラグインとしても使えます。macOS（Apple Silicon または Intel）と Windows（x64）に対応しています。デスクトップアプリの表示言語は英語、フランス語、簡体字中国語、日本語、韓国語から選べます。

## インストールと接続

1. お使いの環境に合った ZIP をダウンロードして展開します。macOS では **Personal Fitness Connector.app** を「アプリケーション」フォルダに移してから開きます。Windows では **Personal Fitness Connector.exe** を起動し、展開したフォルダ内のファイルは同じ場所に置いておきます。コミュニティ配布版の macOS 用ビルドには Apple Developer ID による署名がなく、Windows 用ビルドには発行元署名がありません。
2. [Garmin Connect 個人用 API キー](https://connect.garmin.com/app/settings/personalApiToken)を作成します。アプリにキーを貼り付け、Garmin Connect アカウントの地域を選択して **確認して保存** をクリックします。保存済みのキーを置き換える場合は、先に新しいキーで接続を確認します。キーの作成時に利用条件を確認してください。[Personal API の利用条件と FAQ](https://developer.garmin.com/gc-developer-program/personal/personal-faq/)
3. Strava の履歴を取り込むには、言語を英語に設定して[アカウントデータをエクスポート](https://support.strava.com/en-us/articles/15401919-how-do-i-export-my-strava-data)します。アプリでエクスポートした ZIP、またはその中にある元の `activities.csv` を読み込みます。同じファイルを再度読み込むと、同じ Strava アクティビティ ID の記録が必要に応じて更新され、重複して追加されることはありません。
4. **Codex にインストール** をクリックし、Codex デスクトップアプリを完全に終了してから再起動します。ローカルチャットを開き、接続がまだ有効になっていなければ、ローカルのプラグインマーケットプレイスで **Personal Fitness Connector** を選択します。インストール後に Mac アプリや Windows の展開フォルダを移動した場合は、もう一度 **Codex にインストール** をクリックしてください。

## 利用できるデータ

- Garmin のアクティビティ履歴、心拍数、安静時心拍数、心拍変動（HRV）、睡眠、歩数などを取得できます。Codex ではアクティビティの概要をページ単位で取得したり、ローカルファイルに保存したりできます。取得できる項目は Garmin の提供範囲やデバイスに記録されたデータに応じて変わります。[Garmin Connect Personal API リファレンス](https://developer.garmin.com/gc-developer-program/personal/swagger-docs/)
- Garmin の体組成の履歴には、体重（kg）、BMI、体脂肪率、体水分率、骨量、筋肉量、代謝年齢など、体組成計で記録された項目が含まれます。測定されていない項目は欠損値のまま扱います。
- Garmin の推定最大酸素摂取量（VO₂ max）を mL/kg/min 単位で取得できます。Garmin が返した区分に従って、一般、サイクリング、ローイングとして表示します。Garmin がスポーツ種目を特定しなかった値は、一般の推定値として表示します。フィットネス年齢は、指定した終了日までに取得できる最新の推定値です。
- Strava のアクティビティ概要は、日付やスポーツ種目で絞り込めます。エクスポートに含まれていれば、距離、時間、平均心拍数、最大心拍数も利用できます。読み込み対象はアクティビティの概要で、FIT・GPX ファイル、GPS ルート、説明文、秒単位の心拍数は対象外です。

### Codex への質問例

- 「Garmin に記録された過去半年の体重と体脂肪率の推移を比較して」
- 「最新の VO₂ max とその区分、過去 90 日間の変化を教えて」
- 「読み込んだ Strava の今月のランニングを一覧にして。平均心拍数があるものは、それも表示して」

## データと資格情報

アプリは各ユーザーのデバイスで動作し、ユーザー自身の Garmin キーを使用します。キーは macOS のキーチェーンまたは Windows の資格情報マネージャーに保存され、アクセストークンの取得時に Garmin に送信されます。読み込んだ Strava のアクティビティ概要はローカルの SQLite データベースに保存されます。プラグインを通じて照会したデータは Codex に送信される場合があります。このプロジェクトは独立して開発されており、Garmin と Strava をデータの取得元として使用しています。プロジェクト独自のホスティングサービスはありません。デスクトップアプリから、保存したキーや読み込んだ Strava のアクティビティを削除できます。Garmin キー自体を失効させるには、Garmin Connect でキーを削除してください。

## ソースから実行・ビルド

Windows または macOS で、Tk が使える Python 3.12 を用意します。ターミナルでリポジトリのディレクトリを開き、仮想環境を有効にして以下を実行してください。

```sh
python -m pip install -r requirements.txt
python desktop_ui.py
```

テストは `python -m unittest discover -s tests` で実行できます。使用中のプラットフォーム向けの ZIP をビルドするには、`requirements-build.txt` の依存関係をインストールし、`python scripts/build_desktop.py` を実行します。GitHub Actions では 3 種類のアーカイブをビルドして検証しています。
