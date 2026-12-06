import unittest,sys
from unittest.mock import MagicMock,patch
from pathlib import Path
import windows_setup as w
class WindowsSetup(unittest.TestCase):
    def test_command_handles_spaces(self):
        result=w.startup_command(Path('/Program Files/TelaDrop/teladrop.py'),'/Program Files/Python/python.exe');self.assertIn('"/Program Files/Python/python.exe"',result);self.assertIn('"/Program Files/TelaDrop/teladrop.py"',result)
    def test_registration_is_reversible(self):
        registry=MagicMock();registry.REG_SZ=1;key=registry.CreateKey.return_value.__enter__.return_value
        with patch.object(sys,'platform','win32'),patch.dict(sys.modules,{'winreg':registry}):
            w.set_startup(True,Path('/TelaDrop/teladrop.py'),'/Python/python.exe');registry.SetValueEx.assert_called_once();w.set_startup(False);deleted=[c.args for c in registry.DeleteValue.call_args_list];self.assertIn((key,'TelaDrop'),deleted);self.assertIn((key,'MultiClean'),deleted);self.assertIn((key,'FlowLink'),deleted)
    def test_installed_exe_starts_itself(self):
        with patch.object(sys,'frozen',True,create=True),patch.object(sys,'executable','C:/Program Files/TelaDrop/TelaDrop.exe'):
            self.assertEqual(w.startup_command(),'"C:/Program Files/TelaDrop/TelaDrop.exe"')
    def test_non_windows_does_not_register(self):
        with patch.object(sys,'platform','linux'):
            self.assertFalse(w.startup_enabled())
            with self.assertRaises(RuntimeError):w.set_startup(True)
    def test_legacy_startup_is_migrated(self):
        registry=MagicMock();registry.QueryValueEx.return_value=('pythonw C:/MultiClean/flowlink.py',1)
        with patch.object(sys,'platform','win32'),patch.dict(sys.modules,{'winreg':registry}),patch.object(w,'set_startup') as setter:
            self.assertTrue(w.migrate_legacy_startup());setter.assert_called_once_with(True)

if __name__=='__main__':unittest.main()
