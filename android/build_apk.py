"""Rebuild the preview APK with official Android build-tools 35 and Eclipse ECJ 3.40.
Example: python build_apk.py --platform-jar SDK/platforms/android-35/android.jar --build-tools-dir SDK/build-tools/35.0.0 --ecj ecj-3.40.0.jar --output TelaDrop.apk
Signing key: --keystore (default android/keystore/teladrop.jks, never committed) with the password in
TELADROP_KEYSTORE_PASSWORD. Without a keystore a local test key is created; do not publish APKs signed with it.
"""
import argparse,subprocess,tempfile,zipfile,os
from pathlib import Path

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--platform-jar',required=True);ap.add_argument('--build-tools-dir',required=True);ap.add_argument('--ecj');ap.add_argument('--output',required=True);ap.add_argument('--keystore');a=ap.parse_args()
    root=Path(__file__).resolve().parent;platform=Path(a.platform_jar).resolve();tools=Path(a.build_tools_dir).resolve();ecj=Path(a.ecj).resolve() if a.ecj else None;output=Path(a.output).resolve()
    def run(args):subprocess.run([str(x) for x in args],check=True)
    def binary(name):return tools/(name+'.exe' if os.name=='nt' else name)
    with tempfile.TemporaryDirectory() as tmp:
        build=Path(tmp);gen=build/'gen';classes=build/'classes';dex=build/'dex'
        for p in (gen,classes,dex):p.mkdir()
        unsigned=build/'unsigned.apk';aligned=build/'aligned.apk'
        run([binary('aapt'),'package','-f','-m','-J',gen,'-M',root/'app/src/main/AndroidManifest.xml','-S',root/'app/src/main/res','-I',platform,'-A',root/'app/src/main/assets','-F',unsigned])
        deps=sorted((root/'libs').glob('*.jar'))
        classpath=os.pathsep.join(str(p) for p in [platform,*deps])
        run((['java','-jar',ecj] if ecj else ['javac','-encoding','UTF-8'])+['-source','1.8','-target','1.8','-proc:none','-classpath',classpath,'-d',classes,*sorted((root/'app/src/main/java').rglob('*.java')),*sorted(gen.rglob('*.java'))])
        run(['java','-cp',tools/'lib/d8.jar','com.android.tools.r8.D8','--min-api','26','--lib',platform,'--output',dex,*sorted(classes.rglob('*.class')),*deps])
        with zipfile.ZipFile(unsigned,'a') as z:
            for p in dex.glob('*.dex'):z.write(p,p.name)
            for p in (root/'native').rglob('*.so'):z.write(p,Path('lib')/p.relative_to(root/'native'))
        run([binary('zipalign'),'-f','4',unsigned,aligned])
        keystore=Path(a.keystore).resolve() if a.keystore else root/'keystore/teladrop.jks'
        password=os.environ.get('TELADROP_KEYSTORE_PASSWORD')
        if not keystore.exists():
            if a.keystore or password:raise SystemExit('Keystore nao encontrada: '+str(keystore))
            print('Aviso: criando chave local de teste em '+str(keystore)+'. Nao publique APKs assinados com ela.')
            keystore.parent.mkdir(exist_ok=True);password='android'
            run(['keytool','-genkeypair','-keystore',keystore,'-alias','teladrop','-keyalg','RSA','-keysize','2048','-validity','10000','-storepass',password,'-keypass',password,'-dname','CN=TelaDrop teste'])
        password=password or 'android'
        subprocess.run([str(x) for x in ['java','-jar',tools/'lib/apksigner.jar','sign','--ks',keystore,'--ks-pass','env:KS_PASS','--key-pass','env:KS_PASS','--out',output,aligned]],check=True,env={**os.environ,'KS_PASS':password})
        run(['java','-jar',tools/'lib/apksigner.jar','verify','--verbose',output])
if __name__=='__main__':main()
