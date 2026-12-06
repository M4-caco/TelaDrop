import socket, threading, time, uuid, http.server, xml.etree.ElementTree as ET, subprocess, os, shutil, sys
from xml.sax.saxutils import escape
from urllib.parse import urlsplit
UID='uuid:7be83e9c-36a1-4b3e-91c0-3297db056901'
PORT=8765
TYPES=['upnp:rootdevice',UID,'urn:schemas-upnp-org:device:MediaRenderer:1']
SERVICES=['AVTransport','RenderingControl','ConnectionManager']
TYPES += ['urn:schemas-upnp-org:service:'+s+':1' for s in SERVICES]
state={'uri':'','transport':'STOPPED','volume':'100'}
player=None
lock=threading.RLock()
ACTIONS={'AVTransport':{'SetAVTransportURI':[('InstanceID','in','A_ARG_TYPE_InstanceID'),('CurrentURI','in','AVTransportURI'),('CurrentURIMetaData','in','AVTransportURIMetaData')],'Play':[('InstanceID','in','A_ARG_TYPE_InstanceID'),('Speed','in','TransportPlaySpeed')],'Stop':[('InstanceID','in','A_ARG_TYPE_InstanceID')],'GetTransportInfo':[('InstanceID','in','A_ARG_TYPE_InstanceID'),('CurrentTransportState','out','TransportState'),('CurrentTransportStatus','out','TransportStatus'),('CurrentSpeed','out','TransportPlaySpeed')],'GetPositionInfo':[('InstanceID','in','A_ARG_TYPE_InstanceID')]+[(a,'out',b) for a,b in [('Track','CurrentTrack'),('TrackDuration','CurrentTrackDuration'),('TrackMetaData','CurrentTrackMetaData'),('TrackURI','CurrentTrackURI'),('RelTime','RelativeTimePosition'),('AbsTime','AbsoluteTimePosition'),('RelCount','RelativeCounterPosition'),('AbsCount','AbsoluteCounterPosition')]]},'RenderingControl':{'GetVolume':[('InstanceID','in','A_ARG_TYPE_InstanceID'),('Channel','in','A_ARG_TYPE_Channel'),('CurrentVolume','out','Volume')]},'ConnectionManager':{'GetProtocolInfo':[('Source','out','SourceProtocolInfo'),('Sink','out','SinkProtocolInfo')],'GetCurrentConnectionIDs':[('ConnectionIDs','out','CurrentConnectionIDs')]}}
SINK='http-get:*:video/mp4:*,http-get:*:video/mpeg:*,http-get:*:application/vnd.apple.mpegurl:*,http-get:*:audio/mpeg:*,http-get:*:*:*'
def ip_for(remote='8.8.8.8'):
    with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as s:
        s.connect((remote,80)); return s.getsockname()[0]
def vlc_path():
    for p in [shutil.which('vlc'),os.path.join(os.environ.get('ProgramFiles',''),'VideoLAN','VLC','vlc.exe'),os.path.join(os.environ.get('ProgramFiles(x86)',''),'VideoLAN','VLC','vlc.exe')]:
        if p and os.path.isfile(p): return p
    return None
def stop():
    global player
    if player and player.poll() is None: player.terminate()
    player=None; state['transport']='STOPPED'
def play():
    global player
    u=state['uri']; parsed=urlsplit(u)
    if parsed.scheme not in ('http','https') or not parsed.hostname: raise ValueError('URL nao suportada')
    exe=vlc_path()
    if not exe: raise RuntimeError('Instale VLC primeiro')
    stop(); player=subprocess.Popen([exe,'--no-one-instance','--no-video-title-show','--fullscreen','--play-and-exit','--',u]); state['transport']='PLAYING'
def descriptor():
    services=''.join(f'<service><serviceType>urn:schemas-upnp-org:service:{s}:1</serviceType><serviceId>urn:upnp-org:serviceId:{s}</serviceId><SCPDURL>/{s}/scpd.xml</SCPDURL><controlURL>/{s}/control</controlURL><eventSubURL>/{s}/event</eventSubURL></service>' for s in SERVICES)
    return f'<?xml version="1.0"?><root xmlns="urn:schemas-upnp-org:device-1-0"><specVersion><major>1</major><minor>0</minor></specVersion><device><deviceType>{TYPES[2]}</deviceType><friendlyName>MultiClean</friendlyName><manufacturer>MultiClean</manufacturer><modelName>MultiClean Receiver</modelName><UDN>{UID}</UDN><serviceList>{services}</serviceList></device></root>'
def scpd(s):
    actions=ACTIONS[s]; variables={v for args in actions.values() for _,_,v in args}
    a=''.join(f'<action><name>{name}</name><argumentList>'+''.join(f'<argument><name>{n}</name><direction>{d}</direction><relatedStateVariable>{v}</relatedStateVariable></argument>' for n,d,v in args)+'</argumentList></action>' for name,args in actions.items())
    v=''.join(f'<stateVariable sendEvents="no"><name>{n}</name><dataType>{"ui4" if n in ("A_ARG_TYPE_InstanceID","CurrentTrack") else "ui2" if n=="Volume" else "i4" if n.endswith("CounterPosition") else "string"}</dataType></stateVariable>' for n in sorted(variables))
    return f'<scpd xmlns="urn:schemas-upnp-org:service-1-0"><specVersion><major>1</major><minor>0</minor></specVersion><actionList>{a}</actionList><serviceStateTable>{v}</serviceStateTable></scpd>'
class Handler(http.server.BaseHTTPRequestHandler):
    def reply(self,code,body,kind='text/xml; charset=utf-8'):
        data=body.encode(); self.send_response(code); self.send_header('Content-Type',kind); self.send_header('Content-Length',str(len(data))); self.end_headers(); self.wfile.write(data)
    def do_GET(self):
        if self.path=='/description.xml': self.reply(200,descriptor())
        elif self.path=='/': self.reply(200,'FlowLink ativo','text/plain')
        elif self.path.split('/')[1] in SERVICES and self.path.endswith('/scpd.xml'): self.reply(200,scpd(self.path.split('/')[1]))
        else: self.reply(404,'')
    def do_POST(self):
        try:
            s=self.path.split('/')[1]; assert s in SERVICES and self.path.endswith('/control')
            length=int(self.headers.get('Content-Length','0')); assert 0<length<=65536
            root=ET.fromstring(self.rfile.read(length)); body=next(e for e in root if e.tag.endswith('}Body')); action=body[0]; name=action.tag.split('}')[-1]; args={e.tag.split('}')[-1]:e.text or '' for e in action}; assert name in ACTIONS[s]
            with lock:
                if player and player.poll() is not None: state['transport']='STOPPED'
                out={}
                if name=='SetAVTransportURI': state['uri']=args['CurrentURI']; state['transport']='STOPPED'
                elif name=='Play': play()
                elif name=='Stop': stop()
                elif name=='GetProtocolInfo': out={'Source':'','Sink':SINK}
                elif name=='GetCurrentConnectionIDs': out={'ConnectionIDs':'0'}
                elif name=='GetVolume': out={'CurrentVolume':state['volume']}
                elif name=='GetTransportInfo': out={'CurrentTransportState':state['transport'],'CurrentTransportStatus':'OK','CurrentSpeed':'1'}
                elif name=='GetPositionInfo': out={'Track':'1','TrackDuration':'00:00:00','TrackMetaData':'','TrackURI':state['uri'],'RelTime':'00:00:00','AbsTime':'00:00:00','RelCount':'2147483647','AbsCount':'2147483647'}
            content=''.join(f'<{k}>{escape(v)}</{k}>' for k,v in out.items()); self.reply(200,f'<s:Envelope xmlns:s="http://schemas.xmlsoap.org/soap/envelope/"><s:Body><u:{name}Response xmlns:u="urn:schemas-upnp-org:service:{s}:1">{content}</u:{name}Response></s:Body></s:Envelope>')
        except Exception as e:
            print('Erro:',e,flush=True); self.reply(500,'<s:Envelope xmlns:s="http://schemas.xmlsoap.org/soap/envelope/"><s:Body><s:Fault><faultcode>s:Client</faultcode><faultstring>UPnPError</faultstring></s:Fault></s:Body></s:Envelope>')
def discover():
    group='239.255.255.250'; sock=socket.socket(socket.AF_INET,socket.SOCK_DGRAM,socket.IPPROTO_UDP); sock.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1); sock.bind(('',1900)); sock.setsockopt(socket.IPPROTO_IP,socket.IP_ADD_MEMBERSHIP,socket.inet_aton(group)+socket.inet_aton(ip_for()))
    while True:
        data,addr=sock.recvfrom(8192); msg=data.decode(errors='replace'); headers=dict((k.strip().lower(),v.strip()) for k,v in (line.split(':',1) for line in msg.splitlines()[1:] if ':' in line))
        if not msg.startswith('M-SEARCH') or 'ssdp:discover' not in headers.get('man',''): continue
        for t in TYPES:
            if headers.get('st') not in (t,'ssdp:all'): continue
            usn=UID if t==UID else UID+'::'+t
            response=f'HTTP/1.1 200 OK\r\nCACHE-CONTROL: max-age=120\r\nEXT:\r\nLOCATION: http://{ip_for(addr[0])}:{PORT}/description.xml\r\nSERVER: Windows UPnP/1.0 FlowLink/0.1\r\nST: {t}\r\nUSN: {usn}\r\n\r\n'; sock.sendto(response.encode(),addr)
if __name__=='__main__':
    if not vlc_path(): print('VLC nao encontrado. Instale VLC antes de testar.'); sys.exit(1)
    server=http.server.ThreadingHTTPServer(('0.0.0.0',PORT),Handler)
    threading.Thread(target=discover,daemon=True).start(); print(f'FlowLink ativo: http://{ip_for()}:{PORT} | Ctrl+C encerra',flush=True)
    try: server.serve_forever()
    except KeyboardInterrupt: pass
    finally: stop(); server.server_close()
