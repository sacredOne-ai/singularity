# Order book design

**Owner:** Pavitra Kalola | **Validator:** [a different teammate]

## Inputs

One row is one request, and each row arrives after the one above it.

| Row | Meaning |
|---|---|
| `L id B\|S price qty` | Limit order: buy (B) or sell (S) up to `qty` shares at `price` or better |
| `M id B\|S 0 qty` | Market order: trade now at any price. The 0 is a placeholder and never used as a price |
| `X id` | Cancel whatever is still waiting of that order |

- **Units:** whole rupees and whole shares, both above zero.
- **IDs:** any text without spaces. Once an order is accepted its ID is used up, even after it has
  filled, expired or been cancelled.
- **Bad row:** wrong first letter, wrong number of fields, a side other than B or S, or a price or
  quantity that isn't a whole number above zero. The program checks every row first, and stops with
  `Bad row: ...` before any order reaches the book.

## How the book is stored

One list of waiting orders, both sides together, **in the order they arrived**, plus a set of every
ID used. Each waiting order has an ID, side, price and shares left.

After event 4 the list is `A, B, C, D`. Seen as two sides, best first:

| Bids | Asks |
|---|---|
| D: 6 at ₹99 | B: 3 at ₹101 |
| | C: 5 at ₹101 |
| | A: 4 at ₹102 |

- **Best price:** scan the list, looking only at the other side. Keep the first order found, and
  replace it only when a later one is *strictly* better. On a tie the earlier arrival stays.
- **Find by ID:** scan the list for the ID.
- **Remove:** take the order out and close the gap. The others keep their order, so nobody loses
  their place. A partly filled order is changed where it stands, so it keeps its place too.

## Why this structure

It is the simplest one that can be right: arrival order is just position in the list, so there is
no separate clock or counter to get wrong. The cost is speed. With *n* orders waiting, finding the
best price looks at all *n*, and does so again for every fill. A cancel also looks at up to *n*.

| Considered | Why not now |
|---|---|
| Total shares at each price | Can't say who owns the shares, so it can't report fills or cancel one order |
| Keep the list sorted by price | Every insert must land after its equals; an easy place to break the tie rule |
| A heap for each side | Finds the best order quickly, but cancelling from the middle is awkward and ties need an extra counter |
| A queue for each price | The right design for speed. More parts than ten orders need |

**When one list gets too slow**, use a sorted map from price to a first-come-first-served queue for
each side, and a lookup from ID to the order. To cancel from the middle of a queue, make each queue
a linked list: the lookup gives the order's node, and joining its two neighbours removes it without
moving anyone else. The best price is then the first key in the map.

## Matching rules

- **When it trades:** a limit buy trades while the best ask is at or below its limit; a limit sell
  while the best bid is at or above its limit. A market order trades while anyone is on the other side.
- **Who goes first:** the better price. At the same price, whoever arrived first.
- **Fill price:** always the waiting order's price, never the incoming order's limit.
- **Fill size:** the smaller of the two quantities. An order with 0 left leaves the book. The
  incoming order keeps going until it is full or can't trade.
- **Leftovers:** what is left of a limit order waits in the book. What is left of a market order
  expires; it never waits.

Example, event 5: E buys 6 with a limit of ₹102. It takes 3 from B at ₹101, which empties B, then 3
from C at ₹101. C still waits with 2 at ₹101, first in line. A, at ₹102, is untouched.

## Cancels and bad input

| Case | Result |
|---|---|
| Cancel a waiting or partly filled order | `CANCEL` with the shares it had left. Past fills stand |
| Cancel an unknown, filled, expired or already cancelled ID | `REJECT`; nothing changes |
| New order with a used ID | `REJECT`; nothing changes, and it does not trade |
| Market order with nobody on the other side | The whole order expires |

## What Week 2 has to add

- JSON messages over TCP (Contract 2): `new_order` and `cancel` in; `ack`, `fill` and `book_update`
  out. The matching code in `src/book.cpp` does no input or output, so it can stay as it is, and these
  tests keep running on it.
- One bad message must be rejected on its own, not stop the program.
- Prices in ticks, the smallest price step, held as whole numbers. ₹101.05 is not a whole rupee.
- Who owns each order, so a stranger can't cancel it. Whether the buyer can pay.
- More than one stock, and many clients sending at once but matched one at a time.
- Queues by price, if one list turns out too slow.
