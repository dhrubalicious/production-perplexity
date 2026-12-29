"""Run from backend via uv run python -m scripts.migrate_test_db."""

from alembic.config import Config
from sqlalchemy.engine import make_url

from alembic import command
from app.core.config import get_settings


def main() -> None:
    settings = get_settings()
    if not settings.TEST_DATABASE_URL:
        raise SystemExit("Configure TEST_DATABASE_URL first.")
    test = make_url(settings.TEST_DATABASE_URL.get_secret_value())
    app = make_url(settings.DATABASE_URL.get_secret_value())
    if test.drivername != "mysql+asyncmy" or not (test.database or "").endswith("_test") or test.database == app.database:
        raise SystemExit("Specify a separate MySQL database ending in _test.")
    # Alembic env.py reads the cached settings in this process only.
    settings.DATABASE_URL = settings.TEST_DATABASE_URL
    config = Config("alembic.ini")
    command.upgrade(config, "head")
    command.check(config)


if __name__ == "__main__":
    main()
