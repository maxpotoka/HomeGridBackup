import math
import random
import sys
import time
import tkinter as tk


class SnowDrift:
	def __init__(
		self, canvas, y_base=8, x_start=0, width=0, max_height=6.0,
		bin_size=8, color='#e8f4ff',
	):
		self.canvas = canvas
		self.y_base = y_base
		self.x_start = x_start
		self.width = 0
		self.max_height = max_height
		self.bin_size = bin_size
		self.color = color
		self.heights = []
		self.poly_id = None
		self.line_id = None
		self._dirty = True
		self.resize(x_start, width)

	def resize(self, x_start, width):
		width = max(0, int(width))
		x_start = max(0, int(x_start))
		if x_start == self.x_start and width == self.width:
			return
		old_start, old_width, old_heights = self.x_start, self.width, self.heights
		self.x_start, self.width = x_start, width
		num_bins = max(2, (width + self.bin_size - 1) // self.bin_size)
		self.heights = [0.0] * num_bins
		if old_width and old_heights and width:
			for index, height in enumerate(old_heights):
				x = old_start + (index + 0.5) * old_width / len(old_heights)
				new_index = int((x - x_start) / width * num_bins)
				if 0 <= new_index < num_bins:
					self.heights[new_index] = max(self.heights[new_index], height)
		self._dirty = True

	def set_color(self, color):
		self.color = color
		self._dirty = True

	def add_flake(self, flake_x, stick_chance=0.35):
		if not self.x_start <= flake_x <= self.x_start + self.width:
			return False
		if random.random() > stick_chance:
			return False
		index = min(
			len(self.heights) - 1,
			max(0, int((flake_x - self.x_start) // self.bin_size)),
		)
		if self.heights[index] < self.max_height:
			self.heights[index] = min(
				self.max_height,
				self.heights[index] + random.uniform(0.8, 1.6),
			)
			self._relax(index)
			self._dirty = True
		return True

	def _relax(self, index):
		max_diff = 1.8
		for _ in range(2):
			for neighbor in (index - 1, index + 1):
				if 0 <= neighbor < len(self.heights):
					difference = self.heights[index] - self.heights[neighbor]
					if difference > max_diff:
						transfer = difference * 0.4
						self.heights[index] -= transfer
						self.heights[neighbor] = min(
							self.max_height, self.heights[neighbor] + transfer
						)

	def collect_flakes(self, source_canvas, flakes):
		if not self.width or not self.heights:
			return
		source_x = source_canvas.winfo_rootx()
		source_y = source_canvas.winfo_rooty()
		target_x = self.canvas.winfo_rootx()
		target_y = self.canvas.winfo_rooty() + self.y_base
		source_width = source_canvas.winfo_width()
		for flake in flakes:
			previous_y = source_y + flake.get('previous_y', flake['y'])
			current_y = source_y + flake['y']
			if not previous_y < target_y <= current_y:
				continue
			previous_x = flake.get('previous_x', flake['x'])
			progress = (target_y - previous_y) / (current_y - previous_y)
			hit_x = source_x + previous_x + (
				flake['x'] - previous_x
			) * progress - target_x
			if self.add_flake(hit_x):
				margin = float(flake.get('size', 3))
				flake['y'] = -margin
				flake['x'] = random.uniform(
					margin, max(margin, source_width - margin)
				)
				flake['previous_y'] = flake['y']
				flake['previous_x'] = flake['x']

	def melt_step(self, amount=0.00003):
		changed = False
		for index, height in enumerate(self.heights):
			if height > 0:
				self.heights[index] = max(0.0, height - amount)
				changed = True
		if changed:
			self._dirty = True

	def clear(self):
		self.heights = [0.0] * len(self.heights)
		self._dirty = True
		self.render()

	def render(self):
		if not self._dirty:
			return
		self._dirty = False
		if not self.heights or max(self.heights, default=0.0) < 0.1:
			if self.poly_id is not None:
				self.canvas.delete(self.poly_id)
				self.poly_id = None
			if self.line_id is not None:
				self.canvas.delete(self.line_id)
				self.line_id = None
			return

		edge = []
		for index, height in enumerate(self.heights):
			x = self.x_start + (index + 0.5) * self.width / len(self.heights)
			edge.extend((x, self.y_base - height))
		points = [self.x_start, self.y_base, *edge, self.x_start + self.width, self.y_base]
		if self.poly_id is None:
			self.poly_id = self.canvas.create_polygon(
				points, fill=self.color, outline='', smooth=True, tags='snowcap'
			)
		else:
			self.canvas.coords(self.poly_id, *points)
			self.canvas.itemconfigure(self.poly_id, fill=self.color)
		if self.line_id is None:
			self.line_id = self.canvas.create_line(
				*edge, fill=self.color, width=1, smooth=True, tags='snowcap'
			)
		else:
			self.canvas.coords(self.line_id, *edge)
			self.canvas.itemconfigure(self.line_id, fill=self.color)


class SnowEffect:
	FLAKE_SIZES = (2, 3, 4, 5, 6)

	def __init__(self, canvas, count=20, color='#ffffff', interval_ms=33):
		self.canvas = canvas
		self.count = max(0, int(count))
		self.color = color
		self.colors = (color,)
		self.interval_ms = max(1, int(interval_ms))
		self.font_family = (
			'Segoe UI Symbol' if sys.platform == 'win32'
			else 'Apple Symbols' if sys.platform == 'darwin'
			else 'DejaVu Sans'
		)
		self.flakes = []
		self.running = False
		self._after_id = None
		self._last_frame = time.monotonic()
		self.canvas.bind('<Destroy>', self._on_destroy, add='+')

	def start(self):
		if self.running:
			return
		self.running = True
		self._last_frame = time.monotonic()
		self._animate()

	def stop(self):
		self.running = False
		self._cancel_after()
		for flake in self.flakes:
			try:
				self.canvas.delete(flake['id'])
			except tk.TclError:
				break
		self.flakes.clear()

	def _cancel_after(self):
		if self._after_id is not None:
			try:
				self.canvas.after_cancel(self._after_id)
			except tk.TclError:
				pass
			self._after_id = None

	def set_enabled(self, enabled):
		if enabled:
			self.start()
		else:
			self.stop()

	def set_count(self, count):
		self.count = max(0, int(count))
		if self.running:
			self._sync_flake_count(self.canvas.winfo_width(), self.canvas.winfo_height())

	def set_color(self, color):
		self.color = color
		self.colors = (color,)
		for flake in self.flakes:
			self.canvas.itemconfigure(flake['id'], fill=color)

	def set_palette(self, colors):
		colors = tuple(colors)
		if not colors:
			raise ValueError('Snow palette cannot be empty')
		self.colors = colors
		self.color = colors[-1]
		for flake in self.flakes:
			self.canvas.itemconfigure(
				flake['id'], fill=self._color_for_size(flake['size'])
			)

	def _color_for_size(self, size):
		if len(self.colors) == 1:
			return self.colors[0]
		position = (size - self.FLAKE_SIZES[0]) / (self.FLAKE_SIZES[-1] - self.FLAKE_SIZES[0])
		index = min(len(self.colors) - 1, int(position * (len(self.colors) - 1) + 0.5))
		return self.colors[index]

	def _on_destroy(self, event):
		if event.widget is self.canvas:
			self.running = False
			self._after_id = None
			self.flakes.clear()

	def _new_flake(self, width, height):
		size = random.choice(self.FLAKE_SIZES)
		margin = float(size)
		x = random.uniform(margin, max(margin, width - margin))
		y = random.uniform(margin, max(margin, height - margin))
		return {
			'id': self.canvas.create_text(
				x, y, text='✻', anchor='center', fill=self._color_for_size(size),
				font=(self.font_family, -size), tags='snowflake'
			),
			'x': x,
			'y': y,
			'size': size,
			'speed': random.uniform(0.45, 1.25) + size * 0.16,
			'phase': random.uniform(0, math.tau),
			'phase_speed': random.uniform(0.025, 0.075),
			'sway': random.uniform(0.15, 0.65),
			'wind_factor': random.uniform(0.25, 0.8),
		}

	def _sync_flake_count(self, width, height):
		while len(self.flakes) > self.count:
			flake = self.flakes.pop()
			try:
				self.canvas.delete(flake['id'])
			except tk.TclError:
				break
		if width <= 10 or height <= 10:
			return
		while len(self.flakes) < self.count:
			self.flakes.append(self._new_flake(width, height))

	def _advance(self, width, height, elapsed_frames=1.0, wind=0.0):
		if not self.running or width <= 10 or height <= 10:
			return
		self._sync_flake_count(width, height)
		for flake in self.flakes:
			flake['previous_x'] = flake['x']
			flake['previous_y'] = flake['y']
			margin = float(flake['size'])
			min_x, max_x = margin, max(margin, width - margin)
			min_y, max_y = margin, max(margin, height - margin)
			flake['phase'] += flake['phase_speed'] * elapsed_frames
			flake['x'] += (
				math.sin(flake['phase']) * flake['sway']
				+ wind * flake['wind_factor']
			) * elapsed_frames
			flake['y'] += flake['speed'] * elapsed_frames
			if flake['y'] > max_y:
				flake['y'] = margin
				flake['x'] = random.uniform(min_x, max_x)
			flake['x'] = min(max(flake['x'], min_x), max_x)
			flake['y'] = min(max(flake['y'], min_y), max_y)
			self.canvas.coords(flake['id'], flake['x'], flake['y'])

	def _animate(self):
		if not self.running:
			return

		now = time.monotonic()
		elapsed_frames = min(3.0, max(0.25, (now - self._last_frame) * 1000 / self.interval_ms))
		self._last_frame = now
		try:
			self._advance(self.canvas.winfo_width(), self.canvas.winfo_height(), elapsed_frames)
			self._after_id = self.canvas.after(self.interval_ms, self._animate)
		except tk.TclError:
			self.running = False
			self._after_id = None


class SnowEffectGroup:
	MIN_COUNT = 50
	MAX_COUNT = 400

	def __init__(self, *effects, count=200, interval_ms=50):
		self.effects = effects
		self.accumulators = []
		self.count = self._clamp_count(count)
		self.interval_ms = max(1, int(interval_ms))
		self.running = False
		self._after_id = None
		self._last_sizes = None
		self._last_frame = time.monotonic()
		self._wind_phase = 0.0
		self._scheduler = effects[0].canvas if effects else None
		if self._scheduler is not None:
			self._scheduler.bind('<Destroy>', self._on_destroy, add='+')

	@classmethod
	def _clamp_count(cls, count):
		return min(cls.MAX_COUNT, max(cls.MIN_COUNT, int(count)))

	def set_count(self, count):
		self.count = self._clamp_count(count)
		self._last_sizes = None
		if self.running:
			self._allocate_flakes(self._canvas_sizes())

	def add_accumulator(self, accumulator, source_effect=None):
		self.accumulators.append((accumulator, source_effect))

	def set_enabled(self, enabled):
		if enabled:
			if self.running or self._scheduler is None:
				return
			self.running = True
			self._last_frame = time.monotonic()
			for effect in self.effects:
				effect._cancel_after()
				effect.running = True
			self._animate()
		else:
			self.stop()

	def stop(self):
		self.running = False
		if self._after_id is not None and self._scheduler is not None:
			try:
				self._scheduler.after_cancel(self._after_id)
			except tk.TclError:
				pass
			self._after_id = None
		for effect in self.effects:
			effect.stop()
			try:
				effect.canvas.delete('all')
			except tk.TclError:
				pass

	def _canvas_sizes(self):
		return tuple(
			(effect.canvas.winfo_width(), effect.canvas.winfo_height())
			for effect in self.effects
		)

	def _allocate_flakes(self, sizes):
		areas = [
			width * height if width > 10 and height > 10 else 0
			for width, height in sizes
		]
		total_area = sum(areas)
		if not total_area:
			counts = [0] * len(self.effects)
		else:
			exact = [self.count * area / total_area for area in areas]
			counts = [int(value) for value in exact]
			remainder = self.count - sum(counts)
			order = sorted(
				range(len(exact)),
				key=lambda index: exact[index] - counts[index],
				reverse=True,
			)
			for index in order[:remainder]:
				counts[index] += 1
		for effect, count, (width, height) in zip(self.effects, counts, sizes):
			effect.set_count(count)
			if width > 10 and height > 10:
				effect._sync_flake_count(width, height)
		self._last_sizes = sizes

	def _on_destroy(self, event):
		if event.widget is self._scheduler:
			self.running = False
			self._after_id = None
			for effect in self.effects:
				effect.running = False
				effect._after_id = None
				effect.flakes.clear()

	def _animate(self):
		if not self.running or self._scheduler is None:
			return
		try:
			sizes = self._canvas_sizes()
			if sizes != self._last_sizes:
				self._allocate_flakes(sizes)
			now = time.monotonic()
			elapsed_frames = min(3.0, max(0.25, (now - self._last_frame) * 1000 / self.interval_ms))
			self._last_frame = now
			self._wind_phase += 0.009 * elapsed_frames
			wind = (
				math.sin(self._wind_phase)
				+ 0.35 * math.sin(self._wind_phase * 0.47)
			) * 0.18
			for effect, (width, height) in zip(self.effects, sizes):
				effect._advance(width, height, elapsed_frames, wind)
			for accumulator, source_effect in self.accumulators:
				if source_effect is not None:
					accumulator.collect_flakes(
						source_effect.canvas, source_effect.flakes
					)
				accumulator.advance_snow(elapsed_frames)
			self._after_id = self._scheduler.after(self.interval_ms, self._animate)
		except tk.TclError:
			self.stop()

	def set_color(self, color):
		for effect in self.effects:
			effect.set_color(color)

	def set_palette(self, colors):
		for effect in self.effects:
			effect.set_palette(colors)


class WindowsSnowOverlay:
	TRANSPARENT_COLOR = '#010203'

	def __init__(self, root, fallback, count=60, color='#ffffff'):
		self.root = root
		self.fallback = fallback
		self.count = max(0, int(count))
		self.color = color
		self.overlay = None
		self.canvas = None
		self.effect = fallback
		self.error = None
		self.enabled = False
		self._bindings = []
		if sys.platform == 'win32':
			self._create_overlay()

	def _create_overlay(self):
		window = None
		try:
			window = tk.Toplevel(self.root)
			window.withdraw()
			window.overrideredirect(True)
			window.transient(self.root)
			window.configure(bg=self.TRANSPARENT_COLOR)
			window.attributes('-transparentcolor', self.TRANSPARENT_COLOR)
			canvas = tk.Canvas(
				window,
				bg=self.TRANSPARENT_COLOR,
				highlightthickness=0,
				bd=0,
			)
			canvas.pack(fill='both', expand=True)
			window.update_idletasks()
			self._enable_clickthrough(window)

			self.overlay = window
			self.canvas = canvas
			self.effect = SnowEffect(canvas, count=self.count, color=self.color)
			for sequence in ('<Configure>', '<Map>', '<Unmap>'):
				binding_id = self.root.bind(sequence, self._sync_geometry, add='+')
				if binding_id:
					self._bindings.append((sequence, binding_id))
		except (tk.TclError, OSError, AttributeError, TypeError) as exc:
			self.error = str(exc)
			self._unbind_root_events()
			if window is not None:
				try:
					window.destroy()
				except tk.TclError:
					pass
			self.overlay = None
			self.canvas = None
			self.effect = self.fallback

	def _unbind_root_events(self):
		for sequence, binding_id in self._bindings:
			try:
				self.root.unbind(sequence, binding_id)
			except tk.TclError:
				pass
		self._bindings.clear()

	@staticmethod
	def _enable_clickthrough(window):
		import ctypes

		user32 = ctypes.windll.user32
		hwnd = ctypes.c_void_p(window.winfo_id())
		get_ancestor = user32.GetAncestor
		get_ancestor.argtypes = (ctypes.c_void_p, ctypes.c_uint)
		get_ancestor.restype = ctypes.c_void_p
		top_level_hwnd = get_ancestor(hwnd, 2)
		if not top_level_hwnd:
			raise OSError('Could not resolve overlay top-level window')
		hwnd = ctypes.c_void_p(top_level_hwnd)
		gwl_exstyle = -20
		if ctypes.sizeof(ctypes.c_void_p) == 8:
			get_style = user32.GetWindowLongPtrW
			set_style = user32.SetWindowLongPtrW
			long_type = ctypes.c_ssize_t
		else:
			get_style = user32.GetWindowLongW
			set_style = user32.SetWindowLongW
			long_type = ctypes.c_long

		get_style.argtypes = (ctypes.c_void_p, ctypes.c_int)
		get_style.restype = long_type
		set_style.argtypes = (ctypes.c_void_p, ctypes.c_int, long_type)
		set_style.restype = long_type

		style_flags = 0x20 | 0x80000 | 0x08000000
		style = get_style(hwnd, gwl_exstyle)
		ctypes.set_last_error(0)
		set_style(hwnd, gwl_exstyle, style | style_flags)
		if ctypes.get_last_error() or get_style(hwnd, gwl_exstyle) & style_flags != style_flags:
			raise OSError('Could not enable transparent click-through overlay')

		set_window_pos = user32.SetWindowPos
		set_window_pos.argtypes = (
			ctypes.c_void_p, ctypes.c_void_p,
			ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
			ctypes.c_uint,
		)
		set_window_pos.restype = ctypes.c_int
		flags = 0x0001 | 0x0002 | 0x0004 | 0x0010 | 0x0020
		if not set_window_pos(hwnd, None, 0, 0, 0, 0, flags):
			raise OSError(ctypes.get_last_error(), 'Could not refresh overlay window styles')

	def _sync_geometry(self, event=None):
		if not self.enabled or self.overlay is None or (event is not None and event.widget is not self.root):
			return
		if self.root.state() in ('withdrawn', 'iconic', 'icon'):
			self.overlay.withdraw()
			return

		width = self.root.winfo_width()
		height = self.root.winfo_height()
		if width <= 10 or height <= 10:
			return
		self.overlay.geometry(
			f'{width}x{height}+{self.root.winfo_rootx()}+{self.root.winfo_rooty()}'
		)
		if self.overlay.state() == 'withdrawn':
			self.overlay.deiconify()
		self.overlay.lift(self.root)

	def sync(self):
		self._sync_geometry()

	def set_enabled(self, enabled):
		self.enabled = bool(enabled)
		self.effect.set_enabled(self.enabled)
		if not self.enabled and self.overlay is not None:
			self.overlay.withdraw()
		elif self.enabled:
			self._sync_geometry()

	def set_color(self, color):
		self.color = color
		self.effect.set_color(color)
