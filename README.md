# Cookidoo Casa — Full Home Assistant Integration (Thermomix TM7)

Full-featured Home Assistant custom integration (HACS-compatible) powered by [`cookidoo-executor-adapter`](https://github.com/kitze/cookidoo-executor-adapter) (`https://cookidoo.kitze.casa`).

Replaces the broken built-in HA `cookidoo` integration with real-time 2-way shopping lists, native My Week meal-plan calendar, rich TM7 sensors, and 17 Home Assistant services.

## Entities created (Device: `Thermomix TM7 (Cookidoo)`)

- **To-Do Lists (2-way sync):**
  - `todo.thermomix_tm7_cookidoo_shopping_list` — recipe ingredients (check/uncheck syncs `isOwned`, adding an item adds to Cookidoo)
  - `todo.thermomix_tm7_cookidoo_additional_purchases` — custom grocery items (create, rename, check/uncheck, delete)
- **Calendar:**
  - `calendar.thermomix_tm7_cookidoo_meal_plan` — full **My Week** meal plan synced with TM7 (supports deleting planned meals)
- **Sensors:**
  - `sensor.thermomix_tm7_cookidoo_todays_meals` (count + full recipe objects, images, URLs in attributes)
  - `sensor.thermomix_tm7_cookidoo_last_cooked` (latest recipe + last 15 cooking history entries)
  - `sensor.thermomix_tm7_cookidoo_shopping_list_remaining` (unchecked count + recipes on list)
  - `sensor.thermomix_tm7_cookidoo_bookmarks`
  - `sensor.thermomix_tm7_cookidoo_created_recipes`
  - `sensor.thermomix_tm7_cookidoo_collections`
  - `sensor.thermomix_tm7_cookidoo_thermomix_devices` (`TM7` + accessories + handover readiness)
  - `sensor.thermomix_tm7_cookidoo_subscription`
- **Buttons:**
  - `button.thermomix_tm7_cookidoo_refresh_now`
  - `button.thermomix_tm7_cookidoo_clear_shopping_list`

## Services (`cookidoo_casa.*`)

`plan_meal`, `remove_planned_meal`, `move_planned_meal`, `add_recipe_to_shopping`, `remove_recipe_from_shopping`, `search_recipes` (returns response data), `get_recipe` (returns response data), `bookmark_recipe`, `unbookmark_recipe`, `create_collection`, `add_to_collection`, `set_recipe_note`, `rate_recipe`, `import_url`, `create_recipe` (with TM7 chips), `send_to_tm7`, `stop_tm7_alert`.

## Installation via HACS

1. Open **HACS → Integrations → ⋮ → Custom repositories**.
2. Add `https://github.com/kitze/ha-cookidoo` as category **Integration** and click **Download**.
3. Restart Home Assistant.
4. Go to **Settings → Devices & Services → Add Integration → Cookidoo Casa (Thermomix TM7)**.
5. Enter `https://cookidoo.kitze.casa` and your adapter Bearer token.
6. Remove the old broken built-in `Cookidoo` integration entry.
