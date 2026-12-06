"""QR-only pairing bookkeeping. Auth still uses the existing per-PC token."""
import re,time
from sources import SourceError
class Pairing:
    def __init__(self,devices=None,clock=time.monotonic):self.devices=dict(devices) if isinstance(devices,dict) else {};self.seen={};self.clock=clock
    def register(self,device_id,name='Android'):
        if not isinstance(device_id,str) or not re.fullmatch(r'[A-Za-z0-9_-]{16,80}',device_id):raise SourceError('Identificador do celular invalido.')
        if not isinstance(name,str) or not 0<len(name.strip())<=60:raise SourceError('Nome do celular invalido.')
        if device_id not in self.devices and len(self.devices)>=8:raise SourceError('Limite de celulares conectados atingido.')
        self.devices[device_id]=name.strip();self.seen[device_id]=self.clock();return {'paired':True}
    def ping(self,device_id):
        if device_id not in self.devices:raise SourceError('Leia o QR Code deste PC novamente.')
        self.seen[device_id]=self.clock();return {'paired':True}
    def snapshot(self):return {'paired':bool(self.devices),'phone_online':any(self.clock()-t<45 for t in self.seen.values())}
