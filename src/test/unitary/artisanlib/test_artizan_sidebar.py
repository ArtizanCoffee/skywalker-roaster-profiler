"""Unit tests for the helpers of the left side menu."""

import pytest

from artisanlib.artizan_brand import CREAM, GREEN, SIDEBAR_LINKS
from artisanlib.artizan_sidebar import ACCOUNT_ICON, MENUS, initials, load_icon, plain_text, sidebar_background


@pytest.mark.parametrize('text,expected', [('&File', 'File'), ('Save &As...', 'Save As...'), ('Heat && Air', 'Heat & Air'), ('Mode', 'Mode')])
def test_plain_text(text:str, expected:str) -> None:
    assert plain_text(text) == expected


def test_brand_theme_gives_brand_green() -> None:
    assert sidebar_background(CREAM, GREEN).name().upper() == GREEN


@pytest.mark.parametrize('canvas,title', [('#000000', '#ffffff'), ('#181825', '#89b4fa'), ('#ffffff', '#ffcc00'), ('no color', 'None')])
def test_background_is_always_dark(canvas:str, title:str) -> None:
    assert sidebar_background(canvas, title).lightnessF() < .4


def test_icons_exist() -> None:
    for icon in (ACCOUNT_ICON, *(entry[1] for entry in (*MENUS, *SIDEBAR_LINKS))):
        assert '<svg' in load_icon(icon)


@pytest.mark.parametrize('name,expected', [('Ana Maria Lopez', 'AL'), ('ana', 'A'), ('ana.lopez@example.com', 'AL'), ('ana@example.com', 'A'), ('', '')])
def test_initials(name:str, expected:str) -> None:
    assert initials(name) == expected
