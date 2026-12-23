"""Application stylesheet (dark)."""

BG = "#0e1016"
PANEL = "#151821"
CARD = "#1b1f2b"
CARD_HI = "#232838"
BORDER = "#2a3042"
TEXT = "#e6e8ef"
MUTED = "#8b90a5"
ACCENT = "#7c5cff"
ACCENT_HI = "#9479ff"
GREEN = "#22c55e"
RED = "#ef4444"
AMBER = "#f59e0b"

STATUS_COLORS = {"live": GREEN, "connecting": AMBER, "error": RED, "stopped": "#4b5163"}

STYLE = f"""
* {{ font-family: 'Segoe UI', 'Vazirmatn', sans-serif; font-size: 13px; color: {TEXT}; }}
QMainWindow, QDialog {{ background: {BG}; }}
QWidget#sidebar {{ background: {PANEL}; border-right: 1px solid {BORDER}; }}
QWidget#chatPane {{ background: {BG}; }}
QLabel#brand {{ font-size: 20px; font-weight: 700; color: {TEXT}; }}
QLabel#brandSub {{ color: {MUTED}; font-size: 11px; }}
QLabel#h2 {{ font-size: 14px; font-weight: 600; }}
QLabel#muted, QLabel[muted="true"] {{ color: {MUTED}; font-size: 12px; }}
QLabel#pill {{ background: {CARD_HI}; border: 1px solid {BORDER}; border-radius: 9px;
               padding: 2px 8px; font-size: 11px; color: {MUTED}; }}
QLabel#pillWarn {{ background: rgba(245,158,11,0.15); border: 1px solid {AMBER}; border-radius: 9px;
                   padding: 2px 8px; font-size: 11px; color: {AMBER}; }}
QLabel#pillOk {{ background: rgba(34,197,94,0.12); border: 1px solid {GREEN}; border-radius: 9px;
                 padding: 2px 8px; font-size: 11px; color: {GREEN}; }}
QLabel#keyChip {{ background: {CARD_HI}; border: 1px solid {BORDER}; border-bottom: 2px solid #3a4158;
                  border-radius: 6px; padding: 1px 7px; font-family: 'Consolas'; font-size: 12px; }}
QLabel#wordChip {{ font-weight: 600; font-size: 14px; }}
QLabel:disabled, QLabel#wordChip:disabled {{ color: #565c70; }}
QLabel#keyChip:disabled {{ color: #565c70; background: {CARD}; }}

QFrame#card {{ background: {CARD}; border: 1px solid {BORDER}; border-radius: 12px; }}
QFrame#groupHead {{ background: {CARD_HI}; border: 1px solid {BORDER}; border-radius: 10px; }}
QFrame#groupHead[active="true"] {{ border-color: {ACCENT}; }}
QCheckBox#groupCheck {{ font-weight: 700; font-size: 14px; }}
QFrame#row {{ background: {CARD}; border: 1px solid {BORDER}; border-radius: 10px; }}
QFrame#row:hover {{ border-color: #3a4158; }}
QFrame#row[selected="true"] {{ border-color: {ACCENT}; background: #1f2033; }}

QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox, QFontComboBox {{
    background: {CARD}; border: 1px solid {BORDER}; border-radius: 8px; padding: 6px 10px;
    selection-background-color: {ACCENT}; }}
QLineEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus {{ border-color: {ACCENT}; }}
QComboBox#small {{ padding: 2px 8px; font-size: 12px; border-radius: 6px; min-height: 18px; }}
QComboBox::drop-down, QFontComboBox::drop-down {{ border: none; width: 22px; }}
QComboBox QAbstractItemView {{ background: {CARD}; border: 1px solid {BORDER};
    selection-background-color: {ACCENT}; outline: none; }}
QSpinBox::up-button, QSpinBox::down-button, QDoubleSpinBox::up-button, QDoubleSpinBox::down-button
    {{ width: 0; border: none; }}

QPushButton {{ background: {CARD_HI}; border: 1px solid {BORDER}; border-radius: 8px;
               padding: 7px 14px; font-weight: 500; }}
QPushButton:hover {{ background: #2b3145; border-color: #3a4158; }}
QPushButton:pressed {{ background: #20253a; }}
QPushButton:disabled {{ color: #565c70; background: {CARD}; }}
QPushButton#primary {{ background: {ACCENT}; border-color: {ACCENT}; color: white; }}
QPushButton#primary:hover {{ background: {ACCENT_HI}; }}
QPushButton#danger {{ color: #ff8a8a; }}
QPushButton#danger:hover {{ background: rgba(239,68,68,0.15); border-color: {RED}; }}
QPushButton#ghost {{ background: transparent; border: none; padding: 4px 6px; color: {MUTED}; }}
QPushButton#ghost:hover {{ color: {TEXT}; background: {CARD_HI}; }}
QPushButton#toggleOn {{ background: rgba(34,197,94,0.15); border-color: {GREEN}; color: {GREEN}; }}
QPushButton#iconBtn {{ padding: 0; min-width: 32px; max-width: 32px; min-height: 32px; max-height: 32px;
                       font-size: 15px; }}
QPushButton#iconBtn[active="true"] {{ background: {ACCENT}; border-color: {ACCENT}; }}

QTabWidget::pane {{ border: none; top: -1px; }}
QTabBar::tab {{ background: transparent; color: {MUTED}; padding: 8px 9px; margin-right: 2px;
                border-bottom: 2px solid transparent; font-weight: 600; }}
QTabBar::tab:selected {{ color: {TEXT}; border-bottom-color: {ACCENT}; }}
QTabBar::tab:hover {{ color: {TEXT}; }}
QTabBar QToolButton {{ background: {CARD}; border: 1px solid {BORDER}; border-radius: 4px; }}

QCheckBox {{ spacing: 8px; }}
QCheckBox::indicator {{ width: 16px; height: 16px; border: 1px solid #4b5163; border-radius: 4px;
                        background: {CARD}; }}
QCheckBox::indicator:checked {{ background: {ACCENT}; border-color: {ACCENT};
    }}

QSlider::groove:horizontal {{ height: 4px; background: {BORDER}; border-radius: 2px; }}
QSlider::sub-page:horizontal {{ background: {ACCENT}; border-radius: 2px; }}
QSlider::handle:horizontal {{ background: white; width: 14px; height: 14px; margin: -5px 0;
                              border-radius: 7px; }}

QProgressBar {{ background: {CARD_HI}; border: none; border-radius: 4px; height: 8px;
                text-align: center; font-size: 10px; color: transparent; }}
QProgressBar::chunk {{ border-radius: 4px; background: qlineargradient(x1:0,y1:0,x2:1,y2:0,
                       stop:0 {ACCENT}, stop:1 #c084fc); }}
QProgressBar#big {{ height: 22px; border-radius: 8px; color: white; font-size: 12px;
                    font-weight: 600; background: rgba(20,22,32,0.75); }}
QProgressBar#big::chunk {{ border-radius: 8px; }}

QScrollArea {{ border: none; background: transparent; }}
QWidget#scrollInner {{ background: transparent; }}
QPushButton#adminBtn {{ background: rgba(245,158,11,0.12); border: 1px solid {AMBER}; color: {AMBER};
                        padding: 4px 10px; font-size: 12px; }}
QPushButton#adminBtn:hover {{ background: rgba(245,158,11,0.25); }}
QScrollBar:vertical {{ background: transparent; width: 8px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: #343a50; border-radius: 4px; min-height: 30px; }}
QScrollBar::handle:vertical:hover {{ background: #454c66; }}
QScrollBar::add-line, QScrollBar::sub-line, QScrollBar::add-page, QScrollBar::sub-page
    {{ height: 0; background: none; }}
QScrollBar:horizontal {{ height: 0; }}

QListWidget {{ background: transparent; border: none; outline: none; }}
QListWidget::item {{ border: none; padding: 0; }}
QListWidget::item:selected {{ background: transparent; }}
QMenu {{ background: {CARD}; border: 1px solid #3a4158; padding: 5px; }}
QMenu::item {{ background: transparent; color: {TEXT}; padding: 8px 18px; border-radius: 6px; }}
QMenu::item:selected {{ background: {ACCENT}; color: white; }}
QMenu::item:disabled {{ background: transparent; color: #7a8096; }}
QMenu::separator {{ height: 1px; background: {BORDER}; margin: 5px 6px; }}
QToolTip {{ background: {CARD_HI}; color: {TEXT}; border: 1px solid {BORDER}; padding: 4px 8px; }}
QGroupBox {{ border: 1px solid {BORDER}; border-radius: 10px; margin-top: 14px; padding: 10px; }}
QGroupBox::title {{ subcontrol-origin: margin; left: 10px; padding: 0 4px; color: {MUTED}; }}
"""


def make_dark(app):
    """RetChat is dark, whatever Windows is set to.  In the light mode of Windows everything the style sheet leaves out would
    be white – with RetChat's light text on it."""
    from PyQt6.QtGui import QColor, QPalette
    from PyQt6.QtCore import Qt
    try:
        app.styleHints().setColorScheme(Qt.ColorScheme.Dark)          # the window frames too (Qt 6.8 and newer)
    except (AttributeError, TypeError):
        pass
    pal, R = QPalette(), QPalette.ColorRole
    for role, colour in ((R.Window, BG), (R.WindowText, TEXT), (R.Base, CARD), (R.AlternateBase, PANEL), (R.Text, TEXT),
                         (R.Button, CARD_HI), (R.ButtonText, TEXT), (R.BrightText, "#ffffff"), (R.ToolTipBase, CARD_HI),
                         (R.ToolTipText, TEXT), (R.Highlight, ACCENT), (R.HighlightedText, "#ffffff"), (R.Link, ACCENT_HI),
                         (R.PlaceholderText, "#767c91"), (R.Light, "#3a4158"), (R.Midlight, BORDER), (R.Mid, BORDER),
                         (R.Dark, "#0a0c11"), (R.Shadow, "#000000")):
        pal.setColor(role, QColor(colour))
    for role in (R.Text, R.WindowText, R.ButtonText):
        pal.setColor(QPalette.ColorGroup.Disabled, role, QColor("#565c70"))
    app.setPalette(pal)


def fit_number_boxes(root) -> None:
    """Number boxes show up/down arrows: make each wide enough for its biggest value."""
    from PyQt6.QtGui import QFontMetrics
    from PyQt6.QtWidgets import QDoubleSpinBox, QSpinBox
    for sp in root.findChildren((QSpinBox, QDoubleSpinBox)):
        fm = QFontMetrics(sp.font())
        texts = [sp.textFromValue(sp.maximum()), sp.textFromValue(sp.minimum()), sp.specialValueText() or ""]
        w = max(fm.horizontalAdvance(sp.prefix() + t + sp.suffix()) for t in texts)
        need = max(w + 10 + 24 + 12, sp.sizeHint().width())   # Qt's own measure includes the style padding
        sp.setMaximumWidth(max(sp.maximumWidth(), need))
        sp.setMinimumWidth(max(sp.minimumWidth(), need))


def arrows_css() -> str:
    """Little chevrons so every drop-down and number box shows that it opens / can be stepped.

    Drawn once as PNGs in the cache folder (like the checkbox tick)."""
    from pathlib import Path
    from PyQt6.QtCore import QPointF, Qt
    from PyQt6.QtGui import QColor, QPainter, QPen, QPixmap
    folder = Path.home() / ".ret_chat_cache"
    try:
        folder.mkdir(parents=True, exist_ok=True)
        paths = {}
        for name, colour, up in (("down", "#c5c9d8", False), ("up", "#c5c9d8", True),
                                 ("down_off", "#555b70", False), ("up_off", "#555b70", True)):
            pm = QPixmap(32, 32)
            pm.fill(Qt.GlobalColor.transparent)
            p = QPainter(pm)
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            pen = QPen(QColor(colour), 4.0)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
            p.setPen(pen)
            pts = [QPointF(8, 20), QPointF(16, 12), QPointF(24, 20)] if up else \
                  [QPointF(8, 12), QPointF(16, 20), QPointF(24, 12)]
            p.drawPolyline(pts)
            p.end()
            path = folder / f"arrow_{name}.png"
            pm.save(str(path))
            paths[name] = path.as_posix()
    except Exception:
        return ""
    try:                                   # right-to-left (Persian): the arrows sit on the left
        import i18n
        side = "left" if i18n.LANG == "fa" else "right"
    except Exception:
        side = "right"
    return f"""
QComboBox, QFontComboBox {{ padding-{side}: 26px; }}
QComboBox::drop-down, QFontComboBox::drop-down {{
    subcontrol-origin: padding; subcontrol-position: center right; width: 22px; border: none; }}
QComboBox::down-arrow, QFontComboBox::down-arrow {{ image: url({paths['down']}); width: 12px; height: 12px; }}
QComboBox::down-arrow:on, QFontComboBox::down-arrow:on {{ image: url({paths['up']}); }}
QComboBox::down-arrow:disabled, QFontComboBox::down-arrow:disabled {{ image: url({paths['down_off']}); }}
QSpinBox, QDoubleSpinBox {{ padding-{side}: 24px; }}
QSpinBox::up-button, QDoubleSpinBox::up-button {{
    subcontrol-origin: border; subcontrol-position: top right; width: 20px;
    border: none; border-left: 1px solid {BORDER}; border-top-right-radius: 8px; background: transparent; }}
QSpinBox::down-button, QDoubleSpinBox::down-button {{
    subcontrol-origin: border; subcontrol-position: bottom right; width: 20px;
    border: none; border-left: 1px solid {BORDER}; border-bottom-right-radius: 8px; background: transparent; }}
QSpinBox::up-button:hover, QDoubleSpinBox::up-button:hover,
QSpinBox::down-button:hover, QDoubleSpinBox::down-button:hover {{ background: {CARD_HI}; }}
QSpinBox::up-arrow, QDoubleSpinBox::up-arrow {{ image: url({paths['up']}); width: 10px; height: 10px; }}
QSpinBox::down-arrow, QDoubleSpinBox::down-arrow {{ image: url({paths['down']}); width: 10px; height: 10px; }}
QSpinBox::up-arrow:disabled, QDoubleSpinBox::up-arrow:disabled,
QSpinBox::up-arrow:off, QDoubleSpinBox::up-arrow:off {{ image: url({paths['up_off']}); }}
QSpinBox::down-arrow:disabled, QDoubleSpinBox::down-arrow:disabled,
QSpinBox::down-arrow:off, QDoubleSpinBox::down-arrow:off {{ image: url({paths['down_off']}); }}
QPushButton#srcBtn {{ padding: 9px 8px; font-size: 13px; font-weight: 600; border-radius: 8px; color: {MUTED}; }}
QPushButton#srcBtn:hover {{ color: {TEXT}; border-color: {ACCENT}; }}
QPushButton#srcBtn:checked {{ background: {ACCENT}; border-color: {ACCENT}; color: white; }}
QPushButton#langBtn {{ padding: 3px 12px; font-size: 12px; border-radius: 6px; min-height: 18px; }}
QPushButton#langBtn:checked {{ background: {ACCENT}; border-color: {ACCENT}; color: white; font-weight: 700; }}
"""


def checkbox_css() -> str:
    """Draw a white tick PNG once and point the checkbox indicator at it."""
    from pathlib import Path
    from PyQt6.QtCore import QPointF, Qt
    from PyQt6.QtGui import QColor, QPainter, QPen, QPixmap
    path = Path.home() / ".ret_chat_cache" / "check.png"
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        pm = QPixmap(32, 32)
        pm.fill(Qt.GlobalColor.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        pen = QPen(QColor("white"), 4.2)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        p.setPen(pen)
        p.drawPolyline([QPointF(8, 17), QPointF(14, 23), QPointF(24, 10)])
        p.end()
        pm.save(str(path))
        # "partly" (group editor: the triggers differ) – a dash on a dimmer box
        dash = path.with_name("dash.png")
        pm = QPixmap(32, 32)
        pm.fill(Qt.GlobalColor.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        pen = QPen(QColor("white"), 4.2)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(pen)
        p.drawLine(QPointF(9, 16), QPointF(23, 16))
        p.end()
        pm.save(str(dash))
        return ("QCheckBox::indicator:checked { image: url(%s); }" % path.as_posix() +
                "QCheckBox::indicator:indeterminate { image: url(%s); background:#4b3d8f; border-color:%s; }"
                % (dash.as_posix(), ACCENT) + arrows_css())
    except Exception:
        return ""
