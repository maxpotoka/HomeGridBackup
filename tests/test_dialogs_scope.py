import inspect
import symtable
import textwrap
import unittest

from gui.dialogs import DialogsMixin


class DialogSettingsScopeTests(unittest.TestCase):
	def test_home_grid_toggle_is_not_shadowed_by_local_import(self):
		source = textwrap.dedent(inspect.getsource(DialogsMixin.open_settings))
		module_scope = symtable.symtable(source, inspect.getsourcefile(DialogsMixin.open_settings), 'exec')
		settings_scope = next(
			child for child in module_scope.get_children()
			if child.get_name() == 'open_settings'
		)

		self.assertTrue(settings_scope.lookup('HomeGridToggle').is_global())


if __name__ == '__main__':
	unittest.main()
