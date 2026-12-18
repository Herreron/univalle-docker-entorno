"""
Vistas de servicios web embebidos con QWebEngineView (MVC).
Barra de navegación en 2 filas cuando hay múltiples presets para que ningún botón se aplaste.
"""

from __future__ import annotations

import webbrowser

from PySide6.QtCore import QUrl, Qt
from PySide6.QtWebEngineCore import QWebEngineSettings
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)


class EmbeddedWebTab(QWidget):
    """Pestaña con navegador Chromium (QtWebEngine) integrado y barra legible de navegación."""

    def __init__(
        self,
        default_url: str,
        presets: list[tuple[str, str]] | None = None,
        eager_load: bool = False,
    ) -> None:
        super().__init__()
        self._default_url = default_url
        self._loaded_once = False

        root = QVBoxLayout(self)
        root.setContentsMargins(8, 8, 8, 8)
        root.setSpacing(6)

        # Fila 1: Navegación + barra URL amplia + zoom
        nav_bar = QHBoxLayout()
        nav_bar.setSpacing(6)

        btn_back = QPushButton("◀")
        btn_back.setFixedWidth(32)
        btn_fwd = QPushButton("▶")
        btn_fwd.setFixedWidth(32)
        btn_reload = QPushButton("↻ Recargar")
        btn_home = QPushButton("🏠 Inicio")

        self.url_bar = QLineEdit(default_url)
        self.url_bar.returnPressed.connect(self._on_url_entered)

        btn_zoom_out = QPushButton("A-")
        btn_zoom_out.setFixedWidth(36)
        btn_zoom_in = QPushButton("A+")
        btn_zoom_in.setFixedWidth(36)
        btn_ext = QPushButton("↗")
        btn_ext.setFixedWidth(34)
        btn_ext.setToolTip("Abrir URL actual en navegador externo")

        nav_bar.addWidget(btn_back)
        nav_bar.addWidget(btn_fwd)
        nav_bar.addWidget(btn_reload)
        nav_bar.addWidget(btn_home)
        nav_bar.addWidget(self.url_bar, 1)
        nav_bar.addWidget(btn_zoom_out)
        nav_bar.addWidget(btn_zoom_in)
        nav_bar.addWidget(btn_ext)
        root.addLayout(nav_bar)

        # Fila 2 (solo si hay presets de servicios): botones cómodos sin aplastarse
        if presets and len(presets) > 1:
            presets_bar = QHBoxLayout()
            presets_bar.setSpacing(8)
            for label, target_url in presets:
                p_btn = QPushButton(label)
                p_btn.setProperty("variant", "primary")
                p_btn.setCursor(Qt.CursorShape.PointingHandCursor)
                p_btn.clicked.connect(lambda _c=False, u=target_url: self.navigate_to(u))
                presets_bar.addWidget(p_btn)
            presets_bar.addStretch(1)
            root.addLayout(presets_bar)

        # Motor WebEngine embebido
        self.webview = QWebEngineView()
        settings = self.webview.settings()
        settings.setAttribute(QWebEngineSettings.WebAttribute.LocalStorageEnabled, True)
        settings.setAttribute(QWebEngineSettings.WebAttribute.JavascriptCanAccessClipboard, True)
        self.webview.urlChanged.connect(lambda qurl: self.url_bar.setText(qurl.toString()))
        root.addWidget(self.webview, 1)

        btn_back.clicked.connect(self.webview.back)
        btn_fwd.clicked.connect(self.webview.forward)
        btn_reload.clicked.connect(self.webview.reload)
        btn_home.clicked.connect(lambda: self.navigate_to(self._default_url))
        btn_zoom_out.clicked.connect(
            lambda: self.webview.setZoomFactor(max(0.5, self.webview.zoomFactor() - 0.1))
        )
        btn_zoom_in.clicked.connect(
            lambda: self.webview.setZoomFactor(min(2.0, self.webview.zoomFactor() + 0.1))
        )
        btn_ext.clicked.connect(
            lambda: webbrowser.open(self.url_bar.text().strip() or self._default_url)
        )

        if eager_load:
            self.ensure_loaded()

    def ensure_loaded(self) -> None:
        if not self._loaded_once:
            self._loaded_once = True
            self.webview.setUrl(QUrl(self._default_url))

    def navigate_to(self, url: str) -> None:
        self._loaded_once = True
        self.url_bar.setText(url)
        self.webview.setUrl(QUrl(url))

    def _on_url_entered(self) -> None:
        raw = self.url_bar.text().strip()
        if not raw:
            return
        if not raw.startswith(("http://", "https://")):
            raw = "http://" + raw
        self.navigate_to(raw)
