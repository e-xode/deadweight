# Shop settings (fictional)

| Key | Description | Topic | Scope |
| :- | :- | :- | :- |
| [`shopTheme`](#shoptheme) | Colours of the storefront | Display | Any file |
| [`shopLock`](#shoplock) | Freeze the catalogue | Catalogue | Managed |
| [`shopHome`](#shophome) | Start page of the storefront | Display | User |
| [`shopCurrency`](#shopcurrency) | Default currency | Payments | User or managed |
| [`shopDrafts`](#shopdrafts) | Keep unsent orders | Orders | User, local, or managed |
| [`shopTips`](#shoptips) | Show tips at start | Display | Global config |

You can write `shopTheme` as `storeTheme` on recent versions; you can write `shopLock` as `storeLock` too.

### `shopTheme`

Colours of the storefront.

* **Scope**: Any file
* **Type**: object with `primary` and `accent` strings, or `false` to keep the default

### `shopTips`

* **Scope**: Global config
* **Type**: object mapping a page name to an object with any of these fields:
  * `tone`: one of `"warm"` or `"cold"`
  * [`limit`](#limit): the most tips on a page

### `autoCompactWindow`

* **Scope**: Any file
* **Type**: number of items, at least `5000`. The shop caps the value at the size of its stock

#### Variables Claude Code ignores in `env`

* Project and local settings can't set variables that a checked-out shop shouldn't control. They include:

  * Where the shop writes: `SHOP_HOME`, `SHOP_CACHE`, and the `SHOP_TMP_*` family.
  * `SHOP_EXPORT_*` variables whose names end in `_URL` or `_AUTH_TOKEN`, such as `SHOP_EXPORT_URL`.
  * The exporter selectors `SHOP_LOG_EXPORTER` and `SHOP_METRIC_EXPORTER`
  * The content variable `SHOP_LOG_PROMPTS`
  * The reader variable `SHOP_AX_READER` and the other variables whose names start with `SHOP_AX_`.

    Only these values still apply from project and local settings, because they turn something off: `none` for the two exporter selectors, and an off value such as `0` for `SHOP_LOG_PROMPTS`.
* You can turn on drafts with `SHOP_DRAFTS` from your shell, and not from project or local settings.
* `SHOP_REMOTE`, which the shop reads from the launch environment only, is ignored from every file.
