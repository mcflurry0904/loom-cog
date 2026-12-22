import pytest

from loom_cog.primitives import Tools
from loom_cog.specs import DEFAULT_PRINT, load_specs


@pytest.fixture(scope="session")
def cfg():
    return load_specs()


@pytest.fixture(scope="session")
def tools(cfg):
    return Tools(cfg, cfg.processes[DEFAULT_PRINT])
