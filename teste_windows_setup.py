import unittest,sys
from unittest.mock import MagicMock,patch
from pathlib import Path
import windows_setup as w
class WindowsSetup(unittest.TestCase):
    def test_command_handles_spaces(self):
        result=w.startup_command(Path('/Program Files/FlowLink/flowlink.py'),'/Program Files/Python/python.exe');self.assertIn('"/Program Files/Python/python.exe"',result);self.assertIn('"/Program Files/FlowLink/flowlink.py"',result)
    def test_registration_is_reversible(self):
        registry=MagicMock();registry.REG_SZ=1;key=registry.CreateKey.return_value.__enter__.return_value
        with patch.object(sys,'platform','win32'),patch.dict(sys.modules,{'winreg':registry}):
            w.set_startup(True,Path('/FlowLink/flowlink.py'),'/Python/python.exe');registry.SetValueEx.assert_called_once();w.set_startup(False);self.assertIn(((key,'MultiClean'),),[(c.args,) for c in registry.DeleteValue.call_args_list]);self.assertIn(((key,'FlowLink'),),[(c.args,) for c in registry.DeleteValue.call_args_list])
    def test_non_windows_does_not_register(self):
        with patch.object(sys,'platform','linux'):
            self.assertFalse(w.startup_enabled())
            with self.assertRaises(RuntimeError):w.set_startup(True)
    def test_legacy_startup_is_migrated(self):
        registry=MagicMock();registry.QueryValueEx.return_value=('pythonw C:/FlowLink/flowlink.py',1)
        with patch.object(sys,'platform','win32'),patch.dict(sys.modules,{'winreg':registry}),patch.object(w,'set_startup') as setter:
            self.assertTrue(w.migrate_legacy_startup());setter.assert_called_once_with(True)

if __name__=='__main__':unittest.main()
