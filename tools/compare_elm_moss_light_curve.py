#!/usr/bin/env python3
"""Compare Norby SPRUCE moss light curves with the ELM understory kernel.

This is a Python transcription of MossUnderstoryFPSN and moss_c3_gross at
fixed, explicitly reported environmental conditions. It diagnoses response
shape; it is not a substitute for a compiled kernel test or full simulation.
"""

from pathlib import Path
import argparse

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import netCDF4
import numpy as np
import pandas as pd
from scipy.optimize import minimize_scalar


def smaller_quadratic_root(theta, b, c):
    return (-b - np.sqrt(max(0.0, b*b - 4.0*theta*c))) / (2.0*theta)


def model_net_co2(par, lai, parameters, temperature_c=20.0,
                  co2_ppm=400.0, moss_water_ratio=10.0, rb=100.0,
                  theta_j=0.7, jmax_scale=1.0, photon_scale=1.0):
    """Return model gross minus leaf maintenance respiration at fixed state."""
    p = parameters
    t = 273.15 + temperature_c
    pressure = 101325.0
    cair = pressure * co2_ppm * 1e-6
    oair = pressure * 0.209
    rgas = 8.314

    def ft(ha):
        return np.exp(ha/(rgas*298.15) * (1.0-298.15/t))

    def fth(hd, se):
        return ((1.0+np.exp((-hd+se*298.15)/(rgas*298.15))) /
                (1.0+np.exp((-hd+se*t)/(rgas*t))))

    vc25 = (p["flnr"]*p["fnr"]*(p["act25"]*1000.0/60.0)*p["fnitr"] /
            (p["slatop"]*p["leafcn"]))
    jmax25 = (2.59-0.035*temperature_c)*vc25
    capacity_scale = (1.0-np.exp(-0.3*lai))/(0.3*lai)  # extkn fallback
    vcmaxse = 673.39-0.54*min(max(temperature_c, 5.0), 15.0)
    jmaxse = 664.70-0.65*min(max(temperature_c, 5.0), 15.0)
    wcscalar = min(1.0, max(0.0, -0.656+1.654*np.log10(moss_water_ratio)))
    vcmax = vc25*capacity_scale*ft(p["vcmaxha"])*fth(p["vcmaxhd"], vcmaxse)*wcscalar
    jmax = jmax25*capacity_scale*ft(p["jmaxha"])*fth(p["jmaxhd"], jmaxse)*jmax_scale
    tpu = 0.167*vc25*capacity_scale*ft(p["tpuha"])*fth(p["tpuhd"], vcmaxse)
    lmr = 0.015*vc25*capacity_scale*ft(p["lmrha"])*fth(p["lmrhd"], p["lmrse"])*wcscalar
    wc1 = moss_water_ratio+1.0
    bbb = (-0.195+0.134*wc1-0.0256*wc1**2+0.00228*wc1**3-
           0.0000984*wc1**4+0.00000168*wc1**5)*1e6/0.634
    bbb = min(0.07*1e6/0.634, max(0.005*1e6/0.634, bbb))
    gs_mol = max(bbb*wcscalar, 1.0)
    gb_mol = pressure/(rgas*t)*1e6/rb
    resistance = pressure*(1.4*gs_mol+1.6*gb_mol)/(gb_mol*gs_mol)
    kc = (404.9/1e6)*pressure*ft(p["kcha"])
    ko = (278.4/1e3)*pressure*ft(p["koha"])
    sco = 0.5*0.209/(42.75/1e6)
    cp = (0.5*oair/sco)*ft(p["cpha"])

    out = []
    for q in np.asarray(par, dtype=float):
        # ELM receives visible W m-2; 4.6 converts to photon flux.
        par_leaf = ((1.0-p["rholvis"]-p["taulvis"])*(q/4.6)*
                    (1.0-np.exp(-2.0*lai))/lai)
        qabs = 0.5*(1.0-0.15)*par_leaf*4.6*photon_scale
        je = smaller_quadratic_root(theta_j, -(qabs+jmax), qabs*jmax)

        def gross(ci):
            ac = vcmax*max(ci-cp, 0.0)/max(ci+kc*(1.0+oair/ko), 1e-12)
            aj = je*max(ci-cp, 0.0)/max(4.0*ci+8.0*cp, 1e-12)
            ap = 3.0*tpu
            ai = smaller_quadratic_root(p["theta_cj"], -(ac+aj), ac*aj)
            return smaller_quadratic_root(0.95, -(ai+ap), ai*ap)

        low, high = 0.0, cair
        for _ in range(40):
            ci = 0.5*(low+high)
            residual = ci-cair+max(0.0, gross(ci)-lmr)*resistance
            if residual > 0.0:
                high = ci
            else:
                low = ci
        out.append((gross(0.5*(low+high))-lmr)*lai)
    return np.asarray(out)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--paramfile", type=Path, required=True)
    parser.add_argument("--outdir", type=Path, required=True)
    args = parser.parse_args()
    args.outdir.mkdir(parents=True, exist_ok=True)
    with netCDF4.Dataset(args.paramfile) as ds:
        keys = ("flnr fnr act25 fnitr slatop leafcn vcmaxha vcmaxhd jmaxha "
                "jmaxhd tpuha tpuhd lmrha lmrhd lmrse kcha koha cpha "
                "theta_cj rholvis taulvis").split()
        p = {key: float(ds.variables[key][18]) for key in keys}
    data = pd.read_csv(args.data)
    fig, ax = plt.subplots(figsize=(8.2, 5.4))
    for shade, label, color in [(1, "30% shade", "#df6b26"),
                                (4, "90% shade", "#24745d")]:
        means = data[data.Shade == shade].groupby("Q").CO2_flux.mean()
        ax.plot(means.index, means.values/means.loc[1250], "o-", color=color,
                label=f"Measured, {label}")
    q = np.linspace(0.0, 1250.0, 251)
    for lai, style in [(1.25, "-"), (2.14, "--")]:
        y = model_net_co2(q, lai, p)
        ax.plot(q, y/y[-1], style, color="black", linewidth=2,
                label=f"ELM kernel, LAI {lai}")
        print(f"ELM LAI {lai}: net at 30, 75, 150, 250, 500, 750, 1250 = "
              f"{np.round(model_net_co2([30,75,150,250,500,750,1250],lai,p),2).tolist()}")
    ax.axhline(0.0, color="0.5", linewidth=0.8)
    ax.set(xlim=(0, 1300), ylim=(-1.1, 1.1),
           xlabel="PAR at moss surface (µmol photons m⁻² s⁻¹)",
           ylabel="Net exchange relative to value at PAR = 1250",
           title="SPRUCE shade curves vs current ELM moss response")
    ax.legend(frameon=False, fontsize=9, loc="lower right")
    ax.grid(alpha=0.15)
    fig.tight_layout()
    fig.savefig(args.outdir/"elm_vs_spruce_normalized_light_curve.png", dpi=180)
    plt.close(fig)

    # This subtraction cancels any constant dark-respiration contribution.
    # It is therefore the safer shape comparison while Q=0 is absent from the
    # public CSV and CNP leaf maintenance respiration is a separate flux.
    q_measured = np.array(sorted(data.Q.unique()), dtype=float)
    fig, ax = plt.subplots(figsize=(8.2, 5.4))
    fits = []
    for shade, label, color in [(1, "30% shade", "#df6b26"),
                                (4, "90% shade", "#24745d")]:
        values = data[data.Shade == shade].groupby("Q").CO2_flux.mean().reindex(q_measured).to_numpy()
        target = (values-values[0])/(values[-1]-values[0])
        ax.plot(q_measured, target, "o-", color=color, label=f"Measured, {label}")
        baseline = model_net_co2(q_measured, 2.14, p)
        baseline = (baseline-baseline[0])/(baseline[-1]-baseline[0])

        def loss(jmax_scale):
            predicted = model_net_co2(q_measured, 2.14, p, jmax_scale=jmax_scale)
            predicted = (predicted-predicted[0])/(predicted[-1]-predicted[0])
            return float(np.mean((predicted-target)**2))

        optimum = minimize_scalar(loss, method="bounded", bounds=(0.1, 2.0))
        fits.append({"shade": label, "lai": 2.14,
                     "jmax_scale_shape_only": float(optimum.x),
                     "baseline_shape_rmse": float(np.sqrt(np.mean((baseline-target)**2))),
                     "fitted_shape_rmse": float(np.sqrt(optimum.fun)),
                     "net_1250_baseline": float(model_net_co2([1250], 2.14, p)[0]),
                     "net_1250_shape_fit": float(model_net_co2([1250], 2.14, p,
                                                                  jmax_scale=optimum.x)[0])})
    for lai, style in [(1.25, "-"), (2.14, "--")]:
        response = model_net_co2(q, lai, p)
        first = model_net_co2([30], lai, p)[0]
        last = model_net_co2([1250], lai, p)[0]
        ax.plot(q, (response-first)/(last-first), style, color="black", linewidth=2,
                label=f"ELM baseline, LAI {lai}")
    ax.set(xlim=(25, 1275), ylim=(-0.02, 1.04),
           xlabel="PAR at moss surface (µmol photons m⁻² s⁻¹)",
           ylabel="Fraction of increase from PAR 30 to 1250",
           title="Light-dependent response with dark offset removed")
    ax.legend(frameon=False, fontsize=9, loc="lower right")
    ax.grid(alpha=0.15)
    fig.tight_layout()
    fig.savefig(args.outdir/"elm_vs_spruce_light_increment.png", dpi=180)
    plt.close(fig)
    pd.DataFrame(fits).to_csv(args.outdir/"shape_fit_summary.csv", index=False)
    print(pd.DataFrame(fits).to_string(index=False))
    print("Fixed ELM state: 20 °C, 400 ppm CO₂, moss water 10 g/g dry mass,"
          " rb=100 s/m, VPD below stress threshold, no ice.")


if __name__ == "__main__":
    main()
