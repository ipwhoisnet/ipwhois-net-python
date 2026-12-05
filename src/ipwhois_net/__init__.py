"""Official client for the IPWHOIS.net API.

    >>> from ipwhois_net import IPWhois
    >>> ipw = IPWhois()                      # no key needed for lookup() and my_ip()
    >>> ipw.lookup("github.com")["server"]["country"]

With a free key from https://ipwhois.net/account/api you also get ip(), blacklist(), mac() and usage().
"""

from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Callable, Dict, Mapping, Optional, Sequence

__all__ = ["IPWhois", "IPWhoisError", "__version__"]
__version__ = "1.1.0"

API = "https://ipwhois.net/api/v1"
LOOKUP = "https://ipwhois.net/api/ext/v1/lookup.php"

Json = Dict[str, Any]
Opener = Callable[[urllib.request.Request, float], Any]


class IPWhoisError(Exception):
    """Raised for every failed call. ``code`` is the API error code, for example ``missing_key`` or ``rate_limited``."""

    def __init__(self, message: str, code: str, status: int, retry_after: Optional[int] = None) -> None:
        super().__init__(message)
        self.message = message
        self.code = code
        self.status = status
        self.retry_after = retry_after


def _default_opener(req: urllib.request.Request, timeout: float) -> Any:
    return urllib.request.urlopen(req, timeout=timeout)  # noqa: S310 (fixed https URLs)


class IPWhois:
    """Client for the IPWHOIS.net API.

    :param api_key: key from https://ipwhois.net/account/api. Needed for everything except lookup() and my_ip().
    :param timeout: seconds per request, default 10.
    :param user_agent: added to the User-Agent header, for example ``"my-app/2.1"``.
    """

    def __init__(
        self,
        api_key: Optional[str] = None,
        timeout: float = 10.0,
        user_agent: Optional[str] = None,
        opener: Optional[Opener] = None,
    ) -> None:
        self.api_key = (api_key or "").strip()
        self.timeout = timeout
        self.user_agent = "ipwhois-net-python/" + __version__ + (" " + user_agent if user_agent else "")
        self._open = opener or _default_opener

    def lookup(self, query: str) -> Json:
        """Network, location and blacklist status of an IP address, a domain or a URL. No key needed."""
        host = (query or "").strip()
        if not host:
            raise IPWhoisError("Give an IP address, a domain or a URL.", "invalid_host", 400)
        body = self._request(LOOKUP, headers={"X-Lookup-Host": host})
        result = body.get("host") or {}
        err = result.get("error")
        if isinstance(err, dict):
            raise IPWhoisError(str(err.get("message", "No result.")), str(err.get("code", "no_result")), 200)
        return result

    def my_ip(self) -> Json:
        """Your own public IP address with its network and location. No key needed."""
        return self._request(LOOKUP + "?self=1").get("self") or {}

    def ip(self, ip: Optional[str] = None, fields: Optional[Sequence[str]] = None) -> Json:
        """Full details of one IPv4 or IPv6 address. Leave ``ip`` empty for the caller's own address. Needs a key."""
        path = "/ip/" + urllib.parse.quote(ip.strip(), safe="") if ip else "/ip"
        return self._request(API + path + _fields(fields), key=True)

    def ip_batch(self, ips: Sequence[str], fields: Optional[Sequence[str]] = None) -> Json:
        """Many addresses in one call (paid plans)."""
        return self._request(API + "/ip/batch" + _fields(fields), key=True, payload={"ips": list(ips)})

    def blacklist(self, ip: str) -> Json:
        """Whether an IP address is on the IPWHOIS.net blacklist. Needs a key."""
        return self._request(API + "/blacklist/" + urllib.parse.quote(ip.strip(), safe=""), key=True)

    def blacklist_batch(self, ips: Sequence[str]) -> Json:
        """Blacklist status of many addresses in one call (paid plans)."""
        return self._request(API + "/blacklist/batch", key=True, payload={"ips": list(ips)})

    def mac(self, mac: str) -> Json:
        """Vendor and block of a MAC address or OUI prefix. Needs a key."""
        return self._request(API + "/mac/" + urllib.parse.quote(mac.strip(), safe=""), key=True)

    def mac_search(self, vendor: str) -> Json:
        """OUI blocks registered to a vendor name (paid plans)."""
        return self._request(API + "/mac/search?vendor=" + urllib.parse.quote(vendor.strip(), safe=""), key=True)

    def asn(self, asn: "str | int") -> Json:
        """Who runs an autonomous system, where, and how much address space it holds. Needs a key; counts as one IP lookup."""
        n = str(asn).strip()
        if n[:2].upper() == "AS":
            n = n[2:]
        return self._request(API + "/asn/" + urllib.parse.quote(n, safe=""), key=True)

    def usage(self) -> Json:
        """Plan, rate limit and quota of your key. Does not count against the quota."""
        return self._request(API + "/usage", key=True)

    def _request(
        self,
        url: str,
        key: bool = False,
        payload: Optional[Mapping[str, Any]] = None,
        headers: Optional[Mapping[str, str]] = None,
    ) -> Json:
        if key and not self.api_key:
            raise IPWhoisError(
                "This call needs an API key. Create a free one at https://ipwhois.net/account/api", "missing_key", 401
            )
        h = {"Accept": "application/json", "User-Agent": self.user_agent}
        if headers:
            h.update(headers)
        if self.api_key:
            h["X-API-Key"] = self.api_key
        data = None
        if payload is not None:
            data = json.dumps(payload).encode("utf-8")
            h["Content-Type"] = "application/json"
        req = urllib.request.Request(url, data=data, headers=h, method="POST" if data is not None else "GET")
        status = 200
        retry: Optional[int] = None
        try:
            with self._open(req, self.timeout) as res:
                raw = res.read()
                status = getattr(res, "status", 200)
        except urllib.error.HTTPError as e:
            raw = e.read() or b""
            status = e.code
            ra = e.headers.get("Retry-After") if e.headers else None
            retry = int(ra) if ra and ra.isdigit() else None
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            timed_out = isinstance(e, TimeoutError) or "timed out" in str(e)
            raise IPWhoisError(
                "The request timed out." if timed_out else "Could not reach ipwhois.net.",
                "timeout" if timed_out else "network",
                0,
            ) from None
        try:
            body = json.loads(raw.decode("utf-8")) if raw else None
        except ValueError:
            body = None
        if status >= 400 or not isinstance(body, dict) or body.get("success") is False:
            err = body.get("error") if isinstance(body, dict) else None
            err = err if isinstance(err, dict) else {}
            code = str(err.get("code") or ("rate_limited" if status == 429 else "http_%d" % status))
            if retry is None and isinstance(err.get("retry_after"), int):
                retry = err["retry_after"]
            raise IPWhoisError(str(err.get("message") or "ipwhois.net answered with HTTP %d." % status), code, status, retry)
        return body


def _fields(fields: Optional[Sequence[str]]) -> str:
    return "?fields=" + urllib.parse.quote(",".join(fields), safe="") if fields else ""
