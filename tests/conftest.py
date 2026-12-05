# tests/conftest.py
"""
Pytest configuration for JARVIS tests.
Adds project root to path for imports.
"""

import os
import sys
import tempfile
from pathlib import Path

_TEST_DATA = Path(tempfile.mkdtemp(prefix="jarvis_test_data_"))
# Tests never touch the user's real data (jarvis_data/): reminders, tasks, history, the activity log
os.environ["JARVIS_USER_DATA"] = str(_TEST_DATA)
os.environ["JARVIS_ACTIVITY_LOG"] = str(_TEST_DATA / "activity.log")
# ...and never call a real local model (tests use a fake Ollama server)
os.environ.pop("JARVIS_LOCAL_LLM", None)

# Add project root and jarvis folder to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))
sys.path.insert(0, str(project_root / "jarvis"))
sys.path.insert(0, str(project_root / "jarvis" / "core"))
