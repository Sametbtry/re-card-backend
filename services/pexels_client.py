import httpx
from config import settings

PEXELS_API_URL = "https://api.pexels.com/v1/search"


async def _fetch_pexels_photo(client: httpx.AsyncClient, word: str, page: int) -> str | None:
    headers = {"Authorization": settings.PEXELS_API_KEY}
    params = {"query": word, "per_page": 1, "page": page}
    response = await client.get(PEXELS_API_URL, headers=headers, params=params)
    if response.status_code == 200:
        data = response.json()
        photos = data.get("photos")
        if photos and len(photos) > 0:
            return photos[0]["src"]["medium"]
    return None


async def get_image_for_word(word: str, page: int = 1) -> tuple[str | None, int]:
    if not settings.PEXELS_API_KEY:
        return None, 1

    requested_page = max(1, page)

    async with httpx.AsyncClient() as client:
        image_url = await _fetch_pexels_photo(client, word, requested_page)
        if image_url:
            return image_url, requested_page

        # Wrap around to the first page if the user paginated past the last photo
        if requested_page > 1:
            first_image_url = await _fetch_pexels_photo(client, word, 1)
            if first_image_url:
                return first_image_url, 1

    return None, 1
