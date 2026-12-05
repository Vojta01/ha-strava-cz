"""Test bootstrap for the repository.

Parser and client tests must run on a machine without Home Assistant. In that
case register a namespace-style package that points at the component directory
and skips ``__init__.py``. When Home Assistant is installed (CI, HA test
harness) the real package is imported normally.
"""

from __future__ import annotations

import sys
import types
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

try:
    import pytest_homeassistant_custom_component  # noqa: F401
except ImportError:
    pytest_plugins = []
else:
    pytest_plugins = ["pytest_homeassistant_custom_component"]

    @pytest.fixture(autouse=True)
    def auto_enable_custom_integrations(enable_custom_integrations):
        """Load custom integrations in every HA test."""
        yield

try:
    import homeassistant  # noqa: F401
except ImportError:
    COMPONENTS = ROOT / "custom_components"
    if "custom_components" not in sys.modules:
        components = types.ModuleType("custom_components")
        components.__path__ = [str(COMPONENTS)]
        sys.modules["custom_components"] = components
    if "custom_components.strava_cz" not in sys.modules:
        package = types.ModuleType("custom_components.strava_cz")
        package.__path__ = [str(COMPONENTS / "strava_cz")]
        sys.modules["custom_components.strava_cz"] = package
