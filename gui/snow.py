import math
import random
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


class SnowEffectGroup:
	def __init__(self, *effects):
		self.effects = effects

	def set_enabled(self, enabled):
		for effect in self.effects:
			effect.set_enabled(enabled)

	def set_color(self, color):
		for effect in self.effects:
			effect.set_color(color)
