import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

from services import pexels_client


def _make_mock_response(status_code: int, payload: dict):
    response = MagicMock()
    response.status_code = status_code
    response.json.return_value = payload
    return response


class TestPexelsClient:
    def test_returns_none_when_api_key_missing(self, monkeypatch):
        monkeypatch.setattr(pexels_client.settings, "PEXELS_API_KEY", "")
        url, page = asyncio.run(pexels_client.get_image_for_word("apple", page=2))
        assert url is None
        assert page == 1

    def test_fetches_photo_for_requested_page(self, monkeypatch):
        monkeypatch.setattr(pexels_client.settings, "PEXELS_API_KEY", "valid-key")
        mock_response = _make_mock_response(
            200,
            {"photos": [{"src": {"medium": "https://images.pexels.com/apple-p2.jpg"}}]},
        )

        mock_client = AsyncMock()
        mock_client.__aenter__.return_value = mock_client
        mock_client.get.return_value = mock_response

        with patch("services.pexels_client.httpx.AsyncClient", return_value=mock_client):
            url, page = asyncio.run(pexels_client.get_image_for_word("apple", page=2))

        assert url == "https://images.pexels.com/apple-p2.jpg"
        assert page == 2
        mock_client.get.assert_awaited_once()
        _, kwargs = mock_client.get.call_args
        assert kwargs["params"] == {"query": "apple", "per_page": 1, "page": 2}
        assert kwargs["headers"] == {"Authorization": "valid-key"}

    def test_clamps_page_less_than_one_to_one(self, monkeypatch):
        monkeypatch.setattr(pexels_client.settings, "PEXELS_API_KEY", "valid-key")
        mock_response = _make_mock_response(
            200,
            {"photos": [{"src": {"medium": "https://images.pexels.com/cat.jpg"}}]},
        )

        mock_client = AsyncMock()
        mock_client.__aenter__.return_value = mock_client
        mock_client.get.return_value = mock_response

        with patch("services.pexels_client.httpx.AsyncClient", return_value=mock_client):
            url, page = asyncio.run(pexels_client.get_image_for_word("cat", page=-5))

        assert url == "https://images.pexels.com/cat.jpg"
        assert page == 1

    def test_wraps_around_to_page_1_when_requested_page_empty(self, monkeypatch):
        monkeypatch.setattr(pexels_client.settings, "PEXELS_API_KEY", "valid-key")
        empty_response = _make_mock_response(200, {"photos": []})
        page1_response = _make_mock_response(
            200,
            {"photos": [{"src": {"medium": "https://images.pexels.com/dog-p1.jpg"}}]},
        )

        mock_client = AsyncMock()
        mock_client.__aenter__.return_value = mock_client
        mock_client.get.side_effect = [empty_response, page1_response]

        with patch("services.pexels_client.httpx.AsyncClient", return_value=mock_client):
            url, page = asyncio.run(pexels_client.get_image_for_word("dog", page=4))

        assert url == "https://images.pexels.com/dog-p1.jpg"
        assert page == 1
        assert mock_client.get.await_count == 2

    def test_returns_none_on_http_error(self, monkeypatch):
        monkeypatch.setattr(pexels_client.settings, "PEXELS_API_KEY", "valid-key")
        error_response = _make_mock_response(500, {})

        mock_client = AsyncMock()
        mock_client.__aenter__.return_value = mock_client
        mock_client.get.return_value = error_response

        with patch("services.pexels_client.httpx.AsyncClient", return_value=mock_client):
            url, page = asyncio.run(pexels_client.get_image_for_word("tree", page=1))

        assert url is None
        assert page == 1
