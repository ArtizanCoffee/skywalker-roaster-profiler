#
# ABOUT
# Color theme window: pick a color theme, or create, name and edit your own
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

# A theme is a standard .athm file, thus themes made here also open with menu Config >> Themes >> My Themes >> Load Theme.
# The themes of the user are kept in the data directory of the app, outside of the app itself, such that they survive updates.

import functools
import os
import shutil
import tempfile
import logging
from typing import Any, Final, TYPE_CHECKING, override

from PyQt6.QtCore import QPointF, QRectF, QSettings, QSize, Qt, pyqtSlot
from PyQt6.QtGui import QAction, QColor, QFont, QIcon, QPainter, QPainterPath, QPen, QPixmap
from PyQt6.QtWidgets import (QApplication, QDialogButtonBox, QGridLayout, QHBoxLayout, QLabel, QListWidget, QListWidgetItem,
    QMenu, QMessageBox, QPushButton, QVBoxLayout, QWidget)

from artisanlib.artizan_brand import BROWN, CARAMEL, CARAMEL_LIGHT, CREAM, GREEN, PAPER, SAND, THEME_FILE, brand_theme_path
from artisanlib.dialogs import ArtisanDialog, ArtisanInputDialog, artisan_confirm_save_dialog, artisan_question, artisan_warning
from artisanlib.styles import artisan_minor_push_button_style
from artisanlib.util import argb_colorname2rgba_colorname, getDataDirectory, getResourcePath, rgba_colorname2argb_colorname, toStringList

if TYPE_CHECKING:
    from collections.abc import Callable
    from artisanlib.main import ApplicationWindow

_log: Final[logging.Logger] = logging.getLogger(__name__)

THEME_EXT: Final[str] = '.athm'
LAST_THEME_KEY: Final[str] = 'ArtizanColorTheme' # path of the theme picked last, tells apart themes with equal colors

# Groups of built-in themes in the order shown, each with its folders and files of includes/Themes. The folders and files keep
# the names of the original project, such that its updates still merge. Themes in folders not listed here are shown last.
SCOPE_THEME: Final[str] = 'Artisan/Default' # the colors of the original app
GROUPS: Final[tuple[tuple[str, tuple[str, ...]], ...]] = (
    ('Artizan Coffee Roasters', ('Artizan', 'Artisan')),
    ('Scope', (SCOPE_THEME,)),
    ('Coffee', ('Coffee',)))
MY_THEMES: Final[str] = 'My Themes'
# no longer offered, but still recognized if in use: the Catppuccin color palettes, too similar to each other
HIDDEN_FOLDERS: Final[tuple[str, ...]] = ('Catppuccin',)
# themes shown by another name than the one of their file
SHOWN_NAMES: Final[dict[str, str]] = {
    f'Artizan/{THEME_FILE.removesuffix(THEME_EXT)}': 'Default',
    SCOPE_THEME: 'Scope Default',
    'Coffee/Cafe con Leche': 'Café con Leche',
    'Coffee/Cafe de Olla': 'Café de Olla'}

BRAND_COLORS: Final[tuple[tuple[str, str], ...]] = (
    ('Artizan Green', GREEN), ('Artizan Caramel', CARAMEL), ('Artizan Light Caramel', CARAMEL_LIGHT), ('Artizan Sand', SAND),
    ('Artizan Brown', BROWN), ('Artizan Cream', CREAM), ('Artizan Paper', PAPER))

# color groups in the settings files holding a dictionary, and those holding a single color
COLOR_DICTS: Final[tuple[str, ...]] = ('Colors', 'LCDColors', 'LEDColors')
COLOR_VALUES: Final[tuple[str, ...]] = ('ETBColor', 'BTBColor', 'ETBdeltaColor', 'BTBdeltaColor')
COLOR_LISTS: Final[tuple[str, ...]] = ('events/EvalueColor', 'events/EvalueTextColor')

# settings stored in theme files which are no colors or line styles, but choices of the user on how to roast. A color theme keeps those.
NOT_LOOK: Final[tuple[str, ...]] = (
    'Axis', 'background', 'XT/index', 'XT/index2', 'grid/xgrid', 'grid/ygrid', 'grid/zgrid',
    'events/eventsGraphflag', 'foregroundShowFullflag', 'watermarks')

# The colors offered for editing: title, main color, and further colors that follow it as long as they are the same in the theme.
# %1 to %4 are replaced by the names of the event types
ROLES: Final[tuple[tuple[str, str, tuple[str, ...]], ...]] = (
    ('Window', 'Colors/canvas', ()),
    ('Titles', 'Colors/title', ('Colors/timeguide', 'Colors/aucguide')),
    ('Axis labels', 'Colors/ylabel', ('Colors/xlabel', 'Colors/xt', 'Colors/yt')),
    ('Graph background', 'Colors/background', ('Colors/legendbg', 'Colors/statsanalysisbkgnd')),
    ('Graph text', 'Colors/text', ('Colors/markers', 'Colors/bgeventtext')),
    ('Grid', 'Colors/grid', ('Colors/legendborder', 'Colors/watermarks', 'Colors/analysismask')),
    ('Bean temp (BT)', 'Colors/bt', ('BTBColor', 'LCDColors/bt', 'LEDColors/bt')),
    ('Air temp (ET)', 'Colors/et', ('ETBColor', 'LCDColors/et', 'LEDColors/et', 'Colors/metbox')),
    ('BT rate of rise', 'Colors/deltabt', ('BTBdeltaColor', 'LCDColors/deltabt', 'LEDColors/deltabt')),
    ('ET rate of rise', 'Colors/deltaet', ('ETBdeltaColor', 'LCDColors/deltaet', 'LEDColors/deltaet')),
    ('Drying phase', 'Colors/rect1', ()),
    ('Maillard phase', 'Colors/rect2', ()),
    ('Finishing phase', 'Colors/rect3', ()),
    ('Cooling phase', 'Colors/rect4', ()),
    ('Display background', 'LCDColors/timer', tuple(f'LCDColors/{t}' for t in ('rstimer', 'sv', 'scale', 'slowcoolingtimer', 'deltabt', 'deltaet'))),
    ('Display digits', 'LEDColors/timer', tuple(f'LEDColors/{t}' for t in ('rstimer', 'sv', 'scale', 'slowcoolingtimer', 'phases'))),
    ('%1', 'events/EvalueColor/0', ()),
    ('%2', 'events/EvalueColor/1', ()),
    ('%3', 'events/EvalueColor/2', ()),
    ('%4', 'events/EvalueColor/3', ()))

# color pairs which have to differ to be readable
READABLE: Final[tuple[tuple[str, str], ...]] = (
    ('Colors/title', 'Colors/canvas'), ('Colors/ylabel', 'Colors/canvas'), ('Colors/text', 'Colors/background'),
    ('Colors/bt', 'Colors/background'), ('Colors/et', 'Colors/background'),
    ('Colors/deltabt', 'Colors/background'), ('Colors/deltaet', 'Colors/background'), ('LEDColors/timer', 'LCDColors/timer'))
MIN_CONTRAST: Final[float] = 1.8


# colors in theme files are #rrggbb, #rrggbbaa or names
def to_qcolor(color:str) -> QColor:
    c = QColor(rgba_colorname2argb_colorname(color))
    return c if color != 'None' and c.isValid() else QColor('#F8F8F8') # as for a broken canvas color in updateCanvasColors()


# WCAG contrast ratio, from 1 (same) to 21 (black on white)
def contrast(color1:str, color2:str) -> float:
    def luminance(color:str) -> float:
        c = to_qcolor(color)
        r, g, b = ((v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055)**2.4) for v in (c.redF(), c.greenF(), c.blueF()))
        return 0.2126*r + 0.7152*g + 0.0722*b
    l1, l2 = sorted((luminance(color1), luminance(color2)))
    return (l2 + 0.05) / (l1 + 0.05)


def black_or_white(background:str) -> str:
    return '#ffffff' if contrast('#ffffff', background) >= contrast('#000000', background) else '#000000'


# Color to show a line in on the given background. On dark backgrounds, colors too dark to be seen are lightened.
# Only for drawing: the color set by the user or in the roast file is never replaced by it.
@functools.lru_cache(maxsize=200)
def readable_color(color:str, background:str) -> str:
    if color in {'', 'None'} or black_or_white(background) != '#ffffff' or contrast(color, background) >= 3:
        return color
    c = to_qcolor(color)
    hue, saturation, lightness, _ = c.getHslF()
    while lightness < 1 and contrast(c.name(), background) < 4.5:
        lightness = min(1., lightness + .02)
        c.setHslF(max(0., hue), min(saturation, .7), lightness)
    return c.name() + (color[7:] if color.startswith('#') and len(color) == 9 else '') # keep the transparency


# the color to keep for a line that is drawn in the given color, which is the one it had unless the user picked another
def picked_color(drawn:str, before:str, background:str) -> str:
    shown = readable_color(before, background)
    return before if shown != before and to_qcolor(drawn).rgba() == to_qcolor(shown).rgba() else drawn


# all colors of a theme file, as {'Colors/bt': '#0F3E36', .., 'events/EvalueColor/0': ..}
def read_colors(path:str) -> dict[str, str]:
    settings = QSettings(path, QSettings.Format.IniFormat)
    res:dict[str, str] = {}
    for group in COLOR_DICTS:
        value = settings.value(group)
        if isinstance(value, dict):
            res.update({f'{group}/{k}': str(v) for k, v in value.items()})
    for key in COLOR_VALUES:
        if settings.contains(key):
            res[key] = str(settings.value(key))
    for group in COLOR_LISTS:
        res.update({f'{group}/{i}': str(v) for i, v in enumerate(toStringList(settings.value(group) or []))})
    return res


def write_colors(path:str, changes:dict[str, str]) -> None:
    settings = QSettings(path, QSettings.Format.IniFormat)
    colors = {**read_colors(path), **changes}
    for group in COLOR_DICTS:
        settings.setValue(group, {k[len(group)+1:]: v for k, v in colors.items() if k.startswith(f'{group}/')})
    for key in COLOR_VALUES:
        if key in colors:
            settings.setValue(key, colors[key])
    for group in COLOR_LISTS:
        values = [v for _, v in sorted((int(k[len(group)+1:]), v) for k, v in colors.items() if k.startswith(f'{group}/'))]
        if values:
            settings.setValue(group, values)
    settings.sync()
    if settings.status() != QSettings.Status.NoError:
        raise OSError(f'cannot write {path}')


# the colors to change such that the color with the given key gets the given value and the theme stays consistent
def linked_changes(colors:dict[str, str], key:str, value:str) -> dict[str, str]:
    old = colors.get(key, '')
    followers = next((f for _, k, f in ROLES if k == key), ())
    changes = {k: value for k in followers if old and colors.get(k, '').lower() == old.lower()}
    changes[key] = value
    # keep the digits on the displays and the values on the event marks readable
    for k, v in list(changes.items()):
        if k.startswith('LCDColors/'):
            text = k.replace('LCDColors/', 'LEDColors/')
        elif k.startswith('events/EvalueColor/'):
            text = k.replace('EvalueColor', 'EvalueTextColor')
        else:
            continue
        if text not in changes and text in colors and contrast(colors[text], v) < 2.5:
            changes[text] = black_or_white(v)
    # digits set to the color of their display would vanish
    for k, v in list(changes.items()):
        background = k.replace('LEDColors/', 'LCDColors/')
        if k.startswith('LEDColors/') and k != key and contrast(v, changes.get(background, colors.get(background, '#ffffff'))) < 1.5:
            changes[k] = black_or_white(changes.get(background, colors.get(background, '#ffffff')))
    return changes


def same_colors(a:dict[str, str], b:dict[str, str]) -> bool:
    # the color of the messages is set by the app and not by the theme
    keys = {k for k in a.keys() & b.keys() if k != 'Colors/messages'}
    return bool(keys) and all(to_qcolor(a[k]) == to_qcolor(b[k]) for k in keys)


def user_themes_dir() -> str:
    path = os.path.join(getDataDirectory() or os.path.expanduser('~'), 'Themes')
    os.makedirs(path, exist_ok=True)
    return path


def theme_name(path:str) -> str:
    return os.path.splitext(os.path.basename(path))[0]


def list_themes(folder:str) -> list[str]:
    try:
        return sorted((os.path.join(folder, f) for f in os.listdir(folder) if f.endswith(THEME_EXT) and not f.startswith('.')), key=str.casefold)
    except OSError:
        return []


def themes_root() -> str:
    return os.path.join(getResourcePath(), 'Themes')


# folder and name of a built-in theme, like Artisan/Default, or None for a theme of the user
def builtin_id(path:str) -> str|None:
    folder = os.path.dirname(path)
    if os.path.realpath(os.path.dirname(folder)) != os.path.realpath(themes_root()):
        return None
    return f'{os.path.basename(folder)}/{theme_name(path)}'


def hidden_themes() -> list[str]:
    return [t for f in HIDDEN_FOLDERS for t in list_themes(os.path.join(themes_root(), f))]


# built-in themes as (name of the group, paths), our own with the default theme first
def builtin_groups() -> list[tuple[str, list[str]]]:
    root = themes_root()
    default = os.path.realpath(brand_theme_path())
    listed = {entry for _, entries in GROUPS for entry in entries}
    groups = list(GROUPS)
    groups += [(f, (f,)) for f in sorted(os.listdir(root)) if f not in listed and f not in HIDDEN_FOLDERS and os.path.isdir(os.path.join(root, f))]
    res:list[tuple[str, list[str]]] = []
    for title, entries in groups:
        themes = []
        for entry in entries:
            if '/' in entry:
                path = os.path.join(root, *entry.split('/')) + THEME_EXT
                themes += [path] if os.path.isfile(path) else []
            else:
                themes += [t for t in list_themes(os.path.join(root, entry)) if builtin_id(t) not in listed]
        themes.sort(key=lambda t: (os.path.realpath(t) != default, shown_name(t).casefold()))
        if themes:
            res.append((title, themes))
    return res


# name of a theme in the menu and in the theme window
def shown_name(path:str) -> str:
    return SHOWN_NAMES.get(builtin_id(path) or '', theme_name(path).replace('_', ' '))


# adds the groups of themes to menu Config >> Themes and returns the still empty group for the themes of the user
def fill_theme_menu(aw:'ApplicationWindow', menu:QMenu) -> QMenu|None:
    mine:QMenu|None = None
    for i, (title, themes) in enumerate(builtin_groups()):
        submenu = menu.addMenu(title)
        if submenu is not None:
            for path in themes:
                action = QAction(shown_name(path).replace('&', '&&'), submenu)
                action.setData((path, '', title)) # as in populateListMenu()
                action.triggered.connect(aw.openThemeSettings)
                submenu.addAction(action)
        if i == 0:
            mine = menu.addMenu(QApplication.translate('Menu', MY_THEMES))
    return mine


# returns an explanation if the name cannot be used
def name_problem(name:str, used:list[str]) -> str|None:
    if not name:
        return QApplication.translate('Message', 'Please type a name for the theme.')
    if name.startswith('.') or name.endswith('.') or len(name.encode('utf-8')) > 120 or any(c in '/\\:*?"<>|' or ord(c) < 32 for c in name):
        return QApplication.translate('Message', 'Please use a shorter name with only letters, numbers, spaces and dashes.')
    if name.casefold() in {u.casefold() for u in used}:
        return QApplication.translate('Message', 'There is already a theme named {0}. Please pick another name.').format(name)
    return None


# removes everything from a theme file which is not about the look
def strip_theme(path:str) -> None:
    settings = QSettings(path, QSettings.Format.IniFormat)
    for key in NOT_LOOK:
        settings.remove(key)
    settings.sync()


# applies only the look of a theme file to the main window
def apply_theme(aw:'ApplicationWindow', path:str) -> bool:
    with tempfile.TemporaryDirectory() as folder:
        look = os.path.join(folder, f'theme{THEME_EXT}')
        shutil.copyfile(path, look)
        strip_theme(look)
        res = aw.settingsLoad(look, theme=True, redraw=False)
    # the outlines of curves and texts are cached per curve, but drawn in the graph background color
    type(aw.qmc).line_path_effects.cache_clear()
    aw.updateCanvasColors(checkColors=False)
    aw.applyStandardButtonVisibility()
    aw.update_extraeventbuttons_visibility()
    for dialog in (aw.largeLCDs_dialog, aw.largeDeltaLCDs_dialog):
        if dialog is not None:
            dialog.updateStyles()
    aw.qmc.redraw(False,False,True,True,False) # as in loadThemeFile()
    return res


# keeps the menu Config >> Themes >> My Themes up to date
def update_theme_menu(aw:'ApplicationWindow', add:str|None = None, remove:str|None = None) -> None:
    settings = QSettings()
    files = [f for f in toStringList(settings.value('recentThemeList')) if f not in (add, remove)]
    if add is not None:
        files.insert(0, add)
    settings.setValue('recentThemeList', files[:aw.MaxRecentFiles])
    aw.updateRecentThemeActions()


# a small picture of a roast in the colors of a theme
def draw_preview(painter:QPainter, rect:QRectF, colors:dict[str, str]) -> None:
    def c(key:str, default:str = '#808080') -> QColor:
        return to_qcolor(colors.get(key, default))
    w, h = rect.width(), rect.height()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.fillRect(rect, c('Colors/canvas'))
    painter.translate(rect.topLeft())
    font = QFont(painter.font())
    font.setPixelSize(13)
    font.setBold(True)
    painter.setFont(font)
    painter.setPen(c('Colors/title'))
    painter.drawText(QRectF(12, 6, w - 24, 20), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, QApplication.translate('Label', 'Roast title'))
    # displays
    lcd_w = 62.
    for i, (tag, text) in enumerate((('timer', '08:42'), ('bt', '196.4'), ('et', '221.0'), ('deltabt', '9.8'))):
        box = QRectF(w - lcd_w - 10, 32 + i*34, lcd_w, 27)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(c(f'LCDColors/{tag}'))
        painter.drawRoundedRect(box, 4, 4)
        painter.setPen(c(f'LEDColors/{tag}'))
        painter.drawText(box, Qt.AlignmentFlag.AlignCenter, text)
    # graph
    graph = QRectF(34, 32, w - lcd_w - 58, h - 56)
    painter.fillRect(graph, c('Colors/background'))
    x = graph.left()
    for tag, share in (('rect1', 0.42), ('rect2', 0.33), ('rect3', 0.15), ('rect4', 0.10)):
        painter.fillRect(QRectF(x, graph.top(), graph.width()*share, 14), c(f'Colors/{tag}'))
        x += graph.width()*share
    font.setBold(False)
    font.setPixelSize(10)
    painter.setFont(font)
    for i in range(1, 4):
        y = graph.top() + 14 + (graph.height() - 14)*i/4
        painter.setPen(QPen(c('Colors/grid'), 1))
        painter.drawLine(QPointF(graph.left(), y), QPointF(graph.right(), y))
        painter.setPen(c('Colors/ylabel'))
        painter.drawText(QRectF(0, y - 7, graph.left() - 5, 14), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, str(400 - i*100))
    for i in range(4):
        painter.setPen(c('Colors/xlabel'))
        painter.drawText(QRectF(graph.left() + graph.width()*(i + 0.5)/4 - 20, graph.bottom() + 4, 40, 14), Qt.AlignmentFlag.AlignCenter, str(i*3 + 2))

    def curve(points:tuple[tuple[float, float], ...], color:QColor, width:float) -> None:
        path = QPainterPath()
        for i in range(len(points) - 1):
            (x0, y0), (x1, y1) = points[i], points[i+1]
            p0 = QPointF(graph.left() + x0*graph.width(), graph.bottom() - y0*graph.height())
            p1 = QPointF(graph.left() + x1*graph.width(), graph.bottom() - y1*graph.height())
            if i == 0:
                path.moveTo(p0)
            middle = (p0.x() + p1.x())/2
            path.cubicTo(QPointF(middle, p0.y()), QPointF(middle, p1.y()), p1)
        painter.setPen(QPen(color, width))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawPath(path)

    curve(((0, 0.05), (0.14, 0.50), (0.45, 0.36), (0.88, 0.14)), c('Colors/deltaet'), 1.2)
    curve(((0, 0.02), (0.18, 0.40), (0.50, 0.28), (0.88, 0.09)), c('Colors/deltabt'), 1.2)
    curve(((0, 0.76), (0.12, 0.60), (0.50, 0.74), (0.88, 0.83)), c('Colors/et'), 2)
    curve(((0, 0.62), (0.10, 0.24), (0.45, 0.54), (0.88, 0.72)), c('Colors/bt'), 2.2)
    painter.setPen(c('Colors/text'))
    painter.drawText(QPointF(graph.left() + graph.width()*0.73, graph.bottom() - graph.height()*0.52), 'FC 8:42')
    for i in range(4):
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(c(f'events/EvalueColor/{i}'))
        dot = QRectF(graph.left() + graph.width()*(0.12 + i*0.19), graph.bottom() - 18, 14, 14)
        painter.drawEllipse(dot)
        painter.setPen(c(f'events/EvalueTextColor/{i}', '#ffffff'))
        painter.drawText(dot, Qt.AlignmentFlag.AlignCenter, str(9 - i*2))


class ThemePreview(QWidget):
    def __init__(self, parent:QWidget) -> None:
        super().__init__(parent)
        self.colors:dict[str, str] = {}
        self.setFixedHeight(200)
        self.setMinimumWidth(400)

    @override
    def paintEvent(self, a0:object) -> None:
        painter = QPainter(self)
        draw_preview(painter, QRectF(self.rect()), self.colors)
        painter.end()


def swatch_icon(colors:list[str], ratio:float, size:QSize) -> QIcon:
    pixmap = QPixmap(size * ratio)
    pixmap.setDevicePixelRatio(ratio)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    clip = QPainterPath()
    clip.addRoundedRect(QRectF(0.5, 0.5, size.width() - 1, size.height() - 1), 4, 4)
    painter.setClipPath(clip)
    width = size.width() / len(colors)
    for i, color in enumerate(colors):
        painter.fillRect(QRectF(i*width, 0, width + 1, size.height()), to_qcolor(color))
    painter.setClipping(False)
    painter.setPen(QPen(QColor(128, 128, 128), 1))
    painter.drawPath(clip)
    painter.end()
    return QIcon(pixmap)


class ThemeDialog(ArtisanDialog):

    ICON_SIZE: Final[QSize] = QSize(56, 18)

    def __init__(self, parent:QWidget, aw:'ApplicationWindow') -> None:
        super().__init__(parent, aw)
        self.setModal(True)
        self.setWindowTitle(QApplication.translate('Form Caption', 'Color Themes'))
        self.user_dir = user_themes_dir()
        self.colors:dict[str, str] = {}     # colors of the selected theme
        self.selected:str = ''              # path of the selected theme
        self.originals:dict[str, bytes] = {} # content of the edited themes before the first edit, to be able to discard the edits
        # what the app looks like now, to be able to go back
        self.temp_dir = tempfile.TemporaryDirectory() # pylint: disable=consider-using-with
        self.start_look = os.path.join(self.temp_dir.name, f'start{THEME_EXT}')
        aw.closeEventSettings_theme(self.start_look)
        self.hidden_start:str|None = None   # the theme in use if it is no longer offered
        self.start_is_saved = True          # False if the current colors are not from any theme
        self.start_theme = self._find_start_theme()

        self.list = QListWidget()
        self.list.setIconSize(self.ICON_SIZE)
        self.list.setMinimumWidth(300)
        self.new_button = self._button(QApplication.translate('Button', 'New Theme...'), self.new_theme)
        self.rename_button = self._button(QApplication.translate('Button', 'Rename...'), self.rename_theme)
        self.delete_button = self._button(QApplication.translate('Button', 'Delete'), self.delete_theme)
        list_buttons = QHBoxLayout()
        for b in (self.new_button, self.rename_button, self.delete_button):
            list_buttons.addWidget(b)
        list_buttons.addStretch()
        left = QVBoxLayout()
        left.addWidget(self.list)
        left.addLayout(list_buttons)

        self.name_label = QLabel()
        font = QFont(self.name_label.font())
        font.setBold(True)
        self.name_label.setFont(font)
        self.name_label.setTextFormat(Qt.TextFormat.PlainText)
        self.hint_label = QLabel()
        self.hint_label.setWordWrap(True)
        self.hint_label.setMinimumHeight(self.hint_label.fontMetrics().lineSpacing()*2 + 4)
        self.hint_label.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.preview = ThemePreview(self)
        self.color_buttons:dict[str, QPushButton] = {}
        grid = QGridLayout()
        grid.setHorizontalSpacing(8)
        grid.setVerticalSpacing(5)
        rows = (len(ROLES) + 1) // 2
        for i, (title, key, _) in enumerate(ROLES):
            text = self._role_title(title)
            button = QPushButton()
            button.setFixedSize(88, 24)
            button.setAutoDefault(False)
            button.setAccessibleName(text)
            button.clicked.connect(lambda _checked=False, k=key: self.pick_color(k))
            self.color_buttons[key] = button
            grid.addWidget(QLabel(text), i % rows, (i // rows)*3)
            grid.addWidget(button, i % rows, (i // rows)*3 + 1)
        grid.setColumnMinimumWidth(2, 16)
        right = QVBoxLayout()
        right.addWidget(self.name_label)
        right.addWidget(self.preview)
        right.addWidget(self.hint_label)
        right.addLayout(grid)
        right.addStretch()

        columns = QHBoxLayout()
        columns.addLayout(left)
        columns.addSpacing(10)
        columns.addLayout(right, 1)
        layout = QVBoxLayout()
        layout.addLayout(columns)
        layout.addWidget(self.dialogbuttons)
        self.setLayout(layout)

        self.dialogbuttons.accepted.connect(self.accept)
        self.dialogbuttons.rejected.connect(self.reject)
        ok_button = self.dialogbuttons.button(QDialogButtonBox.StandardButton.Ok)
        if ok_button is not None:
            ok_button.setText(QApplication.translate('Button', 'Use Theme'))

        self.fill_list(self.start_theme)
        self.list.currentItemChanged.connect(self.selection_changed)

    def _button(self, text:str, slot:'Callable[[], None]') -> QPushButton:
        button = QPushButton(text)
        button.setStyleSheet(artisan_minor_push_button_style(self.aw.app.darkmode))
        button.setAutoDefault(False)
        button.clicked.connect(lambda _checked=False: slot())
        return button

    def _role_title(self, title:str) -> str:
        if title.startswith('%'):
            return QApplication.translate('Label', '{0} event').format(self.aw.qmc.etypes[int(title[1]) - 1])
        return QApplication.translate('Label', title)

    # own themes, including those saved elsewhere with Save Theme
    def user_themes(self) -> list[str]:
        own = list_themes(self.user_dir)
        builtin = {os.path.realpath(t) for t in [*hidden_themes(), *(t for _, ts in builtin_groups() for t in ts)]}
        others = [f for f in toStringList(QSettings().value('recentThemeList'))
            if os.path.isfile(f) and f not in own and os.path.realpath(f) not in builtin]
        return own + others

    # only themes made in this window can be changed here
    def is_editable(self, path:str) -> bool:
        return os.path.dirname(path) == self.user_dir

    def all_themes(self) -> list[str]:
        return [t for _, ts in self.groups() for t in ts]

    # own group first, followed by the themes of the user
    def groups(self) -> list[tuple[str, list[str]]]:
        res = builtin_groups()
        res.insert(1, (QApplication.translate('Label', MY_THEMES), self.user_themes()))
        return res

    def _find_start_theme(self) -> str:
        now = read_colors(self.start_look)
        matches = [t for t in [*self.all_themes(), *hidden_themes()] if same_colors(read_colors(t), now)]
        last = QSettings().value(LAST_THEME_KEY)
        if matches:
            start = str(last) if last in matches else matches[0]
            if start in hidden_themes():
                self.hidden_start = start
            return start
        self.start_is_saved = False
        return self.start_look

    def display_name(self, path:str) -> str:
        if path == self.start_look:
            return QApplication.translate('Label', 'Current colors (no name yet)')
        return shown_name(path)

    def fill_list(self, select:str) -> None:
        self.list.blockSignals(True)
        self.list.clear()
        groups = self.groups()
        if not self.start_is_saved:
            groups.insert(0, (QApplication.translate('Label', 'In use now'), [self.start_look]))
        elif self.hidden_start is not None:
            groups.insert(0, (QApplication.translate('Label', 'In use now'), [self.hidden_start]))
        for title, themes in groups:
            if not themes:
                continue
            header = QListWidgetItem(title)
            header.setFlags(Qt.ItemFlag.NoItemFlags)
            font = QFont(self.list.font())
            font.setBold(True)
            header.setFont(font)
            header.setForeground(self.palette().windowText()) # else greyed out as it cannot be selected
            self.list.addItem(header)
            for path in themes:
                item = QListWidgetItem(self.display_name(path))
                item.setData(Qt.ItemDataRole.UserRole, path)
                self._set_icon(item, read_colors(path))
                self.list.addItem(item)
                if path == select:
                    self.list.setCurrentItem(item)
        self.list.blockSignals(False)
        self.selected = select
        self.show_selected()

    def _set_icon(self, item:QListWidgetItem, colors:dict[str, str]) -> None:
        item.setIcon(swatch_icon([colors.get(f'Colors/{k}', '#808080') for k in ('canvas', 'background', 'rect2', 'et', 'bt')],
            self.devicePixelRatioF(), self.ICON_SIZE))

    def show_selected(self) -> None:
        # a theme may not set all colors, those missing keep their current value
        self.colors = {**read_colors(self.start_look), **read_colors(self.selected)}
        editable = self.is_editable(self.selected)
        self.name_label.setText(self.display_name(self.selected))
        self.preview.colors = self.colors
        self.preview.update()
        self.rename_button.setEnabled(editable)
        self.delete_button.setEnabled(editable)
        for key, button in self.color_buttons.items():
            color = to_qcolor(self.colors.get(key, '#808080')).name()
            button.setEnabled(editable)
            button.setText(color)
            button.setStyleSheet(f'QPushButton {{background-color: {color}; color: {black_or_white(color)}; border: 1px solid #80808080; border-radius: 4px;}}')
        titles = {key: self._role_title(title) for title, key, _ in ROLES}
        hard = [f'{titles[a]} / {titles[b]}' for a, b in READABLE
            if a in self.colors and b in self.colors and contrast(self.colors[a], self.colors[b]) < MIN_CONTRAST]
        if not editable:
            self.hint_label.setText(QApplication.translate('Label', 'To change colors, click New Theme. Your theme starts with the colors shown here.'))
        elif hard:
            self.hint_label.setText(QApplication.translate('Label', 'Hard to read, too similar: {0}').format(', '.join(hard[:3])))
        else:
            self.hint_label.setText(QApplication.translate('Label', 'Click a color to change it.'))

    def apply_selected(self) -> bool:
        try:
            return apply_theme(self.aw, self.selected)
        except OSError as e:
            _log.exception(e)
            return False

    @pyqtSlot(QListWidgetItem, QListWidgetItem)
    def selection_changed(self, current:QListWidgetItem|None, _previous:QListWidgetItem|None) -> None:
        if current is not None and current.data(Qt.ItemDataRole.UserRole):
            self.selected = current.data(Qt.ItemDataRole.UserRole)
            self.show_selected()
            self.apply_selected()

    # asks until the name is fine or the user cancels
    def ask_name(self, title:str, name:str, keep:str|None = None) -> str|None:
        used = [n for t in self.all_themes() if t != keep for n in (theme_name(t), shown_name(t))]
        while True:
            dialog = ArtisanInputDialog(self, self.aw, title, QApplication.translate('Label', 'Name of the theme'), name)
            dialog.setMinimumWidth(340)
            dialog.inputLine.selectAll()
            dialog.inputLine.setFocus()
            accepted = dialog.exec()
            name = dialog.text.strip()
            dialog.deleteLater()
            if not accepted:
                return None
            problem = name_problem(name, used)
            if problem is None:
                return name
            artisan_warning(self, self.aw, problem, title)

    def _failed(self, e:Exception) -> None:
        _log.exception(e)
        artisan_warning(self, self.aw, QApplication.translate('Message', 'The theme could not be saved: {0}').format(e), self.windowTitle())

    def new_theme(self) -> None:
        name = self.ask_name(QApplication.translate('Form Caption', 'New Theme'), '')
        if name is None:
            return
        path = os.path.join(self.user_dir, f'{name}{THEME_EXT}')
        try:
            # the selected theme is applied already, thus the current look is the start of the new theme
            self.aw.closeEventSettings_theme(path)
            strip_theme(path)
            if not read_colors(path):
                raise OSError(path)
        except OSError as e:
            self._failed(e)
            return
        update_theme_menu(self.aw, add=path)
        self.fill_list(path)

    def rename_theme(self) -> None:
        old = self.selected
        if not self.is_editable(old):
            return
        name = self.ask_name(QApplication.translate('Form Caption', 'Rename Theme'), theme_name(old), keep=old)
        if name is None or name == theme_name(old):
            return
        path = os.path.join(self.user_dir, f'{name}{THEME_EXT}')
        try:
            os.rename(old, path)
        except OSError as e:
            self._failed(e)
            return
        if old in self.originals:
            self.originals[path] = self.originals.pop(old)
        if QSettings().value(LAST_THEME_KEY) == old:
            QSettings().setValue(LAST_THEME_KEY, path)
        update_theme_menu(self.aw, add=path, remove=old)
        self.fill_list(path)

    def delete_theme(self) -> None:
        path = self.selected
        if not self.is_editable(path) or not artisan_question(self, self.aw,
                QApplication.translate('Message', 'This cannot be undone.'),
                QApplication.translate('Message', 'Delete the theme {0}?').format(theme_name(path)), default_cancel=True):
            return
        try:
            os.remove(path)
        except OSError as e:
            self._failed(e)
            return
        self.originals.pop(path, None)
        update_theme_menu(self.aw, remove=path)
        self.fill_list(brand_theme_path())
        self.apply_selected()

    def pick_color(self, key:str) -> None:
        menu = QMenu(self)
        for name, brand_color in BRAND_COLORS:
            entry = QAction(swatch_icon([brand_color], self.devicePixelRatioF(), QSize(16, 16)), name, menu)
            entry.setIconVisibleInMenu(True)
            entry.setData(brand_color)
            menu.addAction(entry)
        menu.addSeparator()
        other = menu.addAction(QApplication.translate('Menu', 'Other Color...'))
        button = self.color_buttons[key]
        action = menu.exec(button.mapToGlobal(button.rect().bottomLeft()))
        menu.deleteLater()
        if action is None:
            return
        if action is not other:
            self.set_color(key, action.data())
            return
        color = self.aw.colordialog(QColor(to_qcolor(self.colors.get(key, '#808080')).name()), parent=self)
        if color.isValid():
            self.set_color(key, color.name())

    # color as #rrggbb
    def set_color(self, key:str, color:str) -> None:
        path = self.selected
        if not self.is_editable(path):
            return
        # keep the transparency
        alpha = to_qcolor(self.colors.get(key, color)).alpha()
        if alpha < 255:
            c = QColor(color)
            c.setAlpha(alpha)
            color = argb_colorname2rgba_colorname(c.name(QColor.NameFormat.HexArgb))
        try:
            if path not in self.originals:
                with open(path, 'rb') as f:
                    self.originals[path] = f.read()
            write_colors(path, linked_changes(self.colors, key, color))
        except OSError as e:
            self._failed(e)
            return
        self.show_selected()
        item = self.list.currentItem()
        if item is not None:
            self._set_icon(item, self.colors)
        self.apply_selected()

    @pyqtSlot()
    @override
    def accept(self) -> None:
        if self.selected != self.start_look:
            QSettings().setValue(LAST_THEME_KEY, self.selected)
        self.aw.closeEventSettings_theme() # save right away, such that the theme survives if the app gets killed
        self.aw.sendmessage(QApplication.translate('Message', 'Loaded theme {0}').format(self.display_name(self.selected)))
        self.temp_dir.cleanup()
        super().accept()

    @pyqtSlot()
    @override
    def reject(self) -> None:
        changed = [p for p, content in self.originals.items() if self._read(p) != content]
        if changed:
            answer = artisan_confirm_save_dialog(self, self.aw,
                QApplication.translate('Message', 'Save your color changes?'),
                QApplication.translate('Message', 'You changed colors in: {0}').format(', '.join(theme_name(p) for p in changed)), True)
            if answer == QMessageBox.StandardButton.Cancel:
                return
            if answer == QMessageBox.StandardButton.Discard:
                for path in changed:
                    try:
                        with open(path, 'wb') as f:
                            f.write(self.originals[path])
                    except OSError as e:
                        self._failed(e)
        apply_theme(self.aw, self.start_look)
        self.temp_dir.cleanup()
        super().reject()

    @staticmethod
    def _read(path:str) -> bytes:
        try:
            with open(path, 'rb') as f:
                return f.read()
        except OSError:
            return b''

    # closing the window is the same as Cancel, but it has to stay open if the user cancels that
    @override
    def closeEvent(self, a0:Any) -> None:
        if a0 is not None:
            a0.ignore()
        self.reject()


def show_theme_dialog(aw:'ApplicationWindow') -> None:
    if aw.qmc.flagon: # never while connected to a roaster
        return
    ThemeDialog(aw, aw).exec()
