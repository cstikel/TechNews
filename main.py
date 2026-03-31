from __future__ import annotations

import argparse
import importlib
import sys
from pathlib import Path
from typing import Callable

import yaml

from helpers.summarize import summarize_items


def _deep_merge(base: dict, override: dict) -> dict:
    out = dict(base)
    for key, value in override.items():
        if key in out and isinstance(out[key], dict) and isinstance(value, dict):
            out[key] = _deep_merge(out[key], value)
        else:
            out[key] = value
    return out


def _load_config(path: Path) -> dict:
    with path.open(encoding="utf-8") as f:
        data = yaml.safe_load(f)
    cfg = data if isinstance(data, dict) else {}
    local_path = path.parent / "config.local.yaml"
    if local_path.is_file():
        with local_path.open(encoding="utf-8") as f:
            local = yaml.safe_load(f)
        if isinstance(local, dict):
            cfg = _deep_merge(cfg, local)
    return cfg


def _merge_source_config(config: dict, entry: dict) -> dict:
    """Overlay per-source YAML onto api_keys.<type> defaults."""
    source_type = entry.get("type")
    if not source_type:
        raise ValueError("Each source entry must have a 'type' field")
    base = dict(config.get("api_keys", {}).get(source_type, {}))
    for key, value in entry.items():
        if key in ("type", "enabled"):
            continue
        base[key] = value
    return base


def _print_progress(step: int, total: int, label: str) -> None:
    """Render a single-line ASCII progress bar."""
    width = 30
    safe_total = max(total, 1)
    safe_step = min(max(step, 0), safe_total)
    ratio = safe_step / safe_total
    filled = int(width * ratio)
    bar = "#" * filled + "-" * (width - filled)
    percent = int(ratio * 100)
    line = f"\r[{bar}] {percent:3d}% | {label}"
    print(line, end="", flush=True)
    if safe_step >= safe_total:
        print()


def _run_sources(config: dict, status_cb: Callable[[str], None] | None = None) -> list:
    all_items: list = []
    for entry in config.get("sources", []):
        if not entry.get("enabled", True):
            continue
        source_type = entry["type"]
        source_name = entry.get("subreddit", source_type)
        if status_cb:
            status_cb(f"Fetching {source_type}:{source_name}")
        module = importlib.import_module(f"sources.{source_type}")
        fetch = getattr(module, "fetch")
        merged = _merge_source_config(config, entry)
        items = fetch(merged)
        if not isinstance(items, list):
            raise TypeError(f"sources.{source_type}.fetch must return a list")
        all_items.extend(items)
    return all_items


def main() -> int:
    parser = argparse.ArgumentParser(description="Daily digest from configured sources")
    parser.add_argument(
        "--config",
        type=Path,
        default=Path(__file__).resolve().parent / "config.yaml",
        help="Path to config YAML",
    )
    args = parser.parse_args()

    total_steps = 5
    current_step = 0
    progress_started = False

    def stage(label: str, step: int | None = None) -> None:
        nonlocal current_step, progress_started
        if step is not None:
            current_step = step
        _print_progress(current_step, total_steps, label)
        progress_started = True

    config_path = args.config
    try:
        # 1) Parse / validate config path
        if not config_path.is_file():
            print(f"Config not found: {config_path}", file=sys.stderr)
            return 1
        stage(f"Validated config path: {config_path.name}", 1)

        # 2) Load env + config
        try:
            from dotenv import load_dotenv

            load_dotenv(config_path.parent / ".env")
        except ImportError:
            pass
        config = _load_config(config_path)
        stage("Loaded environment and configuration", 2)

        # 3) Fetch sources (with per-source sub-status)
        stage("Fetching sources", 3)
        items = _run_sources(config, status_cb=lambda msg: stage(msg, 3))
        stage(f"Fetched {len(items)} item(s)", 3)

        # 4) Summarize
        stage("Summarizing with OpenAI", 4)
        openai_cfg = config.get("openai", {})
        model = openai_cfg.get("model", "gpt-4o-mini")
        api_key = openai_cfg.get("api_key")
        digest = summarize_items(items, api_key=api_key, model=model)

        # 5) Output
        stage("Writing output", 5)
        out_cfg = config.get("output", {})
        if out_cfg.get("print", True):
            print(digest)

        digest_path = out_cfg.get("digest_file")
        if digest_path:
            path = Path(digest_path)
            if not path.is_absolute():
                path = config_path.parent / path
            path.write_text(digest + "\n", encoding="utf-8")
        return 0
    except Exception as exc:
        if progress_started:
            sys.stderr.write("\n")
        print(f"Run failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
