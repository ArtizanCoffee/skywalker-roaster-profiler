"""Unit tests for the helpers of the browser inside the main window."""

import json
import os

import pytest
from PyQt6.QtCore import QUrl

from artisanlib.artizan_brand import SIDEBAR_LINKS
from artisanlib.artizan_browser import checkout_url, is_checkout, opens_in_app, target_url

STORE = 'https://artizancoffee.com'
CHECKOUT = QUrl(f'{STORE}/checkouts/cn/token')


def test_menu_links_open_in_app() -> None:
    for _, _, links in SIDEBAR_LINKS:
        for _, target in links:
            url = target_url(target)
            assert opens_in_app(url)
            assert not url.isLocalFile() or os.path.isfile(url.toLocalFile())


@pytest.mark.parametrize('address', ['http://artizancoffee.com/products/a', 'https://artizancoffee.com.example.org/', 'https://example.org/artizancoffee.com',
    f'{STORE}/checkouts/cn/token', f'{STORE}/checkout', f'{STORE}/account/login', 'https://shop.app/pay', 'javascript:alert(1)'])
def test_opens_outside(address:str) -> None:
    assert not opens_in_app(QUrl(address))


@pytest.mark.parametrize('address', [f'{STORE}/cart', f'{STORE}/products/checkout-counter', f'{STORE}/collections/parts-burrs?page=2'])
def test_opens_inside(address:str) -> None:
    assert opens_in_app(QUrl(address))


def test_checkout_takes_the_cart_along() -> None:
    cart = {'items': [{'variant_id': 11, 'quantity': 2}, {'variant_id': 22, 'quantity': 1}]}
    assert checkout_url(CHECKOUT, json.dumps(cart)).toString() == f'{STORE}/cart/11:2,22:1'
    cart['discount_codes'] = [{'code': 'TEN', 'applicable': True}, {'code': 'OLD', 'applicable': False}] # type:ignore[list-item]
    assert checkout_url(CHECKOUT, json.dumps(cart)).toString() == f'{STORE}/cart/11:2,22:1?discount=TEN'


@pytest.mark.parametrize('cart', ['', None, '<html>', '[]', '{"items": []}', '{"items": [{"variant_id": "x"}]}'])
def test_checkout_without_a_readable_cart(cart:object) -> None:
    assert checkout_url(CHECKOUT, cart) == CHECKOUT


@pytest.mark.parametrize('address,expected', [(f'{STORE}/checkouts/cn/token', True), ('https://shop.app/checkout/1/cn/token', True), (f'{STORE}/cart', False),
    ('https://example.org/checkout', False)])
def test_is_checkout(address:str, expected:bool) -> None:
    assert is_checkout(QUrl(address)) is expected
