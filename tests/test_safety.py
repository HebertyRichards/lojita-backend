import pytest

from tests.safety import is_protected

REAL = "postgresql://owner:pw@ep-calm-sun-123-pooler.us-east-1.aws.neon.tech/loja?sslmode=require"


@pytest.mark.parametrize(
    "test_url",
    [
        REAL,
        "postgresql://owner:pw@ep-calm-sun-123.us-east-1.aws.neon.tech/loja",
        "postgresql://other:x@EP-CALM-SUN-123.us-east-1.aws.neon.tech:5432/loja",
    ],
)
def test_recognises_the_real_database_under_another_address(test_url):
    assert is_protected(test_url, [REAL])


@pytest.mark.parametrize(
    "test_url",
    [
        "postgresql://owner:pw@ep-other-branch-9.us-east-1.aws.neon.tech/loja",
        "postgresql://postgres@127.0.0.1:55432/loja_tests",
    ],
)
def test_accepts_another_database(test_url):
    assert not is_protected(test_url, [REAL])
