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
				'id': self.canvas.create_oval(
					x - radius, y - radius, x + radius, y + radius,
					fill=self.color, outline='', tags='snowflake'
				),
				'x': x,
				'y': y,
				'r': radius,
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
				radius = flake['r']
				self.canvas.coords(
					flake['id'],
					flake['x'] - radius, flake['y'] - radius,
					flake['x'] + radius, flake['y'] + radius,
				)

		self._after_id = self.canvas.after(self.interval_ms, self._animate)


class SnowLayer:
	TRANSPARENT_COLOR = '#010203'

	def __init__(self, root, background_parent):
		self.root = root
		self.window = None
		self.error = None
		self.canvas = self._create_overlay()
		if self.canvas is None:
			self.canvas = tk.Canvas(
				background_parent,
				bg=root.cget('bg'),
				highlightthickness=0,
				bd=0,
			)
			self.canvas.place(relx=0, rely=0, relwidth=1, relheight=1)
			tk.Misc.lower(self.canvas)

	@property
	def is_overlay(self):
		return self.window is not None

	def _create_overlay(self):
		if sys.platform != 'win32':
			return None

		window = None
		try:
			window = tk.Toplevel(self.root)
			window.withdraw()
			window.overrideredirect(True)
			window.transient(self.root)
			window.configure(bg=self.TRANSPARENT_COLOR)
			window.attributes('-transparentcolor', self.TRANSPARENT_COLOR)
			window.update_idletasks()
			self._enable_clickthrough(window)
			canvas = tk.Canvas(
				window,
				bg=self.TRANSPARENT_COLOR,
				highlightthickness=0,
				bd=0,
			)
			canvas.pack(fill='both', expand=True)
			self.window = window
			return canvas
		except (tk.TclError, OSError, AttributeError, TypeError) as exc:
			self.error = str(exc)
			if window is not None:
				try:
					window.destroy()
				except tk.TclError:
					pass
			return None

	@staticmethod
	def _enable_clickthrough(window):
		import ctypes

		user32 = ctypes.windll.user32
		get_style = getattr(user32, 'GetWindowLongPtrW', user32.GetWindowLongW)
		set_style = getattr(user32, 'SetWindowLongPtrW', user32.SetWindowLongW)
		get_style.argtypes = (ctypes.c_void_p, ctypes.c_int)
		get_style.restype = ctypes.c_ssize_t
		set_style.argtypes = (ctypes.c_void_p, ctypes.c_int, ctypes.c_ssize_t)
		set_style.restype = ctypes.c_ssize_t

		gwl_exstyle = -20
		style = get_style(ctypes.c_void_p(window.winfo_id()), gwl_exstyle)
		style |= 0x20 | 0x80000 | 0x08000000
		set_style(ctypes.c_void_p(window.winfo_id()), gwl_exstyle, style)
		if not get_style(ctypes.c_void_p(window.winfo_id()), gwl_exstyle) & 0x20:
			raise OSError('Could not enable mouse click-through')

	def sync(self, event=None):
		if self.window is None:
			return
		if event is not None and event.widget is not self.root:
			return
		if self.root.state() in ('withdrawn', 'iconic', 'icon'):
			self.window.withdraw()
			return

		width = self.root.winfo_width()
		height = self.root.winfo_height()
		if width <= 1 or height <= 1:
			return
		self.window.geometry(
			f'{width}x{height}+{self.root.winfo_rootx()}+{self.root.winfo_rooty()}'
		)
		if self.window.state() == 'withdrawn':
			self.window.deiconify()
