"""Public product branding is singular; Adventures is the sole plural exception."""
import re
from pathlib import Path
from xml.etree import ElementTree

from fastapi.testclient import TestClient

from app.main import app

ROOT = Path(__file__).resolve().parents[1]
LOGO = ROOT / "app/static/brand/mad-mallard-code-logo.svg"


def test_public_product_name_and_logo_paths():
    with TestClient(app) as client:
        page = client.get("/")
        logo = client.get("/static/brand/mad-mallard-code-logo.svg")
        info = client.get("/api/v1/info")
    assert page.status_code == 200
    assert info.status_code == 200
    assert info.json()["name"] == "Mad Mallard Code"
    assert "Mad Mallard Code" in page.text
    assert "Mad Mallard Solutions" in page.text
    assert "mad-mallard-code-logo.svg" in page.text
    assert logo.status_code == 200
    svg = ElementTree.fromstring(logo.text)
    assert svg.find("{http://www.w3.org/2000/svg}title").text == "Mad Mallard Code"
    labels = [el.text for el in svg.iter() if el.tag.endswith("text") and el.text]
    assert "Mallard" in labels
    assert "Mallards" not in labels
    assert "BY MAD MALLARD SOLUTIONS" in labels
    assert LOGO.exists()


def test_no_unapproved_plural_brand_in_product_surfaces():
    phrases = [
        (ROOT / "app/main.py").read_text(),
        (ROOT / "app/auth.py").read_text(),
        (ROOT / "app/templates/index.html").read_text(),
        LOGO.read_text(),
        (ROOT / "app/static/brand/favicon.svg").read_text(),
        (ROOT / "docs/BRAND.md").read_text(),
    ]
    # Plural is permitted only when the complete Adventures brand appears.
    forbidden = re.compile(r"Mad Mallards(?! Adventures)")
    for text in phrases:
        assert not forbidden.search(text)
    assert "Mad Mallards Adventures" in (ROOT / "docs/BRAND.md").read_text()
