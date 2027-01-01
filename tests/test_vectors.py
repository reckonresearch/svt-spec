"""Every conformance vector, one test each. docs/TRACEABILITY.md maps rules to these IDs."""
import pathlib

import pytest

from svt.vectors import load, run

VECTORS = load(pathlib.Path(__file__).parent.parent / "vectors")


@pytest.mark.parametrize("vector", VECTORS, ids=[v["id"] for v in VECTORS])
def test_vector(vector):
    assert run(vector) is None, vector["title"]
