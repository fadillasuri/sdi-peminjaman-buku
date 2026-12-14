import pytest

from app import create_app


@pytest.fixture
def client(tmp_path):
    app = create_app({"DB_PATH": str(tmp_path / "test.db"), "TESTING": True,
                      "APP_VERSION": "1.0.0", "GIT_COMMIT": "abc1234", "APP_ENV": "test"})
    return app.test_client()
