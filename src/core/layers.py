"""
Layers on the MAIN canvas.

A LayerStack is an ordered list of Layers, bottom first. Every layer owns
its own shape registry (name -> shape, group members included, exactly
like the old flat MAIN registry), so a name only has to be unique inside
its layer. One layer is active: bare names resolve there and new shapes
are created there. Other layers are reached with `layer:name`.

Drawing order is layer order first, then each shape's z_coord inside its
layer. A layer's style overrides how its shapes are drawn without
changing the shapes themselves:

    ASIS   the shapes' own style
    WIRE   outline only, no fill
    GRAY   every shape filled with one gray, then a faint outline of each
           polygon on top so the members of a composite stay visible
"""
import re

from PIL import ImageColor

from src.core.shape import ShapeGroup

STYLES = ('ASIS', 'WIRE', 'GRAY')
DEFAULT_GRAY = '#dddddd'
FAINT_OUTLINE = '#b4b4b4'
DEFAULT_LAYER = 'base'

_NAME_RE = re.compile(r'^[A-Za-z0-9_\-]+$')


def check_layer_name(name):
    """Raise unless name is a usable layer name (letters, digits, _ and -)."""
    if not name or not _NAME_RE.match(name):
        raise ValueError(
            f"Layer name '{name}' is not allowed: use letters, digits, _ and - only"
        )


def parse_gray(value):
    """A GRAY value: 0-255 (gray level) or any PIL color. Returns '#rrggbb'."""
    if value is None:
        return DEFAULT_GRAY
    if re.fullmatch(r'\d{1,3}', value):
        level = int(value)
        if level > 255:
            raise ValueError("GRAY level must be 0-255")
        return f"#{level:02x}{level:02x}{level:02x}"
    try:
        r, g, b = ImageColor.getrgb(value)[:3]
    except ValueError:
        raise ValueError(f"GRAY: '{value}' is not a gray level (0-255) or a color")
    return f"#{r:02x}{g:02x}{b:02x}"


class Layer:
    def __init__(self, name):
        self.name = name
        self.shapes = {}
        self.visible = True
        self.locked = False
        self.style = 'ASIS'
        self.gray = DEFAULT_GRAY

    def flags(self):
        """Short text for LAYER LIST: style and the hidden/locked flags."""
        style = f"GRAY {self.gray}" if self.style == 'GRAY' else self.style
        bits = [style]
        if not self.visible:
            bits.append('hidden')
        if self.locked:
            bits.append('locked')
        return ', '.join(bits)


class LayerStack:
    """The ordered layers of MAIN; layers[0] is drawn first (bottom)."""

    def __init__(self):
        self.reset()

    def reset(self):
        self.layers = [Layer(DEFAULT_LAYER)]
        self.active = DEFAULT_LAYER

    def restore(self, other):
        """Take over another stack's state, keeping this object."""
        self.layers = other.layers
        self.active = other.active

    # -- lookup -------------------------------------------------------

    def names(self):
        return [layer.name for layer in self.layers]

    def find(self, name):
        for layer in self.layers:
            if layer.name == name:
                return layer
        return None

    def get(self, name):
        layer = self.find(name)
        if layer is None:
            raise ValueError(f"No layer '{name}' (layers: {', '.join(self.names())})")
        return layer

    def index(self, name):
        return self.names().index(self.get(name).name)

    @property
    def active_layer(self):
        return self.get(self.active)

    def layer_of(self, shape):
        """The layer whose registry holds this shape object, or None."""
        for layer in self.layers:
            if any(s is shape for s in layer.shapes.values()):
                return layer
        return None

    def all_shapes(self):
        return [s for layer in self.layers for s in layer.shapes.values()]

    # -- structure ----------------------------------------------------

    def add(self, layer, position):
        """Insert a layer at a list position (0 = bottom)."""
        check_layer_name(layer.name)
        if self.find(layer.name):
            raise ValueError(f"Layer '{layer.name}' already exists")
        self.layers.insert(position, layer)

    def move_to(self, name, position):
        layer = self.get(name)
        self.layers.remove(layer)
        position = max(0, min(position, len(self.layers)))
        self.layers.insert(position, layer)


# ----------------------------------------------------------------------
# Drawing
# ----------------------------------------------------------------------

def _leaves(shape):
    """The drawable shapes of a shape: a group's members, recursively,
    in z order; anything else is itself."""
    if isinstance(shape, ShapeGroup):
        members = sorted(shape.get_members(),
                         key=lambda m: m.attrs['style']['z_coord'])
        return [leaf for m in members for leaf in _leaves(m)]
    return [shape]


def _draw_as(shape, draw, **override):
    """Draw a shape with some style values replaced, then put them back."""
    saved = shape.attrs['style']
    shape.attrs['style'] = {**saved, **override}
    try:
        shape.draw(draw)
    finally:
        shape.attrs['style'] = saved


def draw_layer(draw, layer, shapes):
    """Draw one layer's shapes (already in z order) in the layer's style."""
    if layer is None or layer.style == 'ASIS':
        for shape in shapes:
            shape.draw(draw)
        return

    leaves = [leaf for shape in shapes for leaf in _leaves(shape)]
    if layer.style == 'WIRE':
        for leaf in leaves:
            _draw_as(leaf, draw, fill=None, transparency=1.0)
        return

    # GRAY: one flat gray area, then faint outlines of every polygon on
    # top so you can still see what the composite is made of
    for leaf in leaves:
        _draw_as(leaf, draw, fill=layer.gray, color=layer.gray,
                 transparency=1.0)
    for leaf in leaves:
        if leaf.attrs['type'] == 'Polygon':
            _draw_as(leaf, draw, fill=None, color=FAINT_OUTLINE, width=1,
                     transparency=1.0)
