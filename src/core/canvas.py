"""
Canvas management for Shape Studio - Phase 5
Handles the 768x768 PIL image with optional ruler overlay, grid, and z-ordering
"""
from PIL import Image, ImageDraw, ImageFont
from src.config import config


def _fmt(v):
    """Compact number for labels: 28, 0.5, 19.2"""
    return f"{round(v, 4):g}"


class Canvas:
    """Manages the drawing canvas and shape collection"""
    
    def __init__(self, size=768):
        self.size = size
        self.width = config.canvas.width
        self.height = config.canvas.height
        self.image = Image.new('RGBA', (self.width, self.height), (255, 255, 255, 255))
        self.draw = ImageDraw.Draw(self.image)
        self.shapes = []
        self.next_z_coord = 0
        # MAIN only: a callable returning the LayerStack. When set, the
        # shape list is every layer's shapes and drawing goes layer by
        # layer (see _draw_shapes). solo_layer draws just that layer.
        self.layer_provider = None
        self.solo_layer = None
        
        # Display options
        self.show_rulers = True
        self.show_grid = True
        # Grid spacing is a float; grid_unit says whether it counts pixels
        # ('px') or physical units of the viewport SIZE ('unit')
        self.grid_spacing = float(config.canvas.grid_spacing)
        self.grid_unit = 'px'
        # Viewport border: (width_px, height_px) or None
        self.viewport = None
        # Physical size of the viewport, (width_units, height_units) or None
        self.viewport_size = None
        # Tick marks along the viewport border: None or
        # {'spacing', 'unit', 'major', 'labels', 'all'}; show_ticks hides them
        self.ticks = None
        self.show_ticks = True
        # Markers at major-tick intersections inside the viewport:
        # None (off), 'under' (below shapes) or 'top' (above shapes)
        self.markers = None

        # Draw initial grid
        if self.show_grid:
            self._draw_grid_on_canvas(self.draw)

    def add_shape(self, shape):
        """Add shape to canvas with automatic z-order assignment"""
        from src.config import config
        
        auto_assign = config.canvas.auto_assign_zorder
        
        if auto_assign:
            current_z = shape.attrs['style']['z_coord']
            
            # Check if the last history entry is a ZORDER command
            history = shape.attrs.get('history', [])
            last_command = history[-1][1] if history else ""
            is_manual_zorder = last_command.startswith('ZORDER')
            
            if current_z == 0 and not is_manual_zorder:
                # Default z=0 and not from ZORDER command -> auto-assign
                shape.attrs['style']['z_coord'] = self.next_z_coord
                self.next_z_coord += 1
            # Else: explicit z_coord (manual ZORDER), counter unchanged
        
        self.shapes.append(shape)
        self.redraw()

    def remove_shape(self, shape):
        """Remove a shape from the canvas"""
        if shape in self.shapes:
            self.shapes.remove(shape)
            
    def sync_shapes(self, shapes_dict):
        """Sync canvas's shape list with a dictionary of shapes
        
        This rebuilds the canvas to match the executor's registry.
        Use this after deleting/stashing shapes.
        """
        # Replace our shapes list with values from the dict. A group whose
        # members are all registered on their own is skipped - the members
        # draw themselves at their own z, and drawing the group too would
        # paint them twice. Groups whose members aren't registered (LOAD of
        # a stored group) are kept so they still draw.
        from src.core.shape import ShapeGroup
        if self.layer_provider is not None:
            # Layered canvas: always every layer, whatever dict was passed
            shapes = self.layer_provider().all_shapes()
        else:
            shapes = list(shapes_dict.values())
        present = {id(s) for s in shapes}

        def covered(group):
            leaves = group.get_members(recursive=True)
            return bool(leaves) and all(id(leaf) in present for leaf in leaves)

        self.shapes = [s for s in shapes
                       if not (isinstance(s, ShapeGroup) and covered(s))]
        # Redraw everything
        self.redraw()
        
    def clear(self):
        """Clear all shapes and reset canvas"""
        self.shapes = []
        self.image = Image.new('RGB', (self.width, self.height), 'white')
        self.draw = ImageDraw.Draw(self.image)
        
        # Redraw grid if enabled
        if self.show_grid:
            self._draw_grid_on_canvas(self.draw)
        
    def reset_overlays(self):
        """Back to startup overlays: no viewport, SIZE, ticks or markers,
        default grid (on, config spacing in px). Pixel rulers untouched."""
        self.viewport = None
        self.viewport_size = None
        self.ticks = None
        self.show_ticks = True
        self.markers = None
        self.show_grid = True
        self.grid_spacing = float(config.canvas.grid_spacing)
        self.grid_unit = 'px'
        self.redraw()

    def get_shapes(self):
        """Return list of all shapes"""
        return self.shapes
    
    def redraw(self):
        """Redraw all shapes on a fresh canvas, respecting z-order"""
        self.image = Image.new('RGBA', (self.width, self.height), (255, 255, 255, 255))
        self.draw = ImageDraw.Draw(self.image)
        
        # Draw grid first (if enabled) so shapes appear on top
        if self.show_grid:
            self._draw_grid_on_canvas(self.draw)

        # Draw viewport border if set (sits above grid, below shapes)
        if self.viewport is not None:
            self._draw_viewport_border(self.draw)

        # Markers UNDER shapes: a shape covering one hides it
        if self.markers == 'under':
            self._draw_markers(self.draw)

        self._draw_shapes(self.draw)

        # Markers ON TOP: every marker shows
        if self.markers == 'top':
            self._draw_markers(self.draw)

    def _draw_shapes(self, draw):
        """Draw the shape list: by z_coord, or on a layered canvas layer by
        layer (bottom first, hidden layers skipped) in each layer's style.
        A shape not (yet) in any layer's registry counts as the active
        layer's - add_shape can run before the registry entry is made."""
        def by_z(shapes):
            return sorted(shapes, key=lambda s: s.attrs['style']['z_coord'])

        if self.layer_provider is None:
            for shape in by_z(self.shapes):
                shape.draw(draw)
            return

        from src.core.layers import draw_layer
        stack = self.layer_provider()
        where = {}
        for i, layer in enumerate(stack.layers):
            for shape in layer.shapes.values():
                where[id(shape)] = i
        active = stack.index(stack.active)
        buckets = [[] for _ in stack.layers]
        for shape in self.shapes:
            buckets[where.get(id(shape), active)].append(shape)
        for layer, bucket in zip(stack.layers, buckets):
            if not layer.visible:
                continue
            if self.solo_layer is not None and layer.name != self.solo_layer:
                continue
            draw_layer(draw, layer, by_z(bucket))

    MARKER_ARM = 2                   # cross is 2*arm+1 = 5px across
    MARKER_COLOR = (180, 60, 60)     # same muted red as border and ticks

    def marker_points(self):
        """Canvas points where major ticks cross, strictly inside the
        viewport; [] unless a viewport and TICKS are set"""
        if not (self.ticks and self.viewport):
            return []
        step = self.step_px(self.ticks['spacing'], self.ticks['unit'])
        if step is None:
            return []
        major = self.ticks.get('major') or 1
        left, top, right, bottom = self.viewport_box()
        xs = [p for _, p in self._positions(left, step[0] * major, left, right)
              if left < p < right]
        ys = [p for _, p in self._positions(top, step[1] * major, top, bottom)
              if top < p < bottom]
        return [(x, y) for y in ys for x in xs]

    def _draw_markers(self, draw):
        """Small 1px crosses at the major-tick intersections"""
        a, c = self.MARKER_ARM, self.MARKER_COLOR
        for x, y in self.marker_points():
            draw.line([(x - a, y), (x + a, y)], fill=c, width=1)
            draw.line([(x, y - a), (x, y + a)], fill=c, width=1)

    # ------------------------------------------------------------------
    # Viewport geometry
    # ------------------------------------------------------------------

    def viewport_box(self):
        """(left, top, right, bottom) of the viewport in canvas px, or None"""
        if self.viewport is None:
            return None
        vp_w, vp_h = self.viewport
        left = (self.width - vp_w) // 2
        top = (self.height - vp_h) // 2
        return left, top, left + vp_w, top + vp_h

    def px_per_unit(self):
        """(x, y) pixels per physical unit, or None without a viewport SIZE.

        Each axis gets its own scale so the last unit lands exactly on the
        border even though the viewport is rounded to whole pixels."""
        if self.viewport is None or self.viewport_size is None:
            return None
        return (self.viewport[0] / self.viewport_size[0],
                self.viewport[1] / self.viewport_size[1])

    def step_px(self, spacing, unit):
        """Spacing as (x_px, y_px); 'unit' spacing needs a viewport SIZE."""
        if unit == 'unit':
            ppu = self.px_per_unit()
            if ppu is None:
                return None
            return spacing * ppu[0], spacing * ppu[1]
        return float(spacing), float(spacing)

    @staticmethod
    def _positions(origin, step, lo, hi):
        """round(origin + i*step) for every i landing within [lo, hi].
        Each position is computed from the origin, so error doesn't add up."""
        import math
        i_min = math.ceil((lo - origin) / step - 1e-9)
        i_max = math.floor((hi - origin) / step + 1e-9)
        return [(i, int(round(origin + i * step))) for i in range(i_min, i_max + 1)]

    def _draw_grid_on_canvas(self, draw):
        """Draw grid lines every grid_spacing (px or viewport units).

        With a viewport the grid starts at its top-left corner; without one
        it starts at the canvas corner as before."""
        grid_color = (220, 220, 220)  # Light gray
        step = self.step_px(self.grid_spacing, self.grid_unit)
        if step is None:
            return
        box = self.viewport_box()
        ox, oy = (box[0], box[1]) if box else (0, 0)
        # Keep a sane floor so a stray tiny value can't hang the redraw
        sx, sy = max(2.0, step[0]), max(2.0, step[1])

        for _, x in self._positions(ox, sx, 1, self.width - 1):
            draw.line([(x, 0), (x, self.height)], fill=grid_color, width=1)
        for _, y in self._positions(oy, sy, 1, self.height - 1):
            draw.line([(0, y), (self.width, y)], fill=grid_color, width=1)

    def _draw_viewport_border(self, draw):
        """Draw a centered viewport border indicating the physical canvas boundary.

        self.viewport is (width_px, height_px) already in pixel coordinates,
        clamped to fit within the canvas on set.  The border sits above the
        grid but below all shapes.
        """
        vp_w, vp_h = self.viewport

        # Center within canvas
        left   = (self.width  - vp_w) // 2
        top    = (self.height - vp_h) // 2
        right  = left + vp_w
        bottom = top  + vp_h

        border_color = (180, 60, 60)   # Muted red — distinct from gray grid
        border_width = 2

        draw.rectangle(
            [left, top, right, bottom],
            outline=border_color,
            width=border_width
        )

        # Dimension label in top-left corner of the border
        try:
            from PIL import ImageFont
            font = ImageFont.truetype("arial.ttf", 9)
        except Exception:
            from PIL import ImageFont
            font = ImageFont.load_default()

        label = f"{vp_w}×{vp_h}px"
        if self.viewport_size is not None:
            label = f"{_fmt(self.viewport_size[0])}×{_fmt(self.viewport_size[1])} ({label})"
        draw.text((left + 4, top + 3), label, fill=border_color, font=font)

    # ------------------------------------------------------------------
    # Viewport ticks
    # ------------------------------------------------------------------

    TICK_MAJOR = 8          # same lengths and font as the pixel rulers
    TICK_MINOR = 4
    TICK_COLOR = (180, 60, 60)      # same muted red as the viewport border

    def ticks_active(self):
        """True when ticks are set, switched on, and can be placed"""
        if not (self.show_ticks and self.ticks and self.viewport):
            return False
        return self.step_px(self.ticks['spacing'], self.ticks['unit']) is not None

    @staticmethod
    def _tick_font():
        try:
            return ImageFont.truetype("arial.ttf", 9)
        except Exception:
            return ImageFont.load_default()

    def _tick_layout(self):
        """Tick marks per edge plus the padding needed to fit them.

        Returns (marks, pad_x, pad_y). marks is a list of
        (edge, pos_px, length, label_or_None) in canvas coordinates; edge
        is 'top', 'bottom', 'left' or 'right'. Ticks always point outward,
        so the image is padded (equally on both sides, to keep the
        viewport centred) wherever the border is too close to the edge."""
        t = self.ticks
        left, top, right, bottom = self.viewport_box()
        sx, sy = self.step_px(t['spacing'], t['unit'])
        major = t.get('major')
        labels = t.get('labels', False)
        edges = ('top', 'left', 'bottom', 'right') if t.get('all') else ('top', 'left')

        def mark(i):
            is_major = major is None or i % major == 0
            length = self.TICK_MAJOR if is_major else self.TICK_MINOR
            text = _fmt(i * t['spacing']) if labels and is_major else None
            return length, text

        marks = []
        for edge in edges:
            if edge in ('top', 'bottom'):
                positions = self._positions(left, sx, left, right)
            else:
                positions = self._positions(top, sy, top, bottom)
            for i, p in positions:
                length, text = mark(i)
                marks.append((edge, p, length, text))

        # Outward extent each edge needs, label included
        font = self._tick_font()
        probe = ImageDraw.Draw(Image.new('RGB', (1, 1)))
        def text_size(s):
            b = probe.textbbox((0, 0), s, font=font)
            return b[2] - b[0], b[3] - b[1]
        need = {e: 0 for e in ('top', 'bottom', 'left', 'right')}
        for edge, _, length, text in marks:
            extent = length
            if text is not None:
                w, h = text_size(text)
                extent += 3 + (h if edge in ('top', 'bottom') else w)
            need[edge] = max(need[edge], extent + 2)

        gap_l, gap_t = left, top
        gap_r, gap_b = self.width - right, self.height - bottom
        pad_x = max(0, need['left'] - gap_l, need['right'] - gap_r)
        pad_y = max(0, need['top'] - gap_t, need['bottom'] - gap_b)
        return marks, pad_x, pad_y

    def _composite_with_ticks(self, base):
        """base (the canvas image) padded as needed, with ticks drawn"""
        marks, pad_x, pad_y = self._tick_layout()
        out = Image.new('RGB', (self.width + 2 * pad_x, self.height + 2 * pad_y), 'white')
        if base.mode == 'RGBA':
            out.paste(base, (pad_x, pad_y), mask=base.split()[3])
        else:
            out.paste(base, (pad_x, pad_y))
        draw = ImageDraw.Draw(out)
        font = self._tick_font()
        left, top, right, bottom = self.viewport_box()
        c = self.TICK_COLOR
        for edge, p, length, text in marks:
            if edge == 'top':
                x, y = p + pad_x, top + pad_y
                draw.line([(x, y), (x, y - length)], fill=c, width=1)
                if text:
                    b = draw.textbbox((0, 0), text, font=font)
                    draw.text((x - (b[2] - b[0]) // 2 - b[0], y - length - 3 - b[3]),
                              text, fill=c, font=font)
            elif edge == 'bottom':
                x, y = p + pad_x, bottom + pad_y
                draw.line([(x, y), (x, y + length)], fill=c, width=1)
                if text:
                    b = draw.textbbox((0, 0), text, font=font)
                    draw.text((x - (b[2] - b[0]) // 2 - b[0], y + length + 3 - b[1]),
                              text, fill=c, font=font)
            elif edge == 'left':
                x, y = left + pad_x, p + pad_y
                draw.line([(x, y), (x - length, y)], fill=c, width=1)
                if text:
                    b = draw.textbbox((0, 0), text, font=font)
                    draw.text((x - length - 3 - b[2], y - (b[3] - b[1]) // 2 - b[1]),
                              text, fill=c, font=font)
            else:  # right
                x, y = right + pad_x, p + pad_y
                draw.line([(x, y), (x + length, y)], fill=c, width=1)
                if text:
                    b = draw.textbbox((0, 0), text, font=font)
                    draw.text((x + length + 3 - b[0], y - (b[3] - b[1]) // 2 - b[1]),
                              text, fill=c, font=font)
        return out

    def display_offset(self):
        """(x, y) where canvas pixel (0, 0) sits in get_display_image()"""
        if self.ticks_active():
            _, pad_x, pad_y = self._tick_layout()
            return pad_x, pad_y
        if self.show_rulers:
            return self.RULER_MARGIN, self.RULER_MARGIN
        return 0, 0

    def save(self, filename, ticks=True):
        """Save the canvas to PNG - ticks included (image padded to fit)
        unless ticks=False (BATCH output), pixel rulers never"""
        if ticks and self.ticks_active():
            self._composite_with_ticks(self.image).save(filename, 'PNG')
            return
        # Convert RGBA to RGB for saving
        if self.image.mode == 'RGBA':
            rgb_image = Image.new('RGB', self.image.size, (255, 255, 255))
            rgb_image.paste(self.image, mask=self.image.split()[3])  # Use alpha as mask
            rgb_image.save(filename, 'PNG')
        else:
            self.image.save(filename, 'PNG')

    def toggle_rulers(self):
        """Toggle ruler visibility"""
        self.show_rulers = not self.show_rulers
        return self.show_rulers

    def toggle_grid(self):
        """Toggle grid visibility"""
        self.show_grid = not self.show_grid
        self.redraw()  # Redraw to update grid visibility
        return self.show_grid
        
    RULER_MARGIN = 30

    def get_display_image(self):
        """Get a copy of the image for display: with viewport ticks when they
        are active (exactly what SAVE writes), else with the optional pixel
        rulers"""
        if self.ticks_active():
            return self._composite_with_ticks(self.image)
        if self.show_rulers:
            # Create larger image with margin for rulers
            margin = self.RULER_MARGIN
            display_size = self.size + 2 * margin
            display_img = Image.new('RGB', (display_size, display_size), 'white')
            
            # Paste the canvas in the center
            display_img.paste(self.image, (margin, margin))
            
            # Draw rulers on the margin
            self._draw_rulers(display_img, margin)
            
            return display_img
        else:
            # Return canvas without rulers
            return self.image.copy()
        
    def _draw_rulers(self, img, margin):
        """Draw ruler marks with labels OUTSIDE the canvas area"""
        draw = ImageDraw.Draw(img)
        
        # Try to use a small font, fall back to default if not available
        try:
            font = ImageFont.truetype("arial.ttf", 9)
        except:
            font = ImageFont.load_default()
        
        ruler_color = (100, 100, 100)
        tick_length_major = 8
        tick_length_minor = 4
        
        # Major tick every 128 pixels, minor every 64
        major_interval = 128
        minor_interval = 64
        
        # Canvas starts at (margin, margin) in the display image
        canvas_start = margin
        canvas_end = margin + self.size
        
        # Draw top ruler
        for x in range(0, self.size + 1, minor_interval):
            canvas_x = canvas_start + x
            if x % major_interval == 0:
                # Major tick - extends into margin
                draw.line([(canvas_x, canvas_start - tick_length_major), 
                          (canvas_x, canvas_start)], fill=ruler_color, width=1)
                if x < self.size:  # Don't draw number at right edge
                    # Draw number above the tick
                    text = str(x)
                    # Center the text on the tick mark
                    bbox = draw.textbbox((0, 0), text, font=font)
                    text_width = bbox[2] - bbox[0]
                    draw.text((canvas_x - text_width // 2, canvas_start - tick_length_major - 12), 
                             text, fill=ruler_color, font=font)
            else:
                # Minor tick
                draw.line([(canvas_x, canvas_start - tick_length_minor), 
                          (canvas_x, canvas_start)], fill=ruler_color, width=1)
        
        # Draw left ruler
        for y in range(0, self.size + 1, minor_interval):
            canvas_y = canvas_start + y
            if y % major_interval == 0:
                # Major tick - extends into margin
                draw.line([(canvas_start - tick_length_major, canvas_y), 
                          (canvas_start, canvas_y)], fill=ruler_color, width=1)
                if y < self.size:  # Don't draw number at bottom edge
                    # Draw number to the left of the tick
                    text = str(y)
                    bbox = draw.textbbox((0, 0), text, font=font)
                    text_width = bbox[2] - bbox[0]
                    text_height = bbox[3] - bbox[1]
                    draw.text((canvas_start - tick_length_major - text_width - 4, 
                              canvas_y - text_height // 2), 
                             text, fill=ruler_color, font=font)
            else:
                # Minor tick
                draw.line([(canvas_start - tick_length_minor, canvas_y), 
                          (canvas_start, canvas_y)], fill=ruler_color, width=1)
        
        # Draw right ruler (just ticks, no numbers)
        for y in range(0, self.size + 1, minor_interval):
            canvas_y = canvas_start + y
            if y % major_interval == 0:
                draw.line([(canvas_end, canvas_y), 
                          (canvas_end + tick_length_major, canvas_y)], fill=ruler_color, width=1)
            else:
                draw.line([(canvas_end, canvas_y), 
                          (canvas_end + tick_length_minor, canvas_y)], fill=ruler_color, width=1)
        
        # Draw bottom ruler (just ticks, no numbers)
        for x in range(0, self.size + 1, minor_interval):
            canvas_x = canvas_start + x
            if x % major_interval == 0:
                draw.line([(canvas_x, canvas_end), 
                          (canvas_x, canvas_end + tick_length_major)], fill=ruler_color, width=1)
            else:
                draw.line([(canvas_x, canvas_end), 
                          (canvas_x, canvas_end + tick_length_minor)], fill=ruler_color, width=1)
        
        # Draw corner frame to box in the canvas
        draw.rectangle([canvas_start, canvas_start, canvas_end, canvas_end], 
                      outline=ruler_color, width=1)

    def render(self, bg_color='white'):
        """
        Render all shapes on canvas to a PIL Image (without grid/rulers)
        
        Args:
            bg_color: Background color (default: white)
            
        Returns:
            PIL Image object
        """
        # Create blank image
        image = Image.new('RGB', (self.width, self.height), bg_color)
        draw = ImageDraw.Draw(image, 'RGBA')  # RGBA for transparency
        
        self._draw_shapes(draw)
        
        # Convert RGBA to RGB for return
        if image.mode == 'RGBA':
            rgb_image = Image.new('RGB', image.size, bg_color)
            rgb_image.paste(image, mask=image.split()[3])  # Use alpha as mask
            return rgb_image
        
        return image

    def get_shape_by_name(self, shape_name):
        """Get shape by name (helper for enhancement system)"""
        for shape in self.shapes: 
            if shape.name == shape_name:
                return shape
        return None
