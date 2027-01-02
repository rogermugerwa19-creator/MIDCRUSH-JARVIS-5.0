import unittest
from unittest.mock import MagicMock, patch

from actions import blogger_movie_post as blogger


class SourcePage:
    def __init__(self, data):
        self.data = data

    def evaluate(self, _script):
        return self.data


class BloggerMoviePostTests(unittest.TestCase):
    def test_movie_title_prefers_current_page_h1(self):
        page = SourcePage({
            "title": "Episode details | StreamSite",
            "h1": "The Last Journey (2025)",
            "og": "The Last Journey",
        })
        self.assertEqual(
            blogger._source_movie_title(page),
            "The Last Journey (2025)",
        )

    def test_movie_title_removes_site_suffix(self):
        page = SourcePage({
            "title": "Night Runner - Full Movie | Example",
            "h1": "",
            "og": "",
        })
        self.assertEqual(blogger._source_movie_title(page), "Night Runner")

    @patch("actions.blogger_movie_post.urllib.request.urlopen")
    def test_rejects_html_search_page_as_image(self, mocked_open):
        response = MagicMock()
        response.status = 200
        response.headers = {"Content-Type": "text/html; charset=utf-8"}
        response.read.return_value = b"<html>search results</html>"
        manager = MagicMock()
        manager.__enter__.return_value = response
        manager.__exit__.return_value = False
        mocked_open.return_value = manager

        self.assertFalse(blogger._valid_image_url("javascript:alert(1)"))
        self.assertFalse(blogger._valid_image_url("https://example.com/search?q=poster"))

    @patch("actions.blogger_movie_post.urllib.request.urlopen")
    def test_accepts_direct_image_response(self, mocked_open):
        response = MagicMock()
        response.status = 200
        response.headers = {"Content-Type": "image/jpeg"}
        response.read.return_value = b"\xff\xd8\xff" + (b"\x00" * 29)
        manager = MagicMock()
        manager.__enter__.return_value = response
        manager.__exit__.return_value = False
        mocked_open.return_value = manager

        self.assertTrue(blogger._valid_image_url("https://cdn.example/poster.jpg"))

    @patch("actions.web_search._research", return_value="Moana is an animated adventure about a young wayfinder.")
    @patch("actions.blogger_movie_post._find_image")
    def test_prepare_with_explicit_title_does_not_require_devtools(self, find_image, research):
        find_image.return_value = {
            "title": "Moana poster",
            "image_url": "https://cdn.example/moana.jpg",
            "source_page": "https://example.com/moana",
            "publisher": "Example",
        }

        result = blogger.blogger_movie_post({"action": "prepare", "movie_title": "Moana"})

        self.assertIn("status=done", result)
        self.assertIn("movie_title=Moana", result)
        self.assertIn("https://cdn.example/moana.jpg", result)
        find_image.assert_called_once_with("Moana")
        research.assert_called_once()

    @patch("actions.browser_debugger._devtools_endpoints", return_value=[])
    def test_create_draft_reports_missing_connection_without_claiming_success(self, endpoints):
        result = blogger.blogger_movie_post({
            "action": "create_draft",
            "movie_title": "Moana",
            "description": "Moana is an animated adventure about a young wayfinder who sails beyond her island to restore the heart of Te Fiti.",
            "image_url": "",
        })

        self.assertIn("status=failed", result)
        self.assertIn("Blogger insertion is blocked", result)
        self.assertNotIn("status=done", result)
        endpoints.assert_called_once()

    def test_tool_is_draft_only_and_exposes_two_steps(self):
        self.assertEqual(blogger.TOOL["name"], "blogger_movie_post")
        description = blogger.TOOL["description"].lower()
        self.assertIn("never publishes", description)
        self.assertIn("prepare", description)
        self.assertIn("create_draft", description)
        self.assertNotIn("pyautogui", description)


if __name__ == "__main__":
    unittest.main()
