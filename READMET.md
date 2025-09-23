## Overview

This module provides a collection of utility functions for performing common pseudo-random operations. It leverages Python's built-in `random` module to offer functionalities such as generating lists of random integers, selecting a random item from a sequence, and creating a shuffled copy of a list.

## Functions

### `generate_random_integers(count: int, start: int = 0, end: int = 100) -> List[int]`

Generates and returns a list of pseudo-random integers within a specified inclusive range.

**Parameters:**

*   `count` (int): The number of integers to generate.
*   `start` (int, optional): The inclusive lower bound for the random values. Defaults to `0`.
*   `end` (int, optional): The inclusive upper bound for the random values. Defaults to `100`.

**Returns:**

*   `List[int]`: A list containing `count` integers sampled uniformly from the range [`start`, `end`].

**Raises:**

*   `ValueError`: If `count` is a negative number.

**Usage Example:**

```python
# Generate 5 random integers between 1 and 10
random_numbers = generate_random_integers(5, 1, 10)
print(random_numbers)
# Example output: [3, 8, 1, 10, 5]

# Generate 3 random integers with default range (0 to 100)
default_randoms = generate_random_integers(3)
print(default_randoms)
# Example output: [42, 91, 7]
```

### `choose_random_item(items: List[str]) -> str`

Chooses a single random item from a non-empty list of strings.

**Parameters:**

*   `items` (List[str]): A list of strings from which to choose.

**Returns:**

*   `str`: A single string chosen uniformly at random from the `items` list.

**Raises:**

*   `ValueError`: If the input `items` list is empty.

**Usage Example:**

```python
options = ["apple", "banana", "cherry", "date"]
random_fruit = choose_random_item(options)
print(f"Randomly selected fruit: {random_fruit}")
# Example output: Randomly selected fruit: cherry
```

### `shuffle_copy(items: List[int]) -> List[int]`

Returns a shuffled copy of a given list without modifying the original list.

**Parameters:**

*   `items` (List[int]): A list of integers to be shuffled.

**Returns:**

*   `List[int]`: A new list containing the same elements as the input `items` list but in a random order.

**Usage Example:**

```python
original_list = [1, 2, 3, 4, 5]
shuffled_list = shuffle_copy(original_list)

print(f"Original list: {original_list}")
print(f"Shuffled copy: {shuffled_list}")
# Example output:
# Original list: [1, 2, 3, 4, 5]
# Shuffled copy: [3, 1, 5, 2, 4]
```