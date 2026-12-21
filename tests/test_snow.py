import ctypes
import tkinter as tk
import unittest
from types import SimpleNamespace
from unittest import mock

from gui import snow
from gui.snow import SnowDrift, SnowEffect, SnowEffectGroup, WindowsSnowOverlay


class FakeCanvas:
	def __init__(self, width=320, height=200, root_x=0, root_y=0):
		self.width = width
		self.height = height
		self.root_x = root_x
		self.root_y = root_y
		self.items = {}
		self.callbacks = {}
		self.cancelled = []
		self._next_id = 0

	def bind(self, *_args, **_kwargs):
		pass

	def winfo_width(self):
		return self.width

	def winfo_height(self):
		return self.height

	def winfo_rootx(self):
		return self.root_x

	def winfo_rooty(self):
		return self.root_y

	def create_text(self, *coords, **options):
		self._next_id += 1
		self.items[self._next_id] = {'coords': coords, 'options': options}
		return self._next_id

	def create_polygon(self, coords, **options):
		self._next_id += 1
		self.items[self._next_id] = {'coords': tuple(coords), 'options': options}
		return self._next_id

	def create_line(self, *coords, **options):
		self._next_id += 1
		self.items[self._next_id] = {'coords': coords, 'options': options}
		return self._next_id

	def coords(self, item_id, *coords):
		self.items[item_id]['coords'] = coords

	def itemconfigure(self, item_id, **options):
		self.items[item_id]['options'].update(options)

	def delete(self, item_id):
		self.items.pop(item_id, None)

	def after(self, _delay, callback):
		self._next_id += 1
		self.callbacks[self._next_id] = callback
		return self._next_id

	def after_cancel(self, callback_id):
		self.cancelled.append(callback_id)
		self.callbacks.pop(callback_id, None)

	def pack(self, **_kwargs):
		pass


class SnowEffectTests(unittest.TestCase):
	class SnowcapAccumulator:
		def __init__(self):
			self.elapsed = 0.0

		def advance_snow(self, elapsed_frames):
			self.elapsed += elapsed_frames

	def test_snowflakes_use_text_asterisks(self):
		canvas = FakeCanvas()
		snow = SnowEffect(canvas, count=1)

		snow.start()

		item = next(iter(canvas.items.values()))
		self.assertEqual(item['options']['text'], '✻')
		self.assertEqual(len(item['coords']), 2)
		self.assertIn(abs(item['options']['font'][1]), SnowEffect.FLAKE_SIZES)
		self.assertLess(item['options']['font'][1], 0)
		snow.stop()

	def test_animation_waits_for_canvas_to_become_visible(self):
		canvas = FakeCanvas(width=1, height=1)
		snow = SnowEffect(canvas, count=3)

		snow.start()
		self.assertFalse(snow.flakes)
		callback = next(iter(canvas.callbacks.values()))

		canvas.width = 320
		canvas.height = 200
		callback()

		self.assertEqual(len(snow.flakes), 3)
		snow.stop()

	def test_start_and_stop_manage_items_and_timer(self):
		canvas = FakeCanvas()
		snow = SnowEffect(canvas, count=4)

		snow.start()
		self.assertTrue(snow.running)
		self.assertEqual(len(snow.flakes), 4)
		self.assertEqual(len(canvas.callbacks), 1)

		snow.stop()
		self.assertFalse(snow.running)
		self.assertFalse(snow.flakes)
		self.assertFalse(canvas.items)
		self.assertEqual(len(canvas.cancelled), 1)
		self.assertFalse(canvas.callbacks)

	def test_color_change_updates_existing_flakes(self):
		canvas = FakeCanvas()
		snow = SnowEffect(canvas, count=2)
		snow.start()

		snow.set_color('#a8d5ff')

		self.assertTrue(all(
			item['options']['fill'] == '#a8d5ff'
			for item in canvas.items.values()
		))
		snow.stop()

	def test_palette_selects_colors_by_flake_depth(self):
		canvas = FakeCanvas()
		snow = SnowEffect(canvas, count=0)
		colors = ('#8fb8de', '#cce6ff', '#ffffff')
		snow.set_palette(colors)

		self.assertEqual(snow._color_for_size(2), '#8fb8de')
		self.assertEqual(snow._color_for_size(4), '#cce6ff')
		self.assertEqual(snow._color_for_size(6), '#ffffff')

	def test_snowdrift_collects_flakes_crossing_its_top_edge(self):
		source = FakeCanvas(root_x=0, root_y=0)
		panel_canvas = FakeCanvas(width=120, height=100, root_x=100, root_y=100)
		drift = SnowDrift(
			panel_canvas, y_base=50, x_start=0, width=100, max_height=6
		)
		flake = {
			'x': 108, 'y': 151, 'previous_x': 108, 'previous_y': 149, 'size': 3
		}

		with mock.patch('gui.snow.random.random', return_value=0):
			drift.collect_flakes(source, [flake])

		self.assertGreater(max(drift.heights), 0)
		self.assertEqual(flake['y'], -3)
		drift.render()
		self.assertIsNotNone(drift.poly_id)
		self.assertIsNotNone(drift.line_id)

	def test_snowdrift_ignores_flakes_that_do_not_cross_its_top_edge(self):
		source = FakeCanvas()
		panel_canvas = FakeCanvas(root_y=100)
		drift = SnowDrift(
			panel_canvas, y_base=50, x_start=0, width=100
		)
		flake = {
			'x': 20, 'y': 149, 'previous_x': 20, 'previous_y': 147, 'size': 3
		}

		drift.collect_flakes(source, [flake])

		self.assertEqual(max(drift.heights), 0)
		self.assertEqual(flake['y'], 149)

	def test_group_controls_multiple_background_canvases(self):
		canvases = [FakeCanvas(), FakeCanvas()]
		group = SnowEffectGroup(*(SnowEffect(canvas, count=2) for canvas in canvases))
		snowcap = self.SnowcapAccumulator()
		group.add_accumulator(snowcap)

		group.set_enabled(True)
		self.assertEqual(sum(len(effect.flakes) for effect in group.effects), 200)
		self.assertEqual(sum(len(canvas.callbacks) for canvas in canvases), 1)
		self.assertGreater(snowcap.elapsed, 0)
		group.set_color('#a8d5ff')

		self.assertTrue(all(canvas.items for canvas in canvases))
		self.assertTrue(all(
			item['options']['fill'] == '#a8d5ff'
			for canvas in canvases
			for item in canvas.items.values()
		))

		group.set_enabled(False)
		self.assertTrue(all(not canvas.items for canvas in canvases))

	def test_group_sends_flakes_to_their_registered_snowdrift(self):
		class Collector(self.SnowcapAccumulator):
			def __init__(self):
				super().__init__()
				self.canvas = None
				self.flakes = None

			def collect_flakes(self, canvas, flakes):
				self.canvas = canvas
				self.flakes = flakes

		canvas = FakeCanvas()
		effect = SnowEffect(canvas, count=1)
		group = SnowEffectGroup(effect)
		snowdrift = Collector()
		group.add_accumulator(snowdrift, effect)

		group.set_enabled(True)

		self.assertIs(snowdrift.canvas, canvas)
		self.assertIs(snowdrift.flakes, effect.flakes)
		self.assertGreater(snowdrift.elapsed, 0)
		group.set_enabled(False)

	def test_group_applies_theme_palette_to_every_canvas(self):
		canvases = [FakeCanvas(), FakeCanvas()]
		group = SnowEffectGroup(*(SnowEffect(canvas) for canvas in canvases))
		palette = ('#9ecbf7', '#7ab8f5')

		group.set_palette(palette)

		self.assertTrue(all(effect.colors == palette for effect in group.effects))

	def test_group_density_is_clamped_and_adjustable(self):
		canvas = FakeCanvas()
		group = SnowEffectGroup(SnowEffect(canvas), count=10)

		self.assertEqual(group.count, 50)
		group.set_enabled(True)
		self.assertEqual(len(group.effects[0].flakes), 50)

		group.set_count(999)

		self.assertEqual(group.count, 400)
		self.assertEqual(len(group.effects[0].flakes), 400)
		group.set_enabled(False)

	def test_group_resizes_and_keeps_flakes_inside_canvas(self):
		canvases = [FakeCanvas(), FakeCanvas()]
		group = SnowEffectGroup(*(SnowEffect(canvas) for canvas in canvases))
		group.set_enabled(True)

		canvases[0].width, canvases[0].height = 48, 24
		canvases[1].width, canvases[1].height = 75, 38
		callback_id, callback = next(iter(canvases[0].callbacks.items()))
		canvases[0].callbacks.pop(callback_id)
		callback()

		self.assertEqual(sum(len(effect.flakes) for effect in group.effects), 200)
		for effect in group.effects:
			canvas = effect.canvas
			for flake in effect.flakes:
				x, y = canvas.items[flake['id']]['coords']
				margin = flake['size']
				self.assertGreaterEqual(x, margin)
				self.assertLessEqual(x, canvas.width - margin)
				self.assertGreaterEqual(y, margin)
				self.assertLessEqual(y, canvas.height - margin)
		group.set_enabled(False)


class WindowsSnowOverlayTests(unittest.TestCase):
	class Root:
		def state(self):
			return 'normal'

		def winfo_width(self):
			return 800

		def winfo_height(self):
			return 600

		def winfo_rootx(self):
			return 20

		def winfo_rooty(self):
			return 30

		def bind(self, _sequence, _callback, add=None):
			return 'binding-id' if add == '+' else None

		def unbind(self, _sequence, _binding_id):
			pass

	class Overlay:
		def __init__(self, _root):
			self.current_state = 'withdrawn'
			self.geometry_value = None
			self.destroyed = False
			self.attributes_calls = []

		def withdraw(self):
			self.current_state = 'withdrawn'

		def overrideredirect(self, _value):
			pass

		def transient(self, _root):
			pass

		def configure(self, **_kwargs):
			pass

		def attributes(self, *args):
			self.attributes_calls.append(args)

		def update_idletasks(self):
			pass

		def winfo_id(self):
			return 1

		def destroy(self):
			self.destroyed = True

		def geometry(self, geometry):
			self.geometry_value = geometry

		def state(self):
			return self.current_state

		def deiconify(self):
			self.current_state = 'normal'

		def lift(self, _root):
			pass

	def test_windows_overlay_shows_clickthrough_snow_and_stops_cleanly(self):
		root = self.Root()
		window = self.Overlay(root)
		canvas = FakeCanvas()
		fallback = SnowEffectGroup(SnowEffect(FakeCanvas()))
		with mock.patch.object(snow.sys, 'platform', 'win32'), \
				mock.patch.object(snow.tk, 'Toplevel', return_value=window), \
				mock.patch.object(snow.tk, 'Canvas', return_value=canvas), \
				mock.patch.object(WindowsSnowOverlay, '_enable_clickthrough'):
			layer = WindowsSnowOverlay(root, fallback, count=3)
			layer.set_enabled(True)

			self.assertEqual(window.geometry_value, '800x600+20+30')
			self.assertEqual(len(layer.effect.flakes), 3)
			self.assertIn(('-transparentcolor', WindowsSnowOverlay.TRANSPARENT_COLOR), window.attributes_calls)

			layer.set_enabled(False)
			layer.sync()

		self.assertFalse(layer.effect.running)
		self.assertEqual(window.state(), 'withdrawn')

	def test_windows_overlay_failure_uses_background_effect(self):
		root = self.Root()
		window = self.Overlay(root)
		fallback_canvas = FakeCanvas()
		fallback = SnowEffectGroup(SnowEffect(fallback_canvas, count=2))
		with mock.patch.object(snow.sys, 'platform', 'win32'), \
				mock.patch.object(snow.tk, 'Toplevel', return_value=window), \
				mock.patch.object(snow.tk, 'Canvas', return_value=FakeCanvas()), \
				mock.patch.object(WindowsSnowOverlay, '_enable_clickthrough', side_effect=OSError('unsupported')):
			layer = WindowsSnowOverlay(root, fallback)
			layer.set_enabled(True)

		self.assertEqual(layer.error, 'unsupported')
		self.assertTrue(window.destroyed)
		self.assertTrue(fallback_canvas.items)

	def test_clickthrough_uses_32bit_window_style_functions(self):
		style = {'value': 0}
		get_style = mock.Mock(side_effect=lambda *_args: style['value'])

		def set_style(_hwnd, _index, value):
			previous = style['value']
			style['value'] = value
			return previous

		user32 = SimpleNamespace(
			GetAncestor=mock.Mock(return_value=2),
			GetWindowLongW=get_style,
			SetWindowLongW=mock.Mock(side_effect=set_style),
			SetWindowPos=mock.Mock(return_value=1),
		)
		with mock.patch.object(ctypes, 'windll', SimpleNamespace(user32=user32), create=True), \
				mock.patch.object(ctypes, 'sizeof', return_value=4), \
				mock.patch.object(ctypes, 'set_last_error', create=True), \
				mock.patch.object(ctypes, 'get_last_error', return_value=0, create=True):
			WindowsSnowOverlay._enable_clickthrough(self.Overlay(self.Root()))

		self.assertEqual(style['value'] & 0x08080020, 0x08080020)
		self.assertEqual(get_style.call_args_list[0].args[0].value, 2)
		user32.SetWindowPos.assert_called_once()


if __name__ == '__main__':
	unittest.main()
