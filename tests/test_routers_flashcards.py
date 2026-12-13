from unittest.mock import AsyncMock, patch


class TestFlashcardsRouter:
    def test_create_and_list_user_cards(self, client, auth_headers, other_auth_headers):
        res1 = client.post(
            "/api/v2/cards",
            json={
                "word": "ephemeral",
                "translation": "kisa omurlu",
                "example_sentence": "Fame is ephemeral.",
                "example_translation": "Sohret kisa omurludur.",
                "is_public": True,
            },
            headers=auth_headers,
        )
        assert res1.status_code == 201
        card1 = res1.json()
        assert card1["word"] == "ephemeral"
        assert card1["is_public"] is True

        # Create a card for another user; should not appear in test_user's list
        client.post(
            "/api/v2/cards",
            json={"word": "otherword", "translation": "diger"},
            headers=other_auth_headers,
        )

        list_res = client.get("/api/v2/cards", headers=auth_headers)
        assert list_res.status_code == 200
        payload = list_res.json()
        assert payload["total"] == 1
        assert payload["page"] == 1
        assert payload["total_pages"] == 1
        assert payload["items"][0]["id"] == card1["id"]

    def test_search_user_cards_with_query(self, client, auth_headers):
        client.post(
            "/api/v2/cards",
            json={"word": "resilient", "translation": "dayanikli"},
            headers=auth_headers,
        )
        client.post(
            "/api/v2/cards",
            json={"word": "serene", "translation": "sakin"},
            headers=auth_headers,
        )

        res = client.get("/api/v2/cards", params={"q": "resil"}, headers=auth_headers)
        assert res.status_code == 200
        data = res.json()
        assert data["total"] == 1
        assert data["items"][0]["word"] == "resilient"

    def test_public_cards_accessible_without_auth(self, client, auth_headers):
        client.post(
            "/api/v2/cards",
            json={"word": "private_card", "translation": "ozel", "is_public": False},
            headers=auth_headers,
        )
        client.post(
            "/api/v2/cards",
            json={"word": "public_card", "translation": "herkese acik", "is_public": True},
            headers=auth_headers,
        )

        res = client.get("/api/v2/cards/public", params={"skip": 0, "limit": 10})
        assert res.status_code == 200
        data = res.json()
        assert data["total"] == 1
        assert data["items"][0]["word"] == "public_card"

    def test_update_card_permissions_and_not_found(self, client, auth_headers, other_auth_headers):
        created = client.post(
            "/api/v2/cards",
            json={"word": "old", "translation": "eski"},
            headers=auth_headers,
        ).json()
        card_id = created["id"]

        # Owner can update
        updated = client.patch(
            f"/api/v2/cards/{card_id}",
            json={"translation": "guncel"},
            headers=auth_headers,
        )
        assert updated.status_code == 200
        assert updated.json()["word"] == "old"
        assert updated.json()["translation"] == "guncel"

        # Non-owner gets 403
        forbidden = client.patch(
            f"/api/v2/cards/{card_id}",
            json={"translation": "hacked"},
            headers=other_auth_headers,
        )
        assert forbidden.status_code == 403

        # Non-existent card gets 404
        not_found = client.patch(
            "/api/v2/cards/99999",
            json={"translation": "none"},
            headers=auth_headers,
        )
        assert not_found.status_code == 404

    def test_delete_card_permissions_and_not_found(self, client, auth_headers, other_auth_headers):
        created = client.post(
            "/api/v2/cards",
            json={"word": "temp", "translation": "gecici"},
            headers=auth_headers,
        ).json()
        card_id = created["id"]

        # Non-owner gets 403
        assert client.delete(f"/api/v2/cards/{card_id}", headers=other_auth_headers).status_code == 403

        # Owner deletes successfully
        assert client.delete(f"/api/v2/cards/{card_id}", headers=auth_headers).status_code == 204

        # Deleting again returns 404
        assert client.delete(f"/api/v2/cards/{card_id}", headers=auth_headers).status_code == 404

    def test_image_search_endpoint(self, client, auth_headers):
        mock_fetch = AsyncMock(return_value=("https://images.pexels.com/mountain.jpg", 2))
        with patch("routers.flashcards.get_image_for_word", mock_fetch):
            res = client.get(
                "/api/v2/cards/images/search",
                params={"word": "mountain", "page": 2},
                headers=auth_headers,
            )
        assert res.status_code == 200
        assert res.json() == {"image_url": "https://images.pexels.com/mountain.jpg", "page": 2}
        mock_fetch.assert_awaited_once_with("mountain", page=2)

        # page < 1 rejected by query validation
        invalid = client.get(
            "/api/v2/cards/images/search",
            params={"word": "mountain", "page": 0},
            headers=auth_headers,
        )
        assert invalid.status_code == 422
