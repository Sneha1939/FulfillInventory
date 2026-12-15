from pathlib import Path
import os, json, math
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from engine import Engine, GRAPH, WAREHOUSES
from forecast import Forecast, PRODUCTS
ROOT=Path(__file__).parent
class Order(BaseModel):
    product:str; qty:int=Field(ge=1,le=10000); destination:str; priority:int=Field(ge=1,le=3)
class Restock(BaseModel):
    warehouse:str; product:str; qty:int=Field(ge=1,le=10000)
def create_app(db=None):
    app=FastAPI(title='FulfillAI',version='2.0.0'); engine=Engine(db or os.getenv('FULFILL_DB',str(ROOT/'data/inventory.db'))); forecast=Forecast()
    app.mount('/static',StaticFiles(directory=ROOT/'static'),name='static')
    @app.get('/')
    def home(): return FileResponse(ROOT/'static/index.html')
    @app.get('/api/state')
    def state():
        s=engine.snapshot(); predictions=[]
        for p,name in PRODUCTS.items():
            daily=forecast.predict(p); stock=sum(r['qty'] for r in s['stock'] if r['product']==p); demand=sum(daily); safety=round(demand*.2)
            predictions.append(dict(product=p,name=name,daily=daily,demand=demand,stock=stock,safety=safety,replenish=max(0,demand+safety-stock),risk='High' if stock<demand else 'Watch' if stock<demand+safety else 'Low'))
        for o in s['orders']:
            o['decision']=json.loads(o['decision']) if o['decision'] else None
        return dict(**s,forecasts=predictions,metrics=forecast.metrics,graph=GRAPH,warehouses=WAREHOUSES,products=PRODUCTS)
    @app.get('/api/simulate')
    def simulate(surge:int=0, safety:int=20):
        if not -50<=surge<=200 or not 0<=safety<=100: raise HTTPException(422,'Scenario outside supported range')
        snapshot=engine.snapshot(); results=[]
        for p,name in PRODUCTS.items():
            base=sum(forecast.predict(p)); demand=math.ceil(base*(100+surge)/100); buffer=math.ceil(demand*safety/100)
            stock=sum(r['qty'] for r in snapshot['stock'] if r['product']==p)
            results.append(dict(name=name,base=base,demand=demand,stock=stock,safety=buffer,replenish=max(0,demand+buffer-stock)))
        return {'scenario':results,'surge':surge,'safety':safety}
    @app.post('/api/orders',status_code=201)
    def submit(o:Order):
        try: return {'id':engine.submit(o.product,o.qty,o.destination,o.priority)}
        except ValueError as e: raise HTTPException(400,str(e))
    @app.post('/api/process')
    def process(): return {'processed':engine.process()}
    @app.post('/api/orders/{oid}/cancel')
    def cancel(oid:int):
        if not engine.cancel(oid): raise HTTPException(409,'Order missing or already cancelled')
        return {'ok':True}
    @app.post('/api/restock')
    def restock(r:Restock):
        try: engine.restock(r.warehouse,r.product,r.qty); return {'ok':True}
        except ValueError as e: raise HTTPException(400,str(e))
    return app
app=create_app()
