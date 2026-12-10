# Shop helpers (fictional)

| Field | Required | Description |
| :- | :- | :- |
| `name` | Yes | Unique identifier of the helper |
| `description` | Yes | When the shop should call it |
| `model` | No | Model to use: `small`, `large`, or `inherit` |
| `permissionMode` | No | One of `ask`, `trust`, or `lock` |
| `cartLimit` | No | Maximum basket size the helper may touch |
| `autoCompactWindow` | No | Lower the window to a token count of `5000` or more |

The first filter removes these tools, even when listed in the `tools` field:

* `Basket`, when the helper is at the depth limit
* `Refund`
* `wish_list`, which only the clerk can use

The second filter keeps `Checkout`.

## Built-in subagents

> [tab] Scout
>
> A read-only helper.

> [tab] General-shopper
>
> A capable helper.

> [tab] Other
>
> | Agent | Model | When the shop uses it |
> | :- | :- | :- |
> | shop-guide | Small | When you ask about the shop |

An order that names no helper fails when the shop has no `general-shopper` subagent.

## Quickstart

Not a helper: `plan` is a mode.
