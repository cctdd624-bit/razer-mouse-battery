"""Razer mouse power profiles. See docs/compatibility.md for sources and coverage."""
from dataclasses import dataclass
import re

VERSION = "1.0.0"
VID = 0x1532


@dataclass(frozen=True)
class Model:
    name: str
    cable: tuple = ()
    radio: tuple = ()
    transaction: int = 0x1F
    charging: bool = True
    bluetooth: tuple = ()
    accessory: bool = False

    @property
    def links(self):
        for kind, ids in (("USB", self.cable), ("2.4 GHz", self.radio), ("Bluetooth", self.bluetooth)):
            for pid in ids:
                yield pid, kind

    @property
    def transactions(self):
        # Viper Ultimate firmware in the field also answers 3F.
        order = (0x3F, 0xFF, 0x1F) if self.name == "Viper Ultimate" else (
            self.transaction, 0x1F, 0x3F, 0xFF)
        return tuple(dict.fromkeys(order))


MODELS = (
    Model("Atheris", (), (0x0062,), charging=False),
    Model("Basilisk Mobile", (0x00D3,), (0x00D4,), charging=False),
    Model("Basilisk Ultimate", (0x0086,), (0x0088,)),
    Model("Basilisk V3 Pro", (0x00AA,), (0x00AB,)),
    Model("Basilisk V3 Pro 35K", (0x00CC,), (0x00CD,)),
    Model("Basilisk V3 Pro 35K Phantom Green Edition", (0x00D6,), (0x00D7,)),
    Model("Basilisk V3 X HyperSpeed", (), (0x00B9,), charging=False),
    Model("Basilisk V4 Pro", (0x00E2,), (0x00E3,)),
    Model("Basilisk X HyperSpeed", (), (0x0083,), 0xFF, charging=False),
    Model("Cobra HyperSpeed", (0x00DA,), (0x00DB,)),
    Model("Cobra Pro", (0x00AF,), (0x00B0,)),
    Model("DeathAdder V2 Pro", (0x007C,), (0x007D,), 0x3F),
    Model("DeathAdder V2 X HyperSpeed", (), (0x009C,), charging=False),
    Model("DeathAdder V3 HyperSpeed", (0x00C4,), (0x00C5,)),
    Model("DeathAdder V3 Pro", (0x00B6, 0x00C2), (0x00B7, 0x00C3)),
    Model("DeathAdder V4 Pro", (0x00BE,), (0x00BF,)),
    Model("Lancehead", (0x0059,), (0x005A,), 0x3F),
    Model("Lancehead Wireless", (0x0070,), (0x006F,)),
    Model("Mamba 2012", (0x0024,), (0x0025,), 0xFF),
    Model("Mamba Chroma", (0x0044,), (0x0045,), 0xFF),
    Model("Mamba Wireless", (0x0073,), (0x0072,), 0x3F),
    Model("Naga Epic", (0x001F,), (), 0xFF),
    Model("Naga Epic Chroma", (0x003E,), (0x003F,), 0xFF),
    Model("Naga Pro", (0x008F,), (0x0090,)),
    Model("Naga V2 HyperSpeed", (), (0x00B4,), charging=False),
    Model("Naga V2 Pro", (0x00A7,), (0x00A8,)),
    Model("Naga V3 Pro", (0x00E7,), (0x00E8,)),
    Model("Orochi V2", (), (0x0094,), charging=False, bluetooth=(0x0095,)),
    Model("Orochi V2 (2026)", (), (0x00E0,), charging=False),
    Model("Ouroboros", (0x0032,), (), 0xFF),
    Model("Pro Click", (0x0080,), (0x0077,)),
    Model("Pro Click Mini", (), (0x009A,), charging=False),
    Model("Pro Click V2", (0x00D0,), (0x00D1,)),
    Model("Pro Click V2 Vertical Edition", (0x00C7,), (0x00C8,)),
    Model("Viper Mini SE", (0x009E,), (0x009F,)),
    Model("Viper Ultimate", (0x007A,), (0x007B,), 0xFF),
    Model("Viper V2 Pro", (0x00A5,), (0x00A6,)),
    Model("Viper V3 HyperSpeed", (), (0x00B8,), charging=False),
    Model("Viper V3 Pro", (0x00C0,), (0x00C1,)),
    Model("Viper V3 Pro SE", (0x00DE,), (0x00DF,)),
    Model("Viper V4 Pro", (0x00E5,), (0x00E6,)),
    Model("HyperPolling Wireless Dongle", (), (0x00B3,), accessory=True),
    Model("Mouse Dock Pro", (), (0x00A4,), accessory=True),
)
BY_PID = {pid: (model, link) for model in MODELS for pid, link in model.links}
FAMILIES = ("Atheris", "Basilisk", "Cobra", "DeathAdder", "Lancehead", "Mamba",
            "Naga", "Orochi", "Ouroboros", "Pro Click", "Viper")
# Fixed-cable mice have no cell. Do not query their power class.
WIRED_ONLY = frozenset({
    0x0015, 0x0016, 0x0020, 0x0029, 0x002E, 0x002F, 0x0034, 0x0036, 0x0037,
    0x0038, 0x0040, 0x0041, 0x0042, 0x0043, 0x0046, 0x004C, 0x004F, 0x0050,
    0x0053, 0x0054, 0x005B, 0x005C, 0x005E, 0x005F, 0x0060, 0x0064, 0x0065,
    0x0067, 0x006A, 0x006B, 0x006C, 0x006E, 0x0071, 0x0078, 0x0084, 0x0085,
    0x008A, 0x008C, 0x008D, 0x0091, 0x0096, 0x0098, 0x0099, 0x00A1, 0x00A3,
    0x00B2, 0x00CB,
})


def mouse_name(product):
    """Match only a model name. Do not print arbitrary system device names."""
    clean = re.sub(r"[^a-z0-9]", "", product.lower())
    if not clean.startswith("razer"):
        return None
    clean = clean.removeprefix("razer").removeprefix("razer")
    for model in sorted(MODELS, key=lambda x: -len(x.name)):
        key = re.sub(r"[^a-z0-9]", "", model.name.lower())
        if not model.accessory and clean.startswith(key):
            return model.name
    for family in FAMILIES:
        if clean.startswith(family.replace(" ", "").lower()):
            return family + " series"
    return None
