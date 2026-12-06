"""Bounded background work. Only Tk's queue commits a resolved source to a player."""
import threading, time, secrets
from concurrent.futures import ThreadPoolExecutor
from sources import SourceError

class Jobs:
    def __init__(self):
        self.lock=threading.RLock(); self.items={}; self.pool=ThreadPoolExecutor(max_workers=2,thread_name_prefix='TelaDrop-source'); self.closed=False
    def submit(self,work,commit,prepare=False):
        with self.lock:
            if self.closed: raise SourceError('TelaDrop esta encerrando.')
            now=time.monotonic()
            self.items={k:v for k,v in self.items.items() if now-v['_time']<1800}
            if sum(v['status'] in ('queued','resolving','opening','committing') for v in self.items.values())>=8:
                raise SourceError('Ha muitos envios pendentes. Aguarde ou cancele um envio.')
            done=[k for k,v in self.items.items() if v['status'] in ('done','error','cancelled')]
            for k in done[:-24]: self.items.pop(k,None)
            jid=secrets.token_hex(12); job={'id':jid,'status':'queued','message':'Aguardando','kind':'prepare' if prepare else 'open','_time':now}; self.items[jid]=job
        def run():
            try:
                with self.lock:
                    if job['status']=='cancelled': return
                    job.update(status='resolving',message='Preparando midia')
                source=work()
                with self.lock:
                    if job['status']=='cancelled': return
                    job.update(status='opening',message='Guardando video preparado' if prepare else 'Abrindo no PC')
                # The commit itself checks cancellation on the GUI thread.
                def cancelled_or_claim():
                    with self.lock:
                        if job['status']=='cancelled':return True
                        job['status']='committing';return False
                pid=commit(source,cancelled_or_claim)
                with self.lock:
                    if job['status']!='cancelled':
                        if prepare:job.update(status='done',message='Pronto para arrastar',**pid)
                        else:job.update(status='done',message='Video aberto',player_id=pid)
            except Exception as exc:
                with self.lock:
                    if job['status']!='cancelled': job.update(status='error',message=str(exc) if isinstance(exc,SourceError) else 'Nao foi possivel abrir a midia. Verifique os requisitos e o destino.')
        self.pool.submit(run)
        return {'job_id':jid}
    def cancel(self,jid):
        with self.lock:
            job=self.items[jid]
            if job['status'] in ('queued','resolving','opening'): job.update(status='cancelled',message='Envio cancelado')
            return {}
    def get(self,jid):
        with self.lock:
            if jid not in self.items:raise SourceError('Envio nao encontrado.')
            return {k:v for k,v in self.items[jid].items() if not k.startswith('_')}
    def snapshot(self):
        with self.lock: return [{k:v for k,v in j.items() if not k.startswith('_')} for j in self.items.values()]
    def close(self):
        with self.lock:
            self.closed=True
            for j in self.items.values():
                if j['status'] in ('queued','resolving','opening'): j['status']='cancelled'
        self.pool.shutdown(wait=False,cancel_futures=True)
