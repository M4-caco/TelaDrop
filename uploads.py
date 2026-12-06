"""Streaming media upload; never accept a client-supplied filesystem path."""
from pathlib import Path
import secrets, os, shutil
from sources import MEDIA_EXTENSIONS, SourceError
MAX_UPLOAD=2*1024**3
CHUNK=256*1024

def receive(stream,length,filename,directory):
    if not isinstance(filename,str) or any(c in filename for c in '\r\n\0'):raise SourceError('Nome de arquivo inválido.')
    # Treat both separator styles consistently, including requests sent to Linux tests.
    name=filename.replace('\\','/').rsplit('/',1)[-1]; ext=Path(name).suffix.lower()
    if ext not in MEDIA_EXTENSIONS:raise SourceError('Escolha um arquivo de vídeo ou áudio compatível.')
    if not 0<length<=MAX_UPLOAD:raise SourceError('Arquivo vazio ou maior que o limite de 2 GB.')
    directory=Path(directory);directory.mkdir(parents=True,exist_ok=True)
    if shutil.disk_usage(directory).free<length+64*1024**2:raise SourceError('Espaço insuficiente no PC para receber o arquivo.')
    path=directory/(secrets.token_hex(16)+ext);partial=path.with_suffix(ext+'.part')
    try:
        with partial.open('xb') as out:
            remaining=length
            while remaining:
                data=stream.read(min(CHUNK,remaining))
                if not data:raise SourceError('Envio interrompido. Selecione o arquivo novamente.')
                out.write(data);remaining-=len(data)
        partial.replace(path)
    except Exception:
        partial.unlink(missing_ok=True);raise
    return dict(backend='vlc',uri=str(path),title=name[:160],platform='arquivo',local=True,temporary=True)
