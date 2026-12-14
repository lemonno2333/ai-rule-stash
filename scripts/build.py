#!/usr/bin/env python3
"""Build curated Stash and Clash AI rulesets from upstream sources and local overrides."""

from __future__ import annotations

import subprocess
import urllib.request
from dataclasses import dataclass
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
CONFIG_DIR = ROOT / "config"
STASH_DIR = ROOT / "rules" / "stash"
CLASH_DIR = ROOT / "rules" / "clash"

TYPE_ORDER = {
    "DOMAIN": 0,
    "DOMAIN-SUFFIX": 1,
    "DOMAIN-KEYWORD": 2,
    "IP-CIDR": 3,
    "IP-CIDR6": 4,
    "IP-ASN": 5,
}
IP_TYPES = {"IP-CIDR", "IP-CIDR6", "IP-ASN"}


@dataclass(frozen=True)
class Rule:
    rtype: str
    value: str
    options: tuple[str, ...] = ()

    @classmethod
    def parse(cls, raw: str) -> Rule:
        parts = [p.strip() for p in raw.split(",") if p.strip()]
        if len(parts) < 2:
            raise ValueError(f"Invalid rule line: {raw!r}")
        rtype = parts[0].upper()
        value = parts[1].lower()
        opts = [p.lower() for p in parts[2:]]
        if rtype in IP_TYPES and "no-resolve" not in opts:
            opts.append("no-resolve")
        return cls(rtype=rtype, value=value, options=tuple(opts))

    @property
    def key(self) -> tuple[str, str]:
        return (self.rtype, self.value)

    def format(self) -> str:
        parts = [self.rtype, self.value, *self.options]
        return ",".join(parts)


def fetch_text(url: str) -> str:
    """Fetch remote text using urllib with a curl fallback for macOS certs."""
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "stash-ai-builder/1.0"})
        with urllib.request.urlopen(req, timeout=20) as resp:
            return resp.read().decode("utf-8")
    except Exception:
        return subprocess.check_output(["curl", "-fsSL", url], text=True, timeout=20)


def is_covered_by_suffix(rule: Rule, suffixes: set[str]) -> bool:
    """Return True if a DOMAIN or narrower DOMAIN-SUFFIX is covered by a broader DOMAIN-SUFFIX."""
    if rule.rtype not in ("DOMAIN", "DOMAIN-SUFFIX"):
        return False
    parts = rule.value.split(".")
    start = 0 if rule.rtype == "DOMAIN" else 1
    for i in range(start, len(parts)):
        if ".".join(parts[i:]) in suffixes:
            return True
    return False


def build_ruleset(cfg_path: Path) -> None:
    cfg = yaml.safe_load(cfg_path.read_text(encoding="utf-8"))
    stem = cfg_path.stem
    name = cfg.get("name", stem)
    desc = cfg.get("description", "")
    upstream_url = cfg["upstream"]

    exclude_types = {t.upper() for t in cfg.get("exclude_types", [])}
    exclude_keys = {Rule.parse(r).key for r in cfg.get("exclude", [])}
    include_rules = [Rule.parse(r) for r in cfg.get("include", [])]

    upstream_text = fetch_text(upstream_url)
    raw_lines = [
        line.strip()
        for line in upstream_text.splitlines()
        if line.strip() and not line.strip().startswith("#")
    ]

    kept: list[Rule] = []
    excluded_count = 0
    for line in raw_lines:
        rule = Rule.parse(line)
        if rule.rtype in exclude_types or rule.key in exclude_keys:
            excluded_count += 1
            continue
        kept.append(rule)

    merged = kept + include_rules

    # Exact deduplication (preserve first occurrence options)
    unique_map: dict[tuple[str, str], Rule] = {}
    for rule in merged:
        if rule.key not in unique_map:
            unique_map[rule.key] = rule
    unique_rules = list(unique_map.values())

    # Remove narrower DOMAIN / DOMAIN-SUFFIX covered by a broader DOMAIN-SUFFIX
    suffixes = {r.value for r in unique_rules if r.rtype == "DOMAIN-SUFFIX"}
    final_rules = [r for r in unique_rules if not is_covered_by_suffix(r, suffixes)]
    deduped_count = len(merged) - len(final_rules)

    final_rules.sort(key=lambda r: (TYPE_ORDER.get(r.rtype, 99), r.value))
    formatted = [r.format() for r in final_rules]

    STASH_DIR.mkdir(parents=True, exist_ok=True)
    CLASH_DIR.mkdir(parents=True, exist_ok=True)

    stash_header = [
        f"# Name: {name}",
        f"# Description: {desc}",
        f"# Upstream: {upstream_url}",
        f"# Total: {len(formatted)}",
        "",
    ]
    (STASH_DIR / f"{stem}.list").write_text(
        "\n".join(stash_header + formatted) + "\n", encoding="utf-8"
    )

    clash_header = "\n".join(stash_header[:4]) + "\n"
    clash_body = yaml.safe_dump(
        {"payload": formatted}, sort_keys=False, allow_unicode=True
    )
    (CLASH_DIR / f"{stem}.yaml").write_text(
        clash_header + clash_body, encoding="utf-8"
    )

    print(
        f"{stem:8s} | upstream={len(raw_lines):2d} | excluded={excluded_count:2d} | "
        f"included={len(include_rules):2d} | deduped={deduped_count:2d} | final={len(formatted):2d}"
    )


def main() -> None:
    configs = sorted(CONFIG_DIR.glob("*.yaml"))
    if not configs:
        raise SystemExit("No config/*.yaml files found.")
    for cfg_path in configs:
        build_ruleset(cfg_path)


if __name__ == "__main__":
    main()
