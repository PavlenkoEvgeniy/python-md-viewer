from __future__ import annotations

from md_viewer.domain.search import find_matches, next_index


def test_find_matches_is_case_insensitive() -> None:
    matches = find_matches("Alpha alpha ALPHA", "alpha")

    assert len(matches) == 3
    assert [(m.start, m.end) for m in matches] == [(0, 5), (6, 11), (12, 17)]


def test_find_matches_empty_query() -> None:
    assert find_matches("text", "") == []


def test_find_matches_treats_special_characters_literally() -> None:
    matches = find_matches("a.b a+b", "a.b")

    assert len(matches) == 1
    assert matches[0].start == 0


def test_next_index_without_matches() -> None:
    assert next_index(0, 0) == -1


def test_next_index_starts_at_zero() -> None:
    assert next_index(-1, 3) == 0


def test_next_index_starts_at_last_when_backwards() -> None:
    assert next_index(-1, 3, backwards=True) == 2


def test_next_index_wraps_forward() -> None:
    assert next_index(2, 3) == 0


def test_next_index_wraps_backward() -> None:
    assert next_index(0, 3, backwards=True) == 2
