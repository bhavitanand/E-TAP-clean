"""SPF, DKIM and DMARC evaluation: what the receiving server stamped wins, DNS fills the gaps, and nothing is trusted loosely."""
import pytest

from forensics import auth_results as ar


@pytest.fixture
def dns(monkeypatch):
    """A fake DNS: set dns.txt[name] = [records], dns.a[name] = [ips]. Anything unset does not exist."""
    class Zone:
        txt: dict = {}
        a: dict = {}
        asked: list = []
    zone = Zone()
    zone.txt, zone.a, zone.asked = {}, {}, []

    def txt(name):
        zone.asked.append(name)
        return list(zone.txt.get(name, []))

    monkeypatch.setattr(ar, "_query_txt_records", txt)
    monkeypatch.setattr(ar, "_resolve_a_records", lambda name: list(zone.a.get(name, [])))
    return zone


# ---------- Tier 1: what the receiving server wrote ----------

def test_authentication_results_header_is_read():
    headers = {"Authentication-Results": ["mx.example.net; spf=pass smtp.mailfrom=a.com; dkim=fail header.i=@a.com; dmarc=pass header.from=a.com"]}
    assert ar.parse_authentication_results(headers) == {"spf": "pass", "dkim": "fail", "dmarc": "pass"}


def test_checks_the_header_does_not_mention_are_none():
    assert ar.parse_authentication_results({"Authentication-Results": ["mx.example.net; spf=softfail"]}) == {"spf": "softfail", "dkim": None, "dmarc": None}
    assert ar.parse_authentication_results({}) == {"spf": None, "dkim": None, "dmarc": None}


def test_the_first_header_is_the_receiving_servers_and_wins():
    # The server that received the mail adds its header on top. A forged one from the sender sits lower.
    headers = {"Authentication-Results": ["mx.receiver.net; spf=fail; dmarc=fail", "forged.example; spf=pass; dmarc=pass"]}
    assert ar.parse_authentication_results(headers)["spf"] == "fail"
    assert ar.parse_authentication_results(headers)["dmarc"] == "fail"


def test_verdicts_are_case_insensitive():
    assert ar.parse_authentication_results({"Authentication-Results": ["x; SPF=PASS; DKIM=Fail"]})["dkim"] == "fail"


@pytest.mark.parametrize("value,expected", [("pass (domain of x@y.com designates 1.2.3.4)", "pass"), ("  SoftFail ", "softfail"), ("", None)])
def test_received_spf_header(value, expected):
    assert ar.parse_received_spf_header({"Received-SPF": [value]} if value else {}) == expected


# ---------- Tier 2: SPF ----------

def test_spf_needs_a_domain_and_an_address(dns):
    assert ar.evaluate_spf_live("", "1.2.3.4")["verdict"] == "none"
    assert ar.evaluate_spf_live("a.com", None)["verdict"] == "none"


def test_no_spf_record_is_none(dns):
    dns.txt["a.com"] = ["google-site-verification=abc"]
    assert ar.evaluate_spf_live("a.com", "1.2.3.4") == {"verdict": "none", "record_found": False, "explanation": "no SPF record found for a.com"}


@pytest.mark.parametrize("record,ip,verdict", [
    ("v=spf1 ip4:203.0.113.0/24 -all", "203.0.113.50", "pass"),
    ("v=spf1 ip4:203.0.113.0/24 -all", "198.51.100.1", "fail"),
    ("v=spf1 ip4:203.0.113.0/24 ~all", "198.51.100.1", "softfail"),
    ("v=spf1 ip4:203.0.113.0/24 ?all", "198.51.100.1", "neutral"),
    ("v=spf1 ip4:203.0.113.0/24", "198.51.100.1", "neutral"),          # no 'all' at the end
    ("v=spf1 ip6:2001:db8::/32 -all", "2001:db8::5", "pass"),
    ("v=spf1 -ip4:203.0.113.9 +all", "203.0.113.9", "fail"),           # an explicit deny matches first
    ("V=SPF1 ip4:203.0.113.1 -all", "203.0.113.1", "pass"),            # the version tag is case-insensitive
])
def test_spf_mechanisms_and_qualifiers(dns, record, ip, verdict):
    dns.txt["a.com"] = [record]
    assert ar.evaluate_spf_live("a.com", ip)["verdict"] == verdict


def test_spf_a_mechanism_uses_the_domains_address(dns):
    dns.txt["a.com"] = ["v=spf1 a -all"]
    dns.a["a.com"] = ["203.0.113.7"]
    assert ar.evaluate_spf_live("a.com", "203.0.113.7")["verdict"] == "pass"
    assert ar.evaluate_spf_live("a.com", "203.0.113.8")["verdict"] == "fail"


def test_spf_a_mechanism_with_another_domain_and_prefix(dns):
    dns.txt["a.com"] = ["v=spf1 a:mail.b.com/24 -all"]
    dns.a["mail.b.com"] = ["203.0.113.7"]
    assert ar.evaluate_spf_live("a.com", "203.0.113.7")["verdict"] == "pass"


def test_spf_include_passes_through_one_level(dns):
    dns.txt["a.com"] = ["v=spf1 include:_spf.mailer.net -all"]
    dns.txt["_spf.mailer.net"] = ["v=spf1 ip4:192.0.2.0/24 -all"]
    assert ar.evaluate_spf_live("a.com", "192.0.2.10")["verdict"] == "pass"
    assert ar.evaluate_spf_live("a.com", "198.51.100.1")["verdict"] == "fail"


def test_spf_include_chains_stop_instead_of_looping(dns):
    dns.txt["a.com"] = ["v=spf1 include:b.com -all"]
    dns.txt["b.com"] = ["v=spf1 include:a.com -all"]
    assert ar.evaluate_spf_live("a.com", "1.2.3.4")["verdict"] == "fail"       # terminates, falls to -all
    assert ar.evaluate_spf_live("x.com", "1.2.3.4", _depth=2)["verdict"] == "permerror"


def test_spf_ignores_an_unparseable_network(dns):
    dns.txt["a.com"] = ["v=spf1 ip4:not-a-network -all"]
    assert ar.evaluate_spf_live("a.com", "1.2.3.4")["verdict"] == "fail"


def test_cidr_helper_never_raises():
    assert ar._ip_in_cidr("1.2.3.4", "1.2.3.0/24") is True
    assert ar._ip_in_cidr("1.2.3.4", "garbage") is False
    assert ar._ip_in_cidr("garbage", "1.2.3.0/24") is False


# ---------- Tier 2: DKIM ----------

SIG = {"DKIM-Signature": ["v=1; a=rsa-sha256; d=mailer.example.com; s=sel1; h=from:to; bh=abc; b=def"]}


def test_dkim_signature_fields_are_extracted():
    assert ar.extract_dkim_signature_info(SIG) == {"domain": "mailer.example.com", "selector": "sel1"}
    assert ar.extract_dkim_signature_info({}) is None
    assert ar.extract_dkim_signature_info({"DKIM-Signature": ["v=1; a=rsa-sha256"]}) is None


def test_no_signature(dns):
    assert ar.evaluate_dkim_live({}, "a.com")["verdict"] == "no_signature"


def test_missing_key_means_the_signature_cannot_be_trusted(dns):
    result = ar.evaluate_dkim_live(SIG, "example.com")
    assert result["verdict"] == "key_not_found" and result["key_found"] is False
    assert dns.asked == ["sel1._domainkey.mailer.example.com"]


def test_a_key_for_a_different_domain_is_misaligned(dns):
    dns.txt["sel1._domainkey.mailer.example.com"] = ["v=DKIM1; k=rsa; p=MIGf"]
    result = ar.evaluate_dkim_live(SIG, "other.org")
    assert result["verdict"] == "misaligned" and result["key_found"] is True and result["aligned"] is False


def test_a_subdomain_signer_is_aligned_with_the_from_domain(dns):
    dns.txt["sel1._domainkey.mailer.example.com"] = ["v=DKIM1; p=MIGf"]
    result = ar.evaluate_dkim_live(SIG, "example.com")
    assert result["verdict"] == "key_found_unverified" and result["aligned"] is True
    assert "not cryptographically verified" in result["explanation"]


def test_a_lookalike_signing_domain_is_not_aligned(dns):
    """'evilpaypal.com' merely ends with 'paypal.com'; it is a different domain and must not count as the same sender."""
    sig = {"DKIM-Signature": ["v=1; d=evilpaypal.com; s=k1; b=x"]}
    dns.txt["k1._domainkey.evilpaypal.com"] = ["v=DKIM1; p=MIGf"]
    result = ar.evaluate_dkim_live(sig, "paypal.com")
    assert result["aligned"] is False and result["verdict"] == "misaligned"


def test_alignment_ignores_case_and_a_missing_from_domain(dns):
    sig = {"DKIM-Signature": ["v=1; d=Example.COM; s=k1; b=x"]}
    dns.txt["k1._domainkey.Example.COM"] = ["v=DKIM1; p=MIGf"]
    assert ar.evaluate_dkim_live(sig, "example.com")["aligned"] is True
    assert ar.evaluate_dkim_live(sig, None)["aligned"] is False


# ---------- Tier 2: DMARC ----------

def test_dmarc_needs_a_domain(dns):
    assert ar.evaluate_dmarc_live(None)["verdict"] == "no_domain"


def test_no_dmarc_record(dns):
    result = ar.evaluate_dmarc_live("a.com")
    assert result["verdict"] == "no_record" and result["record_found"] is False
    assert dns.asked == ["_dmarc.a.com"]


@pytest.mark.parametrize("record,policy", [
    ("v=DMARC1; p=reject; rua=mailto:r@a.com", "reject"),
    ("v=DMARC1; p=quarantine", "quarantine"),
    ("v=DMARC1; p=none", "none"),
    ("v=DMARC1; rua=mailto:r@a.com", "none"),          # no policy tag defaults to none
])
def test_dmarc_policy_is_read(dns, record, policy):
    dns.txt["_dmarc.a.com"] = ["unrelated", record]
    result = ar.evaluate_dmarc_live("a.com")
    assert result["verdict"] == "record_found" and result["policy"] == policy


# ---------- The combined entry point ----------

def test_header_verdicts_are_used_and_no_dns_is_asked(dns):
    headers = {"Authentication-Results": ["mx.r.net; spf=pass; dkim=pass; dmarc=pass"]}
    out = ar.evaluate_authentication(headers, "a.com", "1.2.3.4")
    assert all(out[k] == {"verdict": "pass", "source": "header_reported", "details": None} for k in ("spf", "dkim", "dmarc"))
    assert dns.asked == []


def test_received_spf_is_used_when_authentication_results_has_no_spf(dns):
    headers = {"Authentication-Results": ["mx.r.net; dkim=pass"], "Received-SPF": ["softfail (not designated)"]}
    out = ar.evaluate_authentication(headers, "a.com", "1.2.3.4")
    assert out["spf"]["verdict"] == "softfail" and out["spf"]["source"] == "header_reported"


def test_dns_fills_in_what_the_headers_did_not_say(dns):
    dns.txt["a.com"] = ["v=spf1 ip4:203.0.113.5 -all"]
    dns.txt["_dmarc.a.com"] = ["v=DMARC1; p=reject"]
    out = ar.evaluate_authentication({"Authentication-Results": ["mx.r.net; dkim=pass"]}, "a.com", "203.0.113.5")
    assert out["spf"] == {"verdict": "pass", "source": "live_dns_check", "details": out["spf"]["details"]}
    assert out["dkim"]["source"] == "header_reported"
    assert out["dmarc"]["verdict"] == "record_found" and out["dmarc"]["details"]["policy"] == "reject"


def test_with_no_headers_and_no_dns_nothing_crashes(dns):
    out = ar.evaluate_authentication({}, "a.com", "1.2.3.4")
    assert out["spf"]["verdict"] == "none" and out["dkim"]["verdict"] == "no_signature" and out["dmarc"]["verdict"] == "no_record"


# ---------- The real DNS wrappers fail soft ----------

def test_dns_wrappers_return_empty_when_dns_is_unavailable(monkeypatch):
    monkeypatch.setattr(ar, "DNS_AVAILABLE", False)
    assert ar._query_txt_records("a.com") == [] and ar._resolve_a_records("a.com") == []


def test_dns_wrappers_return_empty_when_a_lookup_fails(monkeypatch):
    class Boom:
        def __init__(self): self.timeout = self.lifetime = None
        def resolve(self, *a, **k): raise RuntimeError("no network")
    monkeypatch.setattr(ar, "DNS_AVAILABLE", True)
    monkeypatch.setattr(ar.dns.resolver, "Resolver", Boom, raising=False)
    assert ar._query_txt_records("a.com") == [] and ar._resolve_a_records("a.com") == []
