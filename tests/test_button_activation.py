import time
import unittest
from types import SimpleNamespace
from unittest import mock

from gui.widgets import AppleButton
from core import engine as engine_module
from core import network as network_module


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


class LanAndModalTests(unittest.TestCase):
	def test_show_modal_registers_alert_for_gui_poll_loop(self):
		engine = SimpleNamespace(
			state={'lang': 'en'},
			lock=__import__('threading').Lock(),
			modal=None,
		)
		engine_module.BackupEngine.show_modal(engine, 'alert', 'Server missing', 'Enter server address')
		self.assertEqual(engine.modal['type'], 'alert')
		self.assertIn('Server missing', engine.modal['title'])

	def test_scan_clears_stale_discovered_servers_before_search(self):
		engine = SimpleNamespace(
			is_running=False,
			discovered_servers=[('http://old:18899', 1, 2)],
			state={'lang': 'en'},
			lock=__import__('threading').Lock(),
			progress=0,
			pill_text='',
			pill_type='idle',
			stage='',
			_op_t0=0,
			log=mock.Mock(),
			set_pill=mock.Mock(),
			set_progress=mock.Mock(),
			begin_stage=mock.Mock(),
			end_stage=mock.Mock(),
			ask_modal=mock.Mock(return_value=''),
		)
		with mock.patch.object(network_module, 'scan_lan_servers', return_value=[]):
			network_module.run_scan_task(engine)
		self.assertEqual(engine.discovered_servers, [])


if __name__ == '__main__':
	unittest.main()
