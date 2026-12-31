"""Unit tests for artisanlib.artizan_look, the look of the Skywalker Roaster Profiler."""

import os
from pathlib import Path

import pytest

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

from PyQt6.QtGui import QColor
from PyQt6.QtWidgets import QApplication, QCheckBox, QComboBox, QGroupBox, QTabWidget, QVBoxLayout, QWidget

from artisanlib import artizan_look, styles


@pytest.fixture(scope='module')
def app() -> QApplication:
    instance = QApplication.instance()
    return instance if isinstance(instance, QApplication) else QApplication([])


def test_new_styles_replace_the_original_ones() -> None:
    for name in artizan_look.STYLES:
        assert getattr(styles, name) is getattr(artizan_look, name)


def test_original_styles_are_kept_if_switched_off(monkeypatch:pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(artizan_look, 'NEW_LOOK', False)
    namespace:dict[str, object] = {'line_edit_style': 1}
    artizan_look.replace_styles(namespace)
    assert namespace == {'line_edit_style': 1}


@pytest.mark.parametrize('dark', [False, True])
def test_dialog_style_is_applied(app:QApplication, dark:bool, capfd:pytest.CaptureFixture[str]) -> None:
    del app
    dialog = QWidget()
    layout = QVBoxLayout(dialog)
    for widget in (QTabWidget(), QGroupBox('Group'), QComboBox(), QCheckBox('Check')):
        layout.addWidget(widget)
    artizan_look.style_dialog(dialog, dark)
    dialog.grab()
    assert dialog.styleSheet()
    assert 'Could not parse' not in capfd.readouterr().err


def test_images_of_the_dialog_style_exist(app:QApplication) -> None:
    del app
    for dark in (False, True):
        for part in artizan_look.dialog_style(dark).split('url(')[1:]:
            assert Path(part.split(')')[0]).is_file()


def test_white_icons_get_a_dark_copy(app:QApplication) -> None:
    del app
    path = artizan_look.dark_icon_copy('add-01-stroke-rounded-white.svg')
    assert path is not None
    assert artizan_look.LIGHT.ink in Path(path).read_text(encoding='utf-8')


def test_text_is_readable() -> None:
    def luminance(color:str) -> float:
        c = QColor(color)
        r, g, b = (x/12.92 if x <= 0.03928 else ((x + 0.055)/1.055)**2.4 for x in (c.redF(), c.greenF(), c.blueF()))
        return 0.2126*r + 0.7152*g + 0.0722*b
    for t in (artizan_look.LIGHT, artizan_look.DARK):
        for color in (t.ink, t.muted):
            a, b = sorted((luminance(color), luminance(t.card)), reverse=True)
            assert (a + 0.05)/(b + 0.05) >= 4.5


def test_no_blank_line_above_the_recent_roasts(app:QApplication) -> None:
    del app
    from PyQt6.QtWidgets import QListView
    from artisanlib.widgets import RoastsComboBox
    parent = QWidget()
    combo = RoastsComboBox(parent)
    for title, hidden in (('', True), ('Peru Lot 7', False)):
        combo.init(lambda: ['Kenya (5Kg)'], title)
        view = combo.view()
        assert isinstance(view, QListView)
        assert combo.currentText() == title
        assert combo.count() == 2 # the first entry remains, as the positions of the recent roasts depend on it
        assert view.isRowHidden(0) is hidden


def test_main_button_shows_what_a_click_does(app:QApplication) -> None:
    del app
    button = artizan_look.MainButton('ON', 'ON')
    button.setToolTip('Start monitoring')
    assert (button.text(), button.icon_name(), button.accessibleName()) == ('', 'ON', 'ON')
    assert 'Connects to the roaster' in button.toolTip()
    button.setText('OFF') # connected
    button.setToolTip('Stop monitoring')
    assert (button.text(), button.icon_name(), button.accessibleName()) == ('', 'OFF', 'OFF')
    assert 'Nothing was recorded' in button.toolTip()
    button.setToolTip('Stop recording')
    assert 'Stops recording' in button.toolTip()
    button.setText('ON')
    button.setToolTip('Start monitoring')
    assert button.icon_name() == 'ON'


def test_reset_says_what_it_clears(app:QApplication) -> None:
    del app
    button = artizan_look.MainButton('RESET', 'RESET')
    button.setToolTip('Reset')
    assert 'Clears the current roast' in button.toolTip()
    assert 'asked first' in button.toolTip()


def test_icon_has_the_color_of_the_style(app:QApplication) -> None:
    del app
    button = artizan_look.MainButton('START', 'START')
    button.setStyleSheet('QPushButton { background-color: #0F3E36; color: #FFFFFF; }')
    assert button.icon_color == '#FFFFFF'
    for name in artizan_look.ICONS:
        assert not artizan_look.drawn_icon(name, '#FFFFFF', '#888888').isNull()
