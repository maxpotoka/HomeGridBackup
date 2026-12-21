import time
import unittest
from types import SimpleNamespace
from unittest import mock
import threading

from gui import styles
from gui.window import HomeGridApp
from gui.widgets import AppleButton, _button_render_font
from core.i18n import tr
from core import engine as engine_module
from core import network as network_module
from core import backup as backup_module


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
	def test_lan_backup_selection_uses_gui_backup_flow(self):
		root = mock.Mock()
		app = SimpleNamespace(
			root=root,
			_select_discovered_server=mock.Mock(),
			do_backup=mock.Mock(),
		)
		engine = SimpleNamespace(
			state={},
			lock=threading.Lock(),
			app_ref=app,
			is_running=False,
			discovered_servers=[],
			set_pill=mock.Mock(),
			set_progress=mock.Mock(),
			log=mock.Mock(),
			ask_modal=mock.Mock(return_value={
				'action': 'backup',
				'url': 'http://192.168.1.10:18899',
			}),
		)
		with mock.patch.object(network_module, 'scan_lan_servers', return_value=[
			('192.168.1.10', 2, 3),
		]), mock.patch.object(network_module, 'SILENT_MODE', False), mock.patch.object(
			network_module, 'apply_server_auth'
		), mock.patch.object(
			network_module, 'commit_state'
		), mock.patch.object(network_module, '_nstage'):
			network_module.run_scan_task(engine)
		root.after.assert_called_once()
		callback = root.after.call_args.args[1]
		callback()
		app._select_discovered_server.assert_called_once_with('http://192.168.1.10:18899')
		app.do_backup.assert_called_once_with()

	def test_ask_modal_queues_gui_dialog_from_worker_thread(self):
		root = mock.Mock()
		root.state.return_value='withdrawn'
		app = SimpleNamespace(
			root=root,
			last_modal_id=None,
			show_window=mock.Mock(),
			_show_engine_modal=mock.Mock(),
		)
		engine = SimpleNamespace(
			state={'lang': 'en'},
			lock=threading.Lock(),
			modal=None,
			modal_event=threading.Event(),
			modal_result=None,
			app_ref=app,
		)
		app.engine=engine
		results=[]
		with mock.patch.object(engine_module, 'CLI_MODE', False), mock.patch.object(engine_module, 'SILENT_MODE', False):
			worker=threading.Thread(target=lambda:results.append(engine_module.BackupEngine.ask_modal(
				engine, 'lan_found', 'Servers', '', default_val=[]
			)))
			worker.start()
			deadline=time.monotonic()+1
			while engine.modal is None and time.monotonic()<deadline:time.sleep(.001)
			self.assertIsNotNone(engine.modal)
			HomeGridApp._present_pending_modal(app)
			engine_module.BackupEngine.submit_modal(engine,'')
			worker.join(timeout=1)
		self.assertFalse(worker.is_alive())
		self.assertEqual(results, [''])
		app.show_window.assert_called_once()
		app._show_engine_modal.assert_called_once()
		root.after.assert_not_called()

	def test_cloud_path_check_does_not_raise_name_error(self):
		self.assertFalse(backup_module._is_slow_or_cloud_path('/tmp/local-backup'))
		self.assertTrue(backup_module._is_slow_or_cloud_path('//server/share'))
		self.assertFalse(backup_module._is_slow_or_cloud_path('/home/user/pcloud'))
		with mock.patch.object(backup_module.sys, 'platform', 'darwin'):
			self.assertFalse(backup_module._is_slow_or_cloud_path('/Users/alice/pcloud'))
			self.assertTrue(backup_module._is_slow_or_cloud_path('/Volumes/NetworkShare'))

	def test_network_copy_preserves_local_archive_and_copies_sha(self):
		import os
		import tempfile
		with tempfile.TemporaryDirectory() as local_dir, tempfile.TemporaryDirectory() as net_dir:
			archive=os.path.join(local_dir,'backup.zip')
			sha=archive+'.sha256'
			with open(archive,'wb') as fh:fh.write(b'archive-content')
			with open(sha,'w',encoding='utf-8') as fh:fh.write('0'*64+'  backup.zip\n')
			engine=SimpleNamespace(state={
				'net_enabled': True,
				'net_dir': net_dir,
				'copy_buf_kb': 64,
			})
			copied,elapsed=backup_module._copy_archive_to_network(engine,archive,sha)
			self.assertTrue(copied)
			self.assertGreater(elapsed,0)
			self.assertTrue(os.path.isfile(archive))
			self.assertTrue(os.path.isfile(os.path.join(net_dir,'backup.zip')))
			self.assertTrue(os.path.isfile(os.path.join(net_dir,'backup.zip.sha256')))

	def test_log_notifies_gui_for_immediate_render(self):
		root = mock.Mock()
		root.after.side_effect=lambda delay, callback: callback()
		app = SimpleNamespace(
			root=root,
			_render_log_view=mock.Mock(),
			_update_log_summary=mock.Mock(),
		)
		engine = SimpleNamespace(
			state={'lang': 'en'},
			lock=threading.Lock(),
			logs=[],
			progress=0,
			_file_log_buf=[],
			_file_log_last_flush=0.0,
			app_ref=app,
		)
		engine_module.BackupEngine.log(engine, 'Backup started', 'info')
		app._render_log_view.assert_called_once()
		app._update_log_summary.assert_called_once()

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

	def test_backup_start_logs_and_resets_after_missing_storage_error(self):
		engine = SimpleNamespace(
			is_running=False,
			progress=0,
			indeterminate=False,
			live_pack_mbs=0.0,
			live_dl_mbs=0.0,
			live_pack_pct=0.0,
			live_dl_pct=0.0,
			exit_code=0,
			state={
				'lang': 'en',
				'local_enabled': False,
				'cloud_enabled': False,
				'net_enabled': False,
				'backup_dir': '',
				'server': 'http://192.168.1.10:18899',
			},
			lock=threading.Lock(),
			_op_t0=0,
			set_pill=mock.Mock(),
			set_progress=mock.Mock(),
			begin_stage=mock.Mock(),
			end_stage=mock.Mock(),
			log=mock.Mock(),
			flush_logs=mock.Mock(),
			ask_modal=mock.Mock(return_value=''),
			record_op_event=mock.Mock(),
		)
		backup_module.run_backup_task(engine, engine.state['server'])
		self.assertFalse(engine.is_running)
		self.assertTrue(any(
			call.args and 'Запуск резервного копіювання' in str(call.args[0])
			for call in engine.log.call_args_list
		))


class MacGuiAppearanceTests(unittest.TestCase):
	def test_mac_entry_palette_uses_explicit_colors_without_focus_ring(self):
		class FakeEntry:
			def __init__(self):self.options={}
			def configure(self,**options):self.options.update(options)
			def winfo_children(self):return []

		entry=FakeEntry()
		class FakeRoot:
			def winfo_children(self):return[entry]

		style=mock.Mock()
		with mock.patch('sys.platform','darwin'),mock.patch.object(styles.tk,'Entry',FakeEntry),mock.patch.object(styles.ttk,'Style',return_value=style):
			styles.fix_mac_buttons(FakeRoot(),styles.THEMES['dark'])

		self.assertEqual(entry.options['bg'],styles.THEMES['dark']['inp_bg'])
		self.assertEqual(entry.options['fg'],styles.THEMES['dark']['text'])
		self.assertEqual(entry.options['highlightcolor'],styles.THEMES['dark']['border'])
		self.assertEqual(entry.options['highlightthickness'],0)
		self.assertEqual(entry.options['bd'],0)
		style.theme_use.assert_called_once_with('clam')
		style.configure.assert_any_call('TCombobox',fieldbackground=styles.THEMES['dark']['inp_bg'],background=styles.THEMES['dark']['panel'],foreground=styles.THEMES['dark']['text'],bordercolor=styles.THEMES['dark']['border'],lightcolor=styles.THEMES['dark']['border'],darkcolor=styles.THEMES['dark']['border'],arrowcolor=styles.THEMES['dark']['text'])

	def test_mac_fix_does_not_override_custom_button_contrast(self):
		class FakeAppleButton:
			_apple_button=True
			def __init__(self):self.options={}
			def cget(self,key):return{'bg':'#1d6ef2','fg':'#ffffff'}[key]
			def configure(self,**options):self.options.update(options)
			def winfo_children(self):return []

		button=FakeAppleButton()
		class FakeRoot:
			def winfo_children(self):return[button]

		with mock.patch('sys.platform','darwin'),mock.patch.object(styles.ttk,'Style'):
			styles.fix_mac_buttons(FakeRoot(),styles.THEMES['dark'])
		self.assertEqual(button.options,{})

	def test_mac_live_metrics_respect_screen_and_actual_window_size(self):
		root=SimpleNamespace(winfo_screenwidth=lambda:1280,winfo_screenheight=lambda:800,tk=SimpleNamespace(call=lambda *_args:4/3))
		with mock.patch('sys.platform','darwin'):
			metrics=styles._calc_screen_metrics(root,live_outer_wh=(700,460))
		self.assertEqual((metrics['outer_w'],metrics['outer_h']),(700,460))
		self.assertEqual((metrics['win_w'],metrics['win_h']),(692,426))
		with mock.patch('sys.platform','darwin'):
			screen_limited=styles._calc_screen_metrics(root,live_outer_wh=(1400,900))
		self.assertEqual((screen_limited['outer_w'],screen_limited['outer_h']),(1280,744))
		with mock.patch('sys.platform','linux'):
			linux_metrics=styles._calc_screen_metrics(root,live_outer_wh=(700,460))
		self.assertEqual((linux_metrics['outer_w'],linux_metrics['outer_h']),(700,480))

	def test_button_font_adjustment_is_macos_only(self):
		font=('Helvetica Neue',12,'bold')
		with mock.patch('sys.platform','darwin'):
			self.assertEqual(_button_render_font(font),('Helvetica Neue',11,'bold'))
			self.assertEqual(_button_render_font(('Helvetica Neue',9)),('Helvetica Neue',9))
		with mock.patch('sys.platform','linux'):
			self.assertEqual(_button_render_font(font),font)

	def test_translation_preserves_exception_class_names(self):
		self.assertEqual(tr('NameError: _g','uk'),'NameError: _g')
		self.assertEqual(tr('Помилка:','en'),'Error:')


class ModalDeliveryTests(unittest.TestCase):
	def test_pending_modal_is_presented_once_by_ui_polling(self):
		modal={'id':123,'type':'backup_report'}
		root=SimpleNamespace(state=mock.Mock(return_value='withdrawn'))
		app=SimpleNamespace(
			engine=SimpleNamespace(lock=threading.Lock(),modal=modal),
			last_modal_id=None,
			root=root,
			show_window=mock.Mock(),
			_show_engine_modal=mock.Mock(),
		)

		HomeGridApp._present_pending_modal(app)
		HomeGridApp._present_pending_modal(app)

		app.show_window.assert_called_once_with()
		app._show_engine_modal.assert_called_once_with(modal)

	def test_engine_modal_wait_does_not_schedule_tk_from_worker(self):
		root=SimpleNamespace(after=mock.Mock(side_effect=AssertionError('Tk called outside UI polling')))
		engine=SimpleNamespace(
			state={},
			lock=threading.Lock(),
			modal_event=mock.Mock(),
			modal_result='stale',
			app_ref=SimpleNamespace(root=root),
		)
		engine.modal_event.wait.return_value=True

		with mock.patch.object(engine_module,'SILENT_MODE',False),mock.patch.object(engine_module,'CLI_MODE',False):
			result=engine_module.BackupEngine.ask_modal(engine,'backup_report','title','text')

		self.assertIsNone(result)
		engine.modal_event.wait.assert_called_once_with()
		root.after.assert_not_called()
		self.assertEqual(engine.modal['type'],'backup_report')


if __name__ == '__main__':
	unittest.main()
