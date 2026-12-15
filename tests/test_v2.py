import sqlite3
from engine import Engine
from app import create_app
from fastapi.testclient import TestClient

def test_migration(tmp_path):
    p=tmp_path/'old.db'
    with sqlite3.connect(p) as c:
        c.execute('CREATE TABLE orders(id INTEGER PRIMARY KEY AUTOINCREMENT, product TEXT, qty INTEGER, destination TEXT, priority INTEGER, status TEXT, warehouse TEXT, distance INTEGER, route TEXT)')
        c.execute("INSERT INTO orders(product,qty,destination,priority,status) VALUES('P1',2,'North',1,'CANCELLED')")
    e=Engine(p); assert e.snapshot()['orders'][0]['decision'] is None
    Engine(p); assert len(e.snapshot()['orders'])==1

def test_decision_and_simulation(tmp_path):
    c=TestClient(create_app(tmp_path/'api.db'))
    oid=c.post('/api/orders',json=dict(product='P1',qty=40,destination='North',priority=1)).json()['id']
    c.post('/api/process'); s=c.get('/api/state').json(); o=s['orders'][0]
    assert o['warehouse']=='East' and o['distance']==21
    win=next(r for r in o['decision'] if r['reason']=='Selected'); assert win['stock']==45 and win['direct']==24
    assert next(r for r in o['decision'] if r['warehouse']=='North')['reason']=='Insufficient stock'
    scenario=c.get('/api/simulate?surge=30&safety=20').json()['scenario']; assert all(r['demand']>=r['base'] for r in scenario)
    assert c.get('/api/state').json()==s
    assert c.get('/api/simulate?surge=201').status_code==422
    c.post(f'/api/orders/{oid}/cancel'); assert c.get('/api/state').json()['orders'][0]['decision']==o['decision']
    assert c.get('/static/dashboard.js').status_code==200

def test_failed_decision(tmp_path):
    c=TestClient(create_app(tmp_path/'api.db')); c.post('/api/orders',json=dict(product='P1',qty=1000,destination='North',priority=1)); c.post('/api/process')
    o=c.get('/api/state').json()['orders'][0]; assert o['status']=='UNFULFILLED' and all(r['reason']=='Insufficient stock' for r in o['decision'])
