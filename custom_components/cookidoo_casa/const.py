"""Constants for the Cookidoo Casa integration."""

from __future__ import annotations

DOMAIN = "cookidoo_casa"

CONF_BASE_URL = "base_url"
CONF_TOKEN = "token"
CONF_SCAN_INTERVAL = "scan_interval"

DEFAULT_BASE_URL = "https://cookidoo.kitze.casa"
DEFAULT_SCAN_INTERVAL = 300  # seconds (5 minutes)

PLATFORMS = ["todo", "calendar", "sensor", "button"]

SERVICE_PLAN_MEAL = "plan_meal"
SERVICE_REMOVE_PLANNED_MEAL = "remove_planned_meal"
SERVICE_MOVE_PLANNED_MEAL = "move_planned_meal"
SERVICE_ADD_RECIPE_TO_SHOPPING = "add_recipe_to_shopping"
SERVICE_REMOVE_RECIPE_FROM_SHOPPING = "remove_recipe_from_shopping"
SERVICE_SEARCH_RECIPES = "search_recipes"
SERVICE_GET_RECIPE = "get_recipe"
SERVICE_BOOKMARK_RECIPE = "bookmark_recipe"
SERVICE_UNBOOKMARK_RECIPE = "unbookmark_recipe"
SERVICE_CREATE_COLLECTION = "create_collection"
SERVICE_ADD_TO_COLLECTION = "add_to_collection"
SERVICE_SET_RECIPE_NOTE = "set_recipe_note"
SERVICE_RATE_RECIPE = "rate_recipe"
SERVICE_IMPORT_URL = "import_url"
SERVICE_CREATE_RECIPE = "create_recipe"
SERVICE_SEND_TO_TM7 = "send_to_tm7"
SERVICE_STOP_TM7_ALERT = "stop_tm7_alert"
