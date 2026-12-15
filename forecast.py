from pathlib import Path
import numpy as np, pandas as pd, joblib, json
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error
ROOT=Path(__file__).parent
PRODUCTS={'P1':'Headphones','P2':'Keyboard','P3':'Mouse'}
def train():
    rng=np.random.default_rng(42); rows=[]
    for i,p in enumerate(PRODUCTS):
        for t in range(240):
            demand=max(0,round(15+8*i+.045*t+6*(t%7>=5)+rng.normal(0,2)))
            rows.append((p,t,str((pd.Timestamp('2026-01-01')+pd.Timedelta(days=t)).date()),demand))
    df=pd.DataFrame(rows,columns=['product','day','date','units']); df.to_csv(ROOT/'data/sales.csv',index=False)
    df['code']=df['product'].map({p:i for i,p in enumerate(PRODUCTS)}); df['weekday']=df.day%7
    cols=['code','day','weekday']; tr=df.day<200; te=~tr
    model=RandomForestRegressor(n_estimators=80,max_depth=10,random_state=42,n_jobs=1).fit(df.loc[tr,cols],df.loc[tr,'units'])
    y=df.loc[te,'units']; pred=model.predict(df.loc[te,cols]); baseline=df.loc[te,'product'].map(df.loc[tr].groupby('product').units.mean())
    metrics={'mae':round(mean_absolute_error(y,pred),3),'rmse':round(mean_squared_error(y,pred)**.5,3),'baseline_mae':round(mean_absolute_error(y,baseline),3),'train_rows':int(tr.sum()),'test_rows':int(te.sum())}
    joblib.dump(model,ROOT/'data/model.joblib'); (ROOT/'data/metrics.json').write_text(json.dumps(metrics,indent=2)); return metrics
class Forecast:
    def __init__(self):
        self.model=joblib.load(ROOT/'data/model.joblib'); self.metrics=json.loads((ROOT/'data/metrics.json').read_text())
    def predict(self,p):
        days=list(range(240,247)); x=pd.DataFrame({'code':[list(PRODUCTS).index(p)]*7,'day':days,'weekday':[d%7 for d in days]}); return [max(0,round(v)) for v in self.model.predict(x)]
if __name__=='__main__': print(train())
