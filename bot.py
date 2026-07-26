import structlog

from core.config import Settings

log = structlog.get_logger()


def main() -> None:
    settings = Settings()
    log.info("bot.starting", company=settings.company_name)


if __name__ == "__main__":
    main()
