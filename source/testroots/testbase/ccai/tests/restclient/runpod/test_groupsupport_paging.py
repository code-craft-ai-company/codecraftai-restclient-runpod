"""
    .. module:: test_groupsupport_paging
        :platform: Darwin, Linux, Unix, Windows
        :synopsis: Regression tests for ``iter_cursor_pages`` cursor
                   termination — guards against the empty-string-cursor
                   infinite loop (audit RC-H1) and the cursor-cycle
                   infinite loop (audit RC-H3).

    .. moduleauthor:: Myron Walker <myron.walker@gmail.com>
"""

__author__ = "Myron Walker"
__copyright__ = "Copyright 2026, Code Craft AI LLC"
__credits__ = []


from ccai import testbase


from typing import Any, Dict, List, Optional

from ccai.restclient.runpod.apigroups.groupsupport import iter_cursor_pages
from ccai.restclient.runpod.exceptions.runpoderrors import RunpodError


def test_iter_cursor_pages_terminates_on_last_page():
    """
        ``hasNextPage: false`` terminates traversal even when a cursor is
        present (audit RC-H1).
    """
    pages = [
        {"items": [{"id": "a"}],
         "pagination": {"nextCursor": "unused", "hasNextPage": False}},
    ]
    call_count = {"n": 0}

    def fetch_page(cursor: Optional[str]) -> Dict[str, Any]:
        index = call_count["n"]
        call_count["n"] = index + 1
        page = pages[index]
        return page

    collected: List[Dict[str, Any]] = list(iter_cursor_pages(fetch_page=fetch_page, items_field="items"))

    assert len(collected) == 1
    assert call_count["n"] == 1
    return


def test_iter_cursor_pages_terminates_on_none_cursor():
    """
        Traversal follows ``nextCursor`` and ends on a ``None`` cursor with
        ``hasNextPage: false``.
    """
    pages = [
        {"items": [{"id": "a"}],
         "pagination": {"nextCursor": "p2", "hasNextPage": True}},
        {"items": [{"id": "b"}],
         "pagination": {"nextCursor": None, "hasNextPage": False}},
    ]
    call_count = {"n": 0}

    def fetch_page(cursor: Optional[str]) -> Dict[str, Any]:
        index = call_count["n"]
        call_count["n"] = index + 1
        page = pages[index]
        return page

    collected: List[Dict[str, Any]] = list(iter_cursor_pages(fetch_page=fetch_page, items_field="items"))

    assert len(collected) == 2
    return


def test_iter_cursor_pages_raises_on_cursor_cycle():
    """
        A repeated cursor token must raise :class:`RunpodError` rather
        than loop forever (audit RC-H3).
    """
    def fetch_page(cursor: Optional[str]) -> Dict[str, Any]:
        page = {"items": [{"id": "x"}],
                "pagination": {"nextCursor": "stuck", "hasNextPage": True}}
        return page

    with testbase.raises(RunpodError):
        list(iter_cursor_pages(fetch_page=fetch_page, items_field="items"))
    return


def test_iter_cursor_pages_raises_on_missing_item_array():
    """
        MYT-613: a page without the resource-named item array raises
        :class:`RunpodError` instead of yielding nothing.
    """
    def fetch_page(cursor: Optional[str]) -> Dict[str, Any]:
        page = {"data": [{"id": "x"}],
                "pagination": {"nextCursor": None, "hasNextPage": False}}
        return page

    with testbase.raises(RunpodError):
        list(iter_cursor_pages(fetch_page=fetch_page, items_field="pods"))
    return


def test_iter_cursor_pages_raises_on_missing_pagination():
    """
        A REST v2 list page without its ``pagination`` object raises
        :class:`RunpodError`.
    """
    def fetch_page(cursor: Optional[str]) -> Dict[str, Any]:
        page = {"pods": [{"id": "x"}]}
        return page

    with testbase.raises(RunpodError):
        list(iter_cursor_pages(fetch_page=fetch_page, items_field="pods"))
    return


def test_iter_cursor_pages_raises_on_next_page_without_cursor():
    """
        ``hasNextPage: true`` without a ``nextCursor`` raises
        :class:`RunpodError` rather than silently truncating the list.
    """
    def fetch_page(cursor: Optional[str]) -> Dict[str, Any]:
        page = {"pods": [{"id": "x"}],
                "pagination": {"nextCursor": None, "hasNextPage": True}}
        return page

    with testbase.raises(RunpodError):
        list(iter_cursor_pages(fetch_page=fetch_page, items_field="pods"))
    return
