"""A prefix tree (trie) whose children are sorted linked lists.

The project rules forbid using a ready-made hash table for the primary data
structure.  Therefore every node stores the head of a singly linked list of
:class:`ChildLink` objects.  The list is kept sorted by Unicode code point,
which also gives deterministic iteration and a stable lexicographic order.

Complexities (L = word length, D = maximum number of children of a node):

* insert / search / delete : O(L * D)
* prefix count              : O(L) because every node stores ``subtree_count``
* collect a prefix subtree  : O(L + S), S = number of nodes in that subtree
* top-k completion          : O(L + S + m log m), m = words in the subtree
"""

from __future__ import annotations

from typing import Iterator, List, Tuple


class ChildLink:
    """One edge in the sorted linked list of a trie node."""

    __slots__ = ("char", "node", "next")

    def __init__(self, char: str, node: "TrieNode") -> None:
        self.char = char
        self.node = node
        self.next: ChildLink | None = None


class TrieNode:
    """A trie node.

    ``subtree_count`` is the number of distinct dictionary words in the
    subtree rooted at this node.  It makes ``count_prefix`` a simple O(L)
    operation instead of a full subtree traversal.
    """

    __slots__ = ("children", "is_word", "frequency", "subtree_count")

    def __init__(self) -> None:
        self.children: ChildLink | None = None
        self.is_word = False
        self.frequency = 0
        self.subtree_count = 0

    def iter_children(self) -> Iterator[ChildLink]:
        link = self.children
        while link is not None:
            yield link
            link = link.next


class Trie:
    """Persian word-frequency trie with sorted linked-list children."""

    def __init__(self) -> None:
        self.root = TrieNode()
        self._word_count = 0
        self._node_count = 1
        self._total_frequency = 0
        self._alphabet: List[str] = []  # sorted array, used by the spelling generator

    # ------------------------------------------------------------------
    # Basic child-list operations
    # ------------------------------------------------------------------
    @staticmethod
    def _find_link(node: TrieNode, char: str) -> ChildLink | None:
        link = node.children
        while link is not None:
            if link.char == char:
                return link
            if link.char > char:
                return None  # the list is sorted; the character is absent
            link = link.next
        return None

    def _find_or_create_child(self, node: TrieNode, char: str) -> Tuple[ChildLink, bool]:
        """Return (link, created) for *char*, inserting in sorted order."""
        current = node.children
        previous: ChildLink | None = None
        while current is not None and current.char < char:
            previous = current
            current = current.next

        if current is not None and current.char == char:
            return current, False

        new_link = ChildLink(char, TrieNode())
        new_link.next = current
        if previous is None:
            node.children = new_link
        else:
            previous.next = new_link
        self._node_count += 1
        self._add_to_alphabet(char)
        return new_link, True

    @staticmethod
    def _remove_child(node: TrieNode, char: str) -> bool:
        current = node.children
        previous: ChildLink | None = None
        while current is not None and current.char != char:
            previous = current
            current = current.next
        if current is None:
            return False
        if previous is None:
            node.children = current.next
        else:
            previous.next = current.next
        current.next = None
        return True

    def _add_to_alphabet(self, char: str) -> None:
        """Insert *char* into the sorted alphabet array if it is new."""
        low, high = 0, len(self._alphabet)
        while low < high:
            middle = (low + high) // 2
            if self._alphabet[middle] < char:
                low = middle + 1
            else:
                high = middle
        if low < len(self._alphabet) and self._alphabet[low] == char:
            return
        self._alphabet.insert(low, char)

    # ------------------------------------------------------------------
    # Public operations
    # ------------------------------------------------------------------
    def insert(self, word: str, frequency: int = 1) -> bool:
        """Insert *word* or add *frequency* to an existing word.

        Returns ``True`` when a new terminal node was created.
        """
        if not word:
            raise ValueError("واژه نمی‌تواند خالی باشد")
        if frequency <= 0:
            raise ValueError("بسامد باید بزرگ‌تر از صفر باشد")
        return self._insert_recursive(self.root, word, 0, frequency)

    def _insert_recursive(
        self, node: TrieNode, word: str, index: int, frequency: int
    ) -> bool:
        """Insert recursively and update subtree counts on the way back up.

        Recursion is used instead of a ready-made stack.  Every node on the
        path increments ``subtree_count`` exactly once when the word is new.
        """
        if index == len(word):
            if node.is_word:
                node.frequency += frequency
                self._total_frequency += frequency
                return False
            node.is_word = True
            node.frequency = frequency
            node.subtree_count += 1  # the new word counts itself
            self._word_count += 1
            self._total_frequency += frequency
            return True

        link, _created = self._find_or_create_child(node, word[index])
        inserted = self._insert_recursive(link.node, word, index + 1, frequency)
        if inserted:
            node.subtree_count += 1
        return inserted

    def increment(self, word: str, delta: int = 1) -> bool:
        """Add *delta* to the frequency of an existing word."""
        if delta <= 0:
            raise ValueError("مقدار افزایش باید مثبت باشد")
        node = self.find_node(word)
        if node is None or not node.is_word:
            return False
        node.frequency += delta
        self._total_frequency += delta
        return True

    def set_frequency(self, word: str, frequency: int) -> bool:
        """Set the exact frequency of *word*.

        A frequency of zero deletes the word.  Returns ``True`` if the word is
        present after the operation.
        """
        if frequency < 0:
            raise ValueError("بسامد نمی‌تواند منفی باشد")
        if frequency == 0:
            self.delete(word)
            return False
        node = self.find_node(word)
        if node is None or not node.is_word:
            self.insert(word, frequency)
            return True
        self._total_frequency += frequency - node.frequency
        node.frequency = frequency
        return True

    def find_node(self, prefix: str) -> TrieNode | None:
        """Return the node reached by *prefix*, or ``None``."""
        node = self.root
        for char in prefix:
            link = self._find_link(node, char)
            if link is None:
                return None
            node = link.node
        return node

    def contains(self, word: str) -> bool:
        node = self.find_node(word)
        return bool(node is not None and node.is_word)

    def frequency(self, word: str) -> int:
        node = self.find_node(word)
        if node is None or not node.is_word:
            return 0
        return node.frequency

    def count_prefix(self, prefix: str) -> int:
        """Number of distinct words that start with *prefix*."""
        if prefix == "":
            return self._word_count
        node = self.find_node(prefix)
        return 0 if node is None else node.subtree_count

    def collect(self, prefix: str = "") -> List[Tuple[str, int]]:
        """Return all (word, frequency) pairs under *prefix*."""
        node = self.find_node(prefix)
        if node is None:
            return []
        output: List[Tuple[str, int]] = []
        self._collect_recursive(node, prefix, output)
        return output

    def _collect_recursive(
        self,
        node: TrieNode,
        prefix: str,
        output: List[Tuple[str, int]],
    ) -> None:
        if node.is_word:
            output.append((prefix, node.frequency))
        link = node.children
        while link is not None:
            self._collect_recursive(link.node, prefix + link.char, output)
            link = link.next

    def top_k(self, prefix: str = "", k: int = 10) -> List[Tuple[str, int]]:
        """Return the *k* most frequent words under *prefix*.

        Ties are broken lexicographically by Unicode code point so that the
        output is deterministic.
        """
        if k <= 0:
            return []
        results = self.collect(prefix)
        results.sort(key=lambda item: (-item[1], item[0]))
        return results[:k]

    def iter_words(self) -> Iterator[Tuple[str, int]]:
        """Yield every (word, frequency) pair in lexicographic order."""
        yield from self._iter_words_recursive(self.root, "")

    def _iter_words_recursive(
        self, node: TrieNode, prefix: str
    ) -> Iterator[Tuple[str, int]]:
        if node.is_word:
            yield prefix, node.frequency
        link = node.children
        while link is not None:
            yield from self._iter_words_recursive(link.node, prefix + link.char)
            link = link.next

    def delete(self, word: str) -> bool:
        """Delete *word* and prune nodes that become useless."""
        if not word:
            return False
        if not self._delete_recursive(self.root, word, 0):
            return False
        self.root.subtree_count -= 1
        return True

    def _delete_recursive(self, node: TrieNode, word: str, index: int) -> bool:
        """Delete recursively and prune empty nodes on the way back up."""
        if index == len(word):
            if not node.is_word:
                return False
            frequency = node.frequency
            node.is_word = False
            node.frequency = 0
            self._word_count -= 1
            self._total_frequency -= frequency
            return True

        link = self._find_link(node, word[index])
        if link is None:
            return False
        if not self._delete_recursive(link.node, word, index + 1):
            return False

        link.node.subtree_count -= 1
        if not link.node.is_word and link.node.children is None:
            self._remove_child(node, link.char)
            self._node_count -= 1
        return True

    def clear(self) -> None:
        """Remove every word from the trie."""
        self.root = TrieNode()
        self._word_count = 0
        self._node_count = 1
        self._total_frequency = 0
        self._alphabet = []

    # ------------------------------------------------------------------
    # Introspection and validation
    # ------------------------------------------------------------------
    @property
    def word_count(self) -> int:
        return self._word_count

    @property
    def node_count(self) -> int:
        return self._node_count

    @property
    def total_frequency(self) -> int:
        return self._total_frequency

    @property
    def alphabet(self) -> List[str]:
        """Sorted array of all characters ever inserted into this trie."""
        return list(self._alphabet)

    def stats(self) -> dict:
        return {
            "words": self._word_count,
            "nodes": self._node_count,
            "total_frequency": self._total_frequency,
            "alphabet_size": len(self._alphabet),
        }

    def validate(self) -> List[str]:
        """Check invariants and return a list of human-readable errors.

        This method is intentionally independent from the normal operations so
        that tests can detect subtle bookkeeping mistakes.
        """
        errors: List[str] = []

        def walk(node: TrieNode, path: str) -> Tuple[int, int, int]:
            count = 1 if node.is_word else 0
            total_frequency = node.frequency if node.is_word else 0
            nodes = 1
            if node.is_word and node.frequency <= 0:
                errors.append(f"terminals must have positive frequency: {path!r}")
            if not node.is_word and node.frequency != 0:
                errors.append(f"non-terminal has frequency: {path!r}")

            previous: str | None = None
            link = node.children
            while link is not None:
                if previous is not None and not (previous < link.char):
                    errors.append(
                        f"children out of order under {path!r}: "
                        f"{previous!r} then {link.char!r}"
                    )
                if link.char == "":
                    errors.append(f"empty child character under {path!r}")
                child_count, child_frequency, child_nodes = walk(
                    link.node, path + link.char
                )
                count += child_count
                total_frequency += child_frequency
                nodes += child_nodes
                previous = link.char
                link = link.next

            if node.subtree_count != count:
                errors.append(
                    f"subtree_count mismatch at {path!r}: "
                    f"stored={node.subtree_count}, actual={count}"
                )
            return count, total_frequency, nodes

        root_count, root_frequency, counted_nodes = walk(self.root, "")
        if root_count != self._word_count:
            errors.append(
                f"word_count mismatch: stored={self._word_count}, actual={root_count}"
            )
        if root_frequency != self._total_frequency:
            errors.append(
                "total_frequency mismatch: "
                f"stored={self._total_frequency}, actual={root_frequency}"
            )
        if counted_nodes != self._node_count:
            errors.append(
                f"node_count mismatch: stored={self._node_count}, actual={counted_nodes}"
            )
        return errors

    def fuzzy_search(self, word: str, max_distance: int = 2) -> List[Tuple[str, int, int]]:
        """Find dictionary words within Levenshtein distance *max_distance*.

        This is the optional distance-2 feature.  The dynamic-programming row
        is computed while walking the trie, so only subtrees that can still be
        within the allowed distance are visited.  Returns (word, frequency,
        distance) tuples.
        """
        if max_distance < 0:
            raise ValueError("فاصله نمی‌تواند منفی باشد")
        if not word:
            return []

        results: List[Tuple[str, int, int]] = []
        # Row for the empty prefix: distance from "" to each prefix of word.
        initial_row = list(range(len(word) + 1))

        def recurse(
            node: TrieNode, previous_row: List[int], char: str, prefix: str
        ) -> None:
            columns = len(word) + 1
            current_row = [previous_row[0] + 1]
            for column in range(1, columns):
                insert_cost = current_row[column - 1] + 1
                delete_cost = previous_row[column] + 1
                replace_cost = previous_row[column - 1] + (
                    0 if word[column - 1] == char else 1
                )
                current_row.append(min(insert_cost, delete_cost, replace_cost))

            if node.is_word and current_row[-1] <= max_distance:
                results.append((prefix, node.frequency, current_row[-1]))

            # If even the best cell in this row is too large, no descendant can
            # improve it (all costs are non-negative).
            if min(current_row) <= max_distance:
                link = node.children
                while link is not None:
                    recurse(link.node, current_row, link.char, prefix + link.char)
                    link = link.next

        link = self.root.children
        while link is not None:
            recurse(link.node, initial_row, link.char, link.char)
            link = link.next

        return results
