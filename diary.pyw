#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
diary.pyw - Windows 더블클릭 실행용 래퍼

확장자가 .pyw이면 Windows에서 pythonw.exe로 실행되어
콘솔(검은 창) 없이 바로 GUI 일기장이 열립니다.
"""

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

try:
    from src.main import main
    main()
except SystemExit:
    raise
except Exception:
    import traceback
    try:
        import tkinter.messagebox as mb
        mb.showerror("My Diary 실행 오류", traceback.format_exc())
    except Exception:
        pass
