import random
import sys
from collections import Counter
from itertools import product

player_count = 3
score_board = {
    "player_1": 0,
    "player_2": 0,
    "player_3": 0,
}

points_table = {
    "1": 100,
    "5": 50,
    "111": 1000,
    "222": 200,
    "333": 300,
    "444": 400,
    "555": 500,
    "666": 600,
    "123456": 1500,
    "aabbcc": 1000,
}


# --- Precomputation: bust probabilities and expected values per dice count ---

def get_options_for_dice(dice: list[int]) -> dict[str, int]:
    """Return available scoring options and their counts for a given dice roll."""
    number_counts = {str(i): dice.count(i) for i in range(1, 7)}

    options = {
        "1": number_counts["1"],
        "5": number_counts["5"],
        "111": number_counts["1"] // 3,
        "222": number_counts["2"] // 3,
        "333": number_counts["3"] // 3,
        "444": number_counts["4"] // 3,
        "555": number_counts["5"] // 3,
        "666": number_counts["6"] // 3,
        "123456": int(all(number_counts[str(i)] >= 1 for i in range(1, 7))),
        "aabbcc": int(sum(1 for i in range(1, 7) if number_counts[str(i)] == 2) == 3),
    }
    return options


def has_scoring_option(dice: list[int]) -> bool:
    """Check if a dice roll has at least one scoring option."""
    options = get_options_for_dice(dice)
    return any(count > 0 for count in options.values())


def find_all_combinations(dice: list[int]) -> dict[str, int]:
    """Find all possible ways to set dice aside, returning {dice_string: score}.
    Fixed version with proper backtracking."""
    combinations = {}

    def recurse(remaining: list[int], aside: list[int], score: int):
        options = get_options_for_dice(remaining)

        if all(count == 0 for count in options.values()):
            return

        for option, count in options.items():
            if count > 0:
                if option == "aabbcc":
                    counts = Counter(remaining)
                    option_dice = [val for val, cnt in counts.items() if cnt == 2 for _ in range(2)]
                else:
                    option_dice = [int(x) for x in option]

                new_aside = aside + option_dice
                new_score = score + points_table[option]

                key = ''.join(map(str, sorted(new_aside)))
                # Keep the highest score for this particular set of dice
                if key not in combinations or new_score > combinations[key]:
                    combinations[key] = new_score

                new_remaining = remaining.copy()
                for number in option_dice:
                    new_remaining.remove(number)

                recurse(new_remaining, new_aside, new_score)

    recurse(dice, [], 0)
    return get_combinations_without_duplicates(combinations)


def get_combinations_without_duplicates(combinations: dict[str, int]) -> dict[str, int]:
    """Remove duplicate combinations that use the same counts of each number."""
    unique = {}
    for combo, score in combinations.items():
        number_counts = {}
        for num in combo:
            number_counts[num] = number_counts.get(num, 0) + 1
        count_key = ''.join(f"{num}{count}" for num, count in sorted(number_counts.items()))
        if count_key not in unique or score > unique[count_key][1]:
            unique[count_key] = (combo, score)
    return {combo: score for combo, score in unique.values()}


def _compute_bust_probabilities() -> dict[int, float]:
    """Compute exact bust probability for rolling n dice (n=1..6)."""
    bust_probs = {}
    for n in range(1, 7):
        total = 0
        busts = 0
        for roll in product(range(1, 7), repeat=n):
            total += 1
            if not has_scoring_option(list(roll)):
                busts += 1
        bust_probs[n] = busts / total
    return bust_probs


def _compute_expected_single_roll(bust_probs: dict[int, float]) -> dict[int, float]:
    """For each dice count n=1..6, compute the average best-combination score
    across all non-bust rolls. This is the expected points from a single roll
    when you pick the highest-scoring combination."""
    ev = {}
    for n in range(1, 7):
        total_rolls = 0
        total_score = 0
        for roll in product(range(1, 7), repeat=n):
            total_rolls += 1
            combos = find_all_combinations(list(roll))
            if combos:
                # Best single-roll score is the maximum available
                total_score += max(combos.values())
        # Average over ALL rolls (including busts which contribute 0)
        ev[n] = total_score / total_rolls
    return ev


# Precompute at import time
print("Precomputing probabilities and expected values...")
BUST_PROB = _compute_bust_probabilities()
EV_SINGLE_ROLL = _compute_expected_single_roll(BUST_PROB)
print("Done!\n")


# --- Advisor logic ---

def evaluate_option(combo_key: str, combo_score: int, banked: int, total_dice: int) -> dict:
    """Evaluate a combination choice: should you continue or stop after taking it?

    Returns dict with:
        combo: the dice string
        score: points from this combination
        dice_remaining: how many dice left
        ev_continue: expected value if you keep rolling
        ev_stop: value if you stop (None if can't stop)
        best_ev: the better of continue/stop
        action: 'continue' or 'stop'
    """
    dice_used = len(combo_key)
    remaining = total_dice - dice_used
    if remaining == 0:
        remaining = 6  # all dice scored, fresh roll

    new_banked = banked + combo_score

    # EV of continuing: P(not bust) * (banked + future gains), P(bust) * 0
    # Future gains on next roll: EV_SINGLE_ROLL[remaining] on average
    # This is a one-step lookahead; for deeper lookahead we'd recurse,
    # but one step is practical and good enough for real-time advice.
    p_bust = BUST_PROB[remaining]

    # Recursive expected value approximation:
    # If we continue, we get new_banked only if we don't bust.
    # If we don't bust, we gain EV_SINGLE_ROLL[remaining] and can decide again.
    # Simplified: EV_continue ≈ (1 - p_bust) * (new_banked + EV_SINGLE_ROLL[remaining])
    ev_continue = (1 - p_bust) * (new_banked + EV_SINGLE_ROLL[remaining])

    # Can we stop? Need 350+ points and either <=2 dice remaining or all dice were just scored
    can_stop = new_banked >= 350 and (remaining <= 2 or remaining == 6 and dice_used == total_dice)
    ev_stop = new_banked if can_stop else None

    if can_stop and ev_stop >= ev_continue:
        action = "stop"
        best_ev = ev_stop
    else:
        action = "continue"
        best_ev = ev_continue

    return {
        "combo": combo_key,
        "score": combo_score,
        "dice_remaining": remaining,
        "ev_continue": ev_continue,
        "ev_stop": ev_stop,
        "best_ev": best_ev,
        "action": action,
    }


def advise(dice: list[int], banked: int) -> list[dict]:
    """Given a dice roll and banked points, return ranked advice for all options."""
    combinations = find_all_combinations(dice)

    if not combinations:
        return []

    total_dice = len(dice)
    options = []
    for combo_key, combo_score in combinations.items():
        evaluation = evaluate_option(combo_key, combo_score, banked, total_dice)
        options.append(evaluation)

    # Sort by best expected value, descending
    options.sort(key=lambda x: x["best_ev"], reverse=True)
    return options


def format_combo(combo_key: str) -> str:
    """Format a combo key for display, e.g. '115' -> '1, 1, 5'."""
    return ", ".join(combo_key)


def print_advice(options: list[dict], banked: int):
    """Print formatted advice to the terminal."""
    if not options:
        print("\n  No scoring combinations! BUST - you lose all points this turn.\n")
        return

    best = options[0]

    print(f"\n  {'#':<4} {'Set aside':<20} {'Points':<10} {'Dice left':<12} {'EV continue':<14} {'EV stop':<10} {'Action'}")
    print(f"  {'─' * 90}")

    for i, opt in enumerate(options):
        is_best = (i == 0)
        marker = " << BEST" if is_best else ""

        dice_display = f"[{format_combo(opt['combo'])}]"
        ev_stop_str = f"{opt['ev_stop']:.0f}" if opt['ev_stop'] is not None else "-"

        print(f"  {i+1:<4} {dice_display:<20} {opt['score']:<10} {opt['dice_remaining']:<12} {opt['ev_continue']:<14.0f} {ev_stop_str:<10} {opt['action'].upper()}{marker}")

    print()
    if best["action"] == "stop":
        print(f"  >>> Take [{format_combo(best['combo'])}] and STOP. Bank {banked + best['score']} points.")
    else:
        print(f"  >>> Take [{format_combo(best['combo'])}] and CONTINUE rolling {best['dice_remaining']} dice.")
    print()


# --- Turn class (for simulation mode) ---

class Turn:
    def __init__(self):
        self.score = 0
        self.dice_count = 6
        self.end_turn = False
        self.all_dice_scored = False

    def roll_dice(self) -> list[int]:
        return [random.randint(1, 6) for _ in range(self.dice_count)]

    def can_stop(self) -> bool:
        return self.score >= 350 and (self.dice_count <= 2 or self.all_dice_scored)

    def choose_combination_smart(self, combinations: dict[str, int]):
        """Use the advisor algorithm to pick the best combination."""
        options = []
        for combo_key, combo_score in combinations.items():
            evaluation = evaluate_option(combo_key, combo_score, self.score, self.dice_count)
            options.append(evaluation)

        options.sort(key=lambda x: x["best_ev"], reverse=True)
        best = options[0]

        self.dice_count -= len(best["combo"])
        self.all_dice_scored = False

        if self.dice_count == 0:
            self.dice_count = 6
            self.all_dice_scored = True

        self.score += best["score"]

        if best["action"] == "stop" and self.can_stop():
            self.end_turn = True

        return best

    def play_hand(self) -> dict | None:
        dice = self.roll_dice()

        if len(dice) <= 0:
            self.end_turn = True
            self.score = 0
            return None

        combinations = find_all_combinations(dice)

        if len(combinations) == 0:
            self.end_turn = True
            self.score = 0
            return None

        best = self.choose_combination_smart(combinations)
        return {"dice": dice, "best": best}


# --- Interactive advisor mode ---

def interactive_mode():
    print("=" * 50)
    print("  DOBBELEN ADVISOR")
    print("  Type your dice after each roll to get advice.")
    print("=" * 50)
    print()
    print(f"  Bust probabilities:  ", end="")
    for n in range(1, 7):
        print(f"{n}d={BUST_PROB[n]:.1%}  ", end="")
    print()
    print(f"  Avg roll value:      ", end="")
    for n in range(1, 7):
        print(f"{n}d={EV_SINGLE_ROLL[n]:.0f}    ", end="")
    print("\n")

    banked = 0
    dice_count = 6

    while True:
        print(f"  Banked this turn: {banked} pts | Dice to roll: {dice_count}")
        raw = input("  Enter dice (space-separated) or 'q' to quit: ").strip()

        if raw.lower() == 'q':
            print("  Goodbye!")
            break

        if raw.lower() == 'n':
            # New turn
            banked = 0
            dice_count = 6
            print("\n  --- New turn ---\n")
            continue

        try:
            dice = [int(x) for x in raw.split()]
        except ValueError:
            print("  Invalid input. Enter numbers 1-6 separated by spaces.\n")
            continue

        if len(dice) != dice_count:
            print(f"  Expected {dice_count} dice, got {len(dice)}. Try again.\n")
            continue

        if any(d < 1 or d > 6 for d in dice):
            print("  Dice must be 1-6.\n")
            continue

        options = advise(dice, banked)
        print_advice(options, banked)

        if not options:
            # Bust
            banked = 0
            dice_count = 6
            print("  --- Turn over (bust). Press Enter to start new turn ---")
            input()
            print()
            continue

        # Ask what they actually did
        while True:
            choice = input(f"  What did you set aside? (1-{len(options)}, or 'n' for new turn): ").strip()

            if choice.lower() == 'n':
                banked = 0
                dice_count = 6
                print("\n  --- New turn ---\n")
                break

            try:
                idx = int(choice) - 1
                if 0 <= idx < len(options):
                    chosen = options[idx]
                    banked += chosen["score"]
                    dice_count = chosen["dice_remaining"]

                    if chosen["action"] == "stop" and banked >= 350:
                        print(f"\n  Advisor says STOP. You bank {banked} points!")
                        print(f"  (Enter 'n' to start a new turn)\n")
                        # Let them start a new turn
                        new_turn = input("  Start new turn? (y/n): ").strip().lower()
                        if new_turn == 'y':
                            banked = 0
                            dice_count = 6
                            print("\n  --- New turn ---\n")
                    else:
                        print(f"\n  Set aside [{format_combo(chosen['combo'])}] for {chosen['score']} pts. "
                              f"Banked: {banked}. Roll {dice_count} dice.\n")
                    break
                else:
                    print(f"  Enter a number 1-{len(options)}.")
            except ValueError:
                print(f"  Enter a number 1-{len(options)} or 'n'.")


# --- Simulation mode ---

def simulation_mode():
    print("Running simulation...\n")
    turn = Turn()

    while not turn.end_turn:
        result = turn.play_hand()

        if result:
            dice_str = ", ".join(map(str, result["dice"]))
            best = result["best"]
            print(f"  Rolled: [{dice_str}]")
            print(f"  Set aside: [{format_combo(best['combo'])}] = {best['score']} pts | Action: {best['action'].upper()}")
            print(f"  Banked: {turn.score} | Dice remaining: {turn.dice_count}")
        else:
            print("  BUST! No scoring combinations.")

        print()

    print(f"  Final score: {turn.score}\n")


if __name__ == "__main__":
    if "--sim" in sys.argv:
        simulation_mode()
    else:
        interactive_mode()
