# 📔 My Diary - Lightweight Cross-Platform Diary App

윈도우/리눅스에서 동작하는 가볍고 군더더기 없는 일기장 애플리케이션입니다.

## ✨ 주요 기능

- **로컬 저장**: SQLite 데이터베이스 (`~/.local/share/diary-app/diary.db`)
- **마크다운 작성/미리보기**: 실시간 렌더링 지원
- **달력 네비게이션**: 월별 이동, 오늘 하이라이트
- **기분/태그 기록**: 이모지 기분, 해시태그 분류
- **전문 검색**: 내용/태그/기분 통합 검색
- **마크다운 내보내기**: 전체 일기 일괄 내보내기
- **다크/라이트 모드**: 시스템 테마 연동 또는 수동 전환
- **자동 저장(초안)**: 30초마다 임시 저장으로 데이터 손실 방지
- **WAL 모드**: 동시 접속 안전성 및 크래시 복구 강화
- **키보드 단축키**: 전 기능 단축키 지원

## 🚀 빠른 시작

### 필수 조건
- Python 3.10 이상

### 설치 및 실행
```bash
# 저장소 클론
git clone https://github.com/your-username/diary-app.git
cd diary-app

# 가상환경 생성 및 의존성 설치
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
pip install -e ".[dev]"

# 실행
python run.py
```

### 배포용 단일 실행 파일 생성 (선택)
```bash
pip install nuitka
python -m nuitka --standalone --onefile --enable-plugin=tk-inter --windows-icon-from-ico=assets/icon.ico run.py
# 생성물: run.exe (Windows) / run.bin (Linux)
```

## ⌨️ 키보드 단축키

| 단축키 | 기능 |
|--------|------|
| `Ctrl+N` | 새 일기 작성 |
| `Ctrl+S` | 저장 (에디터에서) |
| `Ctrl+F` | 검색창 포커스 |
| `Ctrl+E` | 마크다운 내보내기 |
| `Ctrl+D` | 다크/라이트 모드 토글 |
| `Delete` | 선택된 일기 삭제 |
| `Enter` | 선택된 일기 열기 |
| `Escape` | 다이얼로그 닫기 / 검색 초기화 |

## 📁 데이터 위치

| OS | 경로 |
|----|------|
| Linux | `~/.local/share/diary-app/diary.db` |
| Windows | `%APPDATA%\diary-app\diary.db` |

## 🛠 개발 환경 설정

```bash
# 개발 의존성 설치
pip install -e ".[dev]"

# 코드 포맷팅
black src tests
ruff check src tests

# 테스트 실행
pytest -v --cov=src
```

## 📦 프로젝트 구조

```
diary-app/
├── .github/workflows/test.yml   # CI/CD (Windows + Ubuntu)
├── src/
│   ├── __init__.py
│   ├── main.py                  # 진입점
│   ├── db.py                    # DB 계층 (WAL 모드, CRUD)
│   ├── config.py                # 설정 관리 (테마, 자동저장 등)
│   ├── ui/
│   │   ├── __init__.py
│   │   ├── main_window.py       # 메인 윈도우
│   │   ├── editor_dialog.py     # 작성/수정 다이얼로그
│   │   ├── preview_pane.py      # 마크다운 미리보기
│   │   └── widgets.py           # 커스텀 위젯
│   └── utils/
│       ├── __init__.py
│       ├── date_utils.py
│       └── exporter.py
├── tests/
│   ├── __init__.py
│   ├── test_db.py
│   ├── test_config.py
│   └── test_utils.py
├── assets/
│   └── icon.png
├── pyproject.toml
├── run.py
└── LICENSE
```

## 🔧 기술 스택

- **GUI**: `tkinter` (표준 라이브러리)
- **DB**: `sqlite3` (WAL 모드, 표준 라이브러리)
- **마크다운**: `markdown2` (가벼운 파서)
- **HTML 렌더링**: `tkinterweb` (미리보기용, 선택적)
- **테스트**: `pytest`, `pytest-cov`
- **린팅/포맷**: `ruff`, `black`

## 📄 라이선스

MIT License - 자유롭게 사용, 수정, 배포 가능합니다.

---

**Made with ❤️ for personal productivity**