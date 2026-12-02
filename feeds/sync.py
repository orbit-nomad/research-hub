"""Compatibility launcher for existing feed sync jobs."""
from scripts.feeds.sync import main


if __name__ == '__main__':
    raise SystemExit(main())
