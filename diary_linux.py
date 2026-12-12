#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
diary_linux.py - Linux 더블클릭/메뉴 실행용 래퍼

.desktop 파일이나 파일 관리자에서 실행될 때 올바른 모듈 경로로
GUI 일기장을 띄웁니다. 오류는 stderr로 출력됩니다.
"""

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

# Linux 디스플레이 서버 환경 보정 (Wayland에서 Tk가 실패할 경우 X11 강제)
if sys.platform.startswith("linux") and not os.environ.get("DISPLAY"):
    os.environ.setdefault("GDK_BACKEND", "x11")

try:
    from src.main import main
    main()
except SystemExit:
    raise
except Exception:
    import traceback
    traceback.print_exc()
    sys.exit(1)
