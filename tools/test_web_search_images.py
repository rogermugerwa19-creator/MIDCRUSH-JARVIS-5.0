"""Regression tests for the first-class web image-search mode."""
import sys
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from actions import web_search as module


def test_image_results_keep_only_http_image_addresses():
    with patch.object(module, "_ddg_images", return_value=[
        {"title": "Official poster", "url": "https://studio.example/poster",
         "source": "Studio", "image": "https://cdn.example/poster.jpg"},
        {"title": "Unsafe", "url": "https://example.test",
         "source": "Example", "image": "javascript:alert(1)"},
        {"title": "Missing", "url": "https://example.test",
         "source": "Example", "image": ""},
    ]):
        rows = module.image_results("Moana official poster")
    assert len(rows) == 1
    assert rows[0]["image"] == "https://cdn.example/poster.jpg"


def test_image_formatter_separates_direct_image_from_source_page():
    text = module._format_images("Moana poster", [{
        "title": "Official poster",
        "image": "https://cdn.example/moana.jpg",
        "url": "https://studio.example/movies/moana",
        "source": "Studio",
    }])
    assert "Direct image URL: https://cdn.example/moana.jpg" in text
    assert "Source page: https://studio.example/movies/moana" in text
    assert "Direct image URL" in text


def test_web_search_images_mode_uses_image_results():
    with patch.object(module, "image_results", return_value=[{
        "title": "Moana poster",
        "image": "https://cdn.example/moana.jpg",
        "url": "https://studio.example/moana",
        "source": "Studio",
    }]):
        result = module.web_search({"query": "Moana official poster", "mode": "images"})
    assert "https://cdn.example/moana.jpg" in result
    assert "https://studio.example/moana" in result


if __name__ == "__main__":
    test_image_results_keep_only_http_image_addresses()
    test_image_formatter_separates_direct_image_from_source_page()
    test_web_search_images_mode_uses_image_results()
    print("Web image-search tests passed.")
