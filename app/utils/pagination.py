"""Work out the page buttons under the search results (Member C)."""
from math import ceil


def count_pages(total, per_page):
    """12 results with 10 on a page need 2 pages, so round up."""
    return ceil(total / per_page)


def page_buttons(current, last):
    """Return the page numbers to show. None means a gap, shown as "..."."""
    near = range(current - 2, current + 3)
    shown = [number for number in range(1, last + 1) if number in (1, last) or number in near]
    buttons = []
    for number in shown:
        if buttons and number != buttons[-1] + 1:
            buttons.append(None)
        buttons.append(number)
    return buttons
