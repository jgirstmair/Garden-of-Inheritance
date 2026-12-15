"""
Interactive Pollination Dialog

Provides an interactive interface for pollinating pea plants by clicking
on the stigma with pollen from another plant.
"""

import tkinter as tk
from tkinter import Canvas
from PIL import Image, ImageTk
import math
from emasculation_dialog import (_icfg, _set_cursor, _coords, bind_motion_coalesced,
                                 path_dist)

# Same look as the plant inspection window: cream background, dark brown
# text, Segoe UI, flat buttons (Labels, so the colours also show on a Mac).
BG = "#f5f0e6"
INK = "#3b2a1a"
MUTED = "#6b5a44"
OK_GREEN = "#2e7d32"
CRIMSON = "#B0102C"
BTN_BG = "#e0dccf"
BTN_HOVER = "#d0c8b7"


class _FlatButton(tk.Label):
    """A flat button like the inspector's (configure(command=...) works)."""

    def __init__(self, parent, text="", command=None, **kw):
        kw.setdefault("font", ("Segoe UI", 14, "bold"))
        kw.setdefault("bg", BTN_BG)
        kw.setdefault("fg", "#333333")
        kw.setdefault("padx", 14)
        kw.setdefault("pady", 4)
        kw.setdefault("cursor", "hand2")
        super().__init__(parent, text=text, **kw)
        self._command = command
        self.bind("<Enter>", lambda e: tk.Label.configure(self, bg=BTN_HOVER))
        self.bind("<Leave>", lambda e: tk.Label.configure(self, bg=BTN_BG))
        self.bind("<ButtonRelease-1>", self._click)

    def _click(self, _e=None):
        if callable(self._command):
            self._command()

    def configure(self, cnf=None, **kw):
        if "command" in kw:
            self._command = kw.pop("command")
        return tk.Label.configure(self, cnf, **kw)

    config = configure


class PollinationDialog(tk.Toplevel):
    """
    Interactive dialog for plant pollination.
    
    Displays a flower image with or without anthers (depending on emasculation status).
    Player must click on the stigma (center) to apply pollen.
    """
    
    def __init__(self, parent, flower_color="purple", is_emasculated=False, pollen_source=None, callback=None,
                 highlight_stigma=False):
        """
        Initialize the pollination dialog.
        
        Args:
            parent: Parent tkinter window
            flower_color: Color of the flower ("purple" or "white")
            is_emasculated: Whether the flower has been emasculated (no anthers)
            pollen_source: Name/ID of the pollen source plant
            callback: Function to call when pollination is complete (success: bool)
        """
        super().__init__(parent)
        self.configure(bg=BG)
        
        self.callback = callback
        self.flower_color = flower_color
        self.is_emasculated = is_emasculated
        # (the tutorial: the stigma swells and shrinks gently to show it)
        self.highlight_stigma = bool(highlight_stigma)
        self.pollen_source = pollen_source
        self.completed = False
        # anthers of an unemasculated flower brushed by the brush (their
        # pollen goes onto it): before reaching the stigma / in total
        self._anthers = []
        self._touched = set()
        self.anthers_touched_before = 0
        self.anthers_touched = 0
        
        # Select correct flower image based on emasculation status
        if is_emasculated:
            # Emasculated flower (no anthers)
            if flower_color == "white":
                self.flower_image_path = "icons/flower_white_emasculated.png"
            else:
                self.flower_image_path = "icons/flower_purple_emasculated.png"
        else:
            # Intact flower (with anthers) - we'll add anthers visually
            if flower_color == "white":
                self.flower_image_path = "icons/flower_white_emasculated.png"
            else:
                self.flower_image_path = "icons/flower_purple_emasculated.png"
        
        # Load anther cursor icon (pollen applicator)
        self.anther_cursor_path = "icons/anther.png"
        
        # Display scaling factor (0.5 = 50% size)
        self.display_scale = 0.5
        
        # Stigma location (original coordinates)
        self.stigma_x = 479
        self.stigma_y = 329
        
        # Configure window
        self.withdraw()   # hidden until fully built and positioned — see below
        self.title("Pollination...")
        self.transient(parent)
        self.resizable(False, False)
        
        # Create UI
        self._create_widgets()
        
        # Center the window
        self.update_idletasks()
        x_offset = max(250, self.canvas_width // 2 + 100)
        y_offset = max(250, self.canvas_height // 2 + 100)
        x = parent.winfo_x() + (parent.winfo_width() // 2) - x_offset
        y = parent.winfo_y() + (parent.winfo_height() // 2) - y_offset
        self.geometry(f"+{x}+{y}")

        # Only now become visible — avoids a flash at Tk's default
        # (top-left-ish) position before this repositioning takes effect.
        self.deiconify()
        self.lift()
        self.focus_force()
        self.grab_set()
        
        # Close button handler
        self.protocol("WM_DELETE_WINDOW", self._on_close)
    
    def _create_widgets(self):
        """Create the dialog widgets."""
        # Instructions
        instruction_frame = tk.Frame(self, bg=BG)
        instruction_frame.pack(fill="x", padx=10, pady=10)
        
        title_label = tk.Label(
            instruction_frame,
            text="Apply Pollen!",
            font=("Segoe UI", 16, "bold"),
            bg=BG, fg=INK
        )
        title_label.pack(pady=(0, 5))
        
        # Pollen source info
        if self.pollen_source:
            source_label = tk.Label(
                instruction_frame,
                text=f"Pollen from: {self.pollen_source}",
                font=("Segoe UI", 12),
                bg=BG,
                fg=MUTED
            )
            source_label.pack()
        
        # Status label
        self.status_label = tk.Label(
            instruction_frame,
            text="Brush over the stigma to pollinate",
            font=("Segoe UI", 14, "bold"),
            bg=BG,
            fg=INK
        )
        self.status_label.pack(pady=(5, 0))
        
        # Canvas for flower image
        canvas_frame = tk.Frame(self, bg=BG)
        canvas_frame.pack(padx=20, pady=10)
        
        # Load flower image
        try:
            img = Image.open(self.flower_image_path)
            
            # Store original dimensions
            self.original_width = img.width
            self.original_height = img.height
            
            # Apply display scaling
            display_width = int(img.width * self.display_scale)
            display_height = int(img.height * self.display_scale)
            
            # Resize image
            img = img.resize((display_width, display_height), Image.Resampling.LANCZOS)
            
            # Scale factor for coordinates
            self.scale_factor = self.display_scale
            
            self._flower_pil = img
            self.flower_image = ImageTk.PhotoImage(img)
            self.canvas_width = display_width
            self.canvas_height = display_height
            
            print(f"Loaded flower image: {self.canvas_width}x{self.canvas_height} (scale: {self.scale_factor:.2f})")
        except Exception as e:
            print(f"Error loading flower image: {e}")
            self.flower_image = None
            self.canvas_width = int(600 * self.display_scale)
            self.canvas_height = int(600 * self.display_scale)
            self.original_width = 600
            self.original_height = 600
            self.scale_factor = self.display_scale
        
        self.canvas = Canvas(
            canvas_frame,
            width=self.canvas_width,
            height=self.canvas_height,
            bg="#000000",
            highlightthickness=0
        )
        self.canvas.pack()
        
        # The camel-hair brush (pollinate_64.png), its tip yellow with the
        # pollen it carries — its tip sits exactly on the mouse pointer.
        try:
            from emasculation_dialog import brush_image, BRUSH_PX
            cursor_img, self._brush_tip = brush_image(BRUSH_PX, 1.0)
            self.anther_cursor = ImageTk.PhotoImage(cursor_img)
            self.has_custom_cursor = True
        except Exception as e:
            print(f"Could not load custom cursor: {e}, using hand2 instead")
            self.has_custom_cursor = False
            self.anther_cursor = None
        
        # Draw flower image
        if self.flower_image:
            self.canvas.create_image(
                self.canvas_width // 2,
                self.canvas_height // 2,
                image=self.flower_image
            )
        
        # Create cursor icon overlay (initially hidden)
        if self.has_custom_cursor:
            self.cursor_icon = self.canvas.create_image(
                -100, -100,
                image=self.anther_cursor,
                anchor="nw",
                tags="cursor_icon"
            )
            self.canvas.tag_raise(self.cursor_icon)
        else:
            self.cursor_icon = None
        
        # If flower is NOT emasculated, draw anthers (non-interactive)
        if not self.is_emasculated:
            self._create_anthers()
        
        # Create invisible stigma clickable area
        self._create_stigma_target()

        # the tutorial: the female parts named (stigma and ovary, see the
        # emasculation picture)
        if self.highlight_stigma:
            try:
                from emasculation_dialog import draw_flower_labels
                draw_flower_labels(self.canvas, self.scale_factor, self.canvas_width,
                                   self.canvas_height, names=("Stigma", "Style", "Ovary"))
                self.canvas.tag_raise("part_label")       # (the lines above all)
                if self.cursor_icon:
                    self.canvas.tag_raise(self.cursor_icon)
            except Exception as e:
                print(f"Could not draw the flower labels: {e}")
        if self.highlight_stigma:
            self._start_stigma_pulse()
        
        # Bind events
        self.canvas.bind("<Button-1>", self._on_canvas_click)
        bind_motion_coalesced(self, self._on_mouse_move)
        
        # Set default cursor
        _set_cursor(self, "crosshair")
        
        # Success message frame
        self.success_frame = tk.Frame(self, bg=BG, height=0)
        self.success_frame.pack(fill="x", padx=10, pady=(5, 0))
        
        self.success_label = tk.Label(
            self.success_frame,
            text="",
            font=("Segoe UI", 14, "bold"),
            fg=OK_GREEN,
            bg=BG,
            pady=5
        )
        
        # Button frame
        button_frame = tk.Frame(self, bg=BG)
        button_frame.pack(fill="x", padx=10, pady=(0, 10))
        
        self.cancel_btn = _FlatButton(
            button_frame,
            text="Cancel",
            command=self._on_cancel,
        )
        self.cancel_btn.pack(side="right", padx=5)
    
    def _create_anthers(self):
        """Create non-interactive anthers (visual only) for non-emasculated flowers."""
        import random
        
        # Original 5 anther coordinates with jitter
        base_anther_coords = [
            (437, 387),
            (494.5, 395.5),
            (510.5, 462.5),
            (457.5, 447.5),
            (420.5, 486.5),
        ]
        
        # Apply slight random jitter
        original_anther_coords = []
        for x, y in base_anther_coords:
            jitter_x = random.uniform(-3, 3)
            jitter_y = random.uniform(-3, 3)
            original_anther_coords.append((x + jitter_x, y + jitter_y))
        
        # Add 5 more anthers
        additional_anthers = []
        for x, y in original_anther_coords:
            offset_distance = random.uniform(12, 22)
            offset_angle = random.uniform(0, 2 * math.pi)
            jitter_x = random.uniform(-2, 2)
            jitter_y = random.uniform(-2, 2)
            new_x = x + offset_distance * math.cos(offset_angle) + jitter_x
            new_y = y + offset_distance * math.sin(offset_angle) + jitter_y
            additional_anthers.append((new_x, new_y))
        
        from emasculation_dialog import (filament_bases, pistil_overlay, filament_ctrl,
                                         FILAMENT_BEND, ANTHER_SPREAD)
        # Combine all anthers, spread a little (as in the other windows)
        all_anther_coords = original_anther_coords + additional_anthers
        _mx = sum(p[0] for p in all_anther_coords) / len(all_anther_coords)
        _my = sum(p[1] for p in all_anther_coords) / len(all_anther_coords)
        all_anther_coords = [(_mx + (x - _mx) * ANTHER_SPREAD, _my + (y - _my) * ANTHER_SPREAD)
                             for x, y in all_anther_coords]
        
        # Scale coordinates
        scaled_coords = [
            (x * self.scale_factor, y * self.scale_factor) 
            for x, y in all_anther_coords
        ]
        
        # Where the filaments start: along the ovary, behind the pistil
        from emasculation_dialog import free_filament, stamen_paths, filament_path, FREE_ANTHER
        _free_i = free_filament(scaled_coords)
        if _free_i is not None:
            scaled_coords[_free_i] = ((FREE_ANTHER[0] + random.uniform(-3, 3)) * self.scale_factor,
                                      (FREE_ANTHER[1] + random.uniform(-3, 3)) * self.scale_factor)
        from emasculation_dialog import filaments_behind
        _behind = filaments_behind(len(scaled_coords), _free_i)
        paths = stamen_paths(scaled_coords, self.scale_factor, _free_i, _behind)
        _free_items = ()
        
        # Anther dimensions
        anther_width = int(32 * self.scale_factor)
        anther_height = int(24 * self.scale_factor)
        
        print(f"Creating 10 visual anthers (non-interactive)")
        
        # Create 10 anthers (visual only)
        for i, (x, y) in enumerate(scaled_coords):
            is_additional = i >= 5
            pts = paths[i]
            ctrl_x, ctrl_y = pts[-2]
            
            # The filament (as in the other flower windows)
            _fi = filament_path(self.canvas, pts, self.scale_factor,
                                thin=is_additional and i != _free_i, tags="anther_visual")
            if i not in _behind and i != _free_i:      # (the free one: under the calyx)
                _free_items = tuple(_free_items) + tuple(_fi)  # (in front of the ovary)
            
            # The anther (as in the other flower windows)
            import math as _m
            from emasculation_dialog import anther_shape
            _tag = f"anther_visual_pollen_{len(self._anthers)}"
            _body, _sacs = anther_shape(self.canvas, x, y, _m.atan2(y - ctrl_y, x - ctrl_x),
                                        self.scale_factor, tags="anther_visual",
                                        pollen_tags=("anther_visual", _tag))
            _dot = _tag                              # (both sacs: one tag)
            self._anthers.append({"x": x, "y": y, "body": _body, "dot": _dot,
                                  "r": max(anther_width, anther_height) * 0.45})
        # the pistil over the filaments (they start behind it)
        try:
            ov = pistil_overlay(self.flower_image_path, (self.canvas_width, self.canvas_height))
            if ov is not None:
                self._pistil_photo = ImageTk.PhotoImage(ov)
                self.canvas.create_image(self.canvas_width // 2, self.canvas_height // 2,
                                         image=self._pistil_photo, tags="anther_visual")
                for _it in _free_items:
                    self.canvas.tag_raise(_it)      # (on top of the ovary)
                from emasculation_dialog import calyx_overlay
                cx_ = calyx_overlay(self.flower_image_path,
                                    (self.canvas_width, self.canvas_height), self.scale_factor)
                if cx_ is not None:
                    self._calyx_photo = ImageTk.PhotoImage(cx_)
                    self.canvas.create_image(self.canvas_width // 2, self.canvas_height // 2,
                                             image=self._calyx_photo, tags="anther_visual")
                for a in self._anthers:
                    self.canvas.tag_raise(a["body"])
                    self.canvas.tag_raise(a["dot"])
        except Exception as e:
            print(f"Could not lay the pistil over the filaments: {e}")
    
    def _create_stigma_target(self):
        """Create the invisible clickable stigma target area."""
        # Scale stigma coordinates
        stigma_x = self.stigma_x * self.scale_factor
        stigma_y = self.stigma_y * self.scale_factor
        
        # Click tolerance (larger than visual indicator)
        self.click_tolerance = int(30 * self.scale_factor)
        
        # Visual indicator (small circle) - starts invisible
        indicator_radius = int(15 * self.scale_factor)
        
        # Create visual indicator (will appear on hover)
        # Start with state='hidden' to make it invisible
        self.stigma_indicator = self.canvas.create_oval(
            stigma_x - indicator_radius,
            stigma_y - indicator_radius,
            stigma_x + indicator_radius,
            stigma_y + indicator_radius,
            fill="",  # No fill
            outline="#4caf50",  # Green outline (when visible)
            width=max(2, int(3 * self.scale_factor)),
            dash=(5, 3),  # Dashed line
            state='hidden',  # Start invisible
            tags="stigma_indicator"
        )
        
        # Store stigma position
        self.stigma_scaled_x = stigma_x
        self.stigma_scaled_y = stigma_y
        
        print(f"Created stigma target at ({stigma_x:.1f}, {stigma_y:.1f}) - invisible until hover")
    
    def _start_stigma_pulse(self, radius=22, n=12, gap=0.4, step_deg=3, ms=45):
        """A dashed ring round the stigma that slowly turns (like the
        dashed boxes of the tutorial), until pollen is on it. Its dashes
        are arcs of their own, moved along at each step (Tk's dash
        patterns are drawn solid on Windows for thick lines)."""
        try:
            sx, sy = float(self.stigma_scaled_x), float(self.stigma_scaled_y)
        except Exception:
            return
        r = max(12.0, radius * getattr(self, "scale_factor", 1.0) + 6)
        box = (sx - r, sy - r, sx + r, sy + r)
        seg = 360.0 / n
        ext = seg * (1.0 - gap)
        self._ring_arcs = []
        for k in range(n):
            a0 = k * seg
            under = self.canvas.create_arc(*box, start=a0, extent=ext, style="arc",
                                           outline="#ffffff", width=5, tags="stigma_pulse")
            over = self.canvas.create_arc(*box, start=a0, extent=ext, style="arc",
                                          outline="#b0306a", width=3, tags="stigma_pulse")
            self._ring_arcs.append((under, over, a0))
        self.canvas.tag_raise("part_label")           # (the names' lines above it)
        if self.cursor_icon:
            self.canvas.tag_raise(self.cursor_icon)
        self._ring_turn = 0.0

        def _step():
            self._pulse_job = None
            try:
                if not self.winfo_exists():
                    return
            except Exception:
                return
            if getattr(self, "_pollen_applied", False):
                try:
                    self.canvas.delete("stigma_pulse")
                except Exception:
                    pass
                return
            # clockwise (Tk counts the angles anticlockwise)
            self._ring_turn = (self._ring_turn - step_deg) % 360.0
            try:
                for under, over, a0 in self._ring_arcs:
                    st = (a0 + self._ring_turn) % 360.0
                    self.canvas.itemconfigure(under, start=st)
                    self.canvas.itemconfigure(over, start=st)
            except Exception:
                return
            self._pulse_job = self.after(ms, _step)

        self._pulse_job = self.after(ms, _step)

    def _on_mouse_move(self, event):
        """Handle mouse movement to show hover effects."""
        if self.completed:
            return
        
        # The brush follows the mouse everywhere: on an unemasculated
        # flower it may brush the anther tips on its way (their pollen
        # then sticks to it as well).
        if self.has_custom_cursor and self.cursor_icon:
            tx, ty = getattr(self, "_brush_tip", (0, 0))
            _coords(self, self.cursor_icon, event.x - tx, event.y - ty)
            _icfg(self, self.cursor_icon, state='normal')
            if not getattr(self, "_cursor_on_top", False):
                self.canvas.tag_raise(self.cursor_icon)
                self._cursor_on_top = True
            _set_cursor(self, "none")
        # (along the whole way since the last handled mouse position)
        for i, a in enumerate(self._anthers):
            if i in self._touched:
                continue
            if path_dist(a["x"], a["y"], event) < a["r"]:
                self._touched.add(i)
                self.anthers_touched = len(self._touched)
                if not getattr(self, "_pollen_applied", False):
                    self.anthers_touched_before = self.anthers_touched
                try:
                    self.canvas.itemconfig(a["dot"], fill="#fff4c2")
                except Exception:
                    pass

        # Check if hovering over stigma (also passed on the way since the
        # last handled mouse position)
        distance = path_dist(self.stigma_scaled_x, self.stigma_scaled_y, event)
        
        if distance < self.click_tolerance:
            # Hovering over stigma - keep indicator hidden but show custom cursor
            # Stigma indicator remains hidden at all times
            if not (self.has_custom_cursor and self.cursor_icon):
                _set_cursor(self, "hand2")
            # moving the brush tip onto the stigma is enough (no click needed)
            if distance < self.click_tolerance * 0.7:
                self._apply_pollen()
        else:
            # Not hovering over the stigma (the brush stays visible)
            if not (self.has_custom_cursor and self.cursor_icon):
                _set_cursor(self, "crosshair")
    
    def _on_canvas_click(self, event):
        """Handle click on canvas to check if stigma was clicked."""
        if self.completed:
            return
        
        # Check if click is within stigma bounds
        dx = event.x - self.stigma_scaled_x
        dy = event.y - self.stigma_scaled_y
        distance = math.sqrt(dx * dx + dy * dy)
        
        if distance < self.click_tolerance:
            self._apply_pollen()
            print(f"Stigma clicked at ({event.x}, {event.y})")
    
    def _apply_pollen(self):
        """Apply pollen to the stigma (once — by brushing over it or a click)."""
        if getattr(self, "_pollen_applied", False):
            return
        self._pollen_applied = True
        # Stigma indicator remains hidden - no visual feedback on the indicator itself
        # Visual feedback comes from status message only
        
        # Update status
        self.status_label.config(
            text="✓ Pollination successful!",
            fg="#2e7d32"
        )
        
        # Complete after brief delay
        self.canvas.after(500, self._complete_pollination)
    
    def _complete_pollination(self):
        """Complete the pollination procedure."""
        self.completed = True
        
        # Change cancel button to close
        self.cancel_btn.config(text="Close", command=self._on_complete)
        
        # Auto-close after 2 seconds
        self.after(500, self._on_complete)
    
    def _on_complete(self):
        """Handle successful completion."""
        if self.callback:
            self.callback(True)
        self.destroy()
    
    def _on_cancel(self):
        """Handle cancellation."""
        if self.callback:
            self.callback(False)
        self.destroy()
    
    def _on_close(self):
        """Handle window close button."""
        self._on_cancel()
