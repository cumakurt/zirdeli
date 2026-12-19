"""
CLI entry point: python -m zirdeli <URL> [--config PATH] [--skip-stress] [--stress-mode MODE]
[--aggressive] [--stress-all-urls] [--force] [--accept-responsibility]
"""

import argparse
import sys
from pathlib import Path

from zirdeli.constants import APP_NAME, VERSION
from zirdeli.pipeline import main_sync

VALID_STRESS_MODES: tuple[str, ...] = ("resource_aware", "max_traffic", "until_failure", "ramp_up")

LEGAL_DISCLAIMER = """
  ─────────────────────────────────────────────────────────────────────────
  LEGAL NOTICE — Authorized use only
  ─────────────────────────────────────────────────────────────────────────
  • Target must be legal and authorized (you have explicit permission).
  • Test must be in scope (e.g. penetration test, capacity planning).
  • You assume full legal responsibility for this test.
  ─────────────────────────────────────────────────────────────────────────
"""


def _require_legal_consent(accept_responsibility: bool) -> bool:
    """Show legal disclaimer and require consent. Return True to continue."""
    if accept_responsibility:
        return True
    if not sys.stdin.isatty():
        print(LEGAL_DISCLAIMER)
        print("  Non-interactive: use --accept-responsibility to run.")
        sys.exit(1)
    print(LEGAL_DISCLAIMER)
    try:
        answer = input("  Accept? [y/N] ").strip().lower()
    except (EOFError, KeyboardInterrupt):
        print("\n  Aborted.")
        sys.exit(0)
    if answer in ("y", "yes"):
        return True
    print("  Declined. Exiting.")
    sys.exit(0)


def main() -> None:
    parser = argparse.ArgumentParser(
        prog=APP_NAME,
        description="HTTP/HTTPS stress and traffic amplification analysis. Authorized targets and capacity planning only. NOT a DDoS tool.",
    )
    parser.add_argument("--webgui", action="store_true", help="Start local web portal")
    parser.add_argument("url", nargs="?", help="Start URL (e.g. https://www.example.com)")
    parser.add_argument("--config", "-c", type=Path, default=None, help="Config file (YAML)")
    parser.add_argument("--skip-stress", action="store_true", help="Only crawl and report; do not run stress")
    parser.add_argument("--fresh", action="store_true", help="Ignore cached crawl data and run a new crawl")
    parser.add_argument(
        "--stress-mode",
        choices=VALID_STRESS_MODES,
        default=None,
        help="Stress mode: resource_aware (default), max_traffic, until_failure, ramp_up",
    )
    parser.add_argument(
        "--aggressive",
        action="store_true",
        default=None,
        help="Disable kill_switch and allow high/unlimited RPS (authorized use only).",
    )
    parser.add_argument(
        "--stress-all-urls",
        action="store_true",
        default=None,
        help="Stress all discovered URLs instead of only top N (more traffic).",
    )
    parser.add_argument(
        "--force",
        "-f",
        action="store_true",
        help="Force mode: run until target stops responding (until_failure, toughest scenarios, no time limit). Authorized use only.",
    )
    parser.add_argument(
        "--accept-responsibility",
        action="store_true",
        help="Skip legal consent prompt (e.g. for non-interactive/CI). You still accept responsibility.",
    )
    parser.add_argument("--version", "-v", action="version", version=f"{APP_NAME} {VERSION}")
    args = parser.parse_args()
    if args.webgui:
        if any(value for key, value in vars(args).items() if key not in {"webgui", "config"}):
            parser.error("--webgui only accepts --config")
        from zirdeli.webgui import serve

        serve(args.config)
        return
    if args.url is None:
        parser.error("a URL is required unless using --webgui")

    if not _require_legal_consent(args.accept_responsibility):
        return

    main_sync(
        args.url,
        config_path=args.config,
        skip_stress=args.skip_stress,
        fresh_crawl=args.fresh,
        stress_all_urls=args.stress_all_urls,
        stress_mode=args.stress_mode,
        aggressive=args.aggressive,
        force=args.force,
    )


if __name__ == "__main__":
    main()
