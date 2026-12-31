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

# Besides the links defined in artizan_brand.py, the sidebar holds no menu entries of its own. It mirrors the menu bar at the top, thus entries added there by updates of the
# original project, and those shown or hidden by the UI mode, show up here without any further change.

import os
import re
import logging
from collections.abc import Callable
from typing import Final, TYPE_CHECKING, override

from PyQt6.QtCore import QByteArray, QEvent, QObject, QPoint, QRectF, QSettings, QSize, Qt, QTimer, QUrl, pyqtSlot
from PyQt6.QtGui import QAction, QColor, QDesktopServices, QFont, QPainter, QPen, QPixmap
from PyQt6.QtSvg import QSvgRenderer
from PyQt6.QtWidgets import QApplication, QHBoxLayout, QLabel, QMenu, QPushButton, QScrollArea, QSizePolicy, QToolBar, QVBoxLayout, QWidget, QWidgetAction

from artisanlib.artizan_browser import open_target
from artisanlib.artizan_brand import BRAND_NAME, BRAND_URL, CARAMEL_LIGHT, CREAM, GREEN, PRODUCT_NAME_FILE, SIDEBAR_LINKS
from artisanlib.util import getResourcePath, rgba_colorname2argb_colorname

import plus.config
import plus.connection
import plus.controller

if TYPE_CHECKING:
    from PyQt6.QtGui import QPaintEvent
    from artisanlib.main import ApplicationWindow, VMToolbar

_log: Final[logging.Logger] = logging.getLogger(__name__)

COLLAPSED_KEY: Final[str] = 'ArtizanSidebarCollapsed'

# look of the sidebar; the background color follows the theme, see sidebar_background()
TEXT_COLOR: Final[str] = CREAM
FULL_WIDTH: Final[int] = 240
STRIP_WIDTH: Final[int] = 60      # collapsed
MARGIN: Final[int] = 8            # around the rows
ROW_SPACING: Final[int] = 2
LOGO_WIDTH: Final[int] = 146     # the height follows
LOGO_LEFT: Final[int] = 12       # aligned with the icons of the rows
TOGGLE_WIDTH: Final[int] = 36     # next to the logo
HEADER_MARGIN: Final[int] = 22    # above and below the logo
ROW_RADIUS: Final[int] = 7        # corners of highlighted rows
ROW_HEIGHT: Final[int] = 36       # rows with an icon
ENTRY_HEIGHT: Final[int] = 29     # entries of an open menu
ROW_FONT_SIZE: Final[int] = 14    # in pixels
ENTRY_FONT_SIZE: Final[int] = 13
ICON_SIZE: Final[int] = 20
BADGE_SIZE: Final[int] = 28       # round badge with the initials of the signed in user
ICON_LEFT: Final[int] = 12
TEXT_LEFT: Final[int] = 42
# opacity of the text, and of the text color as background of highlighted rows
ROW_OPACITY: Final[float] = .84
ENTRY_OPACITY: Final[float] = .74
DISABLED_OPACITY: Final[float] = .35
HOVER_OPACITY: Final[float] = .08
CURRENT_OPACITY: Final[float] = .15
PRESSED_OPACITY: Final[float] = .20

TOGGLE_SVG: Final[str] = ('<svg xmlns="http://www.w3.org/2000/svg" fill="none" stroke="currentColor" stroke-width="1.5" viewBox="0 0 24 24">'
    '<rect x="3" y="4" width="18" height="16" rx="3"/><path d="M9 4v16"/></svg>')

# (attribute of the main window holding the menu, icon, shown at the bottom)
# menus of the menu bar not listed here are not shown; the Edit menu acts on the focused text field only
MENUS: Final[tuple[tuple[str, str, bool], ...]] = (
    ('fileMenu', 'folder-01-stroke-rounded-dark.svg', False),
    ('RoastMenu', 'artizan-roaster.svg', False),
    ('ToolkitMenu', 'ruler-dimension-line-stroke-rounded-dark.svg', False),
    ('viewMenu', 'layout-dashboard-stroke-rounded.svg', False),
    ('ConfMenu', 'setting-07-stroke-rounded-dark.svg', True),
    ('helpMenu', 'help-square-stroke-rounded-dark.svg', True))


SIGN_IN: Final[str] = 'Sign in to unlock features'
COMING_SOON: Final[str] = 'Accounts are coming soon.'
ACCOUNT_ICON: Final[str] = 'user-circle-stroke-rounded-dark.svg'


# up to two letters for the badge, taken from a name or an email address
def initials(name:str) -> str:
    words = [w for w in re.split(r'[\W_]+', name.partition('@')[0]) if w]
    return ''.join(w[0] for w in (words if len(words) < 2 else (words[0], words[-1]))).upper()


def plain_text(text:str) -> str:
    return re.sub(r'&(.)', r'\1', text)


def load_icon(name:str) -> str:
    with open(os.path.join(getResourcePath(), 'Icons', name), encoding='utf-8') as f:
        return f.read()


def render_svg(svg:bytes|QByteArray, size:QSize, ratio:float) -> QPixmap:
    pixmap = QPixmap(size * ratio)
    pixmap.setDevicePixelRatio(ratio)
    pixmap.fill(Qt.GlobalColor.transparent)
    renderer = QSvgRenderer(QByteArray(svg))
    if renderer.isValid():
        painter = QPainter(pixmap)
        renderer.render(painter, QRectF(0, 0, size.width(), size.height()))
        painter.end()
    return pixmap


def render_icon(svg:str, color:str, size:int, ratio:float) -> QPixmap:
    colored = re.sub(r'#[0-9a-fA-F]{3,8}\b|currentColor', color, svg)
    if 'fill=' not in colored and 'fill:' not in colored:
        colored = colored.replace('<svg ', f'<svg fill="{color}" ', 1)
    return render_svg(colored.encode('utf-8'), QSize(size, size), ratio)


# background color of the sidebar matching the colors of the main window
def sidebar_background(canvas:str, title:str) -> QColor:
    title_color = QColor(rgba_colorname2argb_colorname(title))
    if title_color.isValid() and title_color.lightnessF() < .35:
        return title_color
    canvas_color = QColor(rgba_colorname2argb_colorname(canvas))
    if canvas_color.isValid() and canvas_color.lightnessF() < .35:
        # tell the sidebar apart from the dark window
        return canvas_color.lighter(140) if canvas_color.lightnessF() > .05 else QColor('#1F1F1F')
    return QColor('#2B2B2B')


class SidebarRow(QPushButton):

    # rows without an icon are the entries of an open menu
    def __init__(self, text:str, parent:QWidget, icon:str|None = None) -> None:
        super().__init__(text, parent)
        self.icon_svg = icon
        self.current = False   # highlighted
        self.compact = False   # icon only
        self.badge = ''        # letters shown in a round badge instead of the icon
        self.trailing = ''     # one of '', 'open', 'closed', 'submenu', 'checked'
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus) # keys have to reach the main window, as they mark events while roasting
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        self.setFixedHeight(ROW_HEIGHT if icon is not None else ENTRY_HEIGHT)

    @override
    def paintEvent(self, a0:'QPaintEvent|None') -> None:
        del a0
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        color = QColor(TEXT_COLOR)
        if not self.isEnabled():
            color.setAlphaF(DISABLED_OPACITY)
        elif not (self.current or self.underMouse()):
            color.setAlphaF(ROW_OPACITY if self.icon_svg is not None else ENTRY_OPACITY)
        highlight = QColor(color)
        highlight.setAlphaF(PRESSED_OPACITY if self.isDown() else CURRENT_OPACITY if self.current else HOVER_OPACITY)
        if self.isEnabled() and (self.current or self.underMouse()):
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(highlight)
            painter.drawRoundedRect(QRectF(self.rect()), ROW_RADIUS, ROW_RADIUS)
        if self.badge:
            self._paint_badge(painter)
        elif self.icon_svg is not None:
            pixmap = render_icon(self.icon_svg, color.name(), ICON_SIZE, self.devicePixelRatioF())
            left = (self.width() - ICON_SIZE) // 2 if self.compact else ICON_LEFT
            painter.setOpacity(color.alphaF())
            painter.drawPixmap(QPoint(left, (self.height() - ICON_SIZE) // 2), pixmap)
            painter.setOpacity(1)
        if not self.compact:
            font = QFont(self.font())
            font.setPixelSize(ROW_FONT_SIZE if self.icon_svg is not None else ENTRY_FONT_SIZE)
            if self.current:
                font.setWeight(QFont.Weight.DemiBold)
            painter.setFont(font)
            painter.setPen(color)
            text_width = self.width() - TEXT_LEFT - (24 if self.trailing else 6)
            painter.drawText(QRectF(TEXT_LEFT, 0, text_width, self.height()), Qt.AlignmentFlag.AlignVCenter | Qt.TextFlag.TextSingleLine | Qt.TextFlag.TextHideMnemonic,
                painter.fontMetrics().elidedText(self.text(), Qt.TextElideMode.ElideRight, text_width))
            self._paint_trailing(painter, color)
        painter.end()

    def _paint_badge(self, painter:QPainter) -> None:
        center = self.width() / 2 if self.compact else ICON_LEFT + ICON_SIZE / 2
        circle = QRectF(center - BADGE_SIZE / 2, (self.height() - BADGE_SIZE) / 2, BADGE_SIZE, BADGE_SIZE)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(CARAMEL_LIGHT))
        painter.drawEllipse(circle)
        font = QFont(self.font())
        font.setPixelSize(12)
        font.setWeight(QFont.Weight.Bold)
        painter.setFont(font)
        painter.setPen(QColor(GREEN))
        painter.drawText(circle, Qt.AlignmentFlag.AlignCenter, self.badge)

    def _paint_trailing(self, painter:QPainter, color:QColor) -> None:
        shapes:dict[str, list[tuple[float, float]]] = {
            'open': [(-4, -2), (0, 2), (4, -2)],
            'closed': [(-2, -4), (2, 0), (-2, 4)],
            'submenu': [(-2, -4), (2, 0), (-2, 4)],
            'checked': [(-4, 0), (-1, 3), (5, -4)]}
        if self.trailing in shapes:
            pen = QPen(color, 1.5)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            painter.setPen(pen)
            x, y = self.width() - 14, self.height() / 2
            points = shapes[self.trailing]
            for (x1, y1), (x2, y2) in zip(points, points[1:], strict=False):
                painter.drawLine(round(x + x1), round(y + y1), round(x + x2), round(y + y2))


class SidebarBody(QWidget):

    def __init__(self, parent:QWidget) -> None:
        super().__init__(parent)
        self.background = QColor()

    # the palette is not reliable here, as style sheets of the tool bar and the main window replace it
    @override
    def paintEvent(self, a0:'QPaintEvent|None') -> None:
        del a0
        painter = QPainter(self)
        painter.fillRect(self.rect(), self.background)
        painter.end()

    # a tool bar hides widgets it has not enough space for, thus ask only for what is always available
    @override
    def sizeHint(self) -> QSize:
        return QSize(self.width(), 100)

    @override
    def minimumSizeHint(self) -> QSize:
        return self.sizeHint()


# A tool bar leaves the central widget, on which the keyboard control of the original project depends, as it is. A dock widget would
# do so as well, but gets stacked with the dock of the sliders, or overlaps it, as the original project sets negative dock margins.
class Sidebar(QToolBar):

    def __init__(self, aw:'ApplicationWindow') -> None:
        super().__init__(aw)
        self.aw = aw
        self.setObjectName('ArtizanSidebar') # needed by QMainWindow.saveState()
        self.setMovable(False)
        self.setFloatable(False)
        self.setAllowedAreas(Qt.ToolBarArea.LeftToolBarArea)
        self.setStyleSheet('QToolBar {border:0px; margin:0px; padding:0px; spacing:0px;}')
        self.setContentsMargins(0, 0, 0, 0)
        tool_bar_layout = self.layout()
        if tool_bar_layout is not None:
            tool_bar_layout.setContentsMargins(0, 0, 0, 0)
            tool_bar_layout.setSpacing(0)
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.PreventContextMenu)
        toggle_view_action = self.toggleViewAction()
        if toggle_view_action is not None:
            toggle_view_action.setVisible(False)

        self.window_min_width:int = aw.minimumWidth()
        self.collapsed:bool = QSettings().value(COLLAPSED_KEY, False, type=bool)
        self.open_menu:str|None = None    # name of the menu showing its entries
        self.open_row:QWidget|None = None # and the row with its title
        self.watched_menus:list[QMenu] = []

        self.body = SidebarBody(self)
        self.body.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Expanding)
        self.body.setObjectName('SidebarBody')
        layout = QVBoxLayout(self.body)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self.header = QWidget(self.body)
        self.header_layout = QHBoxLayout(self.header)
        self.header_layout.setContentsMargins(MARGIN, HEADER_MARGIN, MARGIN, HEADER_MARGIN)
        self.header_layout.setSpacing(0)
        self.toggle_row = SidebarRow('', self.header, TOGGLE_SVG)
        self.toggle_row.compact = True
        self.toggle_row.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self.toggle_row.clicked.connect(self.toggle)
        self.logo = LogoLabel(self.header)
        self.header_layout.addWidget(self.logo, 1)
        self.header_layout.addWidget(self.toggle_row, 0, Qt.AlignmentFlag.AlignTop)
        layout.addWidget(self.header)

        self.scroll_area = QScrollArea(self.body)
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setFrameShape(QScrollArea.Shape.NoFrame)
        self.scroll_area.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        viewport = self.scroll_area.viewport()
        if viewport is not None:
            viewport.setAutoFillBackground(False)
        layout.addWidget(self.scroll_area)

        # below the menus, always in view
        self.account_row = SidebarRow('', self.body, load_icon(ACCOUNT_ICON))
        self.account_row.clicked.connect(self.account_clicked)
        account_layout = QVBoxLayout()
        account_layout.setContentsMargins(MARGIN, 0, MARGIN, MARGIN + 2)
        account_layout.addWidget(self.account_row)
        layout.addLayout(account_layout)
        self.addWidget(self.body)

        self.link_menus:list[tuple[str, QMenu]] = [(icon, self.create_link_menu(title, links)) for title, icon, links in SIDEBAR_LINKS]

        # several changes in a row, as on switching the UI mode, lead to one update
        self.rebuild_timer = QTimer(self)
        self.rebuild_timer.setSingleShot(True)
        self.rebuild_timer.setInterval(0)
        self.rebuild_timer.timeout.connect(self.rebuild)

        aw.addToolBar(Qt.ToolBarArea.LeftToolBarArea, self)
        aw.stack.currentChanged.connect(self.schedule_rebuild)
        aw.main_widget.installEventFilter(self) # gets a new style sheet with every change of the colors
        menu_bar = aw.menuBar()
        if menu_bar is not None:
            menu_bar.installEventFilter(self)

        self.update_colors()
        self.apply_width()
        self.rebuild()
        update_account(aw, aw.ntb)

    def create_link_menu(self, title:str, links:tuple[tuple[str, str], ...]) -> QMenu:
        menu = QMenu(QApplication.translate('Menu', title), self)
        for text, target in links:
            action = QAction(QApplication.translate('Menu', text), menu)
            action.triggered.connect(lambda _=False, n=text, t=target: open_target(self.aw, n, t))
            menu.addAction(action)
        return menu

    # follow the menu bar, its menus, and the colors of the main window
    @override
    def eventFilter(self, a0:QObject|None, a1:QEvent|None) -> bool:
        if a1 is not None:
            if a0 is self.aw.main_widget:
                if a1.type() == QEvent.Type.StyleChange:
                    self.update_colors()
            elif a1.type() in {QEvent.Type.ActionAdded, QEvent.Type.ActionRemoved, QEvent.Type.ActionChanged}:
                self.schedule_rebuild()
        return super().eventFilter(a0, a1)

    @pyqtSlot()
    @pyqtSlot(int)
    def schedule_rebuild(self, _:int = 0) -> None:
        self.rebuild_timer.start()

    def update_colors(self) -> None:
        background = sidebar_background(self.aw.qmc.palette['canvas'], self.aw.qmc.palette['title'])
        if background == self.body.background:
            return
        text = QColor(TEXT_COLOR)
        self.body.background = background
        self.body.update()
        handle = QColor(text)
        handle.setAlphaF(.3)
        scroll_bar = self.scroll_area.verticalScrollBar()
        if scroll_bar is not None:
            scroll_bar.setStyleSheet(
                'QScrollBar:vertical {background:transparent; width:6px; margin:0px;}'
                f'QScrollBar::handle:vertical {{background:{handle.name(QColor.NameFormat.HexArgb)}; border-radius:3px; min-height:24px;}}'
                'QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {height:0px;}'
                'QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {background:transparent;}')

    # the window grows with the sidebar, such that the space of the original window stays available next to it
    def apply_width(self) -> None:
        width = STRIP_WIDTH if self.collapsed else FULL_WIDTH
        self.body.setFixedWidth(width)
        self.setFixedWidth(width)
        min_width = self.window_min_width + width
        screen = self.aw.screen()
        if screen is not None:
            min_width = max(self.window_min_width, min(min_width, screen.availableGeometry().width()))
        self.aw.setMinimumWidth(min_width)
        self.logo.setVisible(not self.collapsed)
        self.toggle_row.setFixedWidth(STRIP_WIDTH - 2*MARGIN if self.collapsed else TOGGLE_WIDTH)
        self.toggle_row.setToolTip(QApplication.translate('Tooltip', 'Show the menu names') if self.collapsed else
            QApplication.translate('Tooltip', 'Hide the menu names'))
        self.account_row.compact = self.collapsed

    @pyqtSlot()
    @pyqtSlot(bool)
    def toggle(self, _:bool = False) -> None:
        self.collapsed = not self.collapsed
        QSettings().setValue(COLLAPSED_KEY, self.collapsed)
        self.apply_width()
        self.rebuild()
        qmc = self.aw.qmc
        # the statistics below the graph depend on its width, see ApplicationWindow.resizeEvent()
        if not qmc.flagon and qmc.statssummary and len(qmc.timex) > 3 and not self.aw.dashboard.dashboard_active():
            self.aw.redrawTimer.start(500)

    @pyqtSlot()
    def rebuild(self) -> None:
        scroll_bar = self.scroll_area.verticalScrollBar()
        position = scroll_bar.value() if scroll_bar is not None else 0
        for watched in self.watched_menus:
            try:
                watched.removeEventFilter(self)
            except RuntimeError: # the menu was deleted on switching the UI mode
                pass
        self.watched_menus = []

        content = QWidget()
        layout = QVBoxLayout(content)
        layout.setContentsMargins(MARGIN, 0, MARGIN, MARGIN)
        layout.setSpacing(ROW_SPACING)

        dashboard_active = self.aw.dashboard.dashboard_active()
        self.add_row(layout, QApplication.translate('Toolbar', 'Home'), 'home.svg', self.show_home, current=dashboard_active)
        self.add_row(layout, QApplication.translate('Menu', 'Graph'), 'graph.svg', self.show_graph, current=self.aw.stack.currentIndex() == 0)

        menu_bar = self.aw.menuBar()
        shown = menu_bar.actions() if menu_bar is not None else []
        open_row:QWidget|None = None
        at_bottom = False
        sections:list[tuple[str, str, bool, QMenu]] = []
        for name, icon, bottom in MENUS:
            menu:QMenu|None = getattr(self.aw, name, None)
            if menu is not None and menu.menuAction() in shown:
                sections.append((name, icon, bottom, menu))
        links = [(m.title(), icon, False, m) for icon, m in self.link_menus]
        sections = [s for s in sections if not s[2]] + links + [s for s in sections if s[2]]
        for name, icon, bottom, menu in sections:
            if bottom and not at_bottom:
                layout.addStretch(1)
                layout.addSpacing(12)
                at_bottom = True
            menu.installEventFilter(self)
            self.watched_menus.append(menu)
            is_open = not self.collapsed and self.open_menu == name
            row = self.add_row(layout, plain_text(menu.title()), icon, None, trailing='open' if is_open else 'closed')
            row.clicked.connect(lambda _=False, n=name, m=menu, r=row: self.menu_clicked(n, m, r))
            if is_open:
                open_row = row
                self.add_entries(layout, menu)
        if not at_bottom:
            layout.addStretch(1)

        self.scroll_area.setWidget(content) # deletes the previous content
        content.setAutoFillBackground(False) # set by the scroll area, but would hide the background of the sidebar
        if scroll_bar is not None:
            layout.activate()
            scroll_bar.setValue(position)
        self.open_row = open_row

    # brings all entries of the open menu into view, or its first ones if there are too many
    @pyqtSlot()
    def scroll_to_open_menu(self) -> None:
        content = self.scroll_area.widget()
        scroll_bar = self.scroll_area.verticalScrollBar()
        viewport = self.scroll_area.viewport()
        if self.open_row is None or content is None or scroll_bar is None or viewport is None:
            return
        rows = [r for r in content.findChildren(SidebarRow) if r.icon_svg is None]
        top = self.open_row.y()
        bottom = max((r.geometry().bottom() for r in rows), default=top) + MARGIN
        if bottom > scroll_bar.value() + viewport.height():
            scroll_bar.setValue(min(top, bottom - viewport.height()))
        elif top < scroll_bar.value():
            scroll_bar.setValue(top)

    def add_row(self, layout:QVBoxLayout, text:str, icon:str, clicked:Callable[[], None]|None, *, current:bool = False, trailing:str = '') -> SidebarRow:
        row = SidebarRow(text, self.body, load_icon(icon))
        row.current = current
        row.trailing = trailing
        row.compact = self.collapsed
        if self.collapsed:
            row.setToolTip(text)
        if clicked is not None:
            row.clicked.connect(clicked)
        layout.addWidget(row)
        return row

    def add_entries(self, layout:QVBoxLayout, menu:QMenu) -> None:
        separator = False
        any_added = False
        for action in menu.actions():
            if action.isSeparator():
                separator = any_added
                continue
            if not action.isVisible():
                continue
            if separator:
                layout.addSpacing(7)
                separator = False
            any_added = True
            row = SidebarRow(plain_text(action.text()), self.body)
            row.setEnabled(action.isEnabled())
            shortcut = action.shortcut().toString(action.shortcut().SequenceFormat.NativeText)
            row.setToolTip(f'{row.text()}  {shortcut}'.rstrip())
            submenu = action.menu()
            if submenu is not None:
                row.trailing = 'submenu'
                row.clicked.connect(lambda _=False, m=submenu, r=row: self.pop_up(m, r))
            else:
                if action.isCheckable() and action.isChecked():
                    row.trailing = 'checked'
                row.clicked.connect(lambda _=False, a=action: self.trigger(a))
            layout.addWidget(row)
        layout.addSpacing(4)

    def menu_clicked(self, name:str, menu:QMenu, row:SidebarRow) -> None:
        if self.collapsed:
            self.pop_up(menu, row)
        else:
            self.open_menu = None if self.open_menu == name else name
            QTimer.singleShot(0, self.open_menu_changed) # not from within the click, as this deletes the row

    @pyqtSlot()
    def open_menu_changed(self) -> None:
        self.rebuild()
        QTimer.singleShot(0, self.scroll_to_open_menu) # after the layout is done

    # Shows the entries of the menu next to the row. The menu itself might be in use by the native menu bar, thus a copy is shown.
    def pop_up(self, menu:QMenu, row:SidebarRow) -> None:
        copy = QMenu(self)
        copy.addActions(menu.actions())
        copy.aboutToHide.connect(copy.deleteLater)
        copy.popup(row.mapToGlobal(QPoint(row.width() + 4, 0)))

    # tooltip: tells what the account button of the tool bar does in the current state
    def update_account(self, tooltip:str) -> None:
        if not plus.config.service_enabled:
            self.account_row.setText(SIGN_IN)
            self.account_row.setToolTip(COMING_SOON)
            return
        account = self.aw.plus_account
        name = '' if account is None else (plus.connection.getNickname() or account)
        self.account_row.setText(name or SIGN_IN)
        self.account_row.badge = initials(name)
        self.account_row.setToolTip(tooltip if account is None else account)
        self.account_row.update()

    @pyqtSlot()
    @pyqtSlot(bool)
    def account_clicked(self, _:bool = False) -> None:
        toolbar = self.aw.ntb
        account = self.aw.plus_account if plus.config.service_enabled else COMING_SOON
        if account is None:
            QTimer.singleShot(0, toolbar.plus)
            return
        menu = QMenu(self)
        title = QLabel(account)
        title.setContentsMargins(12, 6, 12, 6)
        title_action = QWidgetAction(menu)
        title_action.setDefaultWidget(title)
        menu.addAction(title_action)
        if plus.config.service_enabled:
            self.add_account_entries(menu)
        menu.aboutToHide.connect(menu.deleteLater)
        # above the row, or next to the strip
        row = self.account_row
        menu.popup(row.mapToGlobal(QPoint(row.width() + 4, row.height() - menu.sizeHint().height()) if self.collapsed else
            QPoint(0, -menu.sizeHint().height() - 4)))

    def add_account_entries(self, menu:QMenu) -> None:
        toolbar = self.aw.ntb
        menu.addSeparator()
        if not plus.controller.is_connected():
            menu.addAction('Reconnect', self.reconnect)
        elif not plus.controller.is_synced() and not self.aw.qmc.flagon:
            menu.addAction(QApplication.translate('Tooltip', 'Upload to the artisan platform'), toolbar.plus)
        if self.aw.plus_paidUntil is not None:
            menu.addAction(QApplication.translate('Tooltip', 'Subscription'), toolbar.subscription)
        menu.addAction('Sign Out', self.sign_out)

    @staticmethod
    def reconnect() -> None:
        plus.controller.connect(clear_on_failure=False, interactive=False)

    # asks for confirmation; the saved password is removed as well, such that nobody else gets in on a shared computer
    @staticmethod
    def sign_out() -> None:
        plus.controller.disconnect(remove_credentials=True, stop_queue=True, interactive=True, keepON=False)

    # the entry might open a dialog or change the menus, thus the click has to be completed first
    @staticmethod
    def trigger(action:QAction) -> None:
        QTimer.singleShot(0, action.trigger)

    @pyqtSlot()
    def show_home(self) -> None:
        self.aw.dashboard.show_dashboard()

    @pyqtSlot()
    def show_graph(self) -> None:
        self.aw.dashboard.hide_dashboard()


# shows the name of the app and opens the website
class LogoLabel(QPushButton):

    def __init__(self, parent:QWidget) -> None:
        super().__init__(parent)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        self.setAccessibleName(BRAND_NAME)
        self.setToolTip(BRAND_URL.removeprefix('https://'))
        self.clicked.connect(self.open_website)
        self.svg = load_icon(PRODUCT_NAME_FILE).encode('utf-8')
        size = QSvgRenderer(self.svg).defaultSize()
        self.logo_size = QSize(LOGO_WIDTH, round(LOGO_WIDTH * size.height() / max(1, size.width())))
        self.setFixedHeight(self.logo_size.height())

    @pyqtSlot()
    @pyqtSlot(bool)
    def open_website(self, _:bool = False) -> None:
        QDesktopServices.openUrl(QUrl(BRAND_URL))

    @override
    def paintEvent(self, a0:'QPaintEvent|None') -> None:
        del a0
        painter = QPainter(self)
        painter.drawPixmap(QPoint(LOGO_LEFT, 0), render_svg(self.svg, self.logo_size, self.devicePixelRatioF()))
        painter.end()


# Called on each change of the sign-in state, and with each new tool bar. The account button of the sidebar replaces the first two buttons
# of the tool bar and the separator behind them, which stay in use if there is no sidebar.
def update_account(aw:'ApplicationWindow', toolbar:'VMToolbar') -> None:
    sidebar = aw.findChild(Sidebar)
    if sidebar is not None:
        actions = toolbar.actions()
        for action in actions[:3]:
            action.setVisible(False)
        sidebar.update_account(actions[0].toolTip() if actions else '')


def add_sidebar(aw:'ApplicationWindow') -> None:
    try:
        Sidebar(aw)
    except Exception as e: # pylint: disable=broad-except
        _log.exception(e) # the menu at the top is still there
