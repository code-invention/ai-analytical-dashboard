import pytest

from aiad.synthetic.generator import Rows, generate


@pytest.fixture(scope="session")
def synthetic_rows() -> Rows:
    """Small synthetic dataset for tenant 'tenant-a'; build it once per session."""
    return generate("tenant-a", 24, "small")
