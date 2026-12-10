# Shop plugin manifest (fictional)

## Fields

| Field | Type | Description |
| :- | :- | :- |
| `$schema` | String | Editor hint |
| [`name`](#name) | String | Identifier |
| `recipes` | Path, or array of paths | Recipe folders |
| [`hooks`](#hooks) | Path, object, or array of either | Hook files |
| `experimental.coupons` | Path | Coupon files. A top-level `coupons` key still loads, with a warning |
| `experimental.receipts` | Path | Receipt folder, read by another command |

`experimental.receipts` isn't a component path, so the path rules don't cover it.

### `commands`

| Field | Type | Description |
| :- | :- | :- |
| `source` | Path | Not a manifest field |
