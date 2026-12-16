"""Superseded by tools/gen-block-list.py, the ONE script that builds everything from ENGINE's catalog block list (supabase/functions/_shared/blocked_views.ts is one of its outputs).
This stub only forwards, so an old command line still works:   python tools/gen-blocked-views.py   ==   python tools/gen-block-list.py   (no --list: the committed copy is read, nothing else is regenerated)."""
import runpy
import sys
from pathlib import Path

sys.exit(runpy.run_path(str(Path(__file__).with_name("gen-block-list.py")), run_name="gen_block_list")["main"]([]))
