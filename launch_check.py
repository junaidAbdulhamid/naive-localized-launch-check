"""Compare fictional library launch metrics only where event definitions match."""
import argparse
from fractions import Fraction
import json
from pathlib import Path
import re
import sys

FIELDS = ("locale", "variant", "window", "contract", "eligible", "completed")
VARIANTS = ("control", "draft")
SIGNATURE = ("event", "revision", "denominator")


def keys(obj, required, label):
    if not isinstance(obj, dict) or set(obj) != set(required):
        raise ValueError(f"{label} needs exactly {', '.join(required)}")


def make_report(fixture):
    keys(fixture, ("groups",), "fixture")
    if not isinstance(fixture["groups"], list) or not fixture["groups"]:
        raise ValueError("groups must be a nonempty list")
    groups = {}
    for row in fixture["groups"]:
        keys(row, FIELDS, "group")
        locale = row["locale"]
        if not isinstance(locale, str) or not re.fullmatch(r"[a-z]{2}-[A-Z]{2}", locale):
            raise ValueError("locale must use language-REGION form")
        if row["variant"] not in VARIANTS:
            raise ValueError("unknown variant")
        keys(row["contract"], SIGNATURE, "event contract")
        for value in (row["window"], *row["contract"].values()):
            if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9_.-]{1,80}", value):
                raise ValueError("invalid window or contract label")
        eligible, completed = row["eligible"], row["completed"]
        if type(eligible) is not int or type(completed) is not int or not 0 <= completed <= eligible:
            raise ValueError("counts must be integers with 0 <= completed <= eligible")
        pair = groups.setdefault(locale, {})
        if row["variant"] in pair:
            raise ValueError(f"duplicate {locale}/{row['variant']}")
        pair[row["variant"]] = row

    results = []
    for locale, pair in sorted(groups.items()):
        item = {"locale": locale}
        reasons = []
        if len(pair) < 2:
            reasons.append("missing " + next(variant for variant in VARIANTS if variant not in pair))
        else:
            before, after = (pair[key] for key in VARIANTS)
            if before["window"] != after["window"]:
                reasons.append("different observation window")
            for field in SIGNATURE:
                if before["contract"][field] != after["contract"][field]:
                    reasons.append("different " + field)
            reasons.extend(f"{key} has zero eligible" for key in VARIANTS if pair[key]["eligible"] == 0)
        if reasons:
            item.update(status="HOLD", reasons=reasons)
        else:
            item.update(status="COMPARABLE", reasons=[])
            rates = {}
            for key in VARIANTS:
                counts = pair[key]
                count = counts["completed"]
                total = counts["eligible"]
                rates[key] = Fraction(count, total)
                item[key] = {"completed": count, "eligible": total, "rate": str(rates[key])}
            item["delta_percentage_points"] = str((rates["draft"] - rates["control"]) * 100)
        results.append(item)

    return {
        "comparable": sum(row["status"] == "COMPARABLE" for row in results),
        "hold": sum(row["status"] == "HOLD" for row in results),
        "locales": results,
    }


def unique_object(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError(f"duplicate JSON key: {key}")
        obj[key] = value
    return obj


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("fixture", type=Path)
    args = parser.parse_args()
    try:
        fixture = json.loads(args.fixture.read_text(encoding="utf-8"), object_pairs_hook=unique_object)
        report = make_report(fixture)
    except (OSError, ValueError, RecursionError) as exc:
        print(f"Launch check: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(report, indent=2))
    return 1 if report["hold"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
