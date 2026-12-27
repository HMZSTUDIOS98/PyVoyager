"""Side Notes drawer and offline QR code share dialog for PyVoyager."""

from __future__ import annotations

from PyQt6.QtCore import QSettings, QTimer, Qt
from PyQt6.QtGui import QColor, QImage, QPainter, QPixmap
from PyQt6.QtWidgets import (
    QApplication,
    QDockWidget,
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

# ISO/IEC 18004 Level L (Byte mode) tables for Versions 1..10
# (version, total_codewords, ec_codewords_per_block, num_blocks, alignment_centers)
_QR_VERSIONS = [
    (1, 26, 7, 1, ()),
    (2, 44, 10, 1, (6, 18)),
    (3, 70, 15, 1, (6, 22)),
    (4, 100, 20, 1, (6, 26)),
    (5, 134, 26, 1, (6, 30)),
    (6, 172, 18, 2, (6, 34)),
    (7, 196, 20, 2, (6, 22, 38)),
    (8, 242, 24, 2, (6, 24, 42)),
    (9, 292, 30, 2, (6, 26, 46)),
    (10, 346, 18, 4, (6, 28, 50)),
]

# Precomputed GF(256) exp/log tables with primitive polynomial 0x11D
_GF_EXP = [0] * 512
_GF_LOG = [0] * 256
_x = 1
for _i in range(255):
    _GF_EXP[_i] = _x
    _GF_LOG[_x] = _i
    _x <<= 1
    if _x & 0x100:
        _x ^= 0x11D
for _i in range(255, 512):
    _GF_EXP[_i] = _GF_EXP[_i - 255]


def _gf_mul(a: int, b: int) -> int:
    if a == 0 or b == 0:
        return 0
    return _GF_EXP[_GF_LOG[a] + _GF_LOG[b]]


def _rs_generator(degree: int) -> list[int]:
    poly = [1]
    for i in range(degree):
        next_poly = [0] * (len(poly) + 1)
        root = _GF_EXP[i]
        for j, coef in enumerate(poly):
            next_poly[j] ^= coef
            next_poly[j + 1] ^= _gf_mul(coef, root)
        poly = next_poly
    return poly


def _rs_remainder(data: list[int], ec_len: int) -> list[int]:
    gen = _rs_generator(ec_len)
    rem = list(data) + [0] * ec_len
    for i in range(len(data)):
        factor = rem[i]
        if factor != 0:
            for j in range(1, len(gen)):
                rem[i + j] ^= _gf_mul(gen[j], factor)
    return rem[len(data):]


def _format_bits_l_mask0() -> int:
    # Level L = 01, Mask 0 = 000 -> data = 01000 (8)
    data = 0b01000
    rem = data << 10
    for i in range(4, -1, -1):
        if rem & (1 << (i + 10)):
            rem ^= 0x537 << i
    return ((data << 10) | rem) ^ 0x5412


def _version_bits(version: int) -> int:
    rem = version << 12
    for i in range(5, -1, -1):
        if rem & (1 << (i + 12)):
            rem ^= 0x1F25 << i
    return (version << 12) | rem


def generate_qr_matrix(text: str) -> list[list[bool]]:
    """Generate a standards-compliant ISO/IEC 18004 Level-L QR code matrix."""
    raw = (text or "").encode("utf-8")
    chosen = None
    for spec in _QR_VERSIONS:
        ver, total_cw, ec_cw, blocks, _align = spec
        data_cap = total_cw - ec_cw * blocks
        count_bits = 8 if ver <= 9 else 16
        # 4 mode bits + count_bits + 8*len(raw)
        if 4 + count_bits + len(raw) * 8 <= data_cap * 8:
            chosen = spec
            break
    if chosen is None:
        raw = raw[:271]
        chosen = _QR_VERSIONS[-1]

    ver, total_cw, ec_cw, blocks, align = chosen
    data_cap = total_cw - ec_cw * blocks
    count_bits = 8 if ver <= 9 else 16

    bits: list[int] = []

    def append_bits(val: int, length: int):
        for shift in range(length - 1, -1, -1):
            bits.append((val >> shift) & 1)

    append_bits(0b0100, 4)  # Byte mode
    append_bits(len(raw), count_bits)
    for byte in raw:
        append_bits(byte, 8)
    # Terminator
    append_bits(0, min(4, data_cap * 8 - len(bits)))
    while len(bits) % 8 != 0:
        bits.append(0)

    data_cw = [0] * (len(bits) // 8)
    for i in range(len(data_cw)):
        val = 0
        for b in range(8):
            val = (val << 1) | bits[i * 8 + b]
        data_cw[i] = val
    pad_bytes = (0xEC, 0x11)
    pad_idx = 0
    while len(data_cw) < data_cap:
        data_cw.append(pad_bytes[pad_idx & 1])
        pad_idx += 1

    # Split into blocks and compute Reed-Solomon EC codewords
    short_blocks = blocks - (data_cap % blocks)
    short_len = data_cap // blocks
    data_blocks: list[list[int]] = []
    ec_blocks: list[list[int]] = []
    offset = 0
    for b in range(blocks):
        blen = short_len if b < short_blocks else short_len + 1
        blk = data_cw[offset:offset + blen]
        offset += blen
        data_blocks.append(blk)
        ec_blocks.append(_rs_remainder(blk, ec_cw))

    interleaved: list[int] = []
    max_data_len = max(len(b) for b in data_blocks)
    for i in range(max_data_len):
        for blk in data_blocks:
            if i < len(blk):
                interleaved.append(blk[i])
    for i in range(ec_cw):
        for blk in ec_blocks:
            interleaved.append(blk[i])

    size = 17 + 4 * ver
    matrix = [[False] * size for _ in range(size)]
    is_func = [[False] * size for _ in range(size)]

    def set_func(r: int, c: int, dark: bool):
        if 0 <= r < size and 0 <= c < size:
            matrix[r][c] = dark
            is_func[r][c] = True

    def place_finder(top: int, left: int):
        for dr in range(-1, 8):
            for dc in range(-1, 8):
                r, c = top + dr, left + dc
                if not (0 <= r < size and 0 <= c < size):
                    continue
                if 0 <= dr <= 6 and 0 <= dc <= 6:
                    dark = (
                        dr in (0, 6)
                        or dc in (0, 6)
                        or (2 <= dr <= 4 and 2 <= dc <= 4)
                    )
                else:
                    dark = False
                set_func(r, c, dark)

    place_finder(0, 0)
    place_finder(0, size - 7)
    place_finder(size - 7, 0)

    # Timing patterns
    for i in range(8, size - 8):
        set_func(6, i, i % 2 == 0)
        set_func(i, 6, i % 2 == 0)

    # Alignment patterns
    for ar in align:
        for ac in align:
            if is_func[ar][ac]:
                continue
            for dr in range(-2, 3):
                for dc in range(-2, 3):
                    dark = max(abs(dr), abs(dc)) != 1
                    set_func(ar + dr, ac + dc, dark)

    # Reserve format info areas + dark module
    for i in range(9):
        if i != 6:
            set_func(8, i, False)
            set_func(i, 8, False)
    for i in range(8):
        set_func(8, size - 1 - i, False)
        set_func(size - 1 - i, 8, False)
    set_func(size - 8, 8, True)

    # Version info for v >= 7
    if ver >= 7:
        vbits = _version_bits(ver)
        for i in range(18):
            bit = bool((vbits >> i) & 1)
            a = size - 11 + (i % 3)
            b = i // 3
            set_func(a, b, bit)
            set_func(b, a, bit)

    # Place data bits (zigzag upward/downward) with Mask 0: (r + c) % 2 == 0
    bit_stream = []
    for cw in interleaved:
        for shift in range(7, -1, -1):
            bit_stream.append(bool((cw >> shift) & 1))

    bit_idx = 0
    upward = True
    col = size - 1
    while col > 0:
        if col == 6:
            col -= 1
        rows = range(size - 1, -1, -1) if upward else range(size)
        for row in rows:
            for dc in (0, -1):
                c = col + dc
                if not is_func[row][c]:
                    val = bit_stream[bit_idx] if bit_idx < len(bit_stream) else False
                    bit_idx += 1
                    if (row + c) % 2 == 0:
                        val = not val
                    matrix[row][c] = val
        upward = not upward
        col -= 2

    # Write actual format bits (Level L, Mask 0)
    fmt = _format_bits_l_mask0()
    for i in range(6):
        set_func(8, i, bool((fmt >> (14 - i)) & 1))
    set_func(8, 7, bool((fmt >> 8) & 1))
    set_func(8, 8, bool((fmt >> 7) & 1))
    set_func(7, 8, bool((fmt >> 6) & 1))
    for i in range(6):
        set_func(5 - i, 8, bool((fmt >> (5 - i)) & 1))

    for i in range(7):
        set_func(size - 1 - i, 8, bool((fmt >> (14 - i)) & 1))
    for i in range(8):
        set_func(8, size - 8 + i, bool((fmt >> (7 - i)) & 1))

    return matrix


def render_qr_pixmap(text: str, module_size: int = 7, quiet: int = 4) -> QPixmap:
    """Render a QR code matrix into a crisp black-on-white QPixmap."""
    matrix = generate_qr_matrix(text)
    n = len(matrix)
    dim = (n + quiet * 2) * module_size
    image = QImage(dim, dim, QImage.Format.Format_RGB32)
    image.fill(QColor("#FFFFFF"))
    painter = QPainter(image)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor("#0B0F17"))
    for r, row in enumerate(matrix):
        for c, dark in enumerate(row):
            if dark:
                painter.drawRect(
                    (c + quiet) * module_size,
                    (r + quiet) * module_size,
                    module_size,
                    module_size,
                )
    painter.end()
    return QPixmap.fromImage(image)


class QrShareDialog(QDialog):
    """Offline QR code dialog to share the current page URL to a phone."""

    def __init__(self, url: str, parent=None):
        super().__init__(parent)
        self.url = url
        self.setWindowTitle("QR Kod ile Paylaş")
        self.setFixedWidth(360)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 18, 18, 16)
        layout.setSpacing(12)

        title = QLabel("Telefon kamerasıyla okut")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(title)

        self.qr_pixmap = render_qr_pixmap(url, module_size=7, quiet=4)
        self.qr_label = QLabel()
        self.qr_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.qr_label.setPixmap(
            self.qr_pixmap.scaled(
                240, 240,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.FastTransformation,
            )
        )
        layout.addWidget(self.qr_label)

        url_label = QLabel(url)
        url_label.setWordWrap(True)
        url_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        url_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        layout.addWidget(url_label)

        buttons = QHBoxLayout()
        copy_btn = QPushButton("Bağlantıyı kopyala")
        copy_btn.clicked.connect(self._copy_url)
        save_btn = QPushButton("PNG kaydet")
        save_btn.clicked.connect(self._save_png)
        close_btn = QPushButton("Kapat")
        close_btn.clicked.connect(self.accept)
        buttons.addWidget(copy_btn)
        buttons.addWidget(save_btn)
        buttons.addWidget(close_btn)
        layout.addLayout(buttons)

    def _copy_url(self):
        clipboard = QApplication.clipboard()
        if clipboard is not None:
            clipboard.setText(self.url)

    def _save_png(self):
        path, _ = QFileDialog.getSaveFileName(self, "QR Kodu Kaydet", "pyvoyager-qr.png", "PNG (*.png)")
        if path:
            self.qr_pixmap.save(path, "PNG")


class SideNotesDock(QDockWidget):
    """Collapsible right-side quick notes drawer with auto-save."""

    def __init__(self, incognito: bool = False, get_active_page=None, parent=None):
        super().__init__("Hızlı Notlar", parent)
        self.setObjectName("sideNotesDock")
        self.incognito = incognito
        self._get_active_page = get_active_page
        self._settings = QSettings("PyVoyager", "PyVoyager")

        container = QWidget(self)
        layout = QVBoxLayout(container)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(8)

        actions = QHBoxLayout()
        actions.setSpacing(6)
        self.insert_link_btn = QPushButton("Sayfa linkini ekle")
        self.insert_link_btn.clicked.connect(self.insert_active_page_link)
        self.clear_btn = QPushButton("Temizle")
        self.clear_btn.clicked.connect(self.clear_notes)
        actions.addWidget(self.insert_link_btn)
        actions.addWidget(self.clear_btn)
        layout.addLayout(actions)

        self.editor = QTextEdit(container)
        self.editor.setPlaceholderText(
            "Gizli pencerede notlar diske kaydedilmez…"
            if incognito
            else "Buraya hızlı notlarını yaz (otomatik kaydedilir)…"
        )
        if not incognito:
            self.editor.setPlainText(str(self._settings.value("notes/content", "")))
        layout.addWidget(self.editor, 1)

        self.setWidget(container)
        self.setMinimumWidth(260)

        self._save_timer = QTimer(self)
        self._save_timer.setSingleShot(True)
        self._save_timer.setInterval(400)
        self._save_timer.timeout.connect(self._persist_notes)
        self.editor.textChanged.connect(lambda: self._save_timer.start())

    def _persist_notes(self):
        if not self.incognito:
            self._settings.setValue("notes/content", self.editor.toPlainText())

    def insert_active_page_link(self):
        if not callable(self._get_active_page):
            return
        title, url = self._get_active_page()
        if not url:
            return
        prefix = "\n" if self.editor.toPlainText() and not self.editor.toPlainText().endswith("\n") else ""
        self.editor.insertPlainText(f"{prefix}- {title or url}: {url}\n")
        self._persist_notes()

    def clear_notes(self):
        self.editor.clear()
        self._persist_notes()
