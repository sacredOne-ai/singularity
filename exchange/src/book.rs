//! Order book and matching engine for one stock, with price-time priority.
use std::collections::HashSet;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Side {
    Buy,
    Sell,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Kind {
    /// Trades at this price or better; what is left waits in the book.
    Limit(u32),
    /// Trades at any price; what is left expires.
    Market,
}

/// An order waiting in the book.
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct Order {
    pub id: String,
    pub side: Side,
    pub price: u32,
    pub qty: u32,
}

/// Something that happened, in the order it happened.
#[derive(Clone, Debug, PartialEq, Eq)]
pub enum Event {
    Rest { id: String, price: u32, qty: u32 },
    Fill { incoming: String, resting: String, price: u32, qty: u32 },
    Expire { id: String, qty: u32 },
    Cancel { id: String, qty: u32 },
    Reject { id: String },
}

#[derive(Default)]
pub struct Book {
    /// Both sides together, in arrival order. Nothing may reorder this list:
    /// position is what decides a tie.
    waiting: Vec<Order>,
    /// Every order ID ever accepted, so none can be used twice.
    seen: HashSet<String>,
}

impl Book {
    /// Match a new order, then rest or expire whatever is left. `qty` must be above 0.
    pub fn submit(&mut self, id: &str, side: Side, kind: Kind, qty: u32) -> Vec<Event> {
        if !self.seen.insert(id.to_string()) {
            return vec![Event::Reject { id: id.to_string() }];
        }
        let mut events = Vec::new();
        let mut left = qty;

        while left > 0 {
            let Some(i) = self.best_against(side) else { break };
            let resting = &mut self.waiting[i];
            let acceptable = match (kind, side) {
                (Kind::Market, _) => true,
                (Kind::Limit(limit), Side::Buy) => resting.price <= limit,
                (Kind::Limit(limit), Side::Sell) => resting.price >= limit,
            };
            if !acceptable {
                break;
            }
            let size = left.min(resting.qty);
            events.push(Event::Fill {
                incoming: id.to_string(),
                resting: resting.id.clone(),
                price: resting.price, // the waiting order set the price
                qty: size,
            });
            left -= size;
            resting.qty -= size;
            if resting.qty == 0 {
                self.waiting.remove(i); // the rest keep their order
            }
        }

        if left > 0 {
            let id = id.to_string();
            events.push(match kind {
                Kind::Limit(price) => {
                    self.waiting.push(Order { id: id.clone(), side, price, qty: left });
                    Event::Rest { id, price, qty: left }
                }
                Kind::Market => Event::Expire { id, qty: left },
            });
        }
        events
    }

    /// Remove whatever is still waiting. Unknown, filled and cancelled IDs are rejected.
    pub fn cancel(&mut self, id: &str) -> Event {
        let id = id.to_string();
        match self.waiting.iter().position(|o| o.id == id) {
            Some(i) => Event::Cancel { id, qty: self.waiting.remove(i).qty },
            None => Event::Reject { id },
        }
    }

    /// Orders still waiting, in arrival order.
    pub fn waiting(&self) -> &[Order] {
        &self.waiting
    }

    pub fn best_bid(&self) -> Option<u32> {
        self.best_against(Side::Sell).map(|i| self.waiting[i].price)
    }

    pub fn best_ask(&self) -> Option<u32> {
        self.best_against(Side::Buy).map(|i| self.waiting[i].price)
    }

    /// Where the order that an incoming `side` order must trade with first is.
    fn best_against(&self, side: Side) -> Option<usize> {
        let mut best: Option<usize> = None;
        for (i, order) in self.waiting.iter().enumerate() {
            if order.side == side {
                continue;
            }
            let better = match best {
                None => true,
                // Strictly better only: on a tie the earlier arrival stays.
                Some(b) => match side {
                    Side::Buy => order.price < self.waiting[b].price,
                    Side::Sell => order.price > self.waiting[b].price,
                },
            };
            if better {
                best = Some(i);
            }
        }
        best
    }
}
