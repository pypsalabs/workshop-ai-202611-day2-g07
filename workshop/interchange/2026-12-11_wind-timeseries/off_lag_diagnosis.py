"""S1a offset diagnosis (METHOD.md 1, reported only): correlation with lag -2..+2 h for f_off, S1a, S1e, S2,
raw p_max_pu and mean v_hub, full sample. Run from repo root: pixi run python <this file>. Writes cv/S1a_offset_diagnosis.csv."""
import sys
sys.argv=[sys.argv[0]]
sys.path.insert(0,'workshop/interchange/2026-12-11_wind-timeseries')
import numpy as np, pandas as pd, cvlib, fit_ws, fit_ws_offshore as fo
s=cvlib.load_sample(); vh,P,_=fo.off_inputs(s); al=np.ones(len(s.sns),bool)
y=pd.Series(s.y('offwind'),index=s.sns)
ms={'f_off':fit_ws.CurveModel(s,'offwind',False,fit_ws.SET['curve']),
    'S1a':fo.OffChainModel(s,vh,P),'S1e':fo.OffChainModel(s,vh,P,alpha=True,losses=True),
    'S2':fo.OffFreeCurve(s,vh,P,False,'S2'),
    'raw p_max_pu (cap-weighted)':None,'mean v_hub':None}
rows=[]
for k,m in ms.items():
    if k.startswith('raw'): yh=s.pmax['offwind']@s.p_nom['offwind']
    elif k=='mean v_hub': yh=vh@P
    else: yh=m.predict(m.fit(al),al)
    yh=pd.Series(yh,index=s.sns)
    for sub,mask in [('all',None),('winter',[1,2,3,10,11,12]),('summer',[4,5,6,7,8])]:
        r={'series':k,'months':sub}
        for lag in (-2,-1,0,1,2):
            a=yh.shift(lag,freq='h').reindex(y.index); ok=a.notna()
            if mask: ok&=y.index.month.isin(mask)
            r[f'lag{lag:+d}']=np.corrcoef(a[ok],y[ok])[0,1]
        rows.append(r)
df=pd.DataFrame(rows); pd.set_option('display.width',200); print(df.round(4).to_string(index=False))
df.to_csv('workshop/interchange/2026-12-11_wind-timeseries/cv/S1a_offset_diagnosis.csv',index=False,float_format='%.5f')
