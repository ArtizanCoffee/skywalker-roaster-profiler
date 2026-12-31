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
import re
import sys
import time
import logging
from typing import Final, TYPE_CHECKING, override

from PyQt6.QtCore import Qt, QByteArray, QEvent, QEventLoop, QObject, QRectF, QSettings, QVersionNumber, QTranslator
from PyQt6.QtGui import QColor, QFont, QIcon, QPainter, QPalette, QPixmap
from PyQt6.QtSvg import QSvgRenderer
from PyQt6.QtWidgets import QApplication, QMessageBox, QSplashScreen

from artisanlib import __version__
from artisanlib.styles import artisan_dialog_button_style
from artisanlib.util import getResourcePath

if TYPE_CHECKING:
    from PyQt6.QtCore import QUrl
    from artisanlib.main import ApplicationWindow, Artisan

_log: Final[logging.Logger] = logging.getLogger(__name__)

BRAND_NAME: Final[str] = 'Skywalker Roaster Profiler'

# version of this app, to be raised with each release; the GitHub release needs the same number as tag, like v1.0.0
# artisanlib.__version__ stays the version of the original this app is based on, as it is stored in profiles and settings
APP_VERSION: Final[str] = '1.0.0'
RELEASES_API: Final[str] = 'https://api.github.com/repos/ArtizanCoffee/skywalker-roaster-profiler/releases/latest'
RELEASES_URL: Final[str] = 'https://github.com/ArtizanCoffee/skywalker-roaster-profiler/releases/latest'
VIEWER_NAME: Final[str] = f'{BRAND_NAME} Viewer'
ROAST_TITLE: Final[str] = 'Skywalker Roast' # stands for a roast without a name, never shown nor saved
FILE_PREFIX: Final[str] = 'skywalker'       # suggested names of settings and theme files

# brand guide colors
GREEN: Final[str] = '#0F3E36'
CARAMEL: Final[str] = '#976018'
SAND: Final[str] = '#C8BEA7'
BROWN: Final[str] = '#4E352A'
CREAM: Final[str] = '#F1E4D7'
# tints derived from the brand colors
PAPER: Final[str] = '#FBF7F2'       # light cream, behind text and curves
CANVAS: Final[str] = '#F6F5F1'      # behind panes and dialogs
CARAMEL_LIGHT: Final[str] = '#C4914D' # caramel readable on dark backgrounds

LOGO_FILE: Final[str] = 'artizan-logo.svg'
PRODUCT_LOGO_FILE: Final[str] = 'skywalker-logo.svg' # Skywalker Roaster Profiler logo in cream and gold, for dark backgrounds
PRODUCT_MARK_FILE: Final[str] = 'skywalker-mark.svg' # only the roaster of that logo
PRODUCT_NAME_FILE: Final[str] = 'skywalker-name.svg' # only the text of that logo
ICON_FILE: Final[str] = 'artizan-icon.png' # packaged apps use artizan.icns and artizan.ico
THEME_FILE: Final[str] = 'Skywalker Roaster Profiler.athm'
PREVIOUS_THEME_FILE: Final[str] = 'Artizan Cream.athm' # the default theme until the look changed
NEW_THEME_APPLIED_KEY: Final[str] = 'ArtizanLightThemeApplied'
THEME_APPLIED_KEY: Final[str] = 'ArtizanRoastThemeApplied' # kept from the first name, such that the theme is not applied again


# folders of includes/Machines listed in menu Config >> Machine; all others stay in the source but are hidden (None lists all)
VISIBLE_MACHINES: Final[tuple[str, ...]|None] = ('Skywalker',)

# accounts, inventory, schedule and synchronization of the original project's online service artisan.plus
# False switches all of them off: no sign-in, no connection, no links; see service_enabled in plus/config.py
ORIGINAL_ACCOUNTS: Final[bool] = False

# original sponsor and donation boxes on the dashboard
SHOW_SPONSOR_AND_DONATION: Final[bool] = False

BRAND_URL: Final[str] = 'https://artizancoffee.com' # opened by a click on the logo in the left menu

# buttons of the QUICK LINKS box on the dashboard; the box is hidden while there are none
# a target is a web address or a file in the includes folder, a list of targets shows a menu to pick from
QUICK_LINKS: Final[tuple[tuple[str, str|tuple[tuple[str, str], ...]], ...]] = ()

# sections of the left menu besides those of the menu bar: title, icon, and the entries with their targets as above
_STORE: Final[str] = f'{BRAND_URL}/products'
SIDEBAR_LINKS: Final[tuple[tuple[str, str, tuple[tuple[str, str], ...]], ...]] = (
    ('Manuals', 'file-02-stroke-rounded-dark.svg', (
        ('Skywalker V1', 'Manuals/Skywalker_V1.pdf'),
        ('Skywalker V2 Cyber Roaster', 'Manuals/Skywalker_V2_Cyber_Roaster.pdf'),
        ('Skywalker Cubean', 'Manuals/Skywalker_Cubean.pdf'),
        ('Skywalker Cubean Plus', 'Manuals/Skywalker_Cubean_Plus.pdf'),
    )),
    ('Parts', 'artizan-parts.svg', (
        ('V1 Circuit Board A', f'{_STORE}/skywalker-circuit-board-a'),
        ('V1 Drum Motor', f'{_STORE}/skywalker-v1-drum-motor'),
        ('V1 and V2 Heating Element', f'{_STORE}/skywalker-v1-and-v2-heating-element'),
        ('V2 Drum Motor', f'{_STORE}/skywalker-v2-drum-motor'),
        ('Cubean Circuit Board A', f'{_STORE}/skywalker-cubean-circuit-board-a'),
        ('Control Panel', f'{_STORE}/skywalker-control-panel'),
        ('Replacement Bearing', f'{_STORE}/skywalker-coffee-roaster-replacement-bearing'),
        ('All Parts in Our Store', f'{BRAND_URL}/collections/parts-burrs'),
    )),
)

# shown on the splash screen; the full notices are in the About window
BASED_ON: Final[str] = 'Based on Artisan Roaster Scope'

# shown in the About window
MODIFIED_SINCE: Final[str] = 'December 31, 2026'
ABOUT_NOTICE: Final[str] = (
    'Based on <a href="https://github.com/artisan-roaster-scope/artisan" style="color: white">Artisan Roaster Scope</a>'
    f' {__version__}<br>'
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


# monochrome icon in the macOS menu bar, colored icon on all other platforms
def brand_tray_icon() -> QIcon:
    if sys.platform.startswith('darwin'):
        icon = QIcon(os.path.join(getResourcePath(), 'Icons', PRODUCT_MARK_FILE))
        icon.setIsMask(True)
        return icon
    return brand_icon()


# texts naming the original project's online service or file formats keep the name artisan
_KEEP_ARTISAN: Final[re.Pattern[str]] = re.compile(
    r'artisan (platform|account)|[Aa]rtisan (profile|format|CSV|JSON|settings file)|keep artisan going|SUPPORT ARTISAN')
# matches the app name, but not web addresses like docs.artisan.tools
_APP_NAME: Final[re.Pattern[str]] = re.compile(r'(?<![.\w])artisan(viewer)?(?!\.\w)', re.IGNORECASE)


# the original calls the app "scope" in its messages, which are matched exactly to not touch any other text
_SCOPE_MESSAGES: Final[dict[str, str]] = {
    'Scope has been reset': 'Roast has been reset',
    'Scope monitoring...': 'Monitoring...',
    'Scope stopped': 'Monitoring stopped',
    'Scope recording...': 'Recording...',
    'Scope recording stopped': 'Recording stopped'}


# also for roasts saved with the default title of an earlier version or of Artisan
def is_unnamed(title:str) -> bool:
    return title.strip() in {'', ROAST_TITLE, 'Roaster Scope'}


# the name to show for a roast: its title, otherwise the first line of its beans, otherwise nothing
def roast_name(title:str, beans:str|None = '') -> str:
    if not is_unnamed(title):
        return title
    return next((line.strip()[:60] for line in (beans or '').splitlines() if line.strip()), '')


# returns source without the word scope, or None if there is nothing to change
def _without_scope(source:str) -> str|None:
    if source.endswith(': Scope is not recording'): # one message per roast event, like CHARGE or DROP
        return source.replace('Scope is not recording', 'Not recording')
    if 'when the scope is sampling' in source: # autosave help
        return source.replace('when the scope is sampling', 'while the roast is being recorded')
    return _SCOPE_MESSAGES.get(source)


# returns the text to show for source, or None if the regular translation (which might be empty) is to be used
def brand_text(source:str, translation:str|None) -> str|None:
    if source == 'Roaster Scope':
        return ROAST_TITLE
    if not translation and (text := _without_scope(source)) is not None:
        return text
    if 'artisan' not in source.lower() or _KEEP_ARTISAN.search(source):
        return None
    text = translation or source
    if source in {'artisan-settings', 'artisan-theme'}:
        return _APP_NAME.sub(FILE_PREFIX, text)
    if 'Artisan Command' in source or 'Serial/Artisan/' in source:
        return _APP_NAME.sub('App', text)
    return _APP_NAME.sub(lambda m: VIEWER_NAME if m.group(1) else BRAND_NAME, text)


# puts the brand name into the texts of the app in all languages, such that the original source texts can stay unchanged
class BrandTranslator(QTranslator):
    @override
    def translate(self, context:str|None, sourceText:str|None, disambiguation:str|None = None, n:int = -1) -> str|None: # type:ignore[override,unused-ignore]
        # an unknown text comes back empty and has to be returned as None, otherwise it would show up as an empty text
        translation = super().translate(context, sourceText, disambiguation, n) or None
        if sourceText is None:
            return translation
        return brand_text(sourceText, translation) or translation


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
        palette.setColor(role.Window, QColor(CANVAS))
        palette.setColor(role.Base, QColor('#FFFFFF'))
        palette.setColor(role.AlternateBase, QColor(CANVAS))
        palette.setColor(role.Accent, QColor(GREEN))
        palette.setColor(role.Highlight, QColor(GREEN))
        palette.setColor(role.HighlightedText, QColor(CREAM))
        palette.setColor(role.Link, QColor(CARAMEL))
    app.setPalette(palette)


# True if the colors in use are still those of the previous default theme
def uses_previous_theme(aw:'ApplicationWindow') -> bool:
    path = os.path.join(getResourcePath(), 'Themes', 'Artizan', PREVIOUS_THEME_FILE)
    colors = QSettings(path, QSettings.Format.IniFormat).value('Colors')
    return isinstance(colors, dict) and all(aw.qmc.palette.get(k, '').lower() == str(v).lower() for k, v in colors.items() if k != 'messages')


# macOS shows plain message boxes as native alerts, which ignore the app colors and take the blue accent of the system
def style_message_box(mbox:QMessageBox, dark:bool) -> None:
    mbox.setOption(QMessageBox.Option.DontUseNativeDialog)
    accent = QColor(GREEN)
    hover, pressed = (accent.lighter(115), accent.darker(110)) if dark else (accent.darker(115), accent.darker(125))
    mbox.setStyleSheet(
        artisan_dialog_button_style(dark, accent.name(), hover.name(), pressed.name())
        + 'QLabel#qt_msgbox_label { font-weight: bold; }')


# returns the text shown by Help >> Check for Updates
def update_status() -> str:
    try:
        import requests
        r = requests.get(RELEASES_API, timeout=(2,4))
        if r.status_code == 404: # GitHub answers this as long as no release is published
            return 'There are no updates yet.'
        r.raise_for_status()
        match = re.search(r'\d+(\.\d+)*', r.json()['tag_name'])
        if match is None:
            raise ValueError('no version number in the tag of the latest release')
        latest = QVersionNumber.fromString(match.group(0))[0].normalized()
        current = QVersionNumber.fromString(APP_VERSION)[0].normalized()
        if latest > current:
            return (f'{QApplication.translate('About', 'A new release is available.')}<br>'
                f'<a href="{RELEASES_URL}">{QApplication.translate('About', 'Download Release')} {match.group(0)}</a>')
        if latest == current:
            return QApplication.translate('About', 'You are using the latest release.')
        return f'Your version, {APP_VERSION}, is newer than the latest release.'
    except Exception as e: # pylint: disable=broad-except
        _log.error('update check failed: %s', e)
        return QApplication.translate('About', 'There was a problem retrieving the latest version information.  Please check your Internet connection, try again later, or check manually.')


# loads the brand theme on the first start only, such that a theme selected later by the user is kept
def apply_brand_theme_once(aw:'ApplicationWindow') -> None:
    settings = QSettings()
    if settings.contains(NEW_THEME_APPLIED_KEY):
        return
    if settings.contains(THEME_APPLIED_KEY) and not uses_previous_theme(aw):
        settings.setValue(NEW_THEME_APPLIED_KEY, True) # the user selected another theme
        return
    if aw.settingsLoad(brand_theme_path(), theme=True, redraw=False):
        aw.closeEventSettings_theme() # save right away, such that the theme survives if the app gets killed
        settings.setValue(THEME_APPLIED_KEY, True)
        settings.setValue(NEW_THEME_APPLIED_KEY, True)
    else:
        _log.error('failed to load the brand theme')


class BrandSplashScreen(QSplashScreen):

    WIDTH: Final[int] = 560
    HEIGHT: Final[int] = 460
    PRODUCT_LOGO_WIDTH: Final[int] = 280
    PRODUCT_LOGO_TOP: Final[int] = 46
    BY_CENTER: Final[int] = 284 # vertical center of the line "by Artizan"
    BY_LOGO_WIDTH: Final[int] = 120
    LOGO_WIDTH: Final[int] = 340 # also the width of the progress bar
    MIN_VISIBLE: Final[float] = 10 # seconds the splash screen stays up at least

    def __init__(self, app:'Artisan') -> None:
        self._progress:float = 0
        self.loading:bool = True # the main window stays hidden until this is False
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
            painter = QPainter(pixmap)
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            product = QSvgRenderer(os.path.join(getResourcePath(), 'Icons', PRODUCT_LOGO_FILE))
            if product.isValid():
                height = self.PRODUCT_LOGO_WIDTH * product.viewBoxF().height() / product.viewBoxF().width()
                product.render(painter, QRectF((self.WIDTH - self.PRODUCT_LOGO_WIDTH) / 2, self.PRODUCT_LOGO_TOP, self.PRODUCT_LOGO_WIDTH, height))
            # below it "by" and the Artizan logo; the brand guide asks for the cream logo on the green background
            logo = QSvgRenderer(brand_logo_svg(CREAM))
            if logo.isValid():
                font = QFont(painter.font())
                font.setPixelSize(14)
                painter.setFont(font)
                painter.setPen(QColor(SAND))
                by_width = painter.fontMetrics().horizontalAdvance('by')
                logo_height = self.BY_LOGO_WIDTH * logo.viewBoxF().height() / logo.viewBoxF().width()
                x = (self.WIDTH - (by_width + 12 + self.BY_LOGO_WIDTH)) / 2
                painter.drawText(QRectF(x, self.BY_CENTER - 12, by_width + 2, 24), Qt.AlignmentFlag.AlignVCenter, 'by')
                x += by_width + 12
                logo.render(painter, QRectF(x, self.BY_CENTER - logo_height / 2, self.BY_LOGO_WIDTH, logo_height))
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
        painter.drawText(QRectF(0, 398, self.WIDTH, 22), Qt.AlignmentFlag.AlignCenter, f'Version {APP_VERSION}')
        painter.drawText(QRectF(0, 422, self.WIDTH, 22), Qt.AlignmentFlag.AlignCenter, BASED_ON)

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
        self.loading = False
        aw.show()
        self.finish(aw)
        for url in self._opened_urls:
            self._app.open_url(url)
        self._opened_urls = []
