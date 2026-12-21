"""GET /dashboard: the operations team's page (stage 2, "Dashboard").

One document with its style and its script inside it, so the browser loads nothing else, from
this host or any other. The page then reads GET /summary and GET /exposures of this service.
page.html is the markup, page.css the design system and layout, page.js the behaviour.
"""
import os

HERE = os.path.dirname(os.path.abspath(__file__))


class Page(bytes):
    """A body that is sent as it is, as an HTML document."""
    content_type = "text/html; charset=utf-8"


def _text(name):
    with open(os.path.join(HERE, name), encoding="utf-8") as f:
        return f.read()


def build():
    html = _text("page.html")
    return Page(html.replace("/*CSS*/", _text("page.css")).replace("/*JS*/", _text("page.js")).encode("utf-8"))


PAGE = build()


class Dashboard:
    @staticmethod
    def run(service, req):
        return 200, PAGE
