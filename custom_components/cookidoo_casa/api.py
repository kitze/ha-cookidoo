"""Async HTTP client for cookidoo-executor-adapter (cookidoo.kitze.casa)."""

from __future__ import annotations

from typing import Any
from urllib.parse import urlencode

import aiohttp


class CookidooCasaError(Exception):
    """Base error from the Cookidoo Casa adapter."""

    def __init__(self, message: str, status: int | None = None) -> None:
        super().__init__(message)
        self.status = status


class CookidooCasaAuthError(CookidooCasaError):
    """Authentication error (HTTP 401/403)."""


class CookidooCasaClient:
    """Thin async client for the Cookidoo Casa v2 REST adapter."""

    def __init__(
        self,
        session: aiohttp.ClientSession,
        base_url: str,
        token: str,
        timeout: int = 30,
    ) -> None:
        self._session = session
        self._base_url = base_url.rstrip("/")
        self._token = token.strip()
        self._timeout = timeout

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self._token}",
            "Accept": "application/json",
            "Content-Type": "application/json",
        }

    async def _request(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        json_body: dict[str, Any] | None = None,
        timeout: int | None = None,
        auth: bool = True,
    ) -> dict[str, Any]:
        url = f"{self._base_url}{path}"
        if params:
            clean = {k: v for k, v in params.items() if v is not None and v != ""}
            if clean:
                url = f"{url}?{urlencode(clean)}"

        headers = self._headers() if auth else {"Accept": "application/json"}
        req_timeout = aiohttp.ClientTimeout(total=timeout or self._timeout)
        try:
            async with self._session.request(
                method,
                url,
                headers=headers,
                json=json_body,
                timeout=req_timeout,
            ) as resp:
                try:
                    data = await resp.json(content_type=None)
                except Exception:
                    text = await resp.text()
                    data = {"raw": text[:400]}

                if resp.status in (401, 403):
                    msg = data.get("error") if isinstance(data, dict) else f"HTTP {resp.status}"
                    raise CookidooCasaAuthError(str(msg or f"HTTP {resp.status}"), status=resp.status)
                if resp.status >= 400:
                    msg = data.get("error") if isinstance(data, dict) else f"HTTP {resp.status}"
                    raise CookidooCasaError(str(msg or f"HTTP {resp.status}"), status=resp.status)
                return data if isinstance(data, dict) else {"data": data}
        except (CookidooCasaError, CookidooCasaAuthError):
            raise
        except aiohttp.ClientError as err:
            raise CookidooCasaError(f"Connection error talking to {self._base_url}: {err}") from err
        except TimeoutError as err:
            raise CookidooCasaError(f"Timeout talking to {self._base_url}") from err

    async def health(self) -> dict[str, Any]:
        return await self._request("GET", "/health", auth=False, timeout=10)

    # ── Reads ──────────────────────────────────────────────────────────────

    async def get_profile(self) -> dict[str, Any]:
        return await self._request("GET", "/commands/cookidoo.profile.get")

    async def get_devices(self) -> dict[str, Any]:
        return await self._request("GET", "/commands/cookidoo.devices.list")

    async def get_shopping_list(self) -> dict[str, Any]:
        return await self._request("GET", "/commands/cookidoo.shopping.get")

    async def get_meal_plan_week(self, date: str | None = None) -> dict[str, Any]:
        return await self._request(
            "GET",
            "/commands/cookidoo.planner.week",
            params={"date": date} if date else None,
        )

    async def get_meal_plan_day(self, date: str = "today") -> dict[str, Any]:
        return await self._request(
            "GET",
            "/commands/cookidoo.planner.day",
            params={"date": date},
        )

    async def get_recently_cooked(self) -> dict[str, Any]:
        return await self._request("GET", "/commands/cookidoo.recipes.recentlyCooked")

    async def get_bookmarks(self) -> dict[str, Any]:
        return await self._request("GET", "/commands/cookidoo.recipes.bookmarks")

    async def get_created_recipes(self) -> dict[str, Any]:
        return await self._request("GET", "/commands/cookidoo.recipes.created")

    async def get_collections(self) -> dict[str, Any]:
        return await self._request("GET", "/commands/cookidoo.collections.list")

    async def search_recipes(
        self,
        *,
        query: str,
        languages: str | None = None,
        tmv: str | None = None,
        difficulty: str | None = None,
        ingredients: str | None = None,
        exclude_ingredients: str | None = None,
        sortby: str | None = None,
        limit: int = 10,
    ) -> dict[str, Any]:
        return await self._request(
            "GET",
            "/commands/cookidoo.recipes.search",
            params={
                "query": query,
                "languages": languages,
                "tmv": tmv,
                "difficulty": difficulty,
                "ingredients": ingredients,
                "excludeIngredients": exclude_ingredients,
                "sortby": sortby,
                "limit": limit,
            },
        )

    async def get_recipe(self, *, recipe_id: str | None = None, url: str | None = None) -> dict[str, Any]:
        return await self._request(
            "GET",
            "/commands/cookidoo.recipe.get",
            params={"id": recipe_id, "url": url},
        )

    # ── Shopping mutations ─────────────────────────────────────────────────

    async def add_recipes_to_shopping(self, recipe_ids: list[str]) -> dict[str, Any]:
        return await self._request(
            "POST",
            "/commands/cookidoo.shopping.addRecipes",
            json_body={"recipeIds": recipe_ids},
        )

    async def remove_recipes_from_shopping(self, ids: list[str]) -> dict[str, Any]:
        return await self._request(
            "POST",
            "/commands/cookidoo.shopping.removeRecipes",
            json_body={"ids": ids},
        )

    async def add_shopping_items(self, items: list[str]) -> dict[str, Any]:
        return await self._request(
            "POST",
            "/commands/cookidoo.shopping.addItems",
            json_body={"items": items},
        )

    async def edit_shopping_items(self, items: list[dict[str, str]]) -> dict[str, Any]:
        return await self._request(
            "POST",
            "/commands/cookidoo.shopping.editItems",
            json_body={"items": items},
        )

    async def remove_shopping_items(self, ids: list[str]) -> dict[str, Any]:
        return await self._request(
            "POST",
            "/commands/cookidoo.shopping.removeItems",
            json_body={"ids": ids},
        )

    async def set_shopping_owned(
        self,
        *,
        ingredients: list[dict[str, Any]] | None = None,
        additional_items: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        body: dict[str, Any] = {}
        if ingredients:
            body["ingredients"] = ingredients
        if additional_items:
            body["additionalItems"] = additional_items
        return await self._request(
            "POST",
            "/commands/cookidoo.shopping.setOwned",
            json_body=body,
        )

    async def clear_shopping_list(self) -> dict[str, Any]:
        return await self._request("POST", "/commands/cookidoo.shopping.clear", json_body={})

    # ── Planner mutations ──────────────────────────────────────────────────

    async def plan_meal(self, recipe_id: str, date: str = "today") -> dict[str, Any]:
        return await self._request(
            "POST",
            "/commands/cookidoo.planner.addRecipe",
            json_body={"recipeId": recipe_id, "date": date},
        )

    async def remove_planned_meal(self, recipe_id: str, date: str = "today") -> dict[str, Any]:
        return await self._request(
            "POST",
            "/commands/cookidoo.planner.removeRecipe",
            json_body={"recipeId": recipe_id, "date": date},
        )

    async def move_planned_meal(self, recipe_id: str, from_date: str, to_date: str) -> dict[str, Any]:
        return await self._request(
            "POST",
            "/commands/cookidoo.planner.moveRecipe",
            json_body={"recipeId": recipe_id, "fromDate": from_date, "toDate": to_date},
        )

    # ── Organize / Recipe / Device mutations ───────────────────────────────

    async def bookmark_recipe(self, recipe_id: str) -> dict[str, Any]:
        return await self._request(
            "POST",
            "/commands/cookidoo.bookmarks.add",
            json_body={"recipeId": recipe_id},
        )

    async def unbookmark_recipe(self, recipe_id: str) -> dict[str, Any]:
        return await self._request(
            "POST",
            "/commands/cookidoo.bookmarks.remove",
            json_body={"recipeId": recipe_id},
        )

    async def create_collection(self, title: str) -> dict[str, Any]:
        return await self._request(
            "POST",
            "/commands/cookidoo.collections.create",
            json_body={"title": title},
        )

    async def add_to_collection(self, collection_id: str, recipe_id: str) -> dict[str, Any]:
        return await self._request(
            "POST",
            "/commands/cookidoo.collections.addRecipe",
            json_body={"collectionId": collection_id, "recipeId": recipe_id},
        )

    async def set_recipe_note(self, recipe_id: str, text: str) -> dict[str, Any]:
        return await self._request(
            "POST",
            "/commands/cookidoo.recipe.noteSet",
            json_body={"recipeId": recipe_id, "text": text},
        )

    async def rate_recipe(self, recipe_id: str, rating: int) -> dict[str, Any]:
        return await self._request(
            "POST",
            "/commands/cookidoo.recipe.rate",
            json_body={"recipeId": recipe_id, "rating": rating},
        )

    async def import_url(self, recipe_url: str) -> dict[str, Any]:
        return await self._request(
            "POST",
            "/commands/cookidoo.recipe.importUrl",
            json_body={"recipeUrl": recipe_url},
            timeout=60,
        )

    async def create_recipe(self, payload: dict[str, Any]) -> dict[str, Any]:
        return await self._request(
            "POST",
            "/commands/cookidoo.recipe.create",
            json_body=payload,
            timeout=180,
        )

    async def send_to_tm7(self, recipe_id: str, device_id: str | None = None) -> dict[str, Any]:
        body: dict[str, Any] = {"recipeId": recipe_id}
        if device_id:
            body["deviceId"] = device_id
        return await self._request(
            "POST",
            "/commands/cookidoo.devices.sendRecipe",
            json_body=body,
        )

    async def stop_tm7_alert(self, device_id: str | None = None) -> dict[str, Any]:
        body: dict[str, Any] = {}
        if device_id:
            body["deviceId"] = device_id
        return await self._request(
            "POST",
            "/commands/cookidoo.devices.stopAlert",
            json_body=body,
        )
