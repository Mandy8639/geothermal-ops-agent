import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest  # noqa: E402

from app.agent import OpsAgent  # noqa: E402


@pytest.fixture(scope="module")
def agent():
    return OpsAgent()
