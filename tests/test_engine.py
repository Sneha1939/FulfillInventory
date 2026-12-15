from concurrent.futures import ThreadPoolExecutor
from engine import Engine, shortest
from forecast import Forecast
from app import create_app
from fastapi.testclient import TestClient

def test_route():
    d,p=shortest('North'); assert d['East']==21 and p['East']==['North','Central','East']
def test_priority(tmp_path):
    e=Engine(tmp_path/'a.db'); a=e.submit('P1',30,'North',3); b=e.submit('P1',30,'North',1); assert e.process()==[b,a]; o={r['id']:r for r in e.snapshot()['orders']}; assert o[b]['warehouse']=='North' and o[a]['warehouse']!='North'
def test_cancel(tmp_path):
    e=Engine(tmp_path/'a.db'); before=e.snapshot()['stock']; a=e.submit('P1',5,'North',1); e.process(); assert e.cancel(a); assert not e.cancel(a); assert e.snapshot()['stock']==before
def test_insufficient(tmp_path):
    e=Engine(tmp_path/'a.db'); e.submit('P1',1000,'North',1); e.process(); assert e.snapshot()['orders'][0]['status']=='UNFULFILLED'
def test_concurrent(tmp_path):
    path=tmp_path/'a.db'; e=Engine(path); other=Engine(path)
    with ThreadPoolExecutor(max_workers=8) as pool: list(pool.map(lambda i:(e if i%2 else other).submit('P1',10,'North',2),range(30)))
    with ThreadPoolExecutor(max_workers=2) as pool: list(pool.map(lambda x:x.process(),[e,other]))
    s=e.snapshot(); used=sum(o['qty'] for o in s['orders'] if o['status']=='FULFILLED'); remaining=sum(r['qty'] for r in s['stock'] if r['product']=='P1'); assert used+remaining==135 and all(r['qty']>=0 for r in s['stock']) and len(s['orders'])==30
def test_forecast():
    f=Forecast(); assert len(f.predict('P1'))==7 and min(f.predict('P1'))>=0 and f.metrics['test_rows']==120
def test_api(tmp_path):
    c=TestClient(create_app(tmp_path/'api.db')); assert c.get('/').status_code==200; assert c.get('/api/state').status_code==200
    assert c.post('/api/orders',json={'product':'P1','qty':0,'destination':'North','priority':1}).status_code==422
    assert c.post('/api/orders',json={'product':'bad','qty':1,'destination':'North','priority':1}).status_code==400
    oid=c.post('/api/orders',json={'product':'P1','qty':2,'destination':'North','priority':1}).json()['id']; assert c.post('/api/process').json()['processed']==[oid]; assert c.post(f'/api/orders/{oid}/cancel').status_code==200
    assert c.post('/api/restock',json={'product':'P1','warehouse':'North','qty':10}).status_code==200
