from PySide6.QtCore import QByteArray, Qt
from PySide6.QtGui import QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

SVG_NS = 'xmlns="http://www.w3.org/2000/svg"'

RAW_SPRITES: dict[str, str] = {
    "aguacate": f"""<svg {SVG_NS} viewBox="0 0 64 64">
    <ellipse cx="32" cy="54" rx="16" ry="4" fill="#000" opacity="0.22"/>
    <path d="M32 7C21 7 15 22 14 35c-1 12 7 20 18 20s19-8 18-20C49 22 43 7 32 7z" fill="#2d6a3e"/>
    <path d="M32 11c-8.5 0-13.5 13-14.2 24-.7 9.5 5.4 16 14.2 16s14.9-6.5 14.2-16C45.5 24 40.5 11 32 11z" fill="#a3d96c"/>
    <path d="M32 14c-6.5 0-10.6 10.5-11 20.2-.4 6 2.7 11.4 8.2 13-4-2.5-5.6-7.6-5-13.2.8-8.5 4.2-16.2 7.8-20z" fill="#c8eb98" opacity="0.7"/>
    <ellipse cx="32" cy="39" rx="9" ry="10.5" fill="#7c4724"/>
    <ellipse cx="29.5" cy="35.5" rx="3" ry="4.2" fill="#b07246" opacity="0.65" transform="rotate(-18 29.5 35.5)"/>
    <circle cx="28" cy="34" r="1.4" fill="#e6b892" opacity="0.75"/>
  </svg>""",
    "elote": f"""<svg {SVG_NS} viewBox="0 0 64 64">
    <ellipse cx="32" cy="56" rx="15" ry="3.6" fill="#000" opacity="0.22"/>
    <rect x="29" y="45" width="6" height="10" rx="3" fill="#d9a05b"/>
    <rect x="22" y="10" width="20" height="38" rx="10" fill="#f5c438"/>
    <path d="M22 20h20M22 28h20M22 36h20M27 11v36M32 10v38M37 11v36" stroke="#d49312" stroke-width="1.5" opacity="0.65"/>
    <rect x="25" y="13" width="5" height="24" rx="2.5" fill="#ffe680" opacity="0.55"/>
    <path d="M22 45c-6-5-9-15-6-26 4 6 8 15 11 26z" fill="#3a8f4d"/>
    <path d="M42 45c6-5 9-15 6-26-4 6-8 15-11 26z" fill="#2f7d42"/>
    <path d="M24 47c2 3 14 3 16 0l-2-4H26z" fill="#4ca95e"/>
  </svg>""",
    "calabaza": f"""<svg {SVG_NS} viewBox="0 0 64 64">
    <ellipse cx="32" cy="54" rx="19" ry="4" fill="#000" opacity="0.22"/>
    <path d="M30 16c0-5 2-8 6-9 1 2 1 4-1 5-1.5 1-2 2-2 4z" fill="#4d7c3f"/>
    <ellipse cx="21" cy="36" rx="11" ry="15" fill="#c95b1e"/>
    <ellipse cx="43" cy="36" rx="11" ry="15" fill="#c95b1e"/>
    <ellipse cx="32" cy="36" rx="13" ry="16" fill="#eb7c28"/>
    <ellipse cx="32" cy="36" rx="7" ry="15.5" fill="#f5983a"/>
    <ellipse cx="27" cy="29" rx="3" ry="7" fill="#ffc27a" opacity="0.55" transform="rotate(-10 27 29)"/>
    <path d="M29 19c1.5-2 4.5-2 6 0l-1.5 3h-3z" fill="#5e9449"/>
  </svg>""",
    "frijol": f"""<svg {SVG_NS} viewBox="0 0 64 64">
    <ellipse cx="32" cy="53" rx="19" ry="4" fill="#000" opacity="0.22"/>
    <path d="M20 34c-8-1-12-10-6-17 7-8 23-7 28 2 4 7-1 15-9 16-5 .5-8-2-13-1z" fill="#4a2825" transform="rotate(-14 28 25)"/>
    <path d="M22 25c3-2 7-2 10 0" stroke="#7d4a44" stroke-width="2" stroke-linecap="round" fill="none" opacity="0.7" transform="rotate(-14 28 25)"/>
    <path d="M18 47c-6-5-5-16 3-20 10-5 24 0 27 10 3 9-4 16-14 15-6-.6-11-1-16-5z" fill="#2d1d2b"/>
    <path d="M25 32c5-2.5 11-2 15 1" stroke="#6d516b" stroke-width="2.4" stroke-linecap="round" fill="none" opacity="0.75"/>
    <ellipse cx="35" cy="38" rx="4.5" ry="2.2" fill="#e2d6e0" opacity="0.85" transform="rotate(-18 35 38)"/>
    <circle cx="23" cy="36" r="2.2" fill="#8b6b88" opacity="0.45"/>
  </svg>""",
    "nopal": f"""<svg {SVG_NS} viewBox="0 0 64 64">
    <ellipse cx="32" cy="55" rx="16" ry="3.6" fill="#000" opacity="0.22"/>
    <ellipse cx="18" cy="28" rx="7.5" ry="11" fill="#3a8b55" transform="rotate(-26 18 28)"/>
    <ellipse cx="46" cy="26" rx="7" ry="10.5" fill="#3a8b55" transform="rotate(28 46 26)"/>
    <path d="M32 13c-10 0-15 11-14 23 1 11 5 18 14 18s13-7 14-18c1-12-4-23-14-23z" fill="#46a363"/>
    <path d="M27 17c-4 3-6 10-5.5 19 .4 6 2 10 4 12-1-4-1.2-9-1-14 .5-7 2-13 4.5-17z" fill="#7fd194" opacity="0.55"/>
    <g fill="#e6f5d0">
      <circle cx="27" cy="24" r="1.4"/><circle cx="37" cy="24" r="1.4"/>
      <circle cx="24" cy="33" r="1.4"/><circle cx="32" cy="31" r="1.4"/><circle cx="40" cy="33" r="1.4"/>
      <circle cx="28" cy="42" r="1.4"/><circle cx="36" cy="42" r="1.4"/>
      <circle cx="17" cy="25" r="1.1"/><circle cx="46" cy="23" r="1.1"/>
    </g>
    <path d="M28 12c0-3 2-5 4-5s4 2 4 5z" fill="#d9466f"/>
    <path d="M44 15c1-2.5 3-3.5 4.5-2.5s1 3.5-.5 5z" fill="#e85d84"/>
  </svg>""",
    "chile": f"""<svg {SVG_NS} viewBox="0 0 64 64">
    <ellipse cx="32" cy="54" rx="16" ry="3.6" fill="#000" opacity="0.22"/>
    <path d="M35 12c0-3.5 3-5.5 6.5-5" stroke="#4f8f3b" stroke-width="3.5" stroke-linecap="round" fill="none"/>
    <path d="M31 15c3-2 8-1 10 2-1 3-3 4-5 4-2 0-4-1-5-6z" fill="#3d7d30"/>
    <path d="M33 17c-8 4-11 16-8 25 2 6 8 10 15 11-3-4-4-8-3-14 1-7 4-13 6-18-3-4-6-5-10-4z" fill="#d92b3a"/>
    <path d="M34 19c-6 3.5-8.5 13-6 21 1.5 4.8 4.8 8 9 9.5-1.6-3-2-6.5-1.4-11 1-6.5 3.4-12 5-16.5-1.8-2.5-4-3.5-6.6-3z" fill="#ee424e"/>
    <path d="M31 23c-3 4-4 10-2.5 16" stroke="#ff9aa0" stroke-width="2.5" stroke-linecap="round" fill="none" opacity="0.65"/>
  </svg>""",
    "cacao": f"""<svg {SVG_NS} viewBox="0 0 64 64">
    <ellipse cx="32" cy="54" rx="16" ry="3.6" fill="#000" opacity="0.22"/>
    <path d="M32 9c-1.5-2-4-2-5 0" stroke="#5b3420" stroke-width="3" stroke-linecap="round" fill="none"/>
    <path d="M32 10c-12 4-18 15-17 26 1 9 7 16 17 19 10-3 16-10 17-19 1-11-5-22-17-26z" fill="#8b4726"/>
    <path d="M32 11c-6 4-9 13-8.5 23 .5 9 3.5 16 8.5 20 5-4 8-11 8.5-20 .5-10-2.5-19-8.5-23z" fill="#a85b32"/>
    <path d="M32 12v42" stroke="#633018" stroke-width="2" opacity="0.7"/>
    <path d="M24 17c-3 6-4 14-3 22M40 17c3 6 4 14 3 22" stroke="#633018" stroke-width="1.6" fill="none" opacity="0.65"/>
    <ellipse cx="27" cy="26" rx="3" ry="8" fill="#d98b5f" opacity="0.5" transform="rotate(-12 27 26)"/>
  </svg>""",
    "chapulin": f"""<svg {SVG_NS} viewBox="0 0 64 64">
    <ellipse cx="32" cy="52" rx="18" ry="3.6" fill="#000" opacity="0.22"/>
    <path d="M18 22l-7-9M23 20l-4-11" stroke="#c76428" stroke-width="2" stroke-linecap="round"/>
    <path d="M36 33l8-11 8 19" stroke="#a64b17" stroke-width="3.2" stroke-linecap="round" stroke-linejoin="round" fill="none"/>
    <path d="M28 36l-4 11M35 37l-1 10" stroke="#8a3c12" stroke-width="2.4" stroke-linecap="round"/>
    <ellipse cx="35" cy="34" rx="15" ry="7" fill="#c95d22" transform="rotate(-8 35 34)"/>
    <path d="M26 30c7-4 16-3 21 1-6 4-15 4-21-1z" fill="#e07c38"/>
    <circle cx="19" cy="27" r="6.5" fill="#d46628"/>
    <circle cx="16.5" cy="25.5" r="2" fill="#1e293b"/>
    <circle cx="16" cy="25" r="0.7" fill="#fff"/>
    <path d="M29 31h12" stroke="#f5b82e" stroke-width="1.6" stroke-linecap="round" opacity="0.7"/>
  </svg>""",
    "mango": f"""<svg {SVG_NS} viewBox="0 0 64 64">
    <ellipse cx="32" cy="54" rx="15" ry="3.6" fill="#000" opacity="0.22"/>
    <path d="M35 15c1-4 4-6 8-6" stroke="#5b7a38" stroke-width="3" stroke-linecap="round" fill="none"/>
    <path d="M38 14c4-5 11-5 14-1-4 4-10 4-14 1z" fill="#4aa055"/>
    <path d="M34 15c-11-1-19 10-18 22 1 11 9 17 18 16 7-.7 14-7 15-17 1-11-5-20-15-21z" fill="#f59e0b"/>
    <path d="M34 15c-7 0-12 5-14 13 6-2 13-1 19 3 4 3 7 6 8 10 2-3 3-7 2-12-1-8-6-14-15-14z" fill="#ef5b3a" opacity="0.68"/>
    <path d="M26 24c-3.5 5-4 12-2 18" stroke="#fde68a" stroke-width="3.2" stroke-linecap="round" fill="none" opacity="0.75"/>
  </svg>""",
    "quelites": f"""<svg {SVG_NS} viewBox="0 0 64 64">
    <ellipse cx="32" cy="54" rx="16" ry="3.6" fill="#000" opacity="0.22"/>
    <path d="M32 51V21M32 45L20 34M32 42L44 31M32 33L22 23M32 31L42 21" stroke="#367a42" stroke-width="2.6" stroke-linecap="round"/>
    <ellipse cx="32" cy="17" rx="6" ry="9" fill="#52b862"/>
    <ellipse cx="19" cy="31" rx="6" ry="9" fill="#45a858" transform="rotate(-42 19 31)"/>
    <ellipse cx="45" cy="29" rx="6" ry="9" fill="#45a858" transform="rotate(42 45 29)"/>
    <ellipse cx="22" cy="21" rx="5" ry="7.5" fill="#63c770" transform="rotate(-34 22 21)"/>
    <ellipse cx="42" cy="20" rx="5" ry="7.5" fill="#63c770" transform="rotate(34 42 20)"/>
    <path d="M32 13v8" stroke="#9ae6a3" stroke-width="1.5" stroke-linecap="round" opacity="0.7"/>
  </svg>""",
    "refresco": f"""<svg {SVG_NS} viewBox="0 0 64 64">
    <ellipse cx="32" cy="55" rx="14" ry="3.4" fill="#000" opacity="0.22"/>
    <path d="M35 19l5-10 4 1" stroke="#f8fafc" stroke-width="3.2" stroke-linecap="round" stroke-linejoin="round" fill="none"/>
    <path d="M21 20h22l-3 31c-.3 2.3-2 4-4.2 4h-7.6c-2.2 0-3.9-1.7-4.2-4L21 20z" fill="#e11d48"/>
    <rect x="22.5" y="29" width="19" height="10" fill="#f1f5f9" opacity="0.9"/>
    <rect x="19" y="17" width="26" height="5" rx="2.5" fill="#f1f5f9"/>
    <path d="M25 23l1.8 26" stroke="#fda4af" stroke-width="2.6" stroke-linecap="round" opacity="0.65"/>
    <circle cx="37" cy="34" r="2.2" fill="#e11d48" opacity="0.7"/>
  </svg>""",
    "frituras": f"""<svg {SVG_NS} viewBox="0 0 64 64">
    <ellipse cx="32" cy="55" rx="15" ry="3.4" fill="#000" opacity="0.22"/>
    <g stroke="#b45309" stroke-width="1">
      <rect x="21" y="12" width="5.5" height="22" rx="2.5" fill="#fbbf24" transform="rotate(-10 23 23)"/>
      <rect x="27" y="9" width="5.5" height="25" rx="2.5" fill="#fcd34d" transform="rotate(-2 29 21)"/>
      <rect x="33" y="10" width="5.5" height="24" rx="2.5" fill="#fbbf24" transform="rotate(6 35 22)"/>
      <rect x="39" y="14" width="5.5" height="20" rx="2.5" fill="#f59e0b" transform="rotate(14 41 24)"/>
    </g>
    <path d="M18 26c4 3 24 3 28 0l-3.5 25c-.3 2-1.8 3.5-3.8 3.5H25.3c-2 0-3.5-1.5-3.8-3.5L18 26z" fill="#dc2626"/>
    <path d="M22 31l1.8 19" stroke="#fca5a5" stroke-width="2.2" stroke-linecap="round" opacity="0.5"/>
    <circle cx="32" cy="40" r="4.5" fill="#fbbf24" opacity="0.88"/>
  </svg>""",
    "dona": f"""<svg {SVG_NS} viewBox="0 0 64 64">
    <ellipse cx="32" cy="53" rx="18" ry="3.8" fill="#000" opacity="0.22"/>
    <circle cx="32" cy="33" r="20" fill="#d99a5b"/>
    <path d="M12 31c0-11 9-19 20-19s20 8 20 19c0 4-3 6-5.5 3.5-2.5-2.5-5 1.5-8.5 1-3.5-.5-5 4-8 2.5s-5.5-4-9-2c-3.5 2-9-1-9-5z" fill="#ec6fa0"/>
    <circle cx="32" cy="33" r="7.5" fill="#141d31"/>
    <circle cx="32" cy="33" r="8.2" stroke="#b57a42" stroke-width="1.5" fill="none"/>
    <g stroke-width="2.4" stroke-linecap="round">
      <path d="M22 21l3-1.5" stroke="#fde047"/>
      <path d="M36 18l3 1.5" stroke="#38bdf8"/>
      <path d="M43 27l2 2.5" stroke="#f8fafc"/>
      <path d="M19 29l2-2" stroke="#4ade80"/>
      <path d="M29 21l2.5 1" stroke="#f8fafc"/>
    </g>
  </svg>""",
    "dulces": f"""<svg {SVG_NS} viewBox="0 0 64 64">
    <ellipse cx="32" cy="55" rx="13" ry="3" fill="#000" opacity="0.22"/>
    <rect x="30" y="34" width="4" height="20" rx="2" fill="#e2e8f0"/>
    <circle cx="32" cy="24" r="15" fill="#f43f5e"/>
    <path d="M32 24m-11 0a11 11 0 1 1 22 0a8 8 0 1 1 -16 0a5 5 0 1 1 10 0a2.5 2.5 0 1 1 -5 0" stroke="#ffe4e6" stroke-width="2.8" stroke-linecap="round" fill="none"/>
    <ellipse cx="26" cy="17" rx="4" ry="2.2" fill="#fff" opacity="0.6" transform="rotate(-32 26 17)"/>
  </svg>""",
    "hamburguesa": f"""<svg {SVG_NS} viewBox="0 0 64 64">
    <ellipse cx="32" cy="53" rx="20" ry="3.8" fill="#000" opacity="0.22"/>
    <path d="M13 30c0-11 8.5-17 19-17s19 6 19 17z" fill="#e09f4c"/>
    <path d="M19 21c4-4 10-6 16-5" stroke="#f6cf8a" stroke-width="2.6" stroke-linecap="round" fill="none" opacity="0.7"/>
    <g fill="#fef3c7">
      <ellipse cx="25" cy="21" rx="1.6" ry="1" transform="rotate(-15 25 21)"/>
      <ellipse cx="34" cy="19" rx="1.6" ry="1" transform="rotate(10 34 19)"/>
      <ellipse cx="41" cy="23" rx="1.5" ry="1" transform="rotate(20 41 23)"/>
    </g>
    <path d="M11 32c3-2 6 2 9 0s6 2 9 0 6 2 9 0 6 2 9 0 5 2 6 0v3H11z" fill="#52b862"/>
    <rect x="12" y="34" width="40" height="4" rx="2" fill="#f5b82e"/>
    <polygon points="24,38 30,43 36,38" fill="#f5b82e"/>
    <rect x="11" y="37" width="42" height="7" rx="3.5" fill="#6b3a24"/>
    <path d="M13 44h38c0 4.5-3.5 7-8 7H21c-4.5 0-8-2.5-8-7z" fill="#cf8f40"/>
  </svg>""",
    "galletas": f"""<svg {SVG_NS} viewBox="0 0 64 64">
    <ellipse cx="32" cy="54" rx="18" ry="3.6" fill="#000" opacity="0.22"/>
    <circle cx="32" cy="32" r="20" fill="#cf9354"/>
    <circle cx="32" cy="32" r="17.5" fill="#dfa566"/>
    <path d="M21 20c5-4 12-5 18-2" stroke="#f5d29c" stroke-width="2.6" stroke-linecap="round" fill="none" opacity="0.65"/>
    <g fill="#4a2b18">
      <circle cx="24" cy="25" r="3"/>
      <circle cx="39" cy="23" r="2.6"/>
      <circle cx="32" cy="33" r="3.2"/>
      <circle cx="23" cy="39" r="2.5"/>
      <circle cx="40" cy="38" r="3"/>
      <circle cx="31" cy="44" r="2"/>
    </g>
  </svg>""",
    "jugo": f"""<svg {SVG_NS} viewBox="0 0 64 64">
    <ellipse cx="32" cy="55" rx="14" ry="3.4" fill="#000" opacity="0.22"/>
    <path d="M36 16l4-8h6" stroke="#f1f5f9" stroke-width="2.8" stroke-linecap="round" stroke-linejoin="round" fill="none"/>
    <rect x="20" y="16" width="24" height="36" rx="4" fill="#f97316"/>
    <path d="M20 16h12l-4 5H20z" fill="#fb923c"/>
    <path d="M44 16v36H34V16z" fill="#ea580c" opacity="0.65"/>
    <rect x="22" y="25" width="20" height="16" rx="3" fill="#fff7ed" opacity="0.92"/>
    <circle cx="32" cy="33" r="5" fill="#f59e0b"/>
    <path d="M32 28c1-2 3-2.5 4-2" stroke="#4d7c3f" stroke-width="1.6" stroke-linecap="round" fill="none"/>
  </svg>""",
}

_PIXMAP_CACHE: dict[tuple[str, int], QPixmap] = {}


def get_sprite_pixmap(sprite_id: str, size: int = 64) -> QPixmap:
    key = (sprite_id, size)
    cached = _PIXMAP_CACHE.get(key)
    if cached is not None:
        return cached
    svg = RAW_SPRITES.get(sprite_id)
    if not svg:
        empty = QPixmap(size, size)
        empty.fill(Qt.GlobalColor.transparent)
        return empty
    renderer = QSvgRenderer(QByteArray(svg.encode("utf-8")))
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
    renderer.render(painter)
    painter.end()
    _PIXMAP_CACHE[key] = pixmap
    return pixmap


def preload_sprites(sizes: tuple[int, ...] = (32, 96)) -> None:
    for sprite_id in RAW_SPRITES:
        for size in sizes:
            get_sprite_pixmap(sprite_id, size)
