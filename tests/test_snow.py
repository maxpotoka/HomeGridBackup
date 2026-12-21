import unittest

from gui.snow import SnowEffect, SnowEffectGroup


class FakeCanvas:
	def __init__(self, width=320, height=200):
		self.width = width
		self.height = height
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

	def create_oval(self, *coords, **options):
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

class SnowEffectTests(unittest.TestCase):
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

	def test_group_controls_multiple_background_canvases(self):
		canvases = [FakeCanvas(), FakeCanvas()]
		group = SnowEffectGroup(*(SnowEffect(canvas, count=2) for canvas in canvases))

		group.set_enabled(True)
		group.set_color('#a8d5ff')

		self.assertTrue(all(canvas.items for canvas in canvases))
		self.assertTrue(all(
			item['options']['fill'] == '#a8d5ff'
			for canvas in canvases
			for item in canvas.items.values()
		))

		group.set_enabled(False)
		self.assertTrue(all(not canvas.items for canvas in canvases))


if __name__ == '__main__':
	unittest.main()
