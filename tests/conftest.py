
import pytest

from app import create_app


@pytest.fixture
def app(tmp_path):
    """
    Membuat aplikasi Flask khusus pengujian
    dengan database sementara.
    """

    app = create_app({
        "TESTING": True,
        "DB_PATH": str(tmp_path / "test.db"),
        "APP_VERSION": "1.0.0",
        "GIT_COMMIT": "abc1234",
        "APP_ENV": "test",
        "SECRET_KEY": "test-secret-key",
    })

    yield app


@pytest.fixture
def client(app):
    """
    Menyediakan test client untuk menguji endpoint Flask.
    """

    return app.test_client()
