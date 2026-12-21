import time
import unittest
from types import SimpleNamespace
from unittest import mock

from gui.widgets import AppleButton


class AppleButtonActivationTests(unittest.TestCase):
	def make_button(self, disabled=False):
		command = mock.Mock()
		button = SimpleNamespace(
			_state='disabled' if disabled else 'normal',
			_cmd=command,
			_last_activation=0.0,
			_down=True,
			_start_anim=mock.Mock(),
		)
		return button, command

	def test_active_button_is_called_once_within_double_event_window(self):
		button, command = self.make_button()
		with mock.patch('gui.widgets.time.monotonic', return_value=100.0):
			AppleButton._activate(button)
			AppleButton._activate(button)
		command.assert_called_once_with()
		self.assertFalse(button._down)

	def test_disabled_button_does_not_call_command(self):
		button, command = self.make_button(disabled=True)
		AppleButton._activate(button)
		command.assert_not_called()

	def test_button_can_activate_again_after_event_window(self):
		button, command = self.make_button()
		with mock.patch('gui.widgets.time.monotonic', side_effect=[100.0, 100.5]):
			AppleButton._activate(button)
			AppleButton._activate(button)
		self.assertEqual(command.call_count, 2)


if __name__ == '__main__':
	unittest.main()
