#
# ABOUT
# Browser inside the main window, which shows the manuals and the pages of the store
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

# The browser is the third page of the stack holding the graph and the home screen. Thus the buttons, sliders and number displays next to
# and below the graph stay in view, and a running recording just continues. Everything that brings up the graph or the home screen, like
# the start of a recording, closes the browser as well.
#
# The page itself is drawn by PyQt6-WebEngine, an extra package, which is loaded with the first page shown. Without that package
# files and web pages open in the programs the system uses for them.
#
# Passwords and card numbers are never typed into the app: the checkout and account pages of the store open in the normal browser, where the
# address can be checked and saved cards are available. The normal browser does not know the cart of this one, thus it gets a link which
# fills the cart again.

import os
import json
import logging
from typing import Final, TYPE_CHECKING, override

from PyQt6.QtCore import QEvent, QObject, QStandardPaths, Qt, QUrl, QUrlQuery, pyqtSlot
from PyQt6.QtGui import QDesktopServices, QFont, QIcon, QKeyEvent
from PyQt6.QtWidgets import QApplication, QFrame, QHBoxLayout, QLabel, QPushButton, QSizePolicy, QVBoxLayout, QWidget

from artisanlib.artizan_look import artisan_minor_push_button_style, dashboard_icon_path, tones
from artisanlib.util import getResourcePath, open_link

if TYPE_CHECKING:
    from PyQt6.QtWebEngineCore import QWebEngineDownloadRequest, QWebEngineNewWindowRequest
    from artisanlib.main import ApplicationWindow

_log: Final[logging.Logger] = logging.getLogger(__name__)

# Websites shown inside the app, by host name. All others open in the normal browser of the system.
IN_APP_SITES: Final[tuple[str, ...]] = ('artizancoffee.com', 'www.artizancoffee.com')
# pages of those websites which open in the normal browser nevertheless; those of the first list with the content of the cart
CHECKOUT_PATHS: Final[tuple[str, ...]] = ('/checkout', '/checkouts')
CHECKOUT_HOSTS: Final[tuple[str, ...]] = ('shop.app', 'checkout.shopify.com') # the store might forward to those
ACCOUNT_PATHS: Final[tuple[str, ...]] = ('/account', '/customer_authentication')

PDF_VIEW: Final[str] = 'navpanes=0&view=FitH' # full width, without the page previews at the side

READ_CART: Final[str] = """(() => { try {
    const r = new XMLHttpRequest(); r.open('GET', '/cart.js', false); r.send(); return r.responseText;
} catch (e) { return ''; } })()"""

# "Buy it now" and the like skip the cart, whose content is all that can be handed over to the normal browser
HIDE_EXPRESS_CHECKOUT: Final[str] = """(() => {
    const s = document.createElement('style');
    s.textContent = '.shopify-payment-button, .additional-checkout-buttons, .cart__dynamic-checkout-buttons, shopify-accelerated-checkout, shopify-accelerated-checkout-cart {display: none !important}';
    document.documentElement.appendChild(s);
})()"""


def target_url(target:str) -> QUrl:
    if target.startswith(('http://', 'https://')):
        return QUrl(target)
    return QUrl.fromLocalFile(os.path.realpath(os.path.join(getResourcePath(), target)))


def has_path(url:QUrl, paths:tuple[str, ...]) -> bool:
    return any(url.path() == p or url.path().startswith(f'{p}/') for p in paths)


# pages of listed websites are shown only if encrypted
def opens_in_app(url:QUrl) -> bool:
    return url.isLocalFile() or (url.scheme() == 'https' and url.host() in IN_APP_SITES and not has_path(url, CHECKOUT_PATHS + ACCOUNT_PATHS))


def is_checkout(url:QUrl) -> bool:
    return url.host() in CHECKOUT_HOSTS or (url.host() in IN_APP_SITES and has_path(url, CHECKOUT_PATHS))


# The address of the checkout filled with the given cart, as sent by the store; the original address if there is nothing in the cart.
def checkout_url(url:QUrl, cart:object, store:str = IN_APP_SITES[0]) -> QUrl:
    try:
        content = json.loads(str(cart))
        items = ','.join(f"{int(item['variant_id'])}:{int(item['quantity'])}" for item in content['items'])
        if items:
            result = QUrl(f'https://{store}/cart/{items}')
            codes = ','.join(str(c['code']) for c in content.get('discount_codes', []) if c.get('applicable'))
            if codes:
                query = QUrlQuery()
                query.addQueryItem('discount', codes)
                result.setQuery(query)
            return result
    except (ValueError, KeyError, TypeError, AttributeError):
        pass
    return url


class Browser(QWidget):

    # raises an ImportError if PyQt6-WebEngine is not installed
    def __init__(self, aw:'ApplicationWindow') -> None:
        from PyQt6.QtWebEngineCore import QWebEnginePage, QWebEngineProfile, QWebEngineScript, QWebEngineSettings
        from PyQt6.QtWebEngineWidgets import QWebEngineView

        class Page(QWebEnginePage):
            # what leaves the pages shown inside the app, be it by a link, a button or a redirect, opens in the normal browser
            @override
            def acceptNavigationRequest(self, url:QUrl, type:QWebEnginePage.NavigationType, isMainFrame:bool) -> bool: # pylint: disable=redefined-builtin
                if isMainFrame and url.scheme() not in {'about', 'data', 'blob', 'chrome-error'} and not opens_in_app(url):
                    if is_checkout(url) and self.url().host() in IN_APP_SITES:
                        self.runJavaScript(READ_CART, lambda cart: open_outside(checkout_url(url, cart)))
                    else:
                        open_outside(url)
                    return False
                return super().acceptNavigationRequest(url, type, isMainFrame)

        super().__init__(aw.stack)
        self.aw = aw
        self.url = QUrl()
        self.first_page = False     # loading a page picked from the menu
        self.from_dashboard = False # the home screen was shown before

        self.header = QFrame(self)
        self.header.setObjectName('browser_header')
        self.back_button = QPushButton(QApplication.translate('Button', 'Back'), self.header)
        self.close_button = QPushButton(QApplication.translate('Button', 'Close'), self.header)
        self.close_button.setToolTip(QApplication.translate('Tooltip', 'Back to where you were'))
        self.close_button.clicked.connect(self.close_page)
        self.title = QLabel(self.header)
        self.title.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred) # long titles are cut
        font = QFont(QApplication.font())
        font.setPixelSize(16)
        font.setWeight(QFont.Weight.DemiBold)
        self.title.setFont(font)
        self.outside_button = QPushButton(self.header)
        self.outside_button.clicked.connect(self.open_page_outside)
        for button in (self.back_button, self.close_button, self.outside_button):
            button.setFocusPolicy(Qt.FocusPolicy.NoFocus) # keys have to reach the main window, as they mark events while roasting
            button.setCursor(Qt.CursorShape.PointingHandCursor)
        header_layout = QHBoxLayout(self.header)
        header_layout.setContentsMargins(14, 8, 8, 8)
        header_layout.addWidget(self.back_button)
        header_layout.addWidget(self.title, 1)
        header_layout.addWidget(self.outside_button)
        header_layout.addWidget(self.close_button)

        self.profile = QWebEngineProfile(self) # keeps nothing on disk
        self.profile.downloadRequested.connect(self.download)
        self.view = QWebEngineView(self)
        self.page = Page(self.profile, self.view)
        settings = self.page.settings()
        if settings is not None:
            settings.setAttribute(QWebEngineSettings.WebAttribute.PluginsEnabled, True) # needed by the PDF viewer
            settings.setAttribute(QWebEngineSettings.WebAttribute.PdfViewerEnabled, True)
            settings.setAttribute(QWebEngineSettings.WebAttribute.FocusOnNavigationEnabled, False)
        self.page.newWindowRequested.connect(self.new_window)
        self.page.printRequested.connect(self.open_page_outside) # the PDF program of the system has a print dialog
        self.page.loadFinished.connect(self.loaded)
        self.page.titleChanged.connect(self.title_changed)
        self.view.setPage(self.page)
        self.back_button.clicked.connect(self.view.back)
        self.view.urlChanged.connect(self.update_back_button)
        script = QWebEngineScript()
        script.setInjectionPoint(QWebEngineScript.InjectionPoint.DocumentReady)
        script.setSourceCode(HIDE_EXPRESS_CHECKOUT)
        scripts = self.page.scripts()
        if scripts is not None:
            scripts.insert(script)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self.header)
        layout.addWidget(self.view, 1)

        aw.main_widget.installEventFilter(self) # gets a new style sheet with every change of the colors
        self.update_colors()
        aw.stack.addWidget(self)

    def update_colors(self) -> None:
        dark = self.aw.dark_canvas_p()
        t = tones(dark)
        self.header.setStyleSheet(f"""
            QFrame#browser_header {{ background-color: {t.card}; border: 0px; border-bottom: 1px solid {t.line}; }}
            QLabel {{ color: {t.ink}; background-color: transparent; }}""")
        for button in (self.back_button, self.close_button, self.outside_button):
            button.setStyleSheet(artisan_minor_push_button_style(dark))
        self.close_button.setIcon(QIcon(dashboard_icon_path('cancel-01-stroke-rounded-white.svg')))

    @override
    def eventFilter(self, a0:QObject|None, a1:QEvent|None) -> bool:
        if a1 is not None:
            if a0 is self.aw.main_widget:
                if a1.type() == QEvent.Type.StyleChange:
                    self.update_colors()
            elif self.aw.qmc.flagon and isinstance(a0, QWidget) and not a0.inputMethodQuery(Qt.InputMethodQuery.ImEnabled):
                # while connected to a roaster the keys belong to the main window, even after a click into the page, unless a text field is active
                if a1.type() == QEvent.Type.ShortcutOverride:
                    a1.ignore()
                    return True
                if a1.type() == QEvent.Type.KeyPress and isinstance(a1, QKeyEvent):
                    self.aw.keyPressEvent(a1)
                    return True
            elif self.url.isLocalFile() and a1.type() == QEvent.Type.KeyPress and isinstance(a1, QKeyEvent) and a1.key() == Qt.Key.Key_Escape:
                self.close_page() # websites use this key themselves
                return True
        return super().eventFilter(a0, a1)

    @pyqtSlot(bool)
    def loaded(self, _:bool = False) -> None:
        if self.first_page: # do not go back to what was opened from the menu before
            self.first_page = False
            history = self.page.history()
            if history is not None:
                history.clear()
        self.update_back_button()
        # the widget receiving the keys is created with the first page
        proxy = self.view.focusProxy()
        if proxy is not None:
            proxy.installEventFilter(self)

    def show_page(self, title:str, url:QUrl) -> None:
        self.title.setText(title)
        self.outside_button.setText(QApplication.translate('Button', 'Open in PDF App') if url.isLocalFile() else
            QApplication.translate('Button', 'Open in Browser'))
        self.url = url
        self.back_button.setVisible(not url.isLocalFile())
        if url != self.view.url().adjusted(QUrl.UrlFormattingOption.RemoveFragment): # else keep the place in the manual
            self.first_page = True
            page = QUrl(url)
            if url.isLocalFile():
                page.setFragment(PDF_VIEW)
            self.view.load(page)
        if self.aw.stack.currentWidget() is not self:
            self.from_dashboard = self.aw.dashboard.dashboard_active()
            self.aw.stack.setCurrentWidget(self)
            self.aw.update_tool_icons()
            self.aw.ntb.update_tools()
            self.aw.dashboard.disable_graph_tools()

    @pyqtSlot()
    @pyqtSlot(QUrl)
    def update_back_button(self, _:QUrl|None = None) -> None:
        history = self.page.history()
        self.back_button.setEnabled(history is not None and history.canGoBack())

    @pyqtSlot(str)
    def title_changed(self, title:str) -> None:
        if title and not self.url.isLocalFile() and '://' not in title and not title.startswith(self.url.host()):
            self.title.setText(title)

    @pyqtSlot()
    @pyqtSlot(bool)
    def close_page(self, _:bool = False) -> None:
        if self.from_dashboard and not self.aw.qmc.flagstart:
            self.aw.dashboard.show_dashboard()
        else:
            self.aw.dashboard.hide_dashboard()
        self.aw.main_widget.setFocus()

    @pyqtSlot()
    @pyqtSlot(bool)
    def open_page_outside(self, _:bool = False) -> None:
        url = self.view.url()
        open_outside(url if opens_in_app(url) and not self.url.isLocalFile() else self.url)

    def new_window(self, request:'QWebEngineNewWindowRequest') -> None:
        url = request.requestedUrl()
        if opens_in_app(url) and not url.isLocalFile():
            self.view.load(url)
        else:
            open_outside(url)

    def download(self, request:'QWebEngineDownloadRequest') -> None:
        folder = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DownloadLocation)
        if folder:
            request.setDownloadDirectory(folder)
        request.accept()
        self.aw.sendmessage(f'{request.downloadFileName()} > {request.downloadDirectory()}')


def open_outside(url:QUrl) -> None:
    if url.isLocalFile():
        QDesktopServices.openUrl(url)
    elif url.scheme() in {'http', 'https', 'mailto'}: # nothing else a page might ask for
        open_link(url.toString())


# target: a web address or a file in the includes folder
def open_target(aw:'ApplicationWindow', title:str, target:str) -> None:
    url = target_url(target)
    if opens_in_app(url):
        try:
            browser = aw.stack.findChild(Browser) or Browser(aw)
            browser.show_page(title, url)
            return
        except ImportError:
            _log.info('PyQt6-WebEngine is not installed')
        except Exception as e: # pylint: disable=broad-except
            _log.exception(e)
    open_outside(url)
