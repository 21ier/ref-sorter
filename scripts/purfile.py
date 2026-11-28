"""Minimal writer for PureRef 2.x boards (.pur = SQLite database).

Format notes (as observed in boards saved by PureRef 2.1.4; kept for compatibility):
- SQLite, PRAGMA application_id=940753918, user_version=200101, auto_vacuum=1.
- Complex values (QTransform, QRectF, QPainterPath, BigRational...) are QVariant values
  serialized with QDataStream (Qt5 type ids, big endian) and stored as TEXT where each
  byte is one Latin-1 character.
- An image item is centred on its transform origin: image_transform translates by
  (-w/2, -h/2) and image_bounds is the (uncropped) rectangle around the origin.
"""
import hashlib
import os
import sqlite3
import struct

APPLICATION_ID = 940753918
USER_VERSION = 200101
APP_VERSION = "2.1.4"

SCHEMA = [
    "CREATE TABLE items_groups (lock_mode INTEGER,background_color TEXT,id INTEGER PRIMARY KEY)",
    "CREATE TABLE images (width INTEGER,source_type INTEGER,source TEXT,checksum TEXT,origin TEXT,"
    "data BLOB,format TEXT,height INTEGER,id INTEGER PRIMARY KEY)",
    "CREATE TABLE metadata (last_save_path TEXT,last_load_checksum TEXT,thumbnail BLOB,saved INTEGER,"
    "vertical_scroll INTEGER,last_load_path TEXT,horizontal_scroll INTEGER,scene_rect TEXT,"
    "view_transform TEXT,application_version TEXT,id INTEGER PRIMARY KEY)",
    "CREATE TABLE items (comment INTEGER,opacity REAL,z REAL,locked INTEGER,sort_order BLOB,"
    "parent INTEGER,transform BLOB,name TEXT,id INTEGER PRIMARY KEY)",
    "CREATE TABLE items_drawings (strokes BLOB,id INTEGER PRIMARY KEY)",
    "CREATE TABLE items_images (playback_frame INTEGER,playback_state INTEGER,flags INTEGER,"
    "image_bounds BLOB,playback_speed REAL,image_transform BLOB,image INTEGER,id INTEGER PRIMARY KEY)",
    "CREATE TABLE items_notes (fixed_size TEXT,background_color TEXT,text TEXT,style INTEGER,"
    "text_color TEXT,id INTEGER PRIMARY KEY)",
]

# Qt5 QMetaType ids used by PureRef's QDataStream (stream version < Qt 6)
QT_RECTF, QT_SIZEF, QT_COLOR, QT_TRANSFORM, QT_USER = 20, 22, 67, 80, 1024


def _latin(b: bytes) -> str:
    return b.decode("latin-1")


def _raw(v) -> bytes:
    return v.encode("latin-1") if isinstance(v, str) else bytes(v)


def _cstr(s: str) -> bytes:
    b = s.encode() + b"\0"
    return struct.pack(">I", len(b)) + b


def qv_transform(dx=0.0, dy=0.0, sx=1.0, sy=None) -> str:
    sy = sx if sy is None else sy
    return _latin(struct.pack(">IB9d", QT_TRANSFORM, 0, sx, 0, 0, 0, sy, 0, dx, dy, 1.0))


def qv_rectf(x, y, w, h) -> str:
    return _latin(struct.pack(">IB4d", QT_RECTF, 0, x, y, w, h))


def qv_sizef(w, h) -> str:
    return _latin(struct.pack(">IB2d", QT_SIZEF, 0, w, h))


def qv_color(r, g, b, a=255) -> str:
    # QDataStream QColor: qint8 spec(1=Rgb), quint16 a, r, g, b (value*257), quint16 pad
    return _latin(struct.pack(">IBb5H", QT_COLOR, 0, 1, a * 257, r * 257, g * 257, b * 257, 0))


def qv_rect_path(w, h, crop=None) -> str:
    """Visible area of an image in item-local coordinates (image centred on the origin).
    crop = (x0, y0, x1, y1) in image pixels (top-left origin); None = whole image."""
    x0, y0, x1, y1 = crop or (0, 0, w, h)
    l, t, r, b = x0 - w / 2.0, y0 - h / 2.0, x1 - w / 2.0, y1 - h / 2.0
    pts = [(0, l, t), (1, r, t), (1, r, b), (1, l, b), (1, l, t)]
    body = struct.pack(">i", len(pts)) + b"".join(struct.pack(">idd", *p) for p in pts)
    body += struct.pack(">ii", 0, 0)  # cStart, fill rule
    return _latin(struct.pack(">IB", QT_USER, 0) + _cstr("QPainterPath") + body)


def qv_bigrational(n: int) -> str:
    def bigint(v):
        return struct.pack(">iQI", 1, 1, v)  # sign, limb count, limb
    return _latin(struct.pack(">IB", QT_USER, 0) + _cstr("BigRational") + bigint(n) + bigint(1))


def parse_qvariant(v):
    """Decode a stored QVariant value -> (type_id, type_name, payload bytes)."""
    b = _raw(v)
    t, _null = struct.unpack(">IB", b[:5])
    rest, name = b[5:], None
    if t == QT_USER:
        n, = struct.unpack(">I", rest[:4])
        name, rest = rest[4:4 + n].rstrip(b"\0").decode(), rest[4 + n:]
    return t, name, rest


def image_info(path):
    """Return (format, width, height) for PNG/JPEG files using only header parsing."""
    with open(path, "rb") as f:
        head = f.read(32)
        if head.startswith(b"\x89PNG\r\n\x1a\n"):
            w, h = struct.unpack(">II", head[16:24])
            return "PNG", w, h
        if head[:2] == b"\xff\xd8":
            f.seek(2)
            while True:
                marker = f.read(2)
                if len(marker) < 2 or marker[0] != 0xFF:
                    break
                if marker[1] in (0xD8, 0x01) or 0xD0 <= marker[1] <= 0xD7:
                    continue
                seglen, = struct.unpack(">H", f.read(2))
                if marker[1] in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
                    _p, h, w = struct.unpack(">BHH", f.read(5))
                    return "JPG", w, h
                f.seek(seglen - 2, 1)
    raise ValueError(f"unsupported image (PNG/JPEG only): {path}")


class Board:
    def __init__(self):
        self.images, self.items, self.images_items, self.notes, self.groups = [], [], [], [], []
        self._z = 0.0
        self._order = {}
        self._checksums = {}
        self._xform = {}    # image item id -> (origin x, origin y, scale) in scene units
        self.bounds = None  # x0, y0, x1, y1 of placed content

    def _extend(self, x0, y0, x1, y1):
        if self.bounds is None:
            self.bounds = [x0, y0, x1, y1]
        else:
            b = self.bounds
            self.bounds = [min(b[0], x0), min(b[1], y0), max(b[2], x1), max(b[3], y1)]

    def _item(self, name, parent, transform, locked=0):
        iid = len(self.items)
        self._z += 1.0
        order = self._order.get(parent, 0) + 1
        self._order[parent] = order
        self.items.append((None, 1.0, self._z, locked, qv_bigrational(order), parent, transform, name, iid))
        return iid

    def add_image(self, path, cx, cy, scale=1.0, name=None, parent=-1, crop=None, source=None, embed=True,
                  info=None):
        """Place an image so the centre of its visible (cropped) area lands on (cx, cy).
        path: PNG/JPEG file whose bytes are stored in the board; source: path shown in PureRef.
        info: optional precomputed (format, w, h, md5) so linked images are not re-read on every build."""
        if info and not embed:
            fmt, w, h, checksum = info
            data = None
        else:
            fmt, w, h = image_info(path)
            with open(path, "rb") as f:
                data = f.read()
            checksum = hashlib.md5(data).hexdigest()
        if checksum in self._checksums:
            img_id = self._checksums[checksum]
        else:
            img_id = len(self.images)
            src = os.path.abspath(source or path)
            self.images.append((w, 1, src, checksum, src, data if embed else None, fmt, h, img_id))
            self._checksums[checksum] = img_id
        name = name or os.path.splitext(os.path.basename(path))[0]
        x0, y0, x1, y1 = crop or (0, 0, w, h)
        # item origin = image centre; shift it so the visible area is centred on (cx, cy)
        ox = cx - scale * ((x0 + x1) / 2.0 - w / 2.0)
        oy = cy - scale * ((y0 + y1) / 2.0 - h / 2.0)
        iid = self._item(name, parent, qv_transform(ox, oy, scale))
        self._xform[iid] = (ox, oy, scale)
        self.images_items.append((0, 0, 1, qv_rect_path(w, h, crop), 1.0, qv_transform(-w / 2.0, -h / 2.0), img_id, iid))
        vw, vh = (x1 - x0) * scale, (y1 - y0) * scale
        self._extend(cx - vw / 2, cy - vh / 2, cx + vw / 2, cy + vh / 2)
        return iid

    def add_caption(self, html, x, y, scale, image_iid, name="caption", text_color=None, size_hint=None):
        """Transparent note attached to an image item (a child, so it moves with the image in PureRef).
        x, y, scale are scene values; they are converted into the image's local coordinates."""
        ox, oy, s = self._xform[image_iid]
        iid = self._item(name, image_iid, qv_transform((x - ox) / s, (y - oy) / s, scale / s))
        self.notes.append((None, "#00000000", html, None, text_color, iid))
        if size_hint:
            self._extend(x - size_hint[0] / 2, y - size_hint[1] / 2, x + size_hint[0] / 2, y + size_hint[1] / 2)
        return iid

    def add_note(self, html, x, y, scale=1.0, parent=-1, name=None, background_color=None, text_color=None,
                 size_hint=None):
        """Rich-text (HTML) note centred on (x, y). Colours are QColor strings: '#rrggbb' or '#aarrggbb'.
        size_hint=(w, h) in scene units is only used to grow the board bounds."""
        iid = self._item(name or "note", parent, qv_transform(x, y, scale))
        self.notes.append((None, background_color, html, None, text_color, iid))
        if size_hint:
            self._extend(x - size_hint[0] / 2, y - size_hint[1] / 2, x + size_hint[0] / 2, y + size_hint[1] / 2)
        return iid

    def add_group(self, name, parent=-1, lock_mode=None, background_color=None):
        iid = self._item(name, parent, qv_transform(0, 0, 1.0))
        self.groups.append((lock_mode, background_color, iid))
        return iid

    def save(self, path, margin=200.0):
        """Write atomically: build next to the target, then replace it."""
        tmp = path + ".tmp"
        if os.path.exists(tmp):
            os.remove(tmp)
        self._write(tmp, margin)
        os.replace(tmp, path)

    def _write(self, path, margin):
        db = sqlite3.connect(path)
        db.execute("PRAGMA auto_vacuum=1")
        db.execute("PRAGMA page_size=4096")
        db.execute(f"PRAGMA application_id={APPLICATION_ID}")
        db.execute(f"PRAGMA user_version={USER_VERSION}")
        for stmt in SCHEMA:
            db.execute(stmt)
        db.executemany("INSERT INTO images (width,source_type,source,checksum,origin,data,format,height,id) "
                       "VALUES (?,?,?,?,?,?,?,?,?)", self.images)
        db.executemany("INSERT INTO items (comment,opacity,z,locked,sort_order,parent,transform,name,id) "
                       "VALUES (?,?,?,?,?,?,?,?,?)", self.items)
        db.executemany("INSERT INTO items_images (playback_frame,playback_state,flags,image_bounds,playback_speed,"
                       "image_transform,image,id) VALUES (?,?,?,?,?,?,?,?)", self.images_items)
        db.executemany("INSERT INTO items_notes (fixed_size,background_color,text,style,text_color,id) "
                       "VALUES (?,?,?,?,?,?)", self.notes)
        db.executemany("INSERT INTO items_groups (lock_mode,background_color,id) VALUES (?,?,?)", self.groups)
        x0, y0, x1, y1 = self.bounds or (0, 0, 1000, 1000)
        rect = qv_rectf(x0 - margin, y0 - margin, (x1 - x0) + 2 * margin, (y1 - y0) + 2 * margin)
        db.execute("INSERT INTO metadata (last_save_path,last_load_checksum,thumbnail,saved,vertical_scroll,"
                   "last_load_path,horizontal_scroll,scene_rect,view_transform,application_version,id) "
                   "VALUES (NULL,NULL,NULL,0,0,NULL,0,?,?,?,0)", (rect, qv_transform(0, 0, 0.25), APP_VERSION))
        db.commit()
        db.close()


def read_scene_rect(path):
    """(x, y, w, h) stored in a board written by this module (raw SQLite boards only)."""
    db = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    try:
        row = db.execute("SELECT scene_rect FROM metadata").fetchone()
    finally:
        db.close()
    t, _, payload = parse_qvariant(row[0])
    return struct.unpack(">4d", payload[:32]) if t == QT_RECTF else None
