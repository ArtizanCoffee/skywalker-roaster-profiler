#
# COPYRIGHT (C) 2010-2026 The artisan team represented by
#   Marko Luther <marko.luther@gmx.net> (maintainer) and all contributors
#
# LICENSE
# This program or module is free software: you can redistribute it and/or modify
# it under the terms of the GNU Affero General Public License as
# published by the Free Software Foundation, either version 3 of the
# License, or (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU Affero General Public License for more details.
#
# You should have received a copy of the GNU Affero General Public License
# along with this program.  If not, see <https://www.gnu.org/licenses/>.

# tests of the color theme window which need no running app

from pathlib import Path
import shutil

import pytest

from artisanlib.artizan_themes import READABLE, builtin_groups, contrast, hidden_themes, linked_changes, name_problem, picked_color, read_colors, readable_color, same_colors, shown_name, strip_theme, write_colors
from PyQt6.QtCore import QSettings

THEMES = Path(__file__).parents[3] / 'includes' / 'Themes'
DEFAULT = THEMES / 'Artizan' / 'Skywalker Roaster Profiler.athm'


@pytest.fixture
def theme(tmp_path:Path) -> str:
    path = tmp_path / 'My Theme.athm'
    shutil.copyfile(DEFAULT, path)
    return str(path)


def test_write_colors_changes_only_the_given_colors(theme:str) -> None:
    before = read_colors(theme)
    write_colors(theme, {'Colors/bt': '#112233', 'events/EvalueColor/1': '#445566', 'BTBColor': '#778899'})
    after = read_colors(theme)
    assert {k for k in before if before[k] != after[k]} == {'Colors/bt', 'events/EvalueColor/1', 'BTBColor'}
    assert after['Colors/bt'] == '#112233'
    assert before.keys() == after.keys()


def test_all_builtin_themes_are_readable() -> None:
    for path in THEMES.glob('*/*.athm'):
        colors = read_colors(str(path))
        assert {'Colors/canvas', 'Colors/background', 'Colors/bt', 'Colors/et', 'LCDColors/timer'} <= colors.keys(), path


def test_linked_colors_follow() -> None:
    colors = {'Colors/bt': '#0F3E36', 'BTBColor': '#0f3e36', 'LCDColors/bt': '#0F3E36', 'LEDColors/bt': '#ffffff'}
    changes = linked_changes(colors, 'Colors/bt', '#ffeecc')
    assert changes['BTBColor'] == changes['LCDColors/bt'] == '#ffeecc'
    assert changes['LEDColors/bt'] == '#000000' # white digits would not be readable any more


def test_independent_colors_are_kept() -> None:
    assert linked_changes({'Colors/bt': '#0F3E36', 'BTBColor': '#ff0000'}, 'Colors/bt', '#112233') == {'Colors/bt': '#112233'}


def test_strip_theme_keeps_colors(theme:str) -> None:
    before = read_colors(theme)
    strip_theme(theme)
    assert read_colors(theme) == before
    assert not [k for k in QSettings(theme, QSettings.Format.IniFormat).allKeys() if k.startswith('Axis/')]


def test_same_colors() -> None:
    assert same_colors({'a': '#FFFFFF', 'Colors/messages': '#000000'}, {'a': 'white', 'Colors/messages': '#111111'})
    assert not same_colors({'a': '#FFFFFF'}, {'a': '#FFFFFE'})
    assert not same_colors({}, {})


def test_contrast() -> None:
    assert contrast('#000000', '#ffffff') == pytest.approx(21)


@pytest.mark.parametrize('name', ['', 'a/b', '.hidden', 'x' * 200, 'midnight', 'a:b'])
def test_bad_names(name:str) -> None:
    assert name_problem(name, ['Midnight']) is not None


@pytest.mark.parametrize('name', ['Holiday Roast', 'Café 2', "Julio's"])
def test_good_names(name:str) -> None:
    assert name_problem(name, ['Midnight']) is None


def test_groups() -> None:
    groups = dict(builtin_groups())
    assert list(groups) == ['Artizan Coffee Roasters', 'Scope', 'Coffee']
    names = {title: [shown_name(t) for t in themes] for title, themes in groups.items()}
    assert Path(groups['Artizan Coffee Roasters'][0]).samefile(DEFAULT)
    assert names['Artizan Coffee Roasters'][0] == 'Default'
    assert {'Artizan Cream', 'Chalkboard', 'Classic', 'Midnight Glow'} < set(names['Artizan Coffee Roasters'])
    assert names['Scope'] == ['Scope Default']
    assert {'Cold Brew', 'Cubano', 'Cortadito', 'Americano'} < set(names['Coffee'])


def test_every_builtin_theme_is_offered_once_or_hidden() -> None:
    offered = [t for _, themes in builtin_groups() for t in themes]
    assert sorted(Path(t).resolve() for t in offered + hidden_themes()) == sorted(t.resolve() for t in THEMES.glob('*/*.athm'))
    assert [Path(t).stem for t in hidden_themes()] == ['Frappe', 'Macchiato', 'Mocha']


def test_no_theme_is_shown_like_a_group_or_another_theme() -> None:
    groups = builtin_groups()
    shown = [shown_name(t) for _, themes in groups for t in themes]
    assert len(set(shown)) == len(shown)
    assert not {title for title, _ in groups} & set(shown)


def test_own_theme_named_like_a_builtin_file_keeps_its_name() -> None:
    assert shown_name('/somewhere/Artisan/Default.athm') == 'Default'


@pytest.mark.parametrize('path', sorted((THEMES / 'Coffee').glob('*.athm')), ids=lambda p: p.stem)
def test_coffee_themes_are_readable_and_complete(path:Path) -> None:
    colors = read_colors(str(path))
    assert colors.keys() == read_colors(str(DEFAULT)).keys()
    for a, b in READABLE:
        assert contrast(colors[a], colors[b]) >= 3, (a, b)
    for tag in ('bt', 'et', 'deltabt', 'deltaet', 'timer', 'sv'):
        assert contrast(colors[f'LEDColors/{tag}'], colors[f'LCDColors/{tag}']) >= 4.5, tag


def test_coffee_themes_look_different() -> None:
    looks = [tuple(read_colors(str(p))[f'Colors/{k}'] for k in ('canvas', 'background')) for p in (THEMES / 'Coffee').glob('*.athm')]
    assert len(set(looks)) == len(looks)
    assert len({canvas for canvas, _ in looks}) == len(looks)


@pytest.mark.parametrize('background', ['#0A2550', '#162027', '#4D2919', '#0F5C40', '#000000', '#1e1e2e'])
@pytest.mark.parametrize('color', ['#000000', 'black', '#330000', '#0F3E36'])
def test_dark_lines_are_lightened_on_dark_backgrounds(color:str, background:str) -> None:
    assert contrast(readable_color(color, background), background) >= 3


@pytest.mark.parametrize(('color', 'background'), [('#000000', '#FFFFFF'), ('#ffff00', '#FFFFFF'), ('#ff6600', '#0A2550'), ('', '#000000'), ('None', '#000000')])
def test_other_lines_keep_their_color(color:str, background:str) -> None:
    assert readable_color(color, background) == color


def test_lightened_lines_stay_transparent() -> None:
    assert readable_color('#00000080', '#162027').endswith('80')


def test_the_lightened_color_never_replaces_the_color_set() -> None:
    background = '#162027'
    assert picked_color(readable_color('#000000', background), '#000000', background) == '#000000'
    assert picked_color(readable_color('#00000080', background), '#00000080', background) == '#00000080'
    assert picked_color('#ff0000ff', '#000000', background) == '#ff0000ff' # picked by the user
    assert picked_color('#ff0000ff', '#ff0000', background) == '#ff0000ff'
