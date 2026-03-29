from __future__ import annotations

import argparse
import importlib
import sys
from pathlib import Path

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


def _run_sources(config: dict) -> list:
    all_items: list = []
    for entry in config.get("sources", []):
        if not entry.get("enabled", True):
            continue
        source_type = entry["type"]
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

    config_path = args.config
    if not config_path.is_file():
        print(f"Config not found: {config_path}", file=sys.stderr)
        return 1

    try:
        from dotenv import load_dotenv

        load_dotenv(config_path.parent / ".env")
    except ImportError:
        pass

    config = _load_config(config_path)

    items = _run_sources(config)

    openai_cfg = config.get("openai", {})
    model = openai_cfg.get("model", "gpt-4o-mini")
    api_key = openai_cfg.get("api_key")

    digest = summarize_items(items, api_key=api_key, model=model)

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


if __name__ == "__main__":
    raise SystemExit(main())
