import io
import json
import unittest
import urllib.error

from ipwhois_net import IPWhois, IPWhoisError


class FakeResponse(io.BytesIO):
    def __init__(self, body, status=200):
        super().__init__(json.dumps(body).encode())
        self.status = status

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def opener(body, status=200, seen=None):
    def run(req, timeout):
        if seen is not None:
            seen.append(req)
        if status >= 400:
            raise urllib.error.HTTPError(req.full_url, status, "err", {"Retry-After": "30"}, io.BytesIO(json.dumps(body).encode()))
        return FakeResponse(body, status)

    return run


class ClientTest(unittest.TestCase):
    def test_lookup_without_key(self):
        seen = []
        c = IPWhois(opener=opener({"success": True, "host": {"query": "dns.google", "server": {"ip": "8.8.8.8"}}}, seen=seen))
        self.assertEqual(c.lookup("dns.google")["server"]["ip"], "8.8.8.8")
        self.assertEqual(seen[0].full_url, "https://ipwhois.net/api/ext/v1/lookup.php")
        self.assertEqual(seen[0].get_header("X-lookup-host"), "dns.google")
        self.assertIsNone(seen[0].get_header("X-api-key"))

    def test_key_needed(self):
        with self.assertRaises(IPWhoisError) as cm:
            IPWhois(opener=opener({})).blacklist("1.2.3.4")
        self.assertEqual(cm.exception.code, "missing_key")

    def test_paths_and_batch(self):
        seen = []
        c = IPWhois(api_key=" k1 ", opener=opener({"success": True}, seen=seen))
        c.ip("8.8.8.8", fields=["location", "network"])
        c.blacklist_batch(["1.1.1.1"])
        c.mac("00:1A:2B")
        c.asn("AS15169")
        self.assertEqual(seen[0].full_url, "https://ipwhois.net/api/v1/ip/8.8.8.8?fields=location%2Cnetwork")
        self.assertEqual(seen[0].get_header("X-api-key"), "k1")
        self.assertEqual(seen[1].get_method(), "POST")
        self.assertEqual(json.loads(seen[1].data), {"ips": ["1.1.1.1"]})
        self.assertEqual(seen[2].full_url, "https://ipwhois.net/api/v1/mac/00%3A1A%3A2B")
        self.assertEqual(seen[3].full_url, "https://ipwhois.net/api/v1/asn/15169")

    def test_errors(self):
        c = IPWhois(api_key="k", opener=opener({"success": False, "error": {"code": "rate_limited", "message": "Slow down."}}, 429))
        with self.assertRaises(IPWhoisError) as cm:
            c.ip("8.8.8.8")
        self.assertEqual((cm.exception.code, cm.exception.status, cm.exception.retry_after), ("rate_limited", 429, 30))
        d = IPWhois(opener=opener({"success": True, "host": {"error": {"code": "not_resolved", "message": "No A record."}}}))
        with self.assertRaises(IPWhoisError) as cm:
            d.lookup("x.example")
        self.assertEqual(cm.exception.code, "not_resolved")


if __name__ == "__main__":
    unittest.main()
