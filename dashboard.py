"""The Windows dashboard shares the tray's UI thread and its current readings."""
import ctypes
from ctypes import wintypes as w
from functools import lru_cache
import os
from pathlib import Path
import re
import tkinter as tk

from PIL import Image, ImageDraw, ImageFont, ImageTk

from models import MODELS

ASSETS = Path(__file__).parent / "assets"
MODEL_IMAGES = {
    model.name: re.sub(r"[^a-z0-9]+", "-", model.name.lower()).strip("-") + ".webp"
    for model in MODELS
}
FONTS = Path(os.environ["WINDIR"]) / "Fonts"
WIDTH, HEIGHT = 778, 558
BG = "#0e1116"
PANEL = "#171c23"
HERO = "#141d23"
STROKE = "#28313a"
WHITE = "#f3f6fa"
SOFT = "#a3b2c2"
MINT = "#70ebbc"
AMBER = "#ffca6c"
CORAL = "#ff818a"
DARK = "#0b201c"
SEGMENT = "#10151b"
INTERVALS = (15, 30, 60, 300)


@lru_cache(maxsize=48)
def font(size, weight="normal"):
    filename = {"normal": "segoeui.ttf", "medium": "seguisb.ttf", "icons": "segmdl2.ttf"}[weight]
    return ImageFont.truetype(str(FONTS / filename), size)


class Drawing:
    """Draw in logical pixels and downsample once for smooth rounded controls."""
    def __init__(self, width, height, canvas_color, scale):
        self.scale = scale
        self.image = Image.new("RGB", (self.p(width), self.p(height)), canvas_color)
        self.pen = ImageDraw.Draw(self.image)

    def p(self, value):
        return round(value * self.scale)

    def box(self, x, y, width, height, radius, fill, outline=None):
        self.pen.rounded_rectangle(
            (self.p(x), self.p(y), self.p(x + width) - 1, self.p(y + height) - 1),
            radius=self.p(radius), fill=fill, outline=outline, width=self.p(1))

    def text(self, x, y, value, size, color=WHITE, weight="normal", anchor="lm"):
        self.pen.text((self.p(x), self.p(y)), value, font=font(self.p(size), weight),
                      fill=color, anchor=anchor)

    def measure(self, value, size, weight="normal"):
        return font(self.p(size), weight).getlength(value) / self.scale

    def symbol(self, x, y, glyph, size=18, color=SOFT):
        self.text(x, y, glyph, size, color, "icons", "mm")


def _image_path(label):
    # Unlisted HID devices can carry a recognized model name followed by " [ABCD]".
    name = re.sub(r" \[[0-9a-fA-F]{4}\]$", "", label)
    filename = MODEL_IMAGES.get(name)
    return ASSETS / "models" / filename if filename else ASSETS / "mouse.png"


def _make_hero(path, scale):
    surface = Drawing(734, 250, BG, scale)
    p = surface.p
    card = Image.new("RGB", surface.image.size, HERO)
    for candidate in dict.fromkeys((path, ASSETS / "mouse.png")):
        try:
            with Image.open(candidate) as art:
                photo = art.convert("RGB").resize((p(375), p(250)), Image.Resampling.LANCZOS)
        except (OSError, ValueError):
            continue
        fade = Image.new("L", (photo.width, 1))
        fade.putdata([min(255, round(255 * x / p(56))) for x in range(photo.width)])
        card.paste(photo, (card.width - photo.width, 0), fade.resize(photo.size))
        break
    mask = Image.new("L", card.size)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, card.width - 1, card.height - 1),
                                           radius=p(18), fill=255)
    surface.image.paste(card, (0, 0), mask)
    surface.box(0, 0, 734, 250, 18, None, "#2a3c40")
    return surface.image


class Dashboard:
    def __init__(self, state, devices, translate, refresh, set_preference):
        self.state = state
        self.devices = devices
        self.tr = translate
        self.refresh = refresh
        self.set_preference = set_preference
        self.selected = None
        self.buttons = {}
        self.button_styles = {}
        self.scale = 0
        self.visible = False
        self.needs_redraw = False
        self.open_requested = False
        self.root = tk.Tk()
        self.root.withdraw()
        self.root.title("Razer Mouse Battery")
        self.root.configure(bg=BG)
        self.root.resizable(False, False)
        self.root.iconbitmap(default=str(ASSETS / "app.ico"))
        self.root.protocol("WM_DELETE_WINDOW", self.hide)
        self.root.bind("<Escape>", self.hide)
        self.root.bind("<F5>", lambda event: self.refresh())
        self.root.bind("<Control-r>", lambda event: self.refresh())
        self.root.bind("<Configure>", self._size_changed)
        self.surface = tk.Label(self.root, bg=BG, bd=0, highlightthickness=0)
        self.surface.place(x=0, y=0, relwidth=1, relheight=1)
        self.hero = None
        self.hero_key = None
        self.root.update_idletasks()
        native = ctypes.WinDLL("user32")
        native.GetParent.argtypes = [w.HWND]
        native.GetParent.restype = w.HWND
        self.native = native
        self.handle = native.GetParent(self.root.winfo_id())
        if hasattr(native, "GetDpiForWindow"):
            native.GetDpiForWindow.argtypes = [w.HWND]
            native.GetDpiForWindow.restype = w.UINT
        dwm = ctypes.WinDLL("dwmapi")
        dwm.DwmSetWindowAttribute.argtypes = [w.HWND, w.DWORD, ctypes.c_void_p, w.DWORD]
        for attr, value in ((20, 1), (35, 0x16110E), (34, 0x3A3128)):
            dwm.DwmSetWindowAttribute(self.handle, attr, ctypes.byref(w.DWORD(value)), 4)
        self.root.after(50, self._dispatch)

    def _size_changed(self, event):
        if event.widget is self.root and self.visible and self._scale() != self.scale:
            self.request_draw()

    def _scale(self):
        dpi = self.native.GetDpiForWindow(self.handle) if hasattr(self.native, "GetDpiForWindow") else 96
        return min(max(1, dpi / 96), (self.root.winfo_screenheight() - 112) / HEIGHT,
                   (self.root.winfo_screenwidth() - 40) / WIDTH)

    def show(self, selected=None):
        if selected:
            self.selected = selected
        self.visible = True
        self.redraw()
        self.root.deiconify()
        self.root.lift()
        self.root.focus_force()

    def hide(self, event=None):
        self.visible = False
        self.root.withdraw()

    def request_draw(self):
        self.needs_redraw = True

    def request_open(self, selected):
        if selected:
            self.selected = selected
        self.open_requested = True

    def _dispatch(self):
        # A Win32 callback can run inside Tcl's dispatcher. Re-enter Tk only on a Tk event.
        if self.state["closing"]:
            self.root.quit()
            return
        if self.open_requested:
            self.open_requested = False
            self.show()
        elif self.visible and self.needs_redraw:
            self.redraw()
        self.root.after(60 if self.visible else 160, self._dispatch)

    def _photo(self, bitmap, width, height):
        return ImageTk.PhotoImage(bitmap.resize((round(width * self.scale), round(height * self.scale)),
                                                Image.Resampling.LANCZOS), master=self.root)

    def _button(self, key, x, y, width, height, command, style, text="", glyph="", selected=False):
        self.active_keys.add(key)
        if key not in self.buttons:
            widget = tk.Button(self.root, bd=0, highlightthickness=0, relief="flat", overrelief="flat",
                               takefocus=True, cursor="hand2", padx=0, pady=0, command=command)
            for event in ("<Enter>", "<Leave>", "<FocusIn>", "<FocusOut>"):
                widget.bind(event, self._button_state)
            widget.bind("<Return>", lambda event: event.widget.invoke())
            self.buttons[key] = widget
        button = self.buttons[key]
        descriptor = (width, height, style, text, glyph, selected, self.scale)
        if self.button_styles.get(key) != descriptor:
            self.button_styles[key] = descriptor
            button.images = [self._button_image(*descriptor[:-1], hot=hot, focus=focus)
                             for hot, focus in ((False, False), (True, False), (True, True))]
            button.configure(text=text, image=button.images[2 if self.root.focus_get() is button else 0],
                             activebackground=BG, bg=BG)
        button.place(x=round(x * self.scale), y=round(y * self.scale),
                     width=round(width * self.scale), height=round(height * self.scale))

    def _button_state(self, event):
        button = event.widget
        focused = self.root.focus_get() is button
        if event.type == tk.EventType.FocusOut:
            focused = False
        hot = event.type == tk.EventType.Enter
        button.configure(image=button.images[2 if focused else int(hot)])

    def _button_image(self, width, height, style, text, glyph, selected, hot, focus):
        base = {"segment": SEGMENT, "switch": PANEL, "cycle": HERO}.get(style, BG)
        d = Drawing(width, height, base, self.render_scale)
        mid = height / 2
        if style == "switch":
            color = ("#8bf7cd" if hot else MINT) if selected else ("#546579" if hot else "#3c4653")
            d.box(3, 3, width - 6, height - 6, mid, color)
            d.box(width - height + 6 if selected else 6, 6, height - 12, height - 12,
                  mid - 6, DARK if selected else WHITE)
        else:
            if style == "segment":
                bg = ("#29443e" if hot else "#223b37") if selected else ("#1e2a35" if hot else base)
                fg = MINT if selected else (WHITE if hot else SOFT)
                d.box(0, 0, width, height, 7, bg)
            elif style == "primary":
                fg = DARK
                d.box(0, 0, width, height, 10, "#92f6d2" if hot else MINT)
            else:
                fg = WHITE if hot else "#c5d0dc"
                d.box(0, 0, width, height, 10, "#252f3a" if hot else PANEL, "#384453" if hot else STROKE)
            size = 14 if style == "segment" else 15
            gap = 24 if glyph and text else 0
            if glyph:
                left = (width - d.measure(text, size, "medium") - gap) / 2
                d.symbol(left + 8 if text else width / 2, mid, glyph, 16, fg)
            if text:
                d.text((width + gap) / 2, mid - 1, text, size, fg, "medium", "mm")
        if focus:
            d.box(1, 1, width - 2, height - 2, 8, None, WHITE)
        return self._photo(d.image, width, height)

    def _segments(self, d, name, center, options, current, width):
        x = WIDTH - 46 - width
        d.box(x, center - 19, width, 38, 10, SEGMENT)
        count = len(options)
        for index, (value, label) in enumerate(options):
            left = round((width - 8) * index / count)
            right = round((width - 8) * (index + 1) / count)
            self._button((name, value), x + 4 + left, center - 15, right - left, 30,
                         lambda v=value: self.set_preference(name, v), "segment", label,
                         selected=current == value)

    def _picker(self):
        menu = tk.Menu(self.root, tearoff=False)
        try:
            for device in self.devices():
                label = device["label"]
                menu.add_command(label=("✓  " if self.selected == label else "     ") + label,
                                 command=lambda name=label: self.show(name))
            menu.tk_popup(self.root.winfo_rootx() + round(self.scale * 46),
                          self.root.winfo_rooty() + round(self.scale * 119))
        finally:
            menu.destroy()

    def _draw_mouse(self, d, item, multiple):
        tr = self.tr
        r = item["result"]
        unknown = item["label"] == "Razer Mouse Battery"
        name = item["label"] if not unknown else tr("Looking for a mouse", "Поиск мыши")
        if unknown and not self.state["polling"]:
            name = tr("Mouse not found", "Мышь не найдена")
        d.image.paste(self.hero, (d.p(22), d.p(20)))
        d.box(52, 52, 8, 8, 4, MINT if r else SOFT)
        status = tr("Connected", "Подключено") if r else tr("Offline", "Нет связи")
        if unknown and self.state["polling"]:
            status = tr("Scanning…", "Поиск…")
        d.text(69, 55, status, 14, MINT if r else SOFT, "medium")
        if r:
            end = 69 + d.measure(status, 14, "medium")
            d.box(end + 15, 49, 1, 15, 0, "#43515a")
            d.text(end + 30, 55, r.link, 14, "#c2cfdb", "medium")

        limit = 296 if multiple else 341
        size = 29
        while d.measure(name, size, "medium") > limit and size > 19:
            size -= 1
        if d.measure(name, size, "medium") <= limit:
            d.text(50, 94, name, size, WHITE, "medium")
        else:
            words = name.split()
            split = min(range(1, len(words)), key=lambda i: abs(
                d.measure(" ".join(words[:i]), size) - d.measure(" ".join(words[i:]), size)))
            d.text(50, 83, " ".join(words[:split]), size, WHITE, "medium")
            d.text(50, 106, " ".join(words[split:]), size, WHITE, "medium")
        if multiple:
            self._button("devices", 354, 78, 34, 34, self._picker, "cycle", glyph="\ue70d")

        if r:
            color = CORAL if r.percent <= 20 else (AMBER if r.percent <= 50 else MINT)
            number = str(r.percent)
            d.text(47, 159, number, 72, WHITE, "medium")
            percent_x = 51 + d.measure(number, 72, "medium")
            d.text(percent_x, 171, "%", 36, SOFT, "medium")
            if r.charging:
                label = tr("Fully charged", "Заряжено") if r.percent == 100 else tr("Charging", "Заряжается")
                pill_x = percent_x + 52
                d.box(pill_x, 151, d.measure(label, 14, "medium") + 43, 31, 15, "#1a3b34")
                points = [(10, 0), (1, 10), (6, 10), (4, 17), (14, 6), (9, 6)]
                d.pen.polygon([(d.p(pill_x + 10 + x), d.p(158 + y)) for x, y in points], fill=MINT)
                d.text(pill_x + 30, 166, label, 14, MINT, "medium")
            elif r.percent <= 20:
                d.text(percent_x + 48, 168, tr("Low battery", "Низкий заряд"), 15, color, "medium")
            for i in range(32):
                start = 52 + i * 10
                d.box(start, 218, 8, 14, 2, "#34404a")
                fill = min(1, max(0, r.percent * 32 / 100 - i))
                if fill:
                    d.box(start, 218, max(1, fill * 8), 14, 2, color)
        elif item["last_good"] is not None:
            d.text(51, 159, f'{item["last_good"]}%', 56, SOFT, "medium")
            d.text(52, 219, tr("Last reading at ", "Последнее чтение в ") + item["last_seen"], 15, SOFT)
        else:
            d.text(51, 155, tr("Wake the mouse or connect", "Разбуди мышь или подключи"), 17, SOFT)
            d.text(51, 182, tr("its USB receiver.", "USB-приёмник."), 17, SOFT)

    def _draw_options(self, d):
        tr = self.tr
        d.box(22, 286, 734, 192, 16, PANEL, STROKE)
        for y in (350, 414):
            d.box(46, y, 686, 1, 0, STROKE)
        for y, glyph, title in (
            (318, "\ue916", tr("Refresh interval", "Интервал обновления")),
            (382, "\uea8f", tr("Low battery alerts", "Уведомления о заряде")),
            (446, "\ue774", tr("Language", "Язык интерфейса")),
        ):
            d.symbol(58, y, glyph, 19, "#a0b6c8")
            d.text(86, y - 1, title, 16, WHITE, "medium")

        interval = self.state["interval"]
        options = [(15, tr("15 s", "15 с")), (30, tr("30 s", "30 с")),
                   (60, tr("1 min", "1 мин")), (300, tr("5 min", "5 мин"))]
        if interval not in INTERVALS:
            options.append((interval, f"{interval:g}" + tr(" s", " с")))
        self._segments(d, "interval", 318, options, interval, 280 if len(options) == 4 else 380)
        d.text(662, 381, tr("At 20% and 10%", "При 20% и 10%"), 14, SOFT, anchor="rm")
        self._button("alerts", 679, 366, 53, 32, lambda: self.set_preference(
            "alerts", not self.state["alerts"]), "switch", tr("Alerts", "Уведомления"),
            selected=self.state["alerts"])
        self._segments(d, "language", 446, [("ru", "Русский"), ("en", "English")],
                       self.state["language"], 204)

    def redraw(self):
        self.needs_redraw = False
        if not self.visible or self.state["closing"]:
            return
        devices = self.devices()
        if not devices:
            return
        new_scale = self._scale()
        if self.scale != new_scale:
            self.scale = new_scale
            self.render_scale = 2 if new_scale <= 1.5 else 3
            width, height = round(WIDTH * self.scale), round(HEIGHT * self.scale)
            self.root.geometry(f"{width}x{height}")
        self.active_keys = set()
        current = next((s for s in devices if s["label"] == self.selected), None)
        if current is None:
            current = next((s for s in devices if s["result"]), devices[0])
            self.selected = current["label"]
        hero_key = (_image_path(current["label"]), self.render_scale)
        if self.hero_key != hero_key:
            self.hero = _make_hero(*hero_key)
            self.hero_key = hero_key
        d = Drawing(WIDTH, HEIGHT, BG, self.render_scale)
        self._draw_mouse(d, current, len(devices) > 1)
        self._draw_options(d)
        tr = self.tr
        if self.state.get("error"):
            message = self.state["error"]
        elif self.state["polling"]:
            message = tr("Refreshing…", "Обновление…")
        else:
            message = tr("Updated at ", "Обновлено в ") + self.state.get("updated", "—")
        d.symbol(34, 516, "\ue823", 15)
        d.text(52, 515, message, 14, CORAL if self.state.get("error") else SOFT)
        self._button("hide", 482, 495, 116, 42, self.hide, "secondary", tr("To tray", "В трей"), "\ue74b")
        self._button("refresh", 610, 495, 146, 42, self.refresh, "primary", tr("Refresh", "Обновить"), "\ue72c")
        for key in set(self.buttons) - self.active_keys:
            self.buttons.pop(key).destroy()
            self.button_styles.pop(key)
        self.bitmap = self._photo(d.image, WIDTH, HEIGHT)
        self.surface.configure(image=self.bitmap)
