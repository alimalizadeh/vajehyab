"""Trie with children stored in a sorted singly linked list.

The main data structure does not use a ready-made hash table.  Every node
keeps ``subtree_count`` so prefix counting only walks the prefix and reads a
counter, and ``frequency`` on the terminal node so top-k completion can rank
words.
"""

from __future__ import annotations

from typing import Iterator, List, Tuple


class ChildLink:
    """One edge in the linked list of children."""

    __slots__ = ("char", "node", "next")

    def __init__(self, char: str, node: "TrieNode") -> None:
        self.char = char
        self.node = node
        self.next: ChildLink | None = None


class TrieNode:
    __slots__ = ("children", "is_word", "frequency", "subtree_count")

    def __init__(self) -> None:
        self.children: ChildLink | None = None
        self.is_word = False
        self.frequency = 0
        self.subtree_count = 0


class Trie:
    def __init__(self) -> None:
        self.root = TrieNode()
        self._word_count = 0
        self._node_count = 1
        self._total_frequency = 0
        self._alphabet: List[str] = []

    # ------------------------------------------------------------------
    # Linked-list helpers
    # ------------------------------------------------------------------
    @staticmethod
    def _find_link(node: TrieNode, char: str) -> ChildLink | None:
        link = node.children
        while link is not None and link.char < char:
            link = link.next
        if link is not None and link.char == char:
            return link
        return None

    def _add_child(self, node: TrieNode, char: str) -> ChildLink:
        """Create a child link in sorted position."""
        new_link = ChildLink(char, TrieNode())
        if node.children is None or char < node.children.char:
            new_link.next = node.children
            node.children = new_link
        else:
            previous = node.children
            while previous.next is not None and previous.next.char < char:
                previous = previous.next
            new_link.next = previous.next
            previous.next = new_link
        self._node_count += 1
        if char not in self._alphabet:
            self._alphabet.append(char)
        return new_link

    @staticmethod
    def _remove_child(node: TrieNode, char: str) -> None:
        link = node.children
        previous = None
        while link is not None and link.char != char:
            previous = link
            link = link.next
        if link is None:
            return
        if previous is None:
            node.children = link.next
        else:
            previous.next = link.next

    # ------------------------------------------------------------------
    # Core operations
    # ------------------------------------------------------------------
    def insert(self, word: str, frequency: int = 1) -> bool:
        """Insert a word, or add *frequency* to an existing word."""
        if not word:
            raise ValueError("واژه نمی‌تواند خالی باشد")
        if frequency <= 0:
            raise ValueError("بسامد باید بزرگ‌تر از صفر باشد")

        node = self.root
        path = [node]
        for char in word:
            link = self._find_link(node, char)
            if link is None:
                link = self._add_child(node, char)
            node = link.node
            path.append(node)

        is_new = not node.is_word
        if is_new:
            node.is_word = True
            self._word_count += 1
            node.subtree_count += 1
            for parent in path[:-1]:
                parent.subtree_count += 1
        node.frequency += frequency
        self._total_frequency += frequency
        return is_new

    def increment(self, word: str, delta: int = 1) -> bool:
        if delta <= 0:
            raise ValueError("مقدار افزایش باید مثبت باشد")
        node = self.find_node(word)
        if node is None or not node.is_word:
            return False
        node.frequency += delta
        self._total_frequency += delta
        return True

    def find_node(self, prefix: str) -> TrieNode | None:
        node = self.root
        for char in prefix:
            link = self._find_link(node, char)
            if link is None:
                return None
            node = link.node
        return node

    def contains(self, word: str) -> bool:
        node = self.find_node(word)
        return node is not None and node.is_word

    def frequency(self, word: str) -> int:
        node = self.find_node(word)
        return node.frequency if node is not None and node.is_word else 0

    def count_prefix(self, prefix: str = "") -> int:
        if not prefix:
            return self._word_count
        node = self.find_node(prefix)
        return node.subtree_count if node is not None else 0

    def iter_words(self, prefix: str = "") -> Iterator[Tuple[str, int]]:
        node = self.find_node(prefix)
        if node is None:
            return

        def walk(current: TrieNode, text: str) -> Iterator[Tuple[str, int]]:
            if current.is_word:
                yield text, current.frequency
            link = current.children
            while link is not None:
                yield from walk(link.node, text + link.char)
                link = link.next

        yield from walk(node, prefix)

    def top_k(self, prefix: str = "", k: int = 10) -> List[Tuple[str, int]]:
        if k <= 0:
            return []
        result = list(self.iter_words(prefix))
        result.sort(key=lambda item: (-item[1], item[0]))
        return result[:k]

    def delete(self, word: str) -> bool:
        """Delete a word and prune nodes that are no longer needed."""
        if not word:
            return False

        node = self.root
        edges: List[Tuple[TrieNode, ChildLink]] = []
        for char in word:
            link = self._find_link(node, char)
            if link is None:
                return False
            edges.append((node, link))
            node = link.node

        if not node.is_word:
            return False

        self._total_frequency -= node.frequency
        self._word_count -= 1
        node.is_word = False
        node.frequency = 0
        self.root.subtree_count -= 1

        for parent, link in reversed(edges):
            link.node.subtree_count -= 1
            if not link.node.is_word and link.node.children is None:
                self._remove_child(parent, link.char)
                self._node_count -= 1
        return True

    def clear(self) -> None:
        self.__init__()

    # ------------------------------------------------------------------
    # Statistics, validation and fuzzy search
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
        return sorted(self._alphabet)

    def stats(self) -> dict:
        return {
            "words": self._word_count,
            "nodes": self._node_count,
            "total_frequency": self._total_frequency,
            "alphabet_size": len(self._alphabet),
        }

    def validate(self) -> List[str]:
        """Return a list of invariant violations (empty means healthy)."""
        errors: List[str] = []

        def walk(node: TrieNode, path: str) -> Tuple[int, int, int]:
            words = 1 if node.is_word else 0
            total = node.frequency if node.is_word else 0
            nodes = 1
            if node.is_word and node.frequency <= 0:
                errors.append(f"frequency must be positive: {path!r}")
            if not node.is_word and node.frequency:
                errors.append(f"non-terminal frequency: {path!r}")

            previous = None
            link = node.children
            while link is not None:
                if previous is not None and previous >= link.char:
                    errors.append(f"children out of order under {path!r}")
                child_words, child_total, child_nodes = walk(
                    link.node, path + link.char
                )
                words += child_words
                total += child_total
                nodes += child_nodes
                previous = link.char
                link = link.next

            if node.subtree_count != words:
                errors.append(
                    f"subtree_count mismatch at {path!r}: "
                    f"{node.subtree_count} != {words}"
                )
            return words, total, nodes

        words, total, nodes = walk(self.root, "")
        if words != self._word_count:
            errors.append("word_count mismatch")
        if total != self._total_frequency:
            errors.append("total_frequency mismatch")
        if nodes != self._node_count:
            errors.append("node_count mismatch")
        return errors

    def fuzzy_search(
        self, word: str, max_distance: int = 2
    ) -> List[Tuple[str, int, int]]:
        """Return (word, frequency, distance) within Levenshtein distance."""
        if max_distance < 0:
            raise ValueError("فاصله نمی‌تواند منفی باشد")
        if not word:
            return []

        results: List[Tuple[str, int, int]] = []
        first_row = list(range(len(word) + 1))

        def walk(
            node: TrieNode, previous: List[int], char: str, prefix: str
        ) -> None:
            current = [previous[0] + 1]
            for column in range(1, len(word) + 1):
                current.append(
                    min(
                        current[column - 1] + 1,
                        previous[column] + 1,
                        previous[column - 1] + (word[column - 1] != char),
                    )
                )
            if node.is_word and current[-1] <= max_distance:
                results.append((prefix, node.frequency, current[-1]))
            if min(current) <= max_distance:
                link = node.children
                while link is not None:
                    walk(link.node, current, link.char, prefix + link.char)
                    link = link.next

        link = self.root.children
        while link is not None:
            walk(link.node, first_row, link.char, link.char)
            link = link.next
        return results
