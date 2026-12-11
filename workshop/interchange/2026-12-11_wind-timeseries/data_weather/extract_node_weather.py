"""D1: node-mean weather from the 2025 cutout for German onwind/offwind nodes.

Usage: pixi run python -I extract_node_weather.py <cutout.nc> <resources_dir> <outdir> [--full-year]
--full-year: all 8760 h of 2025 (weather incl. September), output full_<tech>_<var>.csv.gz.
Reads only wnd100m, wnd_shear_exp, wnd_azimuth, temperature, box 3.0-15.5E / 47-55.8N,
2025 without September (September time steps are never selected).
Weights per bus: availability (fraction of cell) x cell area (km2), normalised per bus.
wnd_azimuth: vector mean of u = ws*sin(az), v = ws*cos(az); also writes u100/v100 means.
"""
import sys, time
from pathlib import Path
import numpy as np
import pandas as pd
import xarray as xr

t0 = time.time()
FULL = "--full-year" in sys.argv  # weather only: all 8760 h incl. September, files prefixed full_
args = [a for a in sys.argv[1:] if a != "--full-year"]
cutout, res, out = Path(args[0]), Path(args[1]), Path(args[2])
PREFIX = "full_" if FULL else ""
out.mkdir(parents=True, exist_ok=True)
X0, X1, Y0, Y1 = 3.0, 15.5, 47.0, 55.8  # west edge 3.0E: German EEZ "Entenschnabel" (offwind-dc weights from 3.3E)
VARS = ["wnd100m", "wnd_shear_exp", "wnd_azimuth", "temperature"]

ds = xr.open_dataset(cutout)[VARS].sel(x=slice(X0, X1), y=slice(Y0, Y1))
times = pd.DatetimeIndex(ds.time.values)
keep = (times.year == 2025) & ((times.month != 9) | FULL)  # default: September never loaded
assert FULL or not ((times[keep].month == 9).any())

# cell area km2 on the sphere for a regular 0.3 deg grid
R = 6371.0088
dx = dy = 0.3
lat = ds.y.values
area_y = (R**2) * np.deg2rad(dx) * (np.sin(np.deg2rad(lat + dy / 2)) - np.sin(np.deg2rad(lat - dy / 2)))

weights, rows = {}, []
for tech, files in {"onwind": ["onwind"], "offwind": ["offwind-ac", "offwind-dc"]}.items():
    for f in files:
        a = xr.open_dataarray(res / f"availability_matrix_{f}.nc")
        a = a.sel(bus=[b for b in a.bus.values if str(b).startswith("DE")])
        tot_full = a.sum(["y", "x"]).values
        a = a.sel(x=slice(X0, X1), y=slice(Y0, Y1))
        assert np.allclose(a.sum(["y", "x"]).values, tot_full), f"{f}: weight outside box"
        w = (a * xr.DataArray(area_y, dims="y", coords={"y": a.y})).fillna(0.0)
        for b in a.bus.values:
            wb = w.sel(bus=b).values
            if wb.sum() <= 0:
                continue
            key = (tech, f, str(b))
            weights[key] = wb / wb.sum()
            yy, xx = np.meshgrid(a.y.values, a.x.values, indexing="ij")
            rows.append(dict(bus=str(b), tech=tech, carrier=f,
                             x=float((weights[key] * xx).sum()), y=float((weights[key] * yy).sum()),
                             weight_sum_km2=float(wb.sum()), n_cells=int((wb > 0).sum())))
buses = pd.DataFrame(rows)
keys = list(weights)
W = np.stack([weights[k] for k in keys])  # (nbus, ny, nx)
colnames = [f"{k[0]}|{k[1]}|{k[2]}" for k in keys]

# read in blocks aligned to the file's time chunks (2190 h), skipping September
idx_keep = np.where(keep)[0]
chunk = 2190
res_parts = {v: [] for v in ["wnd100m", "wnd_shear_exp", "wnd_azimuth", "temperature", "u100", "v100"]}
for c0 in range(0, len(times), chunk):
    sel = idx_keep[(idx_keep >= c0) & (idx_keep < c0 + chunk)]
    if len(sel) == 0:
        continue
    blk = ds.isel(time=sel).load()
    assert FULL or not (pd.DatetimeIndex(blk.time.values).month == 9).any()
    ws, az = blk.wnd100m.values, blk.wnd_azimuth.values
    u, v = ws * np.sin(az), ws * np.cos(az)
    def agg(arr):
        return np.einsum("tyx,byx->tb", arr.astype("float64"), W)
    tidx = pd.DatetimeIndex(blk.time.values, name="time_utc")
    for name, arr in [("wnd100m", ws), ("wnd_shear_exp", blk.wnd_shear_exp.values),
                      ("temperature", blk.temperature.values - 273.15), ("u100", u), ("v100", v)]:
        res_parts[name].append(pd.DataFrame(agg(arr), index=tidx, columns=colnames))
    print(f"block {c0}: {len(sel)} h, {time.time()-t0:.0f} s", flush=True)
    del blk, ws, az, u, v

dfs = {k: pd.concat(v) for k, v in res_parts.items() if v}
azm = np.mod(np.arctan2(dfs["u100"].values, dfs["v100"].values), 2 * np.pi)
dfs["wnd_azimuth"] = pd.DataFrame(azm, index=dfs["u100"].index, columns=colnames)

units = {"wnd100m": "m/s", "wnd_shear_exp": "1", "wnd_azimuth": "rad (atlite: arctan2(u,v), direction wind blows towards, 0..2pi)",
         "temperature": "degC (2 m)", "u100": "m/s (eastward)", "v100": "m/s (northward)"}
for tech in ["onwind", "offwind"]:
    cols = [c for c in colnames if c.startswith(tech + "|")]
    for name, df in dfs.items():
        d = df[cols].astype("float32")
        d.columns = [c.split("|", 1)[1] for c in cols]  # "<carrier>|<bus>"
        d.to_csv(out / f"{PREFIX}{tech}_{name}.csv.gz", float_format="%.4f")
if not FULL:
    buses.to_csv(out / "buses.csv", index=False)

# checks
print("NaN total:", int(sum(df.isna().sum().sum() for df in dfs.values())))
print("hours:", len(dfs["wnd100m"]), "first/last:", dfs["wnd100m"].index[0], dfs["wnd100m"].index[-1])
print("months:", sorted(set(dfs["wnd100m"].index.month)))
m = dfs["wnd100m"].mean()
for tech in ["onwind", "offwind"]:
    s = m[[c for c in colnames if c.startswith(tech + "|")]]
    print(tech, "annual mean wnd100m (" + ("full year" if FULL else "excl. Sep") + ") min/median/max:", round(s.min(), 2), round(s.median(), 2), round(s.max(), 2))
print(buses.groupby("carrier")[["x", "y"]].describe().round(2).T)
print(f"runtime {time.time()-t0:.0f} s")
