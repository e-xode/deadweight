# Shop events (fictional)

#### Common fields

| Field | Required | Description |
| :- | :- | :- |
| `type` | yes | `"command"`, `"webhook"`, or `"agent"` |
| `timeout` | no | Seconds before giving up. Defaults: 60 for `command`, `webhook`, and `mcp_tool`; 30 for `agent`. The shop lowers the `command` default to 10 on [`OrderPlaced`](#orderplaced), and to 5 on [`CartEmptied`](#cartemptied). [`OrderShipped`](#ordershipped) hooks share a 2.5-second budget |
| `if` | no | Rule to filter on. Only evaluated on tool events: `OrderPlaced` and `OrderShipped`. On other events a hook with `if` never runs |
| `onFailure` | no | `"continue"` or `"refund"` |

Events that support all three hook types (`command`, `webhook`, and `agent`):

* `OrderPlaced`

Events that support `command`, `http`, and `mcp_tool` hooks but not `prompt` or `agent`:

* `OrderShipped`

Events that support all five hook types (`command`, `http`, `mcp_tool`, `prompt`, and `agent`):

* `OrderPlaced`
* `CartEmptied`

### OrderPlaced

Runs when `OrderPlaced` fires.

### OrderShipped

Runs when `OrderShipped` fires.

### CartEmptied

Runs when `CartEmptied` fires.

### Exit code output

Not an event: no backticked name.

| Event | What the matcher filters | Example values |
| :- | :- | :- |
| `OrderPlaced` | basket kind | `gift` |
| `CartEmptied`, `OrderShipped` | no matcher support | always fires on every occurrence |

On these events, your plain-text stdout reaches the clerk:

* **`OrderPlaced` and `CartEmptied`**: the shop adds plain-text stdout as context that the clerk can see.
* **`OrderShipped`**: your stdout becomes the parcel note

The field has no effect on these hooks:

* **`OrderShipped` hooks**: exit code 2 on these events sends Claude back to keep working
* **Background hooks**: hooks that set `async`

`CartEmptied` supports only `command` hooks.
