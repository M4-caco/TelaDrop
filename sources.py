"""Normalize user links before any I/O. DLNA keeps its established VLC path."""
import re
from urllib.parse import urlsplit, parse_qs, unquote
from pathlib import Path

MEDIA_EXTENSIONS={'.mp4','.mkv','.webm','.mov','.avi','.m4v','.m3u8','.mpd','.mp3','.m4a','.aac','.wav','.flac','.ogg','.ts','.mpeg','.mpg','.opus'}
class SourceError(ValueError): pass

def http_url(value):
    if not isinstance(value,str) or not value or len(value)>8192 or any(ord(c)<32 or c.isspace() for c in value):
        raise SourceError('Cole um link HTTP ou HTTPS válido, sem espaços.')
    try:
        u=urlsplit(value)
        if u.scheme not in ('http','https') or not u.hostname or u.username is not None or u.password is not None or not u.port and u.netloc.endswith(':'):
            raise ValueError()
        _=u.port
    except ValueError:
        raise SourceError('Link inválido. Use HTTP ou HTTPS sem usuário e senha.') from None
    return u

def youtube_id(u):
    host=u.hostname.lower().rstrip('.')
    if host in ('youtu.be','www.youtu.be'): value=u.path.strip('/').split('/')[0]
    elif host in ('youtube.com','www.youtube.com','m.youtube.com','music.youtube.com','youtube-nocookie.com','www.youtube-nocookie.com'):
        parts=u.path.strip('/').split('/')
        value=parse_qs(u.query).get('v',[''])[0] if u.path=='/watch' else parts[1] if len(parts)==2 and parts[0] in ('shorts','live','embed','v') else ''
    else: return None
    if not re.fullmatch(r'[A-Za-z0-9_-]{11}',value):
        raise SourceError('Use o link de um vídeo, Short ou live do YouTube; playlists e canais não sao vídeos.')
    return value

def start_seconds(query):
    q=parse_qs(query); value=q.get('t',q.get('start',['0']))[0]
    if value.isdigit(): return min(int(value),604800)
    m=re.fullmatch(r'(?:(\d+)h)?(?:(\d+)m)?(?:(\d+)s)?',value)
    return min(sum(int(v or 0)*k for v,k in zip(m.groups(),(3600,60,1))),604800) if m else 0

def classify(value,mode='auto'):
    if mode not in ('auto','direct'): raise SourceError('Modo de abertura inválido.')
    u=http_url(value); host=u.hostname.lower().rstrip('.')
    if mode=='direct': return dict(backend='vlc',uri=value,title='Link de mídia',platform='link',local=False)
    video=youtube_id(u)
    if video:
        return dict(backend='web',platform='youtube',media_id=video,start=start_seconds(u.query),title='YouTube · '+video,uri=value,local=False)
    if host in ('twitch.tv','www.twitch.tv','m.twitch.tv'):
        parts=u.path.strip('/').split('/')
        if len(parts)==2 and parts[0]=='videos' and parts[1].isdigit(): data=dict(video='v'+parts[1])
        elif len(parts)==1 and re.fullmatch(r'[A-Za-z0-9_]{1,25}',parts[0]) and parts[0].lower() not in ('directory','downloads','settings'):
            data=dict(channel=parts[0].lower())
        else: return dict(backend='extract',uri=value,platform='twitch',title='Twitch',local=False)
        return dict(backend='web',platform='twitch',title='Twitch · '+next(iter(data.values())),uri=value,local=False,**data)
    if host.endswith('.googlevideo.com') and u.path=='/videoplayback':
        return dict(backend='vlc',uri=value,title='YouTube',platform='link',local=False)
    ext=Path(unquote(u.path)).suffix.lower()
    if ext in MEDIA_EXTENSIONS: return dict(backend='vlc',uri=value,title=Path(unquote(u.path)).name[:160],platform='link',local=False)
    return dict(backend='extract',uri=value,platform='kick' if host in ('kick.com','www.kick.com') else 'web',title='Link',local=False)

class QuietLogger:
    # Extractor messages can contain signed media URLs. Keep these out of logs/UI.
    def debug(self,*args,**kwargs): pass
    def warning(self,*args,**kwargs): pass
    def error(self,*args,**kwargs): pass

def resolve(value,mode='auto'):
    source=classify(value,mode)
    if source['backend']!='extract': return source
    try:
        from yt_dlp import YoutubeDL
    except ImportError: raise SourceError('Instale os requisitos novos pelo Instalar.bat para abrir esta plataforma.') from None
    options={'quiet':True,'no_warnings':True,'logger':QuietLogger(),'noplaylist':True,'skip_download':True,
             'socket_timeout':12,'retries':1,'extractor_retries':1,'cachedir':False,
             'format':'best[acodec!=none][vcodec!=none]/best','playlistend':1}
    try:
        with YoutubeDL(options) as ydl: info=ydl.extract_info(value,download=False)
    except Exception: raise SourceError('A plataforma não disponibilizou uma mídia reproduzível. Confira o link, a disponibilidade e atualize os requisitos. Conteúdo com login ou DRM não é suportado.') from None
    if not isinstance(info,dict) or info.get('_type') in ('playlist','multi_video') or info.get('has_drm') or info.get('requested_formats'):
        raise SourceError('O link não oferece um fluxo único compatível. Use um vídeo individual ou o player oficial.')
    uri=info.get('url',''); http_url(uri)
    source['is_live']=info.get('is_live') is True or info.get('live_status')=='is_live'
    source.update(backend='vlc',uri=uri,title=str(info.get('title') or source['title'])[:160],headers={})
    from variants import from_extractor, headers_for
    source['headers']=headers_for(info.get('http_headers'))
    source['variants']=from_extractor(info)
    return source

def match_youtube(metadata, entries):
    import unicodedata
    def norm(value):
        text=unicodedata.normalize('NFKC',str(value or '')).casefold()
        return ' '.join(re.findall(r'\w+',text))
    def channel_matches(item):
        raw=str(metadata['channel']).strip()
        aliases=[item.get(k) for k in ('channel','uploader','uploader_id','channel_id')]
        for key in ('channel_url','uploader_url'):
            url=urlsplit(str(item.get(key) or ''))
            if url.hostname in ('www.youtube.com','youtube.com') and url.path.startswith('/@'):
                aliases.append(unquote(url.path.strip('/')))
        if raw.startswith('@'):
            return any(str(a or '').strip().casefold()==raw.casefold() for a in aliases)
        return any(norm(raw)==norm(a) for a in aliases if a)
    ids=set()
    for item in entries:
        if not isinstance(item,dict) or norm(item.get('title'))!=norm(metadata['title']):
            continue
        if not channel_matches(item):
            continue
        duration=metadata.get('duration',0)
        seconds=item.get('duration')
        if duration and isinstance(seconds,(float,int)) and abs(duration-seconds)>3:
            continue
        if re.fullmatch(r'[A-Za-z0-9_-]{11}',str(item.get('id',''))):
            ids.add(item['id'])
    if len(ids)!=1:
        raise SourceError('O YouTube não retornou um único vídeo correspondente ao título e canal.')
    return classify('https://www.youtube.com/watch?v='+ids.pop())

def lookup_youtube(metadata):
    try:
        from yt_dlp import YoutubeDL
        from yt_dlp.utils import DownloadError
    except ImportError:
        raise SourceError('Busca do YouTube indisponível. Execute Instalar.bat no PC.') from None
    options=dict(quiet=True,logger=QuietLogger(),extract_flat=True,skip_download=True,
                 socket_timeout=8,retries=0,extractor_retries=0,cachedir=False)
    query=metadata['title']+' '+metadata['channel']
    # The phone can expose either a translated title or the original.
    for lang in ('pt', 'en'):
        args={'youtube':{'lang':[lang]}}
        with YoutubeDL(dict(options,extractor_args=args)) as client:
            try:
                result=client.extract_info('ytsearch8:'+query,download=False)
            except DownloadError:
                raise SourceError('O PC não conseguiu consultar o YouTube. Confira a conexão e a instalação do yt-dlp.') from None
        try:
            return match_youtube(metadata,(result or {}).get('entries') or [])
        except SourceError:
            if lang=='en':raise

def resolve_isolated(value,mode='auto'):
    """Extraction has a hard wall-clock bound and cannot hold the GUI or exit."""
    if isinstance(value,dict):
        for field in ('title','channel'):
            if not isinstance(value.get(field),str) or not 0<len(value[field].strip())<=512:
                raise SourceError('Título ou canal indisponível.')
        if type(value.get('duration')) is not int or value['duration']<0:
            raise SourceError('Duração inválida.')
    else:
        source=classify(value,mode)
        if source['backend']!='extract':return source
    import subprocess,sys,json
    try:
        # Installed builds are one executable: it handles --resolve itself.
        command=[sys.executable,'--resolve'] if getattr(sys,'frozen',False) else [sys.executable,str(Path(__file__).resolve()),'--resolve']
        result=subprocess.run(command,input=json.dumps({'uri':value,'mode':mode}),capture_output=True,text=True,timeout=65,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    except subprocess.TimeoutExpired: raise SourceError('A plataforma demorou demais. Tente novamente mais tarde.') from None
    try: out=json.loads(result.stdout)
    except (ValueError,TypeError): raise SourceError('Falha ao preparar o link. Execute Instalar.bat.') from None
    if out.get('error'):raise SourceError(out['error'])
    return out['source']

def resolver_main():
    import sys,json
    try:
        d=json.loads(sys.stdin.read()); print(json.dumps({'source':lookup_youtube(d['uri']) if isinstance(d['uri'],dict) else resolve(d['uri'],d.get('mode','auto'))}))
    except SourceError as exc:print(json.dumps({'error':str(exc)}))
    except Exception:print(json.dumps({'error':'Falha ao preparar a plataforma.'}))

if __name__=='__main__':resolver_main()
