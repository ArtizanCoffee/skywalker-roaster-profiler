#
# ABOUT
# Skywalker Roaster Profiler branding by Artizan Coffee Roasters: colors, loading splash screen and first-start theme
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

# To rebrand: replace includes/Icons/artizan-logo.svg and edit the colors below.
# The graph colors live in includes/Themes/Artizan/Skywalker Roaster Profiler.athm

import os
import time
import logging
from typing import Final, TYPE_CHECKING, override

from PyQt6.QtCore import Qt, QByteArray, QEvent, QEventLoop, QObject, QRectF, QSettings
from PyQt6.QtGui import QColor, QFont, QIcon, QPainter, QPalette, QPixmap
from PyQt6.QtSvg import QSvgRenderer
from PyQt6.QtWidgets import QApplication, QSplashScreen

from artisanlib.util import getResourcePath

if TYPE_CHECKING:
    from PyQt6.QtCore import QUrl
    from artisanlib.main import ApplicationWindow, Artisan

_log: Final[logging.Logger] = logging.getLogger(__name__)

BRAND_NAME: Final[str] = 'Skywalker Roaster Profiler'

# brand guide colors
GREEN: Final[str] = '#0F3E36'
CARAMEL: Final[str] = '#976018'
SAND: Final[str] = '#C8BEA7'
BROWN: Final[str] = '#4E352A'
CREAM: Final[str] = '#F1E4D7'
# tints derived from the brand colors
PAPER: Final[str] = '#FBF7F2'       # light cream, behind text and curves
CARAMEL_LIGHT: Final[str] = '#C4914D' # caramel readable on dark backgrounds

LOGO_FILE: Final[str] = 'artizan-logo.svg'
HAND_FILE: Final[str] = 'artizan-hand.svg'
ICON_FILE: Final[str] = 'artizan-icon.png' # packaged apps use artizan.icns and artizan.ico
THEME_FILE: Final[str] = 'Skywalker Roaster Profiler.athm'
THEME_APPLIED_KEY: Final[str] = 'ArtizanRoastThemeApplied' # kept from the first name, such that the theme is not applied again


# original sponsor and donation boxes on the dashboard
SHOW_SPONSOR_AND_DONATION: Final[bool] = False

# shown on the splash screen; the full notices are in the About window
BASED_ON: Final[str] = 'Based on Artisan Roaster Scope'

# shown in the About window
MODIFIED_SINCE: Final[str] = 'December 31, 2026'
ABOUT_NOTICE: Final[str] = (
    'Based on <a href="https://github.com/artisan-roaster-scope/artisan" style="color: white">Artisan Roaster Scope</a><br>'
    'Copyright © 2010-2026 the artisan team and all contributors<br><br>'
    f'This is a modified version, changed by Artizan Coffee Roasters since {MODIFIED_SINCE}.<br>'
    'It is not affiliated with or endorsed by the artisan project.<br>'
    'It comes with absolutely no warranty.<br>'
    '<a href="https://github.com/ArtizanCoffee/skywalker-roaster-profiler" style="color: white">Source code of this version</a>')


def brand_logo_svg(color:str) -> QByteArray:
    with open(os.path.join(getResourcePath(), 'Icons', LOGO_FILE), encoding='utf-8') as f:
        return QByteArray(f.read().replace(GREEN, color).encode('utf-8'))


def brand_icon() -> QIcon:
    return QIcon(os.path.join(getResourcePath(), 'Icons', ICON_FILE))


def brand_theme_path() -> str:
    return os.path.join(getResourcePath(), 'Themes', 'Artizan', THEME_FILE)


# colors of menus, dialogs, tables and input fields; the main window is colored by the theme
def apply_brand_palette(app:QApplication, dark:bool) -> None:
    # start from an empty palette, such that all roles not set here keep following the system
    palette = QPalette()
    role = QPalette.ColorRole
    if dark:
        palette.setColor(role.Accent, QColor(CARAMEL_LIGHT))
        palette.setColor(role.Highlight, QColor(CARAMEL))
        palette.setColor(role.HighlightedText, QColor(CREAM))
        palette.setColor(role.Link, QColor(CARAMEL_LIGHT))
    else:
        palette.setColor(role.Window, QColor(CREAM))
        palette.setColor(role.Base, QColor(PAPER))
        palette.setColor(role.AlternateBase, QColor(CREAM))
        palette.setColor(role.Accent, QColor(GREEN))
        palette.setColor(role.Highlight, QColor(GREEN))
        palette.setColor(role.HighlightedText, QColor(CREAM))
        palette.setColor(role.Link, QColor(CARAMEL))
    app.setPalette(palette)


# loads the brand theme on the first start only, such that a theme selected later by the user is kept
def apply_brand_theme_once(aw:'ApplicationWindow') -> None:
    settings = QSettings()
    if settings.contains(THEME_APPLIED_KEY):
        return
    if aw.settingsLoad(brand_theme_path(), theme=True, redraw=False):
        aw.closeEventSettings_theme() # save right away, such that the theme survives if the app gets killed
        settings.setValue(THEME_APPLIED_KEY, True)
    else:
        _log.error('failed to load the brand theme')


class BrandSplashScreen(QSplashScreen):

    WIDTH: Final[int] = 560
    HEIGHT: Final[int] = 460
    HAND_HEIGHT: Final[int] = 130
    LOGO_WIDTH: Final[int] = 340
    MIN_VISIBLE: Final[float] = 10 # seconds the splash screen stays up at least

    def __init__(self, app:'Artisan') -> None:
        self._progress:float = 0
        self._app = app
        self._opened_urls:list[QUrl] = []
        self._shown_at:float = time.monotonic()
        super().__init__(self._render_background(app.devicePixelRatio()))
        # without this macOS hides the splash screen whenever another app, like the Terminal it was started from, is in front
        self.setAttribute(Qt.WidgetAttribute.WA_MacAlwaysShowToolWindow)
        # the splash screen processes events before the main window exists, thus files opened meanwhile are kept for later
        app.installEventFilter(self)

    def _render_background(self, ratio:float) -> QPixmap:
        pixmap = QPixmap(round(self.WIDTH * ratio), round(self.HEIGHT * ratio))
        pixmap.setDevicePixelRatio(ratio)
        pixmap.fill(QColor(GREEN))
        try:
            # the brand guide asks for the cream logo on the green background
            renderer = QSvgRenderer(brand_logo_svg(CREAM))
            size = renderer.defaultSize()
            if renderer.isValid() and size.width() > 0:
                logo_height = self.LOGO_WIDTH * size.height() / size.width()
                painter = QPainter(pixmap)
                painter.setRenderHint(QPainter.RenderHint.Antialiasing)
                renderer.render(painter, QRectF((self.WIDTH - self.LOGO_WIDTH) / 2, 248 - logo_height / 2, self.LOGO_WIDTH, logo_height))
                hand = QSvgRenderer(os.path.join(getResourcePath(), 'Icons', HAND_FILE))
                if hand.isValid():
                    hand_width = self.HAND_HEIGHT * hand.viewBoxF().width() / hand.viewBoxF().height()
                    hand.render(painter, QRectF((self.WIDTH - hand_width) / 2, 36, hand_width, self.HAND_HEIGHT))
                painter.end()
        except Exception as e: # pylint: disable=broad-except
            _log.exception(e) # a missing logo must not prevent the app from starting
        return pixmap

    @override
    def drawContents(self, painter:QPainter|None) -> None:
        if painter is None:
            return
        font = QFont(painter.font())
        font.setPixelSize(16)
        painter.setFont(font)
        painter.setPen(QColor(CREAM))
        painter.drawText(QRectF(0, 342, self.WIDTH, 26), Qt.AlignmentFlag.AlignCenter, f'Loading {BRAND_NAME}…')
        bar = QRectF((self.WIDTH - self.LOGO_WIDTH) / 2, 384, self.LOGO_WIDTH, 4)
        painter.fillRect(bar, QColor(255, 255, 255, 40))
        # the bar fills evenly over the time the splash screen is up, but never ahead of the loading
        elapsed = (time.monotonic() - self._shown_at) / self.MIN_VISIBLE
        bar.setWidth(bar.width() * max(0., min(1., elapsed, self._progress)))
        painter.fillRect(bar, QColor(CARAMEL_LIGHT))
        font.setPixelSize(13)
        painter.setFont(font)
        painter.setPen(QColor(SAND))
        painter.drawText(QRectF(0, 412, self.WIDTH, 22), Qt.AlignmentFlag.AlignCenter, BASED_ON)

    @override
    def mousePressEvent(self, a0:object) -> None:
        pass # do not hide on click

    @override
    def eventFilter(self, a0:QObject|None, a1:QEvent|None) -> bool:
        if a0 is self._app and a1 is not None and a1.type() == QEvent.Type.FileOpen:
            self._opened_urls.append(a1.url()) # type:ignore[attr-defined]
            return True
        return super().eventFilter(a0, a1)

    def progress(self, fraction:float) -> None:
        self._progress = max(0., min(1., fraction))
        self.repaint()
        QApplication.processEvents(QEventLoop.ProcessEventsFlag.ExcludeUserInputEvents)

    def start(self) -> None:
        self.show()
        self.raise_() # on macOS this also brings the app to the front
        # the time counts from the moment the splash screen is really on the screen
        window = self.windowHandle()
        give_up = time.monotonic() + 2
        while window is not None and not window.isExposed() and time.monotonic() < give_up:
            self.progress(0)
            time.sleep(0.03)
        self._shown_at = time.monotonic()
        self.progress(0.1)

    def close_for(self, aw:'ApplicationWindow') -> None:
        self.progress(1)
        while time.monotonic() - self._shown_at < self.MIN_VISIBLE:
            self.progress(1)
            time.sleep(0.03)
        self._app.removeEventFilter(self)
        aw.show()
        self.finish(aw)
        for url in self._opened_urls:
            self._app.open_url(url)
        self._opened_urls = []
