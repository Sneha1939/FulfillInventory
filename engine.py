import heapq, sqlite3, threading, json
from contextlib import contextmanager
from forecast import PRODUCTS
GRAPH={'North':{'Central':12,'East':24},'Central':{'North':12,'East':9,'South':15},'East':{'North':24,'Central':9,'South':11},'South':{'Central':15,'East':11}}
WAREHOUSES=['North','East','South']
def shortest(source):
    dist={source:0}; paths={source:[source]}; q=[(0,source)]
    while q:
        d,u=heapq.heappop(q)
        if d!=dist[u]: continue
        for v,w in GRAPH[u].items():
            nd=d+w
            if nd<dist.get(v,float('inf')):
                dist[v]=nd; paths[v]=paths[u]+[v]; heapq.heappush(q,(nd,v))
    return dist,paths
class Engine:
    def __init__(self,path):
        self.path=str(path); self.lock=threading.RLock()
        with self.tx() as c:
            c.executescript('CREATE TABLE IF NOT EXISTS stock(warehouse TEXT, product TEXT, qty INTEGER CHECK(qty>=0), PRIMARY KEY(warehouse,product)); CREATE TABLE IF NOT EXISTS orders(id INTEGER PRIMARY KEY AUTOINCREMENT, product TEXT, qty INTEGER, destination TEXT, priority INTEGER, status TEXT, warehouse TEXT, distance INTEGER, route TEXT);')
            if not any(r[1]=="decision" for r in c.execute("PRAGMA table_info(orders)")):
                c.execute("ALTER TABLE orders ADD COLUMN decision TEXT")
            for i,w in enumerate(WAREHOUSES):
                for j,p in enumerate(PRODUCTS): c.execute('INSERT OR IGNORE INTO stock VALUES(?,?,?)',(w,p,30+15*i+10*j))
    @contextmanager
    def tx(self):
        with self.lock:
            c=sqlite3.connect(self.path,timeout=15); c.row_factory=sqlite3.Row
            try:
                c.execute('BEGIN IMMEDIATE'); yield c; c.commit()
            except Exception: c.rollback(); raise
            finally: c.close()
    def submit(self,p,qty,dest,priority):
        if p not in PRODUCTS or dest not in GRAPH or qty<1 or priority not in (1,2,3): raise ValueError('Invalid order')
        with self.tx() as c: return c.execute("INSERT INTO orders(product,qty,destination,priority,status) VALUES(?,?,?,?,'PENDING')",(p,qty,dest,priority)).lastrowid
    def process(self):
        with self.tx() as c:
            q=[(r['priority'],r['id'],dict(r)) for r in c.execute("SELECT * FROM orders WHERE status='PENDING'")]; heapq.heapify(q); results=[]
            while q:
                _,oid,o=heapq.heappop(q); d,paths=shortest(o['destination'])
                rows=[dict(r) for r in c.execute('SELECT * FROM stock WHERE product=?',(o['product'],))]
                candidates=[(d[r['warehouse']],r['warehouse']) for r in rows if r['qty']>=o['qty'] and r['warehouse'] in d]
                winner=min(candidates) if candidates else None
                decision=[]
                for r in rows:
                    w=r['warehouse']; distance=d.get(w); direct=0 if w==o['destination'] else GRAPH[w].get(o['destination'])
                    reason='Insufficient stock' if r['qty']<o['qty'] else 'Unreachable' if distance is None else 'Selected' if winner==(distance,w) else 'Longer route' if distance>winner[0] else 'Tie-break by warehouse name'
                    decision.append(dict(warehouse=w,stock=r['qty'],distance=distance,direct=direct,route=list(reversed(paths[w])) if w in paths else [],reason=reason))
                c.execute('UPDATE orders SET decision=? WHERE id=?',(json.dumps(decision),oid))
                if not winner:
                    c.execute("UPDATE orders SET status='UNFULFILLED' WHERE id=?",(oid,)); results.append(oid); continue
                distance,w=winner; c.execute('UPDATE stock SET qty=qty-? WHERE warehouse=? AND product=?',(o['qty'],w,o['product'])); c.execute("UPDATE orders SET status='FULFILLED',warehouse=?,distance=?,route=? WHERE id=?",(w,distance,' → '.join(reversed(paths[w])),oid)); results.append(oid)
            return results
    def cancel(self,oid):
        with self.tx() as c:
            o=c.execute('SELECT * FROM orders WHERE id=?',(oid,)).fetchone()
            if not o or o['status']=='CANCELLED': return False
            if o['status']=='FULFILLED': c.execute('UPDATE stock SET qty=qty+? WHERE warehouse=? AND product=?',(o['qty'],o['warehouse'],o['product']))
            c.execute("UPDATE orders SET status='CANCELLED' WHERE id=?",(oid,)); return True
    def restock(self,w,p,qty):
        if w not in WAREHOUSES or p not in PRODUCTS or qty<1: raise ValueError('Invalid restock')
        with self.tx() as c: c.execute('UPDATE stock SET qty=qty+? WHERE warehouse=? AND product=?',(qty,w,p))
    def snapshot(self):
        with self.tx() as c: return {'stock':[dict(r) for r in c.execute('SELECT * FROM stock ORDER BY warehouse,product')],'orders':[dict(r) for r in c.execute('SELECT * FROM orders ORDER BY id DESC')]}
