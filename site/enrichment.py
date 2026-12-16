"""Bounded public evidence for summaries; public HTML only."""
import hashlib
import ipaddress
import os
import re
from urllib.parse import urljoin, urlsplit, urlunsplit

import requests
import trafilatura
import yaml

DEFAULTS = {"enabled": False, "max_items": 8, "max_chars": 12000,
            "timeout": 12}
EXTRA_HOSTS = {"arxiv.org", "www.arxiv.org", "www.nature.com", "idp.nature.com",
               "www.science.org", "huggingface.co", "github.com"}


def settings():
    custom = yaml.safe_load(os.environ.get("CUSTOM_CONFIG", "")) or {}
    configured = custom.get("enrichment", {})
    if not isinstance(configured, dict):
        raise ValueError("Invalid enrichment configuration")
    # Ignore only the retired keys so existing deployed YAML keeps working.
    retired = {"bohr_enabled", "bohr_daily_calls", "bohr_payment_source"}
    configured = {key: value for key, value in configured.items() if key not in retired}
    if set(configured) - set(DEFAULTS):
        raise ValueError("Invalid enrichment configuration")
    value = {**DEFAULTS, **configured}
    if not isinstance(value["enabled"], bool):
        raise ValueError("Invalid enrichment switch")
    for key, maximum in (("max_items", 24), ("max_chars", 24000), ("timeout", 30)):
        if type(value[key]) is not int or not 0 <= value[key] <= maximum or (key in {"max_chars", "timeout"} and not value[key]):
            raise ValueError("Invalid enrichment bound")
    return value


def checked_url(url, hosts):
    p = urlsplit(url)
    if p.scheme != "https" or p.hostname not in hosts or p.username or p.password or p.port not in {None, 443}:
        raise ValueError("URL not in public source allowlist")
    try:
        ipaddress.ip_address(p.hostname)
    except ValueError:
        return url
    raise ValueError("IP addresses are not source domains")


def public_text(url, hosts, config):
    checked_url(url, hosts)
    p = urlsplit(url)
    if p.hostname in {"arxiv.org", "www.arxiv.org"}:
        match = re.fullmatch(r"/(?:abs|pdf|html)/(\d{4}\.\d{4,5}(?:v\d+)?)(?:\.pdf)?", p.path)
        if match:
            url = "https://arxiv.org/html/" + match[1]
    for _ in range(4):
        with requests.get(checked_url(url, hosts), timeout=config["timeout"], stream=True,
                          allow_redirects=False, headers={"User-Agent": "AI4S-Hot/1.0"}) as response:
            if response.status_code in {301, 302, 303, 307, 308}:
                url = urljoin(url, response.headers.get("Location", ""))
                continue
            response.raise_for_status()
            if response.status_code != 200 or "html" not in response.headers.get("Content-Type", "").lower():
                raise ValueError("No public HTML")
            chunks, size = [], 0
            for chunk in response.iter_content(65536):
                size += len(chunk)
                if size > 2_000_000:
                    raise ValueError("Document exceeds extraction size limit")
                chunks.append(chunk)
            text = trafilatura.extract(b"".join(chunks)) or ""
            if len(text) < 800 or any(s in text[:1000].lower() for s in ("verify you are human", "access denied", "enable javascript and cookies")):
                raise ValueError("Insufficient article evidence")
            clean = urlsplit(url)
            return {"kind": "public_html", "text": text[:config["max_chars"]],
                    "url": urlunsplit((clean.scheme, clean.netloc, clean.path, "", ""))}
    raise ValueError("Too many redirects")


def enrich(items, sources, config=None):
    config = config or settings()
    receipt = {"status": "disabled", "attempted": 0, "public_html": 0, "fallback": 0}
    evidence = {}
    if not config["enabled"]:
        return evidence, receipt
    receipt["status"] = "ok"
    hosts = EXTRA_HOSTS | {urlsplit(s.get("url", "")).hostname for s in sources}
    candidates = [p for p in items if not p.get("summary")]
    candidates.sort(key=lambda p: (p.get("group") == "science", p.get("published_at") or p.get("first_seen", "")), reverse=True)
    for item in candidates[:config["max_items"]]:
        receipt["attempted"] += 1
        content = None
        try:
            content = public_text(item["url"], hosts, config)
            receipt["public_html"] += 1
        except Exception:
            pass
        if content:
            content["sha256"] = hashlib.sha256(content["text"].encode()).hexdigest()
            evidence[item["id"]] = content
        else:
            receipt["fallback"] += 1
    if receipt["fallback"]:
        receipt["status"] = "partial"
    return evidence, receipt
