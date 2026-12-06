"""Short-lived resolved sources. Preparing never creates or starts a player."""
import secrets,time
from sources import SourceError
class Prepared:
    def __init__(self,ttl=600,limit=8,clock=time.monotonic):self.ttl=ttl;self.limit=limit;self.clock=clock;self.items={}
    def expire(self):
        now=self.clock()
        self.items={k:v for k,v in self.items.items() if now-v['created']<self.ttl}
    def add(self,source):
        self.expire()
        while len(self.items)>=self.limit:self.items.pop(next(iter(self.items)))
        token=secrets.token_urlsafe(24);self.items[token]={'created':self.clock(),'source':dict(source)}
        return {'prepared_id':token,'title':source.get('title','Video'),'expires_in':self.ttl}
    def get(self,token):
        self.expire()
        if token not in self.items:raise SourceError('O vídeo preparado expirou. Prepare novamente.')
        return dict(self.items[token]['source'])
    def consume(self,token):self.items.pop(token,None)
