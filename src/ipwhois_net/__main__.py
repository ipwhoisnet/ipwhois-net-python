"""Command line: ``ipwhois-net 8.8.8.8``, ``ipwhois-net example.com`` or just ``ipwhois-net`` for your own IP."""

from __future__ import annotations

import argparse
import json
import os
import sys
from typing import List, Optional

from . import IPWhois, IPWhoisError, __version__


def main(argv: Optional[List[str]] = None) -> int:
    p = argparse.ArgumentParser(prog="ipwhois-net", description="Look up an IP address, domain or URL on IPWHOIS.net.")
    p.add_argument("query", nargs="?", help="IP address, domain or URL. Empty: your own IP.")
    p.add_argument("--json", action="store_true", help="print the raw JSON answer")
    p.add_argument("--key", default=os.environ.get("IPWHOIS_KEY", ""), help="API key (default: $IPWHOIS_KEY)")
    p.add_argument("--version", action="version", version="%(prog)s " + __version__)
    a = p.parse_args(argv)
    ipw = IPWhois(api_key=a.key)
    try:
        if a.query:
            r = ipw.lookup(a.query)
            s, listed = r.get("server") or {}, (r.get("blacklist") or {}).get("listed")
        else:
            s, listed = ipw.my_ip(), None
            r = s
    except IPWhoisError as e:
        print("error: " + e.message, file=sys.stderr)
        return 1
    if a.json:
        print(json.dumps(r, indent=2, ensure_ascii=False))
        return 0
    rows = [
        ("IP", s.get("ip")),
        ("Network", " · ".join(x for x in [s.get("isp"), "AS%s" % s["asn"] if s.get("asn") else ""] if x)),
        ("Organization", s.get("organization") if s.get("organization") != s.get("isp") else ""),
        ("Type", s.get("type")),
        ("Location", ", ".join(dict.fromkeys(x for x in [s.get("city"), s.get("region"), s.get("country")] if x))),
        ("Blacklist", "" if listed is None else ("listed" if listed else "not listed")),
        ("Report", r.get("report_url") or s.get("report_url")),
    ]
    for k, v in rows:
        if v:
            print("%-13s %s" % (k, v))
    return 0


if __name__ == "__main__":
    sys.exit(main())
