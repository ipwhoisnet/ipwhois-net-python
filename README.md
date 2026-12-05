# ipwhois-net

Official Python client for the [IPWHOIS.net API](https://ipwhois.net/api): where an IP address is, which network owns it, what kind of connection it is, whether it is on the blacklist, and who made a MAC address.

Standard library only, no dependencies. Python 3.9 or newer. Typed.

```
pip install ipwhois-net
```

## Quick start

```python
from ipwhois_net import IPWhois

ipw = IPWhois()  # no key needed for lookup() and my_ip()

r = ipw.lookup("github.com")
print(r["server"]["ip"], r["server"]["isp"], r["server"]["country"], r["blacklist"]["listed"])

me = ipw.my_ip()
print(me["ip"], me["city"])
```

With a free API key from [ipwhois.net/account/api](https://ipwhois.net/account/api) you get the full API:

```python
import os
from ipwhois_net import IPWhois

ipw = IPWhois(api_key=os.environ["IPWHOIS_KEY"])

ip = ipw.ip("8.8.8.8")
print(ip["location"]["city"], ip["network"]["asn"], ip["network"]["connection_type"])

print(ipw.blacklist("185.220.101.4")["listed"])
print(ipw.mac("00:1A:2B:3C:4D:5E")["vendor"]["company"])
print(ipw.asn("AS15169")["name"])
```

## Command line

```
$ ipwhois-net dns.google
IP            8.8.4.4
Network       Google · AS15169
Organization  Google LLC
Type          hosting
Location      Massachusetts, United States
Blacklist     not listed
Report        https://ipwhois.net/domain/dns.google
```

`ipwhois-net` alone shows your own IP. `--json` prints the raw answer. The key comes from `--key` or the `IPWHOIS_KEY` environment variable.

## Methods

| Method | Key | What it returns |
|---|---|---|
| `lookup(ip_or_domain_or_url)` | no | network, location and blacklist status of an IP, or of the server behind a domain |
| `my_ip()` | no | your own public IP with network and location |
| `ip(ip=None, fields=None)` | yes | everything about one IP address; no `ip` means your own |
| `ip_batch(ips, fields=None)` | paid plan | many addresses in one call |
| `blacklist(ip)` | yes | `listed: True` or `False` |
| `blacklist_batch(ips)` | paid plan | many addresses in one call |
| `mac(mac)` | yes | vendor, block and device type of a MAC address or OUI |
| `mac_search(vendor)` | paid plan | OUI blocks registered to a vendor |
| `asn(asn)` | yes | who runs an AS number, its countries and how many IPv4 and IPv6 ranges it holds |
| `usage()` | yes | plan and quota of your key, not counted |

Options: `IPWhois(api_key=None, timeout=10.0, user_agent=None)`.

## Errors

Every failed call raises `IPWhoisError` with `code`, `status`, `message` and, when the API sends it, `retry_after` in seconds.

```python
from ipwhois_net import IPWhoisError

try:
    ipw.ip("8.8.8.8")
except IPWhoisError as e:
    if e.code == "rate_limited":
        print("wait", e.retry_after, "seconds")
```

## Limits

Without a key: 200 lookups a day per connection, basic fields. A free key: 1,000 a day. Paid plans: more lookups, full fields and batch calls. See [pricing](https://ipwhois.net/pricing).

## License

MIT
