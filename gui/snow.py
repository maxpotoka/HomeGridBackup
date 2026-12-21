import math
import random
import sys
import tkinter as tk


class SnowEffect:
	def __init__(self, canvas, count=45, color='#ffffff', interval_ms=33):
		self.canvas = canvas
		self.count = max(0, int(count))
		self.color = color
		self.interval_ms = max(1, int(interval_ms))
		self.font_family = (
			'Segoe UI Symbol' if sys.platform == 'win32'
			else 'Apple Symbols' if sys.platform == 'darwin'
			else 'DejaVu Sans'
		)
		self.flakes = []
		self.running = False
		self._after_id = None
		self.canvas.bind('<Destroy>', self._on_destroy, add='+')

	def start(self):
		if self.running:
			return
		self.running = True
		self._animate()

	def stop(self):
		self.running = False
		if self._after_id is not None:
			try:
				self.canvas.after_cancel(self._after_id)
			except tk.TclError:
				pass
			self._after_id = None
		for flake in self.flakes:
			try:
				self.canvas.delete(flake['id'])
			except tk.TclError:
				break
		self.flakes.clear()

	def set_enabled(self, enabled):
		if enabled:
			self.start()
		else:
			self.stop()

	def set_color(self, color):
		self.color = color
		for flake in self.flakes:
			self.canvas.itemconfigure(flake['id'], fill=color)

	def _on_destroy(self, event):
		if event.widget is self.canvas:
			self.running = False
			self._after_id = None
			self.flakes.clear()

	def _init_flakes(self, width, height):
		for _ in range(self.count):
			x = random.uniform(0, width)
			y = random.uniform(0, height)
			radius = random.uniform(1.5, 3.5)
			self.flakes.append({
				'id': self.canvas.create_text(
					x, y, text='✻', fill=self.color,
					font=(self.font_family, int(radius * 4)),
					tags='snowflake'
				),
				'x': x,
				'y': y,
				'speed': random.uniform(0.8, 2.2),
				'phase': random.uniform(0, math.tau),
			})

	def _animate(self):
		if not self.running:
			return

		width = self.canvas.winfo_width()
		height = self.canvas.winfo_height()
		if width > 10 and height > 10:
			if not self.flakes:
				self._init_flakes(width, height)
			for flake in self.flakes:
				flake['phase'] += 0.04
				flake['y'] += flake['speed']
				flake['x'] += math.sin(flake['phase']) * 0.6
				if flake['y'] > height:
					flake['y'] = -5
					flake['x'] = random.uniform(0, width)
				elif flake['x'] < 0:
					flake['x'] = width
				elif flake['x'] > width:
					flake['x'] = 0
				self.canvas.coords(
					flake['id'],
					flake['x'], flake['y'],
				)

		self._after_id = self.canvas.after(self.interval_ms, self._animate)


class SnowEffectGroup:
	def __init__(self, *effects):
		self.effects = effects

	def set_enabled(self, enabled):
		for effect in self.effects:
			effect.set_enabled(enabled)

	def set_color(self, color):
		for effect in self.effects:
			effect.set_color(color)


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
