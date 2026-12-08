"""Local development entry point: `python -m mellow`."""

import uvicorn

from mellow.app import create_app
from mellow.config import load_settings
from mellow.log import configure_logging


def main() -> None:
    settings = load_settings()
    configure_logging(settings)
    uvicorn.run(
        create_app(settings),
        host=str(settings.host),
        port=settings.port,
        log_level=settings.log_level.lower(),
        # Use our redacting JSON handler; our middleware logs requests without query strings.
        log_config=None,
        access_log=False,
    )


if __name__ == "__main__":
    main()
