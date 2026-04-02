import random
from collections import Counter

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


class Turn:
    score = 0
    dice_count = 6
    end_turn = False
    options = {}

    def roll_dice(self) -> list[int]:
        return [random.randint(1, 6) for _ in range(self.dice_count)]

    def can_stop(self) -> bool:
        # TODO: Also when there is a combination possible with all 6 dice (if they are all worth points)
        return self.score >= 350 and (self.dice_count == 1 or self.dice_count == 2)

    def get_options(self, dice: list[int]) -> list[str]:
        print('Getting options for: ', dice)
        number_counts = {}
        options = {}

        number_counts = {
            "1": dice.count(1),
            "2": dice.count(2),
            "3": dice.count(3),
            "4": dice.count(4),
            "5": dice.count(5),
            "6": dice.count(6),
        }

        print('Number counts: ', number_counts)

        options = {
            "1": number_counts["1"],
            "5": number_counts["5"],
            "111": number_counts["1"] // 3,
            "222": number_counts["2"] // 3,
            "333": number_counts["3"] // 3,
            "444": number_counts["4"] // 3,
            "555": number_counts["5"] // 3,
            "666": number_counts["6"] // 3,
            "123456": int(number_counts["1"] == 1 and number_counts["2"] == 1 and number_counts["3"] == 1 and number_counts["4"] == 1 and number_counts["5"] == 1 and number_counts["6"] == 1),
            "aabbcc": int([number_counts["1"] == 2, number_counts["2"] == 2, number_counts["3"] == 2, number_counts["4"] == 2, number_counts["5"] == 2, number_counts["6"] == 2].count(True) == 3),
        }

        print('Options: ', options)

        return options
    
    def get_combinations_without_duplicates(self, combinations: dict[str, int]) -> dict[str, int]:
        # Create a dictionary to store unique combinations based on number counts
        unique_combinations = {}
        
        for combination, score in combinations.items():
            # Count the occurrences of each number in the combination
            number_counts = {}
            for num in combination:
                number_counts[num] = number_counts.get(num, 0) + 1
            
            # Create a key that represents the counts of each number
            # Sort the numbers to ensure consistent ordering
            count_key = ''.join(f"{num}{count}" for num, count in sorted(number_counts.items()))
            
            # Only keep the combination if we haven't seen this count pattern before
            # or if this combination has a higher score
            if count_key not in unique_combinations or score > unique_combinations[count_key][1]:
                unique_combinations[count_key] = (combination, score)
        
        # Convert back to the original format
        return {combo: score for combo, score in unique_combinations.values()}

    def get_combinations(self, dice: list[int]):
        combinations, _,_ = self.find_combinations(dice, {}, [], 0)
        return self.get_combinations_without_duplicates(combinations)

    def find_combinations(self, dice: list[int], combinations: dict[str, int] = {},  dice_set_aside: list[int] = [], score: int = 0) -> list[str]:
        options = self.get_options(dice)

        if all(count == 0 for count in options.values()):
            # print('no more options left')
            return combinations, [], 0

        for option, count in options.items():
            if count > 0:

                # what if you put 1, 2, 3 etc. aside
                if option == "aabbcc":
                    counts = Counter(dice)
                    option_dice = [val for val, cnt in counts.items() if cnt == 2 for _ in range(2)]
                else:
                    option_dice = [int(x) for x in option]

                dice_set_aside.extend(option_dice)
                score += points_table[option]

                combinations[''.join(map(str, dice_set_aside))] = score

                # print('put dice aside: ', dice_set_aside)

                new_dice = dice.copy() 

                for number in option_dice:
                    new_dice.remove(number)
                
                # print('after put dice aside: ', new_dice)

                combinations, dice_set_aside, score = self.find_combinations(new_dice, combinations, dice_set_aside, score)

        return combinations, dice_set_aside, score
    


    def choose_combination(self, combinations: dict[str, int]) -> str:
        print('Choosing combination from: ', combinations)
        set_aside = random.choice(list(combinations.items()))

        print('Set aside: ', set_aside[0], 'with score: ', set_aside[1])
        self.dice_count -= len(set_aside[0])
        
        # If all dice are set aside, player continues with 6 dice again
        if self.dice_count == 0:
            self.dice_count = 6

        self.score += set_aside[1]


    
    def play_hand(self) -> list[int]:
        # Roll the dice
        dice = self.roll_dice()

        if len(dice) <= 0:
            self.end_turn = True
            self.score = 0
            return

        print('Dice for the hand: ',dice)

        # Find all combinations
        combinations = self.get_combinations(dice)
        # print(combinations)

        # When no combinations found, turn ends with 0 points
        if len(combinations) == 0:
            print('no combinations found, ending turn')
            self.end_turn = True
            self.score = 0
            return
        
        # Choose a random combination of dice to set aside
        self.choose_combination(combinations)

       


if __name__ == "__main__":
    turn = Turn()

    while not turn.end_turn:
        turn.play_hand()

        print('Score: ', turn.score)
        print('Dice count: ', turn.dice_count)
        print('Can stop: ', turn.can_stop())
        print('End turn: ', turn.end_turn)

        print('--------------------------------')

        if turn.can_stop():
            turn.end_turn = True
            break
    
    print('final score: ', turn.score)
    
