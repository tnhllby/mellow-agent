from importlib.metadata import version

import mellow


def test_package_version_matches_distribution_metadata() -> None:
    assert mellow.__version__ == version("mellow-agent")
