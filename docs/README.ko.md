# Personal Fitness Connector

[English](../README.md) · [Français](README.fr.md) · [简体中文](README.zh-CN.md) · [日本語](README.ja.md) · **한국어**

[최신 버전 다운로드](https://github.com/FrogHarkness/personal-fitness-connector/releases/latest)

Garmin Connect 기록과 직접 내보낸 Strava 운동 기록을 Codex에서 조회할 수 있는 데스크톱 앱이자 로컬 플러그인입니다. macOS(Apple Silicon, Intel)와 Windows(x64)에서 실행됩니다. 데스크톱 앱은 영어, 프랑스어, 중국어 간체, 일본어, 한국어를 지원합니다.

## 설치 및 연결

1. 컴퓨터에 맞는 ZIP 파일을 내려받아 압축을 풉니다. macOS에서는 **Personal Fitness Connector.app**을 응용 프로그램 폴더로 옮긴 뒤 엽니다. Windows에서는 압축을 푼 폴더를 그대로 유지하고 그 안의 **Personal Fitness Connector.exe**를 실행합니다. 이 커뮤니티 빌드에는 Apple Developer ID 서명과 Windows 게시자 서명이 적용되어 있지 않습니다.
2. [Garmin Connect 개인 API 키](https://connect.garmin.com/app/settings/personalApiToken)를 만듭니다. 앱에 키를 붙여넣고 Garmin 계정 지역을 선택한 다음 **확인 후 저장**을 누릅니다. 앱은 연결을 확인한 뒤 기존 키를 교체합니다. 키를 만들 때 [개인 API 이용 약관](https://developer.garmin.com/gc-developer-program/personal/personal-faq/)을 확인하세요.
3. Strava의 표시 언어를 영어로 설정한 뒤 [계정 데이터를 내보냅니다](https://support.strava.com/en-us/articles/15401919-how-do-i-export-my-strava-data). 앱에서 ZIP 파일이나 그 안의 원본 `activities.csv`를 가져옵니다. 같은 파일을 다시 가져와도 활동 ID가 같으면 기존 항목을 업데이트하거나 그대로 유지합니다.
4. **Codex에 설치**를 누르고 Codex 데스크톱 앱을 완전히 종료한 뒤 다시 실행합니다. 로컬 채팅을 열고 **Personal Fitness Connector**가 아직 활성화되어 있지 않으면 로컬 플러그인 마켓플레이스에서 선택합니다. 이후 앱이나 Windows의 압축 해제 폴더를 옮겼다면 설치 버튼을 다시 누릅니다.

## 조회할 수 있는 데이터

- [Garmin Connect 개인 API](https://developer.garmin.com/gc-developer-program/personal/swagger-docs/)에서 제공하는 운동 기록, 심박수, 안정 시 심박수, 심박 변이도(HRV), 수면, 걸음 수 등을 조회할 수 있습니다. Codex에서 운동 요약을 페이지 단위로 조회하거나 로컬 파일로 저장할 수 있습니다. 조회 범위는 Garmin에서 제공하는 데이터와 기기에 기록된 항목에 따라 달라집니다.
- Garmin의 체성분 기록에서 체중(kg), BMI, 체지방률, 체수분율, 골량, 근육량, 대사 나이와 체중계에 기록된 기타 항목을 확인할 수 있습니다. 기록이 없는 항목은 빈값으로 유지됩니다.
- Garmin의 VO₂ max 추정치(mL/kg/min)에는 Garmin이 반환한 일반, 사이클링, 로잉 분류가 표시됩니다. Garmin이 운동 종류를 지정하지 않으면 일반 추정치로 표시합니다. 피트니스 나이는 조회 종료일을 기준으로 확인할 수 있는 가장 최근 추정치입니다.
- Strava 운동 요약은 날짜 및 운동 종류별로 조회할 수 있습니다. 내보낸 파일에 있는 거리, 운동 시간, 평균 심박수와 최대 심박수가 포함됩니다. FIT·GPX 파일, GPS 경로, 활동 설명, 초 단위 심박수는 가져오기 대상에서 제외됩니다.

### Codex 질문 예시

- “지난 6개월 동안 Garmin에 기록된 체중과 체지방률 추이를 비교해 줘.”
- “가장 최근 VO₂ max 수치와 운동 분류를 알려 주고, 지난 90일간 어떻게 변했는지 보여 줘.”
- “이번 달에 가져온 Strava 러닝 기록을 나열하고 평균 심박수가 있는 경우 함께 보여 줘.”

## 데이터 및 자격 증명

각 사용자는 자신의 기기에서 앱을 실행하고 본인의 Garmin 키를 사용합니다. 키는 macOS 키체인 또는 Windows 자격 증명 관리자에 저장되며, 액세스 토큰을 발급받을 때 Garmin으로 전송됩니다. 가져온 Strava 운동 요약은 로컬 SQLite 데이터베이스에 저장됩니다. 플러그인에서 조회를 요청한 데이터는 Codex로 전송될 수 있습니다. 이 독립 프로젝트는 Garmin과 Strava를 데이터 출처로 사용하며, 데스크톱 앱과 플러그인은 별도의 호스팅 서비스 없이 실행됩니다. 데스크톱 앱에서 저장된 키와 가져온 Strava 기록을 지울 수 있습니다. Garmin 키 자체를 폐기하려면 Garmin Connect에서 삭제하세요.

## 소스 코드에서 빌드

Windows 또는 macOS에서 Tk를 사용할 수 있는 Python 3.12가 필요합니다. 이 저장소 디렉터리에서 터미널을 열어 가상 환경을 활성화하고 아래 명령을 실행합니다.

```sh
python -m pip install -r requirements.txt
python desktop_ui.py
```

테스트는 `python -m unittest discover -s tests`로 실행합니다. 현재 플랫폼용 ZIP을 만들려면 `requirements-build.txt`의 의존성을 설치하고 `python scripts/build_desktop.py`를 실행합니다. GitHub Actions는 세 가지 설치용 ZIP을 빌드하고 검증합니다.
