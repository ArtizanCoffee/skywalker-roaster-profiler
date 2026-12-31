#
# ABOUT
# Menu on the left side of the main window, which collapses to a narrow strip of icons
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

# The look of the app: colors, corners, buttons, fields, sliders, number displays and the home screen.
#
# styles.py of the original project holds one function per kind of control. The functions of the same name here replace those,
# see the last lines of styles.py. That way updates of the original project can still be merged into styles.py.
# apply_look() adds what cannot be done by a style sheet. Set NEW_LOOK to False to get the previous look back.

import os
import re
import logging
import tempfile
from typing import Final, TYPE_CHECKING, override

from PyQt6.QtCore import QByteArray, QEvent, QObject, QRectF, QSize, Qt, QTimer
from PyQt6.QtGui import QColor, QFont, QFontDatabase, QIcon, QPainter, QPixmap
from PyQt6.QtSvg import QSvgRenderer
from PyQt6.QtWidgets import QApplication, QLabel, QPushButton, QSizePolicy, QStyle, QStyleOption, QWidget

from artisanlib.util import getResourcePath

if TYPE_CHECKING:
    from artisanlib.dashboard import Dashboard
    from artisanlib.main import ApplicationWindow, VMToolbar
    from artisanlib.widgets import MyQLCDNumber

_log: Final[logging.Logger] = logging.getLogger(__name__)

NEW_LOOK: Final[bool] = True

# of the buttons with icons at the top of the main window
MAIN_BUTTON_WIDTH: Final[int] = 64

# corners
RADIUS: Final[int] = 8         # buttons and fields
CARD_RADIUS: Final[int] = 12   # panes of the home screen

# fonts
FONT_FAMILY: Final[str] = 'Inter'
FONT_FILES: Final[tuple[str, ...]] = ('Inter-Regular.ttf', 'Inter-SemiBold.ttf')

# brand colors
GREEN: Final[str] = '#0F3E36'
GREEN_HOVER: Final[str] = '#1B5549'
GREEN_PRESSED: Final[str] = '#0A2C26'
CARAMEL: Final[str] = '#976018'
CARAMEL_HOVER: Final[str] = '#AE7426'
CARAMEL_PRESSED: Final[str] = '#7D4F12'
CARAMEL_LIGHT: Final[str] = '#C4914D'


class Tones:
    def __init__(self, dark:bool) -> None:
        self.card = '#262A29' if dark else '#FFFFFF'
        self.field = '#1E2221' if dark else '#FFFFFF'
        self.subtle = '#2F3433' if dark else '#F4F2ED'   # quiet areas, hovered items
        self.pressed = '#3A403E' if dark else '#E9E6DE'
        self.line = '#3D4442' if dark else '#E4E0D7'     # hairlines around cards
        self.border = '#4C5452' if dark else '#D3CEC2'   # around buttons and fields
        self.ink = '#F2F1ED' if dark else '#1D2624'      # main text
        self.muted = '#A9AFAC' if dark else '#66706C'    # secondary text
        self.faint = '#737A77' if dark else '#A5AAA6'    # disabled text
        self.accent = CARAMEL_LIGHT if dark else GREEN


LIGHT: Final[Tones] = Tones(False)
DARK: Final[Tones] = Tones(True)

# True while the main window has a dark background; for the styles which are not told about that
class _State: # pylint: disable=too-few-public-methods
    dark:bool = False


def tones(dark:bool) -> Tones:
    return DARK if dark else LIGHT


def mix(color:str, base:str, share:float) -> str:
    a, b = QColor(color), QColor(base)
    return QColor(*(round(x*share + y*(1 - share)) for x, y in (
        (a.red(), b.red()), (a.green(), b.green()), (a.blue(), b.blue())))).name()


#### style sheets

def _solid(selector:str, background:str, hover:str, pressed:str, color:str = '#FFFFFF', border:str|None = None) -> str:
    border = background if border is None else border
    return f"""
        {selector} {{ background-color: {background}; color: {color}; border: 1px solid {border}; }}
        {selector}:hover {{ background-color: {hover}; }}
        {selector}:pressed {{ background-color: {pressed}; }}
    """


def _quiet(selector:str, t:Tones) -> str:
    return _solid(selector, t.card, t.subtle, t.pressed, t.ink, t.border)


def _disabled(selector:str, t:Tones) -> str:
    return f"""
        {selector}:disabled {{ background-color: {t.subtle}; color: {t.faint}; border: 1px solid {t.line}; }}
    """


# main action
def artisan_push_button_style(dark:bool=False) -> str:
    t = tones(dark)
    return f"""
        QPushButton {{ border-radius: {RADIUS}px; padding: 6px 12px; }}
        {_solid('QPushButton', GREEN, GREEN_HOVER, GREEN_PRESSED)}
        QPushButton#plus_button, QPushButton#minus_button {{ padding: 0px; }}
        {_quiet('QPushButton#plus_button', t)}
        {_quiet('QPushButton#minus_button', t)}
        {_disabled('QPushButton', t)}
        {_disabled('QPushButton#plus_button', t)}
        {_disabled('QPushButton#minus_button', t)}
    """


# all other actions
def artisan_minor_push_button_style(dark:bool=False, large:bool=False) -> str:
    t = tones(dark)
    return f"""
        QPushButton {{ border-radius: {RADIUS}px; height: {18 if large else 16}px; padding: 5px 12px; }}
        {_quiet('QPushButton', t)}
        {_disabled('QPushButton', t)}
        QPushButton::menu-indicator {{ subcontrol-origin: padding; subcontrol-position: center right; right: 8px; }}
    """


def link_push_button_style(dark:bool=False) -> str:
    return artisan_minor_push_button_style(dark, True)


def artisan_dialog_button_style(is_dark_mode:bool, accent_name:str, accent_hover:str, accent_pressed:str) -> str:
    del accent_name, accent_hover, accent_pressed
    t = tones(is_dark_mode)
    b = 'QDialogButtonBox QPushButton'
    return f"""
        {b} {{ outline: none; border-radius: {RADIUS}px; padding: 5px 18px; font-size: 13px; min-width: 60px; height: 20px; }}
        {_quiet(b, t)}
        {_solid(f'{b}:default', GREEN, GREEN_HOVER, GREEN_PRESSED)}
        {_disabled(b, t)}
    """


# RESET, ON/OFF, START/STOP and CONTROL at the top of the main window
def push_button_style(simulator:bool, button:str, min_height:int, min_width:int, font_size:int, border_radius:int) -> str:
    del border_radius, min_width
    t = tones(_State.dark)
    if button == 'STOP':
        colors = _solid('QPushButton', GREEN, GREEN_HOVER, GREEN_PRESSED)
    elif button in {'ON', 'PIDactive'}: # running
        colors = _solid('QPushButton', CARAMEL, CARAMEL_HOVER, CARAMEL_PRESSED)
    elif button == 'OFF':
        colors = _solid('QPushButton', mix(GREEN, t.card, .5 if _State.dark else .1), mix(GREEN, t.card, .65 if _State.dark else .16),
            mix(GREEN, t.card, .8 if _State.dark else .24), t.ink if _State.dark else GREEN, mix(GREEN, t.card, .8 if _State.dark else .3))
    else:
        colors = _quiet('QPushButton', t)
    if simulator and button in {'ON', 'OFF', 'STOP'}: # outlined, to tell a simulation apart
        accent = CARAMEL_LIGHT if _State.dark else CARAMEL if button == 'ON' else GREEN
        colors = _solid('QPushButton', t.card, t.subtle, t.pressed, accent, accent)
    return f"""
        QPushButton {{ min-height: {min_height - 2}px; min-width: {MAIN_BUTTON_WIDTH - 2}px; padding: 0px; border-radius: {RADIUS}px;
            font-size: {font_size - 1}px; font-family: '{FONT_FAMILY}'; font-weight: 600; }}
        {colors}
        QPushButton:!enabled {{ background-color: {t.subtle}; color: {t.faint}; border: 1px solid {t.line}; }}
    """


def artisan_sv_plus_push_button_style(min_width:int, font_size:int, border_radius:int) -> str:
    del border_radius
    return f"""
        QPushButton {{ min-width: {min_width}px; border-radius: {RADIUS}px; font-size: {font_size}px; font-weight: 600; }}
        {_solid('QPushButton', CARAMEL, CARAMEL_HOVER, CARAMEL_PRESSED)}
    """


def artisan_sv_minus_push_button_style(min_width:int, font_size:int, border_radius:int) -> str:
    del border_radius
    return f"""
        QPushButton {{ min-width: {min_width}px; border-radius: {RADIUS}px; font-size: {font_size}px; font-weight: 600; }}
        {_solid('QPushButton', '#3F6B60', '#4F7F73', GREEN)}
    """


# CHARGE, DRY END, .. below the graph; flat buttons are those already used, the selected one is up next for the keyboard
def event_button_style(dark:bool, major:bool) -> str:
    t = tones(dark)
    colors = _solid('QPushButton', GREEN, GREEN_HOVER, GREEN_PRESSED, border=mix('#FFFFFF', GREEN, .25) if dark else None) if major else _quiet('QPushButton', t)
    return f"""
        QPushButton {{ border-radius: {RADIUS}px; font-weight: 600; }}
        {colors}
        {_solid('QPushButton:flat', t.subtle, t.subtle, t.pressed, t.faint, t.subtle)}
        {_disabled('QPushButton', t)}
        {_solid('QPushButton[Selected=true]', CARAMEL, CARAMEL_HOVER, CARAMEL_PRESSED)}
        {_solid('QPushButton[Selected=true]:flat', t.subtle, t.subtle, t.pressed, t.faint, CARAMEL_LIGHT)}
    """


# for buttons with an animated background color
def major_button_style() -> str:
    return event_button_style(_State.dark, True)


# The buttons defined by the user keep their color as a tint. A button that is switched on shows its full color.
def extra_event_button_style(min_width:str, font_size:int, rounding:str, color:str, text_color:str, active:bool) -> str:
    t = tones(_State.dark)
    base = QColor(color).name()
    if active:
        background, hover, text, border = base, QColor(base).lighter(108).name(), QColor(text_color).name(), base
    else:
        background, hover = mix(base, t.card, .20), mix(base, t.card, .34)
        text, border = t.ink, mix(base, t.border, .45)
    rounding = rounding.replace('4px', f'{RADIUS - 2}px')
    return f"""
        QPushButton {{ min-width: {min_width}; margin: 0px; padding: 0px; font-size: {font_size}px; font-weight: normal; {rounding} }}
        {_solid('QPushButton', background, hover, border, text, border)}
    """


def tool_button_icon_style(dark:bool, light_icon:str, dark_icon:str, border_width:int = 3, border_radius:int = 7) -> str:
    t = tones(dark)
    folder = os.path.join(getResourcePath(), 'Icons').replace(os.sep, '/')
    icon, disabled_icon = (dark_icon, light_icon) if dark else (light_icon, dark_icon)
    return f"""
        QToolButton {{ background-color: transparent; outline: none; border: {border_width}px solid transparent;
            border-radius: {border_radius}px; image: url({folder}/{icon}); }}
        QToolButton:disabled {{ image: url({folder}/{disabled_icon}); }}
        QToolButton:hover {{ background-color: {t.subtle}; }}
        QToolButton:pressed {{ background-color: {t.pressed}; }}
    """


def tool_button_frame_style(dark:bool) -> str:
    t = tones(dark)
    return f"""
        QFrame {{ border: 1px solid {t.border}; border-radius: {RADIUS}px; background-color: {t.card}; }}
        QFrame:hover {{ background-color: {t.subtle}; }}
        QFrame:disabled {{ background-color: {t.subtle}; border-color: {t.line}; }}
    """


def toolbar_style(color:str, background_color:str, border_color:str, selected_background_color:str) -> str:
    del border_color, selected_background_color
    t = tones(_State.dark)
    return f"""
        QToolBar {{ background-color: {background_color}; border: 0px; color: {color}; spacing: 2px; margin: 0px; }}
        QToolBar::separator {{ background-color: {t.border}; width: 1px; margin: 9px 18px; }}
        QToolButton {{ border: 0px; border-radius: {RADIUS}px; margin: 0px; padding: 6px; background-color: transparent; }}
        QToolButton:hover {{ background-color: {t.pressed}; }}
        QToolButton:checked {{ background-color: {mix(t.accent, t.card, .2)}; }}
    """


def _field(t:Tones, selector:str) -> str:
    return f"""
        {selector} {{ border: 1px solid {t.border}; border-radius: {RADIUS - 2}px; }}
        {selector}:hover {{ border-color: {t.faint}; }}
        {selector}:focus {{ border-color: {t.accent}; outline: none; }}
    """


def line_edit_style(dark:bool = False, bold:bool = False, color:str = 'palette(text)', background_color:str = 'palette(base)', selection_background_color: str|None = None) -> str:
    t = tones(dark)
    return f"""
        {_field(t, 'QLineEdit')}
        QLineEdit {{ font-weight: {'600' if bold else 'normal'}; color: {color}; background-color: {background_color}; padding: 3px 7px;
            {f'selection-background-color: {selection_background_color};' if selection_background_color is not None else ''} }}
        QLineEdit:disabled {{ border-color: {t.line}; color: {t.faint}; background-color: {t.subtle}; }}
    """


def text_edit_style(darkmode:bool, background_color: str|None = None, selection_background_color: str|None = None,
        border_color: str|None = None, color: str|None = None) -> str:
    del border_color
    t = tones(darkmode)
    s = 'QTextEdit, QPlainTextEdit, ClickableTextEdit'
    return f"""
        {s} {{ background-color: {background_color or 'palette(base)'}; color: {color or 'palette(text)'}; padding: 6px;
            border: 1px solid {t.border}; border-radius: {RADIUS}px;
            {f'selection-background-color: {selection_background_color};' if selection_background_color is not None else ''} }}
        QTextEdit:focus, QPlainTextEdit:focus, ClickableTextEdit:focus {{ border-color: {t.accent}; }}
        {scroller_style(darkmode)}
    """


def combobox_style(dark:bool, down_arrow_icon_path:str, font_weight:str = 'normal',
        dark_background_color:str = '', view_dark_background_color:str = '') -> str:
    del dark_background_color, view_dark_background_color
    t = tones(dark)
    return f"""
        QComboBox {{ combobox-popup: 0; border: 1px solid {t.border}; border-radius: {RADIUS - 2}px; padding: 2px 8px 2px 9px;
            background: {t.field}; color: {t.ink}; font-weight: {'600' if font_weight == 'bold' else font_weight}; min-height: 24px; max-height: 24px; }}
        QComboBox:hover {{ border-color: {t.faint}; }}
        QComboBox:focus, QComboBox:on {{ border-color: {t.accent}; }}
        QComboBox:disabled {{ color: {t.faint}; background: {t.subtle}; border-color: {t.line}; }}
        QComboBox::drop-down {{ subcontrol-origin: padding; subcontrol-position: top right; width: 20px; border: 0px; margin-right: 5px; }}
        QComboBox::down-arrow {{ image: url({down_arrow_icon_path}); width: 14px; height: 14px; }}
        QComboBox QAbstractItemView {{ border: 1px solid {t.border}; border-radius: {RADIUS}px; background-color: {t.card}; color: {t.ink};
            selection-background-color: {t.pressed}; selection-color: {t.ink}; font-weight: normal; outline: 0px; padding: 4px; }}
        QComboBox QAbstractItemView::item:!enabled {{ color: {t.faint}; }}
        QComboBox QListView::item {{ height: 28px; padding-left: 8px; border-radius: {RADIUS - 3}px; background-color: transparent; }}
        QComboBox QListView::item:selected {{ background-color: {t.pressed}; color: {t.ink}; }}
    """


def spin_box_style(dark:bool = False) -> str:
    t = tones(dark)
    folder = os.path.join(getResourcePath(), 'Icons').replace(os.sep, '/')
    tone = '-white' if dark else ''
    kinds = ('QSpinBox', 'QDoubleSpinBox', 'QTimeEdit')
    def each(suffix:str) -> str:
        return ', '.join(f'{k}{suffix}' for k in kinds)
    return f"""
        {each('')} {{ background-color: palette(base); color: palette(text); border: 1px solid {t.border}; border-radius: {RADIUS - 2}px;
            padding: 3px 4px 3px 6px; selection-background-color: palette(highlight); }}
        {each(':hover')} {{ border-color: {t.faint}; }}
        {each(':focus')} {{ border-color: {t.accent}; outline: none; }}
        {each(':disabled')} {{ border-color: {t.line}; color: {t.faint}; background-color: {t.subtle}; }}
        {each('::up-button')} {{ subcontrol-origin: border; subcontrol-position: top right; width: 17px; border: 0px; margin: 2px 2px 0px 0px;
            border-radius: 3px; background-color: transparent; }}
        {each('::down-button')} {{ subcontrol-origin: border; subcontrol-position: bottom right; width: 17px; border: 0px; margin: 0px 2px 2px 0px;
            border-radius: 3px; background-color: transparent; }}
        {each('::up-button:hover')}, {each('::down-button:hover')} {{ background-color: {t.pressed}; }}
        {each('::up-arrow')} {{ image: url({folder}/arrow-up-01-stroke-rounded{tone}.svg); width: 9px; height: 9px; }}
        {each('::down-arrow')} {{ image: url({folder}/arrow-down-01-stroke-rounded{tone}.svg); width: 9px; height: 9px; }}
    """


def artisan_slider_style(dark:bool, color:str) -> str:
    t = tones(dark)
    return f"""
        QSlider::groove:vertical {{ background: {t.pressed}; border: 0px; width: 4px; border-radius: 2px; }}
        QSlider::sub-page:vertical {{ background: {t.pressed}; border: 0px; width: 4px; border-radius: 2px; }}
        QSlider::add-page:vertical {{ background: {color}; border: 0px; width: 4px; border-radius: 2px; }}
        QSlider::handle:vertical {{ background: {t.card}; border: 2px solid {color}; height: 14px; margin: 0px -7px; border-radius: 9px; }}
        QSlider::handle:vertical:hover, QSlider::handle:vertical:focus {{ background: {mix(color, t.card, .25)}; }}
        QSlider::add-page:vertical:disabled {{ background: {t.border}; }}
        QSlider::handle:vertical:disabled {{ background: {t.subtle}; border-color: {t.border}; }}
    """


def scroller_style(darkmode:bool) -> str:
    t = tones(darkmode)
    return f"""
        QScrollBar:vertical {{ background: transparent; margin: 0px 0px 0px 6px; width: 14px; }}
        QScrollBar:horizontal {{ background: transparent; margin: 6px 0px 0px 0px; height: 14px; }}
        QScrollBar::handle:vertical {{ background-color: {t.border}; min-height: 28px; border-radius: 4px; }}
        QScrollBar::handle:horizontal {{ background-color: {t.border}; min-width: 28px; border-radius: 4px; }}
        QScrollBar::handle:hover {{ background-color: {t.faint}; }}
        QScrollBar::add-line, QScrollBar::sub-line {{ background: none; width: 0px; height: 0px; }}
        QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}
    """


def table_style(darkmode:bool) -> str:
    t = tones(darkmode)
    return f"""
        QTableWidget {{ border: none; background-color: transparent; gridline-color: {t.line}; }}
        QTableView {{ selection-background-color: {t.pressed}; selection-color: {t.ink}; }}
        QHeaderView {{ background-color: transparent; }}
        QTableView QTableCornerButton::section, QAbstractScrollArea::corner {{ background-color: transparent; border: none; }}
        {scroller_style(darkmode)}
    """


def horizontal_header_style(darkmode:bool) -> str:
    t = tones(darkmode)
    return f"""
        QHeaderView::section {{ background-color: transparent; color: {t.muted}; border: 0px; border-bottom: 1px solid {t.border};
            padding: 4px; font-weight: 600; }}
        QTableWidget > QHeaderView::section:hover {{ color: {t.ink}; background-color: {t.subtle}; }}
    """


def vertical_header_style(darkmode:bool) -> str:
    t = tones(darkmode)
    return f"""
        QHeaderView::section {{ background-color: transparent; color: {t.muted}; border: 0px; border-bottom: 1px solid {t.line};
            padding-right: 6px; padding-left: 4px; font-weight: normal; }}
        QTableWidget > QHeaderView::section:hover {{ color: {t.ink}; background-color: {t.subtle}; }}
        QTableWidget > QHeaderView::section:checked, QHeaderView::section:selected {{ font-weight: 600; color: {t.ink}; background-color: {t.pressed}; }}
    """


# the parts of a dialog which do not get a style of their own: tabs, groups, menus and check boxes
def dialog_style(dark:bool) -> str:
    t = tones(dark)
    icons = os.path.join(getResourcePath(), 'Icons').replace(os.sep, '/')
    return f"""
        QTabWidget::pane {{ border: 0px; border-top: 1px solid {t.line}; background: transparent; }}
        QTabWidget::tab-bar {{ alignment: left; left: 4px; }}
        QTabBar {{ qproperty-drawBase: 0; background: transparent; }}
        QTabBar::tab {{ background: transparent; border: 0px; border-bottom: 2px solid transparent; color: {t.muted}; padding: 7px 10px; margin-right: 4px; }}
        QTabBar::tab:hover {{ color: {t.ink}; border-bottom-color: {t.border}; }}
        QTabBar::tab:selected {{ color: {t.ink}; border-bottom-color: {t.accent}; }}
        QTabBar::tab:disabled {{ color: {t.faint}; }}
        QGroupBox {{ background-color: {t.card}; border: 1px solid {t.line}; border-radius: {RADIUS}px; margin-top: 20px; }}
        QGroupBox[title=""] {{ margin-top: 0px; }}
        QGroupBox::title {{ subcontrol-origin: margin; subcontrol-position: top left; left: 2px; color: {t.muted}; background: transparent; }}
        {combobox_style(dark, f"{icons}/arrow-down-01-stroke-rounded-{'dark' if dark else 'light'}.svg")}
        QComboBox {{ min-height: 20px; max-height: 20px; }}
        QCheckBox, QRadioButton {{ spacing: 7px; background: transparent; }}
        QCheckBox::indicator, QGroupBox::indicator {{ width: 14px; height: 14px; border: 1px solid {t.faint}; border-radius: 4px; background-color: {t.field}; }}
        QRadioButton::indicator {{ width: 14px; height: 14px; border: 1px solid {t.faint}; border-radius: 8px; background-color: {t.field}; }}
        QCheckBox::indicator:hover, QRadioButton::indicator:hover {{ border-color: {t.accent}; }}
        QCheckBox::indicator:checked, QGroupBox::indicator:checked {{ background-color: {GREEN if not dark else CARAMEL}; border-color: {GREEN if not dark else CARAMEL};
            image: url({icons}/tick-01-stroke-rounded-white.svg); }}
        QCheckBox::indicator:indeterminate {{ background-color: {mix(t.accent, t.card, .4)}; }}
        QRadioButton::indicator:checked {{ width: 6px; height: 6px; border: 5px solid {GREEN if not dark else CARAMEL}; background-color: #FFFFFF; }}
        QCheckBox::indicator:disabled, QRadioButton::indicator:disabled, QGroupBox::indicator:disabled {{ border-color: {t.line}; background-color: {t.subtle}; }}
        QCheckBox::indicator:checked:disabled {{ border-color: {t.faint}; background-color: {t.faint}; }}
        QRadioButton::indicator:checked:disabled {{ border-color: {t.faint}; }}
    """


# called at the start of the initialization of each dialog
def style_dialog(dialog:QWidget, dark:bool) -> None:
    if NEW_LOOK:
        dialog.setStyleSheet(dialog_style(dark))


def separator_line_style(dark:bool) -> str:
    return f'QFrame[frameShape="4"] {{ border: none; max-height: 1px; background-color: {tones(dark).line}; }}'


# a frame around the display only where it would not stand out against the window
def qlcd_style(color:str, background_color:str, border:bool) -> str:
    del border
    t = tones(_State.dark)
    line = t.line if QColor(background_color) in (QColor(t.card), QColor('#FFFFFF')) else background_color
    return f"""
        QLCDNumber, MyQLCDNumber {{ border: 1px solid {line}; border-radius: {RADIUS}px; color: {color}; background-color: {background_color}; }}
    """


def dashboard_style(dark:bool, group_border_class:bool, canvas_color:str) -> str:
    t = tones(dark)
    return f"""
        QLabel {{ background-color: transparent; border: 0px; color: {t.muted}; }}
        QLabel:disabled {{ color: {t.faint}; }}
        QLabel#roast_label, QLabel#profile_label {{ color: {t.ink}; }}
        QGroupBox {{ color: {t.ink}; border: 1px solid {t.line}; border-radius: {CARD_RADIUS}px; background-color: {t.card}; }}
        QGroupBox:title {{ top: 9px; left: 11px; color: {t.ink}; }}
        QStackedWidget {{ background-color: {canvas_color if group_border_class else 'transparent'}; }}
        QGroupBox#inventory_group {{ padding-top: 10px; border: 1px solid {t.line}; border-radius: {RADIUS}px; background-color: {t.subtle}; }}
        QWidget#inventory_page, QWidget#no_inventory_page {{ background-color: transparent; }}
    """


STYLES: Final[tuple[str, ...]] = ('artisan_push_button_style', 'artisan_minor_push_button_style', 'link_push_button_style', 'artisan_dialog_button_style',
    'push_button_style', 'artisan_sv_plus_push_button_style', 'artisan_sv_minus_push_button_style', 'tool_button_icon_style', 'tool_button_frame_style',
    'toolbar_style', 'line_edit_style', 'text_edit_style', 'combobox_style', 'spin_box_style', 'artisan_slider_style', 'scroller_style', 'table_style',
    'horizontal_header_style', 'vertical_header_style', 'separator_line_style', 'qlcd_style', 'dashboard_style')


# called at the end of styles.py with its namespace
def replace_styles(namespace:dict[str, object]) -> None:
    if NEW_LOOK:
        for name in STYLES:
            if name in namespace: # else renamed by the original project, which then keeps its own look
                namespace[name] = globals()[name]


#### number displays

# draws the text of a number display in the font of the app instead of LCD segments
def paint_display(lcd:'MyQLCDNumber', text:str) -> None:
    painter = QPainter(lcd)
    option = QStyleOption()
    option.initFrom(lcd)
    style = lcd.style()
    if style is not None:
        style.drawPrimitive(QStyle.PrimitiveElement.PE_Widget, option, painter, lcd) # background and border
    text = text.strip()
    if text:
        # as wide as the usual number of digits, such that the size does not change with the value
        chars = max(len(text), min(lcd.digitCount(), 5))
        pad = max(4., lcd.width()*.08)
        font = QFont(FONT_FAMILY)
        font.setWeight(QFont.Weight.DemiBold)
        font.setFeature(QFont.Tag('tnum'), 1) # digits of equal width
        font.setPixelSize(max(9, round(min(lcd.height()*.60, (lcd.width() - 2*pad) / (chars*.60)))))
        painter.setFont(font)
        painter.setPen(lcd.palette().color(lcd.foregroundRole()))
        centered = ':' in text or lcd.digitCount() < 3 or lcd.height() > 80
        painter.drawText(QRectF(lcd.rect()).adjusted(pad, 0, -pad, 0),
            Qt.AlignmentFlag.AlignVCenter | (Qt.AlignmentFlag.AlignHCenter if centered else Qt.AlignmentFlag.AlignRight), text)
    painter.end()


#### fonts

_fonts_loaded:list[bool] = []

# makes the font available to both, the controls and the graph
def load_fonts() -> None:
    if _fonts_loaded:
        return
    _fonts_loaded.append(True)
    from matplotlib import font_manager
    for name in FONT_FILES:
        path = os.path.join(getResourcePath(), 'Fonts', name)
        try:
            QFontDatabase.addApplicationFont(path)
            font_manager.fontManager.addfont(path)
        except Exception as e: # pylint: disable=broad-except
            _log.exception(e) # the default fonts are used then


# font families of the graph; those of the original project still draw the characters the font of the app does not have
def graph_fonts(families:list[str]) -> list[str]:
    if not NEW_LOOK:
        return families
    load_fonts()
    return [FONT_FAMILY] + families


#### home screen and controls

_icon_dir:list[tempfile.TemporaryDirectory[str]] = []

# The original buttons are colored and have white icons, while most of the new ones are white and need dark icons.
# Returns the path of a dark copy of a white icon.
def dark_icon_copy(name:str) -> str|None:
    try:
        if not _icon_dir:
            _icon_dir.append(tempfile.TemporaryDirectory(prefix='skywalker-icons'))
        path = os.path.join(_icon_dir[0].name, name)
        if not os.path.exists(path):
            with open(os.path.join(getResourcePath(), 'Icons', name), encoding='utf-8') as f:
                svg = re.sub(r'#[0-9a-fA-F]{3,8}\b|currentColor|\bwhite\b', LIGHT.ink, f.read())
            with open(path, 'w', encoding='utf-8') as f:
                f.write(svg)
        return path.replace(os.sep, '/')
    except OSError as e:
        _log.exception(e)
        return None


# icons of dialogs, which follow the dark mode of the system; None for the original one
def look_icon_path(name:str) -> str|None:
    if NEW_LOOK and name.endswith('-white.svg') and not getattr(QApplication.instance(), 'darkmode', False):
        return dark_icon_copy(name)
    return None


# icons of the home screen, which follows the background of the main window
def dashboard_icon_path(name:str) -> str:
    if NEW_LOOK and (name.endswith('-white.svg') or name.startswith('settings-01-')) and not _State.dark:
        path = dark_icon_copy(name)
        if path is not None:
            return path
    return os.path.join(getResourcePath(), 'Icons', name).replace(os.sep, '/')


# the inventory of the home screen is hidden while logged out; the profile button of the left menu opens the login
def arrange_inventory(dashboard:'Dashboard') -> None:
    ui = dashboard.ui
    ui.inventory_group.setTitle(ui.inventory_group.title().capitalize())
    ui.inventory_group.setFixedHeight(75)

    def update(page:int) -> None:
        ui.inventory_group.setVisible(page != 0)

    ui.inventory_stackedWidget.currentChanged.connect(update)
    update(ui.inventory_stackedWidget.currentIndex())


#### the buttons at the top of the main window

# drawn on a grid of 24x24; {c} is the color
ICONS: Final[dict[str, str]] = {
    'RESET': '<path d="M4 12a8 8 0 1 0 2.6-5.9L4 8.5"/><path d="M4 3.8v4.7h4.7"/>',
    'ON': '<path d="M12 3.2v8.6"/><path d="M6.6 6.8a7.8 7.8 0 1 0 10.8 0"/>',
    'OFF': '<rect x="6" y="6" width="12" height="12" rx="1.5" fill="{c}"/>',
    'START': '<path d="M7.5 5v14l11.5-7z" fill="{c}"/>',
    'CONTROL': '<path d="M5 4v7.5M5 16.5V20M12 4v2.5M12 11.5V20M19 4v8.5M19 17.5V20"/>'
        '<circle cx="5" cy="14" r="2.2"/><circle cx="12" cy="9" r="2.2"/><circle cx="19" cy="15" r="2.2"/>',
    'FIT': '<path d="M8 4H5a1 1 0 0 0-1 1v3M16 4h3a1 1 0 0 1 1 1v3M8 20H5a1 1 0 0 1-1-1v-3M16 20h3a1 1 0 0 0 1-1v-3"/>'
        '<rect x="8.5" y="9.5" width="7" height="5" rx=".8"/>',
    'BACK': '<path d="M19.5 12h-15M10.5 5.5 4 12l6.5 6.5"/>',
    'FORWARD': '<path d="M4.5 12h15M13.5 5.5 20 12l-6.5 6.5"/>',
    'PAN': '<path d="M12 3v18M3 12h18M9.3 5.7 12 3l2.7 2.7M9.3 18.3 12 21l2.7-2.7M5.7 9.3 3 12l2.7 2.7M18.3 9.3 21 12l-2.7 2.7"/>',
    'ZOOM': '<circle cx="10.5" cy="10.5" r="6.5"/><path d="M15.3 15.3 20.5 20.5M10.5 7.8v5.4M7.8 10.5h5.4"/>',
    'LINES': '<path d="M3.5 17c4 0 4-10 8.5-10s4.5 7 8.5 7"/><path d="M3.5 21h17" stroke-dasharray="1.5 3.5"/>'}


def drawn_icon(name:str, color:str, disabled:str, width:float = 2) -> QIcon:
    icon = QIcon()
    for c, mode in ((color, QIcon.Mode.Normal), (disabled, QIcon.Mode.Disabled)):
        pixmap = QPixmap(96, 96)
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        QSvgRenderer(QByteArray((f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="{c}" stroke-width="{width}" '
            f'stroke-linecap="round" stroke-linejoin="round">{ICONS[name].replace("{c}", c)}</svg>').encode())).render(painter)
        painter.end()
        icon.addPixmap(pixmap, mode)
    return icon


# RESET, ON/OFF, START and CONTROL: an icon instead of the text. The text remains the name of the button in the tool tip and for screen readers.
# A power sign connects, a triangle starts recording, and a square stops, such that the states differ by more than their color.
class MainButton(QPushButton):
    def __init__(self, kind:str, text:str) -> None:
        super().__init__()
        self.kind = kind
        self.label = text
        self.tip = ''
        self.icon_color = LIGHT.ink
        self.setText(text)

    @override
    def setText(self, text:str|None) -> None:
        self.label = text or ''
        if not NEW_LOOK:
            super().setText(text)
            return
        self.setAccessibleName(self.label)
        self.update_icon()
        self.setToolTip(self.tip)

    @override
    def setToolTip(self, a0:str|None) -> None:
        self.tip = a0 or ''
        if not NEW_LOOK:
            super().setToolTip(a0)
            return
        super().setToolTip(f'<b>{self.label.capitalize()}</b><br>{self.description()}')

    # what the button does right now, for somebody new to the app
    def description(self) -> str:
        if self.kind == 'RESET':
            return QApplication.translate('Tooltip', 'Clears the current roast from the screen (its graph, name, beans and notes) and goes back to Home, ready for a new roast. '
                'If the roast is not saved yet, you are asked first. Roasts you saved, the background roast and your settings stay as they are.')
        if self.kind == 'START':
            return QApplication.translate('Tooltip', 'Starts the timer and records a new roast. Connects to the roaster first if it is not on yet. '
                'A roast on the screen is cleared; if it is not saved yet, you are asked first.')
        if self.kind == 'CONTROL':
            if getattr(getattr(self.window(), 'ui_mode', None), 'name', '') == 'PRODUCTION':
                return QApplication.translate('Tooltip', 'Turns the automatic heat control (PID) on or off.')
            return QApplication.translate('Tooltip', 'Opens the automatic heat control (PID), where you set the temperature the roaster should hold or follow.')
        if self.icon_name() == 'ON':
            return QApplication.translate('Tooltip', 'Connects to the roaster and shows the live temperatures. Nothing is recorded until you press Start. '
                'A roast on the screen is cleared; if it is not saved yet, you are asked first.')
        if self.tip == QApplication.translate('Tooltip', 'Stop recording'):
            return QApplication.translate('Tooltip', 'Stops recording. The roast stays on the screen.')
        return QApplication.translate('Tooltip', 'Stops reading the temperatures. Nothing was recorded.')

    @override
    def event(self, e:QEvent|None) -> bool:
        if NEW_LOOK and e is not None and e.type() == QEvent.Type.ToolTip:
            self.setToolTip(self.tip) # depends on the mode of the app
        return super().event(e)

    # the icon has the color which the style gives to the text
    @override
    def setStyleSheet(self, styleSheet:str|None) -> None:
        super().setStyleSheet(styleSheet)
        color = re.search(r'(?<![-\w])color: (#[0-9a-fA-F]{6})', styleSheet or '')
        if NEW_LOOK and color is not None:
            self.icon_color = color.group(1)
            self.update_icon()

    def icon_name(self) -> str:
        if self.kind == 'ON' and self.label == QApplication.translate('Button', 'OFF'):
            return 'OFF'
        return self.kind

    def update_icon(self) -> None:
        self.setIconSize(QSize(22, 22))
        self.setIcon(drawn_icon(self.icon_name(), self.icon_color, tones(_State.dark).faint))


# the tools for the graph get icons like the main buttons and a tool tip which says what they do
def style_tools(ntb:'VMToolbar') -> None:
    if not NEW_LOOK:
        return
    t = tones(_State.dark)
    for action, icon, name, description in (
            (ntb.home_tool, 'FIT', QApplication.translate('Toolbar', 'Show whole graph'),
                QApplication.translate('Tooltip', 'Undoes all zooming and moving. Your roast is not changed. While recording, it also turns following the roast on or off.')),
            (ntb.back_tool, 'BACK', QApplication.translate('Toolbar', 'Previous view'),
                QApplication.translate('Tooltip', 'Goes back to how the graph was zoomed before.')),
            (ntb.forward_tool, 'FORWARD', QApplication.translate('Toolbar', 'Next view'),
                QApplication.translate('Tooltip', 'Goes forward again after Previous view.')),
            (ntb.pan_tool, 'PAN', QApplication.translate('Toolbar', 'Move the graph'),
                QApplication.translate('Tooltip', 'Click it, then drag the graph to move it. Drag with the right mouse button to stretch or shrink it. Click it again when you are done.')),
            (ntb.zoom_tool, 'ZOOM', QApplication.translate('Toolbar', 'Zoom in on an area'),
                QApplication.translate('Tooltip', 'Click it, then drag a box around the part of the graph you want to see larger. Click it again when you are done.')),
            (ntb.edit_curve_parameters_action, 'LINES', QApplication.translate('Toolbar', 'Line styles'),
                QApplication.translate('Tooltip', 'Changes the color, width and style of the lines in the graph.'))):
        if action is not None:
            action.setIcon(drawn_icon(icon, t.ink, t.faint, 1.8))
            action.setText(name)
            action.setToolTip(f'<b>{name}</b><br>{description}')


# in place of the title of the graph while the roast has no name; a widget, such that it never gets into pictures and reports of the graph
class NameHint(QPushButton):
    def __init__(self, aw:'ApplicationWindow') -> None:
        super().__init__(QApplication.translate('Label', 'Name this roast'), aw.qmc.canvas)
        self.aw = aw
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip(QApplication.translate('Tooltip', 'Opens Home, where you can type the name of the coffee you are roasting.'))
        self.clicked.connect(self.open_name)
        self.hide()
        aw.qmc.canvas.mpl_connect('draw_event', lambda _: self.place())

    # follows the graph with each redraw
    def place(self) -> None:
        from artisanlib.artizan_brand import roast_name # imports the styles, which import this file
        qmc = self.aw.qmc
        title = qmc.title_artist
        if (title is None or (qmc.title_text or '').strip() or roast_name(qmc.title, qmc.beans) or qmc.flagstart or
                qmc.designerflag or qmc.wheelflag or self.aw.comparator is not None):
            self.hide()
            return
        ratio = qmc.canvas.device_pixel_ratio
        x, y = title.get_transform().transform(title.get_position())
        size = round(title.get_fontsize() * qmc.fig.dpi / 72 / ratio)
        self.setStyleSheet(f"""
            QPushButton {{ border: none; background: transparent; padding: 0px; text-align: left; color: {tones(_State.dark).muted};
                font-family: '{FONT_FAMILY}'; font-size: {size}px; }}
            QPushButton:hover {{ text-decoration: underline; }}
        """)
        self.adjustSize()
        self.move(round(x / ratio), max(0, round(qmc.canvas.height() - y / ratio - (self.height() - size) / 2)))
        self.show()

    def open_name(self) -> None:
        self.aw.dashboard.show_dashboard()
        self.aw.dashboard.ui.title_comboBox.setFocus()


# layout and texts of the home screen
def arrange_dashboard(dashboard:'Dashboard') -> None:
    ui = dashboard.ui
    for label in (ui.roast_label, ui.profile_label):
        label.setStyleSheet('') # the color comes from dashboard_style()
        font = QFont(QApplication.font())
        font.setPixelSize(18)
        font.setWeight(QFont.Weight.DemiBold)
        label.setFont(font)
    font = QFont(QApplication.font())
    font.setPixelSize(13)
    font.setWeight(QFont.Weight.DemiBold)
    ui.inventory_group.setFont(font)
    arrange_inventory(dashboard)
    for layout in (ui.verticalLayout, ui.verticalLayout_4):
        layout.setContentsMargins(18, 14, 18, 16)
        layout.setSpacing(10)
    ui.verticalLayout_4.setSpacing(7)
    ui.verticalLayout_5.setSpacing(14)
    ui.groupBox_profile.setFixedHeight(134)
    # the lines below the titles are not needed with the larger margins
    ui.roast_frame.setVisible(False)
    ui.profile_frame.setVisible(False)
    for button in (ui.plus_button, ui.minus_button):
        button.setFixedSize(30, 30)
        button.setIconSize(QSize(16, 16))
    # the quick links move from their own, nearly empty pane to the title of the roast pane
    if dashboard.quick_link_buttons:
        ui.groupBox_links.setVisible(False)
        ui.groupBox_links.setMinimumHeight(0)
        position = ui.horizontalLayout_2.indexOf(ui.batch_nr)
        for i, button in enumerate(dashboard.quick_link_buttons):
            button.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
            button.setMinimumHeight(0)
            button.setMaximumHeight(30)
            button.setIcon(QIcon())
            ui.horizontalLayout_2.insertWidget(position + 3 + i, button)
        ui.horizontalLayout_2.insertSpacing(position + 3, 4)
        ui.horizontalLayout_6.setStretch(1, 0) # the column of the quick links
        gap = ui.horizontalLayout_6.itemAt(2)
        spacer = None if gap is None else gap.spacerItem()
        if spacer is not None:
            spacer.changeSize(0, 0)
        ui.horizontalLayout_6.invalidate()


def sentence_case(label:QLabel) -> None:
    text = label.text()
    if text.isupper():
        label.setText(text.capitalize())


class Look(QObject):

    def __init__(self, aw:'ApplicationWindow') -> None:
        super().__init__(aw)
        self.aw = aw
        # several changes in a row lead to one update; the toolbar is replaced after the style sheet of the window was set
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.setInterval(0)
        self.timer.timeout.connect(self.refresh)
        aw.main_widget.installEventFilter(self) # gets a new style sheet with every change of the colors
        self.toolbar:VMToolbar|None = None
        self.name_hint = NameHint(aw)
        self.message = QLabel() # position of the mouse in the graph, or a greeting on the home screen
        aw.level1layout.insertWidget(0, self.message)
        arrange_dashboard(aw.dashboard)
        aw.level1layout.setContentsMargins(8, 0, 12, 0)
        self.refresh()

    @override
    def eventFilter(self, a0:QObject|None, a1:QEvent|None) -> bool:
        if a0 is self.aw.main_widget and a1 is not None and a1.type() == QEvent.Type.StyleChange:
            _State.dark = self.aw.dark_canvas_p()
            self.timer.start()
        return super().eventFilter(a0, a1)

    def refresh(self) -> None:
        aw = self.aw
        _State.dark = dark = aw.dark_canvas_p()
        aw.ntb.setIconSize(QSize(24, 24))
        if aw.ntb is not self.toolbar:
            self.arrange_toolbar()
        style_tools(aw.ntb)
        for major in (aw.buttonCHARGE, aw.buttonDROP):
            self.set_style(major, event_button_style(dark, True))
        for button in (aw.buttonDRY, aw.buttonFCs, aw.buttonFCe, aw.buttonSCs, aw.buttonSCe, aw.buttonCOOL, aw.buttonEVENT):
            self.set_style(button, event_button_style(dark, False))
        aw.updateLCDcolors()
        if not aw.qmc.flagon:
            self.main_buttons()
        # home screen
        ui = aw.dashboard.ui
        sentence_case(ui.roast_label)
        sentence_case(ui.profile_label)
        if ui.inventory_group.title().isupper():
            ui.inventory_group.setTitle(ui.inventory_group.title().capitalize())
        for button, icon in ((ui.properties_pushButton, 'settings-01-stroke-rounded-dark.svg'), (ui.load_pushButton, 'file-02-stroke-rounded-white.svg'),
                (ui.create_pushButton, 'add-01-stroke-rounded-white.svg')): # the others get their icon with each update of the home screen
            button.setIcon(QIcon(dashboard_icon_path(icon)))

    # moves the tools for the graph next to the main buttons, separated by a line; the message remains on the left
    def arrange_toolbar(self) -> None:
        aw = self.aw
        ntb = self.toolbar = aw.ntb
        # Home and Graph in the menu on the left do the same as this button
        if ntb.dashboard_tool is not None:
            ntb.dashboard_tool.setVisible(False)
            ntb.dashboard_tool = None # otherwise the dashboard shows it again
        for action in ntb.actions():
            if action.isSeparator() or ntb.widgetForAction(action) is ntb.locLabel:
                action.setVisible(False)
        self.message.setFont(ntb.locLabel.font())
        self.message.setStyleSheet(ntb.locLabel.styleSheet())
        self.message.setText(ntb.locLabel.text())
        ntb.locLabel = self.message
        line = ntb.addSeparator()
        home = ntb.home_tool
        if home is not None: # the tools are hidden on the home screen
            line.setVisible(home.isVisible())
            home.changed.connect(lambda: line.setVisible(home.isVisible()))
        aw.level1layout.removeWidget(ntb)
        ntb.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Preferred)
        aw.level1layout.insertWidget(aw.level1layout.indexOf(aw.buttonRESET), ntb)

    @staticmethod
    def set_style(widget:QWidget, style:str) -> None:
        if widget.styleSheet() != style:
            widget.setStyleSheet(style)

    # RESET, ON, START and CONTROL while not connected to a roaster
    def main_buttons(self) -> None:
        aw = self.aw
        for button, kind in ((aw.buttonRESET, 'RESET'), (aw.buttonONOFF, 'OFF'), (aw.buttonSTARTSTOP, 'STOP'), (aw.buttonCONTROL, 'PID')):
            self.set_style(button, push_button_style(bool(aw.simulator), kind, min_height=aw.main_button_min_height,
                min_width=aw.main_button_min_width, font_size=aw.button_font_size, border_radius=aw.button_border_radius))


# called once at the end of the initialization of the main window
def apply_look(aw:'ApplicationWindow') -> None:
    if NEW_LOOK:
        load_fonts()
        aw.look = Look(aw) # type:ignore[attr-defined]
