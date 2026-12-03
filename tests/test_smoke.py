"""Smoke tests to verify basic package structure and test runner setup."""


def test_src_package_importable() -> None:
    """Verify that top-level source packages can be imported."""
    import src
    import src.contracts
    import src.ingest
    import src.simulators

    assert src is not None
    assert src.contracts is not None
    assert src.ingest is not None
    assert src.simulators is not None
