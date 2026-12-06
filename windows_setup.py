"""Per-user setup and reversible Windows startup. Never needs administrator access."""
import os,sys,subprocess,shutil,secrets,json
from pathlib import Path
from datetime import datetime
APP_NAME='MultiClean'

def startup_command(script=None,executable=None):
    script=Path(script or Path(__file__).with_name('flowlink.py')).resolve()
    exe=Path(executable or sys.executable)
    candidate=exe.with_name('pythonw.exe')
    if candidate.exists():exe=candidate
    return subprocess.list2cmdline([str(exe),str(script)])

def set_startup(enabled,script=None,executable=None):
    if sys.platform!='win32':raise RuntimeError('Inicializacao automatica requer Windows.')
    import winreg
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER,r'Software\Microsoft\Windows\CurrentVersion\Run') as key:
        if enabled:
            winreg.SetValueEx(key,APP_NAME,0,winreg.REG_SZ,startup_command(script,executable))
            try:winreg.DeleteValue(key,'FlowLink')
            except FileNotFoundError:pass
        else:
            try:winreg.DeleteValue(key,APP_NAME)
            except FileNotFoundError:pass
            try:winreg.DeleteValue(key,'FlowLink')
            except FileNotFoundError:pass

def startup_enabled():
    if sys.platform!='win32':return False
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,r'Software\Microsoft\Windows\CurrentVersion\Run') as key:
            return winreg.QueryValueEx(key,APP_NAME)[0]==startup_command()
    except OSError:return False

def install():
    if sys.platform!='win32':raise RuntimeError('Instalador destinado ao Windows.')
    base=Path(os.environ['LOCALAPPDATA'])/'FlowLink';versions=base/'versions';versions.mkdir(parents=True,exist_ok=True)
    from flowlink import VERSION
    target=versions/(VERSION+'-'+datetime.now().strftime('%Y%m%d-%H%M%S')+'-'+secrets.token_hex(2));target.mkdir()
    source=Path(__file__).parent
    allowed={'.py','.html','.css','.js','.txt','.bat','.mp4','.md','.ps1'}
    for p in source.iterdir():
        if p.is_file() and p.suffix.lower() in allowed:shutil.copy2(p,target/p.name)
    if (source/'runtime_assets').is_dir():shutil.copytree(source/'runtime_assets',target/'runtime_assets')
    # New environments are separate, so a failed install leaves existing versions usable.
    subprocess.run([sys.executable,'-m','venv',str(target/'.venv')],check=True)
    python=target/'.venv'/'Scripts'/'python.exe'
    subprocess.run([str(python),'-m','pip','install','-r',str(target/'requirements.txt')],check=True)
    command=startup_command(target/'flowlink.py',python)
    programs=Path(os.environ['APPDATA'])/'Microsoft'/'Windows'/'Start Menu'/'Programs'/'MultiClean';programs.mkdir(parents=True,exist_ok=True)
    # A PowerShell literal is escaped before constructing the shortcut command.
    def literal(s):return "'"+str(s).replace("'","''")+"'"
    code="$s=(New-Object -ComObject WScript.Shell).CreateShortcut("+literal(programs/'MultiClean.lnk')+");$s.TargetPath="+literal(python.with_name('pythonw.exe'))+";$s.Arguments="+literal(subprocess.list2cmdline([str(target/'flowlink.py')]))+";$s.WorkingDirectory="+literal(target)+";$s.Save()"
    subprocess.run(['powershell','-NoProfile','-NonInteractive','-Command',code],check=True)
    receipt={'version':VERSION,'path':str(target),'python':str(python)}
    (base/'installation.json').write_text(json.dumps(receipt,indent=2),encoding='utf-8')
    print('Instalado no seu usuario. Abra MultiClean pelo menu Iniciar. Versoes anteriores e configuracoes foram preservadas.')
    print('Para iniciar com o Windows, ative a opcao nas preferencias do MultiClean instalado.')
    return target

if __name__=='__main__':
    try:
        if '--install' in sys.argv:install()
        elif '--enable-startup' in sys.argv:set_startup(True);print('Inicio automatico ativado para esta pasta.')
        elif '--disable-startup' in sys.argv:set_startup(False);print('Inicio automatico desativado.')
        else:print('Use --install, --enable-startup ou --disable-startup.')
    except Exception:
        print('Nao foi possivel concluir. A versao anterior permanece disponivel. Execute novamente com Python 64 bits e internet.');sys.exit(1)

def migrate_legacy_startup():
    """Keep the user's existing startup choice when FlowLink becomes MultiClean."""
    if sys.platform!='win32':return False
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,r'Software\Microsoft\Windows\CurrentVersion\Run') as key:
            command=winreg.QueryValueEx(key,'FlowLink')[0]
        if isinstance(command,str) and 'flowlink.py' in command.lower():
            set_startup(True);return True
    except OSError:pass
    return False
