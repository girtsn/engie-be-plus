"""Bounded structured parser prototype for the pinned upstream auth flow."""
from html.parser import HTMLParser
import re

MAX_BODY = 1_000_000
STATE = re.compile(r"[?&]state=([a-zA-Z0-9_-]+)")

class FormParser(HTMLParser):
    def __init__(self, marker):
        super().__init__(convert_charrefs=True)
        self.marker = marker
        self.found = False
        self.inside = False
        self.inputs = {}
        self.hrefs = []
        self.parts = []

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        if tag == "form" and not self.found:
            match = (values.get("data-form-primary") == "true"
                     if self.marker == 'data-form-primary="true"'
                     else self.marker in (values.get("class") or "").split()
                     or values.get("id") == self.marker)
            if match:
                self.found = self.inside = True
        if tag == "a" and values.get("href"):
            self.hrefs.append(values["href"])
        if self.inside:
            self.parts.append(self.get_starttag_text() or "")
            if tag == "input" and (values.get("type") or "").lower() == "hidden":
                name = values.get("name")
                if name:
                    self.inputs[name] = values.get("value") or ""

    def handle_endtag(self, tag):
        if tag == "form" and self.inside:
            self.inside = False

    def handle_data(self, data):
        if self.inside:
            self.parts.append(data)


def parse(body, marker='data-form-primary="true"'):
    if len(body) > MAX_BODY:
        raise ValueError("Authentication HTML exceeds diagnostic limit")
    parser = FormParser(marker)
    parser.feed(body)
    parser.close()
    return parser


def harvest(body, *, form_marker='data-form-primary="true"'):
    return parse(body, form_marker).inputs


def state_from_body(body):
    parser = parse(body)
    if parser.found:
        if state := parser.inputs.get("state"):
            return state
        match = STATE.search("".join(parser.parts))
        return match.group(1) if match else None
    for href in parser.hrefs:
        if match := STATE.search(href):
            return match.group(1)
    return None
