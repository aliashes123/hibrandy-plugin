"""HTML, robots and sitemap parsing without third-party dependencies."""

import json
import re
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit
import xml.etree.ElementTree as ET

from .network import FetchError, bounded_gzip
from .schema_entities import inspect_entities


def _robot_octets(value):
    # RFC 9309 compares equivalent unreserved octets; reserved escaped slashes
    # retain their escaped form so /a%2Fb is not confused with /a/b.
    from urllib.parse import quote
    value = quote(value, safe="/%*?$:@!&'()+,;=-._~")
    def replace(match):
        char = chr(int(match.group(1), 16))
        return char if char.isascii() and (char.isalnum() or char in "-._~") else "%" + match.group(1).upper()
    return re.sub(r"%([0-9a-fA-F]{2})", replace, value)


class PageParser(HTMLParser):
    def __init__(self, url):
        super().__init__(convert_charrefs=True)
        self.url = url
        self.title = []
        self.description = ""
        self.meta_robots = []
        self.canonicals = []
        self.h1 = []
        self.links = []
        self.images = []
        self.schemas = []
        self.hreflang = []
        self.text = []
        self._stack = []
        self._schema = None

    def handle_starttag(self, tag, attrs):
        values = {key: value or "" for key, value in attrs}
        self._stack.append(tag)
        if tag == "meta":
            name = values.get("name", "").lower()
            if name == "description":
                self.description = values.get("content", "")
            if name in ("robots", "googlebot", "bingbot"):
                self.meta_robots.append({"agent": name, "content": values.get("content", "")})
        if tag == "link":
            rel = values.get("rel", "").lower().split()
            href = values.get("href", "")
            if "canonical" in rel and href:
                self.canonicals.append(self._join(href))
            if "alternate" in rel and "hreflang" in values:
                self.hreflang.append({"language": values["hreflang"], "url": self._join(href)})
        if tag == "a" and values.get("href"):
            self.links.append({"url": self._join(values["href"]), "rel": values.get("rel", "")})
        if tag == "img":
            self.images.append({"src": values.get("src", ""), "alt": values.get("alt")})
        if tag == "script" and values.get("type", "").split(";", 1)[0].strip().lower() == "application/ld+json":
            self._schema = []
        if tag in {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"}:
            self._stack.pop()

    def _join(self, value):
        try:
            return urljoin(self.url, value)
        except ValueError:
            return value  # Preserve malformed source evidence; traversal validates it later.

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag in self._stack:
            self.handle_endtag(tag)

    def handle_endtag(self, tag):
        if tag == "script" and self._schema is not None:
            raw = "".join(self._schema)
            try:
                value = json.loads(raw)
                self.schemas.append({"valid": True, "value": value})
            except (ValueError, RecursionError):
                self.schemas.append({"valid": False, "excerpt": raw[:200]})
            self._schema = None
        if tag in self._stack:
            index = len(self._stack) - 1 - self._stack[::-1].index(tag)
            del self._stack[index:]

    def handle_data(self, data):
        if self._schema is not None:
            self._schema.append(data)
        if "title" in self._stack:
            self.title.append(data)
        if "h1" in self._stack:
            self.h1.append(data)
        if not any(tag in self._stack for tag in ("script", "style", "noscript", "template", "head")):
            self.text.append(data)

    def result(self):
        clean = lambda values: re.sub(r"\s+", " ", " ".join(values)).strip()
        content = clean(self.text)
        return {
            "title": clean(self.title), "description": self.description.strip(),
            "metaRobots": self.meta_robots, "canonicals": self.canonicals,
            "h1": clean(self.h1), "links": self.links, "images": self.images,
            "schemas": self.schemas, "entityChecks": inspect_entities(self.schemas), "hreflang": self.hreflang,
            "text": content, "wordCount": len(content.split()),
        }


def parse_html(body, url):
    parser = PageParser(url)
    parser.feed(body)
    parser.close()
    return parser.result()


class RobotsPolicy:
    """RFC-style group specificity and longest path matching, including * and $."""

    def __init__(self, text="", status=200):
        self.status = status
        self.groups = []
        self.sitemaps = []
        agents, rules, delay = [], [], None
        seen_rules = False
        for raw in text.splitlines():
            line = raw.split("#", 1)[0].strip()
            if ":" not in line:
                continue
            key, value = (x.strip() for x in line.split(":", 1))
            key = key.lower()
            if key == "sitemap" and value:
                self.sitemaps.append(value)
            elif key == "user-agent":
                if seen_rules:
                    self.groups.append((agents, rules, delay))
                    agents, rules, delay, seen_rules = [], [], None, False
                agents.append(value.lower())
            elif key in ("allow", "disallow") and agents:
                seen_rules = True
                if value:
                    rules.append((key == "allow", value))
            elif key == "crawl-delay" and agents:
                seen_rules = True
                try:
                    delay = max(0.0, float(value))
                except ValueError:
                    pass
        if agents:
            self.groups.append((agents, rules, delay))

    def _matching(self, agent):
        scores = [(max((len(a) if a != "*" else 0 for a in agents if a == "*" or a in agent.lower()), default=-1), rules, delay)
                  for agents, rules, delay in self.groups]
        best = max((x[0] for x in scores), default=-1)
        return [(rules, delay) for score, rules, delay in scores if score == best and score >= 0]

    def allowed(self, url, agent="BrandiliteAudit"):
        if self.status in (401, 403) or self.status >= 500 or self.status == 0 or self.status == 429:
            return False  # Conservative failure policy; do not bypass inaccessible rules.
        if self.status == 404 or self.status == 410:
            return True
        parts = urlsplit(url)
        path = parts.path or "/"
        if parts.query:
            path += "?" + parts.query
        path = _robot_octets(path)
        matches = []
        for rules, _ in self._matching(agent):
            for allow, rule in rules:
                rule = _robot_octets(rule)
                pattern = re.escape(rule).replace(r"\*", ".*")
                if rule.endswith("$"):
                    pattern = pattern[:-2] + "$"
                if re.match("^" + pattern, path):
                    matches.append((len(rule.replace("*", "").rstrip("$")), allow))
        return max(matches, default=(0, True))[1]

    def crawl_delay(self, agent="BrandiliteAudit"):
        return max((delay for _, delay in self._matching(agent) if delay is not None), default=0.0)


def parse_sitemap(body, max_bytes=2 * 1024 * 1024, max_urls=10000):
    if body.startswith(b"\x1f\x8b"):
        body = bounded_gzip(body, max_bytes)
    if len(body) > max_bytes:
        raise FetchError("Sitemap exceeds byte limit")
    if b"\x00" in body or body.startswith((b"\xff\xfe", b"\xfe\xff")):
        raise FetchError("Sitemap must use UTF-8 XML, not UTF-16/32")
    if b"<!DOCTYPE" in body.upper() or b"<!ENTITY" in body.upper():
        raise FetchError("DTD and entity declarations are forbidden in sitemap XML")
    try:
        root = ET.fromstring(body)
    except (ET.ParseError, RecursionError) as exc:
        raise FetchError("Invalid sitemap XML") from exc
    kind = root.tag.rsplit("}", 1)[-1]
    if kind not in ("urlset", "sitemapindex"):
        raise FetchError("Expected sitemap urlset or sitemapindex")
    values = []
    for item in root:
        expected = "url" if kind == "urlset" else "sitemap"
        if item.tag.rsplit("}", 1)[-1] != expected:
            continue
        for child in item:
            if child.tag.rsplit("}", 1)[-1] == "loc" and child.text:
                values.append(child.text.strip())
                if len(values) > max_urls:
                    raise FetchError("Sitemap URL limit exceeded")
    return kind, values
