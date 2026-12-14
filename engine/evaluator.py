"""Hand evaluator: score the best 5-card poker hand out of 5, 6 or 7 cards.

The score is ONE integer, and a bigger score always means a better hand,
so comparing two hands is just `score_a > score_b`.

How the integer is built (base 16, like hex digits):

    score = category, then up to 5 tiebreaker ranks, each one hex digit

    category: 0 high card, 1 pair, 2 two pair, 3 trips, 4 straight,
              5 flush, 6 full house, 7 quads, 8 straight flush

Example: kings full of fives = category 6, tiebreakers [K, 5]
    K = rank 11 = 0xB, 5 = rank 3 = 0x3
    score = 0x6B3000 = 7,024,640
Any full house beats any flush because the leading digit (6 > 5) decides
first, exactly like 600,000 > 599,999.

Algorithm (no lookup tables, so you can read every line):
  1. Count how many of each rank and each suit we have.
  2. If some suit has 5+ cards -> flush. Check those cards for a straight
     (straight flush), otherwise take the top 5 of that suit.
  3. Look for a straight with a 13-bit "rank mask".
  4. Otherwise group ranks by count (4 = quads, 3 = trips, 2 = pair).
"""

from __future__ import annotations

HIGH_CARD, PAIR, TWO_PAIR, TRIPS, STRAIGHT, FLUSH, FULL_HOUSE, QUADS, STRAIGHT_FLUSH = range(9)

CATEGORY_NAMES = [
    "High Card", "Pair", "Two Pair", "Three of a Kind", "Straight",
    "Flush", "Full House", "Four of a Kind", "Straight Flush",
]

RANK_NAMES = ["2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K", "A"]

# Bit pattern 0b11111 = five ranks in a row.
FIVE_IN_A_ROW = 0b11111


def _pack(category: int, ranks: list[int]) -> int:
    """category=6, ranks=[11, 3] -> 0x6B3000. Always 6 hex digits total."""
    score = category
    for i in range(5):
        score = score * 16 + (ranks[i] if i < len(ranks) else 0)
    return score


def _straight_high(rank_mask: int) -> int:
    """Return the top rank of the best straight in a 13-bit mask, or -1.

    Bit r is set if we hold rank r (bit 0 = '2', bit 12 = 'A').
    The ace can also play low (A-2-3-4-5, "the wheel"), so we copy the ace
    bit into a new bit below the 2 by shifting everything left by one.
    """
    extended = (rank_mask << 1) | ((rank_mask >> 12) & 1)
    # In `extended`, bit 0 is "ace low" and bit r+1 is rank r.
    for top in range(13, 3, -1):  # top bit of the 5-in-a-row window
        if (extended >> (top - 4)) & FIVE_IN_A_ROW == FIVE_IN_A_ROW:
            return top - 1  # convert back to a normal rank (wheel -> 3 = '5')
    return -1


def evaluate(cards: list[int]) -> int:
    """Score the best 5-card hand in `cards` (5 to 7 card ints)."""
    rank_counts = [0] * 13
    suit_counts = [0, 0, 0, 0]
    for c in cards:
        rank_counts[c >> 2] += 1   # c >> 2 is the same as c // 4, a bit faster
        suit_counts[c & 3] += 1    # c & 3 is the same as c % 4

    # --- flushes (and straight flushes) ---
    for suit in range(4):
        if suit_counts[suit] >= 5:
            suit_mask = 0
            for c in cards:
                if c & 3 == suit:
                    suit_mask |= 1 << (c >> 2)
            high = _straight_high(suit_mask)
            if high >= 0:
                return _pack(STRAIGHT_FLUSH, [high])
            top5 = [r for r in range(12, -1, -1) if suit_mask >> r & 1][:5]
            # Safe to return now: with only 7 cards, if 5 share a suit there
            # are only 2 other cards, which is not enough to also make quads
            # or a full house (both need 3+ cards outside the suit).
            return _pack(FLUSH, top5)

    # --- group the ranks: which ranks appear 4, 3, 2, 1 times ---
    quads, trips, pairs, singles = [], [], [], []
    for r in range(12, -1, -1):  # high ranks first, so lists come out sorted
        n = rank_counts[r]
        if n == 4:
            quads.append(r)
        elif n == 3:
            trips.append(r)
        elif n == 2:
            pairs.append(r)
        elif n == 1:
            singles.append(r)

    if quads:
        kicker = max([r for r in trips + pairs + singles])
        return _pack(QUADS, [quads[0], kicker])

    if trips and (len(trips) >= 2 or pairs):
        # With two sets of trips, the lower one plays as the pair.
        pair_rank = max(trips[1:] + pairs)
        return _pack(FULL_HOUSE, [trips[0], pair_rank])

    rank_mask = 0
    for r in range(13):
        if rank_counts[r]:
            rank_mask |= 1 << r
    high = _straight_high(rank_mask)
    if high >= 0:
        return _pack(STRAIGHT, [high])

    if trips:
        return _pack(TRIPS, [trips[0]] + sorted(pairs + singles, reverse=True)[:2])

    if len(pairs) >= 2:
        # With three pairs, the third pair's rank can still be the kicker.
        kicker = max(pairs[2:] + singles)
        return _pack(TWO_PAIR, [pairs[0], pairs[1], kicker])

    if pairs:
        return _pack(PAIR, [pairs[0]] + singles[:3])

    return _pack(HIGH_CARD, singles[:5])


def category(score: int) -> int:
    """Leading hex digit of the score: 0 (high card) .. 8 (straight flush)."""
    return score >> 20


def hand_name(score: int) -> str:
    """Human-readable name, e.g. 'Full House, Kings full of 5s'."""
    cat = category(score)
    tb = [(score >> (4 * i)) & 0xF for i in range(4, -1, -1)]  # 5 tiebreakers
    r = [RANK_NAMES[x] for x in tb]
    if cat == STRAIGHT_FLUSH:
        return "Royal Flush" if tb[0] == 12 else f"Straight Flush, {r[0]} high"
    if cat == QUADS:
        return f"Four of a Kind, {r[0]}s"
    if cat == FULL_HOUSE:
        return f"Full House, {r[0]}s full of {r[1]}s"
    if cat == FLUSH:
        return f"Flush, {r[0]} high"
    if cat == STRAIGHT:
        return f"Straight, {r[0]} high"
    if cat == TRIPS:
        return f"Three of a Kind, {r[0]}s"
    if cat == TWO_PAIR:
        return f"Two Pair, {r[0]}s and {r[1]}s"
    if cat == PAIR:
        return f"Pair of {r[0]}s"
    return f"High Card, {r[0]}"
