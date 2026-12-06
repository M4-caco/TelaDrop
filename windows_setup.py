"""Per-user setup and reversible Windows startup. Never needs administrator access."""
import os,sys,subprocess,shutil,secrets,json
from pathlib import Path
from datetime import datetime
APP_NAME='TelaDrop'
# Startup entries written by the app under its earlier names.
LEGACY_NAMES=('MultiClean','FlowLink')

def startup_command(script=None,executable=None):
    if getattr(sys,'frozen',False) and script is None:return subprocess.list2cmdline([sys.executable])
    script=Path(script or Path(__file__).with_name('teladrop.py')).resolve()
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
            for name in LEGACY_NAMES:
                try:winreg.DeleteValue(key,name)
                except FileNotFoundError:pass
        else:
            for name in (APP_NAME,*LEGACY_NAMES):
                try:winreg.DeleteValue(key,name)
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
    from teladrop import VERSION,BASE as base
    versions=base/'versions';versions.mkdir(parents=True,exist_ok=True)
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
    command=startup_command(target/'teladrop.py',python)
    programs=Path(os.environ['APPDATA'])/'Microsoft'/'Windows'/'Start Menu'/'Programs'/'TelaDrop';programs.mkdir(parents=True,exist_ok=True)
    # A PowerShell literal is escaped before constructing the shortcut command.
    def literal(s):return "'"+str(s).replace("'","''")+"'"
    code="$s=(New-Object -ComObject WScript.Shell).CreateShortcut("+literal(programs/'TelaDrop.lnk')+");$s.TargetPath="+literal(python.with_name('pythonw.exe'))+";$s.Arguments="+literal(subprocess.list2cmdline([str(target/'teladrop.py')]))+";$s.WorkingDirectory="+literal(target)+";$s.Save()"
    subprocess.run(['powershell','-NoProfile','-NonInteractive','-Command',code],check=True)
    receipt={'version':VERSION,'path':str(target),'python':str(python)}
    (base/'installation.json').write_text(json.dumps(receipt,indent=2),encoding='utf-8')
    print('Instalado no seu usuário. Abra TelaDrop pelo menu Iniciar. Versões anteriores e configurações foram preservadas.')
    print('Para iniciar com o Windows, ative a opção nas preferências do TelaDrop instalado.')
    return target

if __name__=='__main__':
    try:
        if '--install' in sys.argv:install()
        elif '--enable-startup' in sys.argv:set_startup(True);print('Início automático ativado para esta pasta.')
        elif '--disable-startup' in sys.argv:set_startup(False);print('Inicio automatico desativado.')
        else:print('Use --install, --enable-startup ou --disable-startup.')
    except Exception:
        print('Não foi possível concluir. A versão anterior permanece disponível. Execute novamente com Python 64 bits e internet.');sys.exit(1)

def migrate_legacy_startup():
    """Keep the user's startup choice from the FlowLink/MultiClean versions."""
    if sys.platform!='win32':return False
    import winreg
    for name in LEGACY_NAMES:
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER,r'Software\Microsoft\Windows\CurrentVersion\Run') as key:
                command=winreg.QueryValueEx(key,name)[0]
            if isinstance(command,str) and 'flowlink.py' in command.lower():
                set_startup(True);return True
        except OSError:pass
    return False
