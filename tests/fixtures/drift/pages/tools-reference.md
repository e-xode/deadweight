# Tools of an invented shop CLI

Fictional page in the table format of the tools reference, for tests only.

| Tool | Description | Permission required |
| :- | :- | :- |
| `Basket` | Lists the items in the basket | No |
| `Checkout` | Charges the basket | Yes |
| `Refund` | Returns a payment | Yes |
| `Voucher` | Removed in v3.2.0. Previously applied a voucher to the basket | No |
| `wish_list` | Saves an item for later | No |

A webhook watch takes a `hook` input with two fields:

| Field | Required | Description |
| :- | :- | :- |
| `url` | Yes | Where to post |
| `secret` | No | Shared secret |
