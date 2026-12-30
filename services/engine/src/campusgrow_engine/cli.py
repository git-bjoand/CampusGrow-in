from __future__ import annotations

import argparse
import json
import sys

from loguru import logger

from campusgrow_engine.crawler.pipeline import run_crawler
from campusgrow_engine.crawler.schemas import TargetType


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="campusgrow-crawler",
        description="CLI runner crawler loker & lomba CampusGrow-in.",
    )
    parser.add_argument(
        "--target",
        choices=["all", "job", "competition"],
        default="all",
        help="Jenis target crawler (default: all).",
    )
    parser.add_argument(
        "--source",
        default=None,
        help="Filter slug sumber tertentu di tabel crawl_sources.",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Batas maksimal kandidat URL per sumber.",
    )
    parser.add_argument(
        "--keyword",
        action="append",
        dest="keywords",
        default=None,
        help="Override kata kunci pencarian (bisa diulang).",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    target: TargetType | None = None if args.target == "all" else args.target

    logger.info("Memulai campusgrow-crawler (target={}, source={})", args.target, args.source)
    summary = run_crawler(
        target_type=target,
        source_slug=args.source,
        limit_per_source=args.limit,
        keywords_override=args.keywords,
    )
    print(json.dumps(summary.model_dump(), indent=2))
    return 1 if summary.errors and summary.sources_processed == 0 else 0


if __name__ == "__main__":
    sys.exit(main())
