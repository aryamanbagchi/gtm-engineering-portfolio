"""Exact span alignment, conservative duplicate detection, and bounded public URL reads."""
import hashlib
import ipaddress
import re
import socket
from datetime import datetime
from difflib import SequenceMatcher
from urllib.parse import urlparse, urlunparse, parse_qsl, urlencode, urljoin
import httpx
from bs4 import BeautifulSoup
from . import store
from .models import SourceInput

MAX_SOURCES = 30
MAX_TOTAL_CHARS = 80000


def normalized(text):
    return " ".join(text.split())


def quote_span(text, quote):
    """Collapse Unicode whitespace only. Preserve case, punctuation and character offsets."""
    chunks = list(re.finditer(r"\S+", text))
    chars, positions = [], []
    for i, token in enumerate(chunks):
        if i:
            chars.append(" ")
            positions.append((chunks[i - 1].end(), token.start()))
        for j, char in enumerate(token.group()):
            chars.append(char)
            positions.append((token.start() + j, token.start() + j + 1))
    needle = normalized(quote)
    start = "".join(chars).find(needle)
    if not needle or start < 0:
        raise ValueError("Quote does not occur in its attributed source")
    a, b = positions[start][0], positions[start + len(needle) - 1][1]
    return {"start": a, "end": b, "quote": text[a:b], "context": text[max(0, a-180):min(len(text), b+180)]}


def canonical_url(url):
    p = urlparse(url)
    query = [(k, v) for k, v in parse_qsl(p.query) if not k.lower().startswith("utm_") and k not in ("fbclid", "gclid", "tl")]
    return urlunparse((p.scheme.lower(), p.netloc.lower(), p.path.rstrip("/"), "", urlencode(sorted(query)), ""))


def dedup_key(text):
    return " ".join(re.findall(r"\w+", text.casefold()))


def find_duplicate(item, sources):
    candidate = dedup_key(item["text"])
    for old in sources:
        if old["role"] != item["role"] or old["synthetic"] != item["synthetic"] or old.get("visibility", "public") != item.get("visibility", "public"):
            continue
        known = dedup_key(old["text"])
        if candidate == known:
            return old["id"], "Same text after case, punctuation and whitespace normalization"
        if min(len(candidate), len(known)) >= 80 and SequenceMatcher(None, candidate, known, autojunk=False).ratio() >= .94:
            return old["id"], "Near-identical text (similarity at least 0.94); inspect original import if distinct"
    return None, ""


def public_url(url):
    p = urlparse(url)
    if p.scheme != "https" or not p.hostname or p.username or p.password or p.port not in (None, 443):
        raise ValueError("URL ingestion accepts public HTTPS URLs on port 443 only")
    try:
        addresses = socket.getaddrinfo(p.hostname, 443, type=socket.SOCK_STREAM)
    except OSError:
        raise ValueError("Could not resolve the website host; paste its text instead")
    if not addresses or any(not ipaddress.ip_address(a[4][0]).is_global for a in addresses):
        raise ValueError("Private, local and reserved network addresses are blocked")
    return url


def fetch_text(url):
    """No cookies, browser execution, crawling, auth bypass or automatic retries."""
    initial = url
    with httpx.Client(timeout=httpx.Timeout(12), follow_redirects=False, trust_env=False) as client:
        for _ in range(4):
            public_url(url)
            with client.stream("GET", url, headers={"User-Agent": "CustomerIntelligencePrototype/1.0 (single-page research)"}) as response:
                if response.status_code in (301, 302, 303, 307, 308):
                    url = urljoin(url, response.headers.get("location", ""))
                    continue
                if response.status_code != 200:
                    raise ValueError("Website returned HTTP %s; paste permitted text instead" % response.status_code)
                content_type = response.headers.get("content-type", "").lower()
                if not any(t in content_type for t in ("text/html", "text/plain")):
                    raise ValueError("Only HTML and plain-text pages are supported")
                data = bytearray()
                for chunk in response.iter_bytes():
                    data.extend(chunk)
                    if len(data) > 1_000_000:
                        raise ValueError("Page exceeds the 1 MB download limit; supply a selected excerpt")
                raw = data.decode(response.encoding or "utf-8", errors="replace")
                if "html" in content_type:
                    soup = BeautifulSoup(raw, "html.parser")
                    for tag in soup(["script", "style", "nav", "footer", "header", "noscript", "svg"]):
                        tag.decompose()
                    text = (soup.find("main") or soup.find("article") or soup).get_text("\n", strip=True)
                else:
                    text = raw
                if len(text) > 16000:
                    raise ValueError("Extracted page exceeds 16,000 characters; paste a bounded excerpt. No text was silently truncated")
                if len(normalized(text)) < 30:
                    raise ValueError("No useful text found; the page may require JavaScript. Paste text instead")
                return text, url, hashlib.sha256(bytes(data)).hexdigest()
    raise ValueError("Too many redirects from the supplied URL")


def import_items(study_id, items):
    sources = store.get_study(study_id)["sources"]
    records = []
    for raw in items:
        record = {"input": raw, "status": "failed", "source_id": None, "message": ""}
        try:
            item = SourceInput.model_validate(raw).model_dump()
            if item["kind"] == "sample":
                item["synthetic"] = True
            for field in ("published_at", "collected_at"):
                if item[field]:
                    datetime.fromisoformat(item[field].replace("Z", "+00:00"))
            if item["url"] and urlparse(item["url"]).scheme not in ("http", "https"):
                raise ValueError("Source links must use http or https")
            item["retrieved_at"] = store.now()
            item["raw_response_sha256"] = None
            if not item["text"].strip():
                if not item["url"]:
                    raise ValueError("Supply source text or a public HTTPS URL")
                item["text"], item["resolved_url"], item["raw_response_sha256"] = fetch_text(item["url"])
                item["ingestion"] = "url: HTML converted to text; original response hash retained"
                item["unit"] = "document"
            else:
                item["ingestion"] = "supplied text preserved verbatim"
                item["resolved_url"] = item["url"]
            if len(normalized(item["text"])) < 12:
                raise ValueError("Supply at least 12 non-whitespace characters of evidence")
            item["role"] = "company" if item["kind"] in ("homepage", "product_docs", "service_brief", "proposal") else "context" if item["kind"] == "research_context" else "customer"
            item["collected_at"] = item["collected_at"] or item["retrieved_at"]
            digest = hashlib.sha256((item["role"] + str(item["synthetic"]) + ("internal:" if item["visibility"] == "internal" else "") + normalized(item["text"])).encode()).hexdigest()
            item["id"] = "src_" + digest[:20]
            item["text_sha256"] = hashlib.sha256(item["text"].encode()).hexdigest()
            duplicate, reason = find_duplicate(item, sources)
            if duplicate:
                record.update(status="duplicate", source_id=duplicate, message=reason)
            else:
                if len(sources) >= MAX_SOURCES or sum(len(s["text"]) for s in sources) + len(item["text"]) > MAX_TOTAL_CHARS:
                    raise ValueError("Study limit reached: 30 unique records or 80,000 total characters. Create a new study")
                store.save_source(study_id, item)
                sources.append(item)
                record.update(status="processed", source_id=item["id"], message="Original text saved; ready for analysis")
        except Exception as exc:
            # Never include HTTP bodies, environment values or validation input dumps in errors.
            message = str(exc) if isinstance(exc, ValueError) and type(exc) is ValueError else "Input could not be processed (%s). Check fields, dates and network access." % type(exc).__name__
            record["message"] = message[:350]
        records.append(store.save_import(study_id, record))
    return records


def counts(sources):
    customers = [s for s in sources if s["role"] == "customer"]
    return {"records": len(sources), "sources": len({s["collection_group"] or canonical_url(s["url"]) or s["id"] for s in sources}),
            "feedback_items": sum(s["unit"] == "feedback_item" for s in customers),
            "customer_documents": sum(s["unit"] == "document" for s in customers),
            "unique_customers": None, "synthetic_records": sum(s["synthetic"] for s in sources)}
