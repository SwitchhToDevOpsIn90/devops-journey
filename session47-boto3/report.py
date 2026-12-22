import json
import sys

# Rough monthly list prices in USD. Estimates only.
FLAT = {"unassociated_eips": 3.65, "nat_gateways": 32.0,
        "load_balancers": 16.0, "eks_clusters": 73.0}
NOTE = {"stopped_instances": "disk still bills (size not checked)",
        "s3_buckets": "size not checked"}
PER_GB = {"unattached_volumes": 0.08, "snapshots": 0.05}


def item_cost(check, item):
    if check in FLAT:
        return FLAT[check]
    if check in PER_GB:
        return item["gb"] * PER_GB[check]
    return 0.0


def render(report):
    lines, total, count = [], 0.0, 0
    for r in report:
        if "error" in r:
            lines.append(f"{r['region']:<12} {r['check']:<20} ERROR {r['error']}")
            continue
        for item in r["items"]:
            cost = item_cost(r["check"], item)
            total += cost
            count += 1
            name = item.get("id") or item.get("name") or item.get("ip")
            est = NOTE.get(r["check"]) or f"~${cost:.2f}/mo"
            lines.append(f"{r['region']:<12} {r['check']:<20} {name:<24} {est}")
    lines.append("scanned: " + ", ".join(sorted({r["region"] for r in report})))
    errors = sum(1 for r in report if "error" in r)
    if errors:
        lines.append(f"{errors} error(s): report is incomplete")
    lines.append(f"{count} findings, ~${total:.2f}/month from priced items only")
    return "\n".join(lines), count


def exit_code(report):
    """1 if anything was found or any check errored; an error is never 'clean'."""
    return 1 if any("error" in r or r["items"] for r in report) else 0


if __name__ == "__main__":
    data = json.load(sys.stdin)
    text, count = render(data)
    print(text)
    sys.exit(exit_code(data))
