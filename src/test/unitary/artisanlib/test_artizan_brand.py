"""Unit tests for the brand texts of artisanlib.artizan_brand."""

import pytest

from artisanlib.artizan_brand import BRAND_NAME, ROAST_TITLE, VIEWER_NAME, BrandTranslator, brand_text, is_unnamed, roast_name


@pytest.mark.parametrize('source,translation,expected', [
    ('Roaster Scope', None, ROAST_TITLE),
    ('Roaster Scope', 'Röstoskop', ROAST_TITLE),
    ('artisan configured for {0}', None, f'{BRAND_NAME} configured for {{0}}'),
    ('artisan configured for {0}', 'artisan konfiguriert für {0}', f'{BRAND_NAME} konfiguriert für {{0}}'),
    ('Welcome to the artisanViewer!', None, f'Welcome to the {VIEWER_NAME}!'),
    ('Artisan Platform', None, f'{BRAND_NAME} Platform'),
    ('Artisan Command', None, 'App Command'),
    ('artisan-settings', None, 'skywalker-settings'),
    ('Connected in Artisan.  See https://docs.artisan.tools/x', None, f'Connected in {BRAND_NAME}.  See https://docs.artisan.tools/x'),
])
def test_brand_text_replaced(source:str, translation:str|None, expected:str) -> None:
    assert brand_text(source, translation) == expected


@pytest.mark.parametrize('source', [
    'Sign in to your artisan account',
    'Upload to the artisan platform',
    'Not a genuine Artisan profile. Load it anyway?',
    'Invalid artisan format',
    'artisan CSV...',
    'Start',
])
def test_brand_text_kept(source:str) -> None:
    assert brand_text(source, None) is None


def test_translator_without_catalog() -> None:
    translator = BrandTranslator()
    assert translator.translate('Menu', 'Machine') is None # not '', which would blank the text
    assert translator.translate('Plus', 'Sign in to your artisan account') is None
    assert translator.translate('Scope Title', 'Roaster Scope') == ROAST_TITLE


@pytest.mark.parametrize('title, beans, name', [
    ('Kenya Lot 7', 'Peru', 'Kenya Lot 7'),
    ('Skywalker Roast', '\nPeru Lot 7\nwashed', 'Peru Lot 7'), # default title of an earlier version
    ('Roaster Scope', '', ''), # default title of Artisan
    ('', None, ''),
])
def test_name_of_a_roast(title:str, beans:str|None, name:str) -> None:
    assert roast_name(title, beans) == name
    assert is_unnamed(title) is (title != 'Kenya Lot 7')
