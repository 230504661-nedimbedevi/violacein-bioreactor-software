"""iML1515 genome-scale model with COBRApy: FBA, tryptophan potential, bottlenecks.

Needs `pip install cobra` and either data/iML1515.json (download from BiGG:
http://bigg.ucsd.edu/models/iML1515) or internet access for cobra.io.load_model.
Wild-type iML1515 gives the THEORETICAL tryptophan potential; a real producer
strain has extra genetic modifications that are not in this model.
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

GLC, O2, TRP = "EX_glc__D_e", "EX_o2_e", "EX_trp__L_e"
BIOMASS = "BIOMASS_Ec_iML1515_core_75p37M"
LOCAL_MODEL = Path(__file__).resolve().parents[1] / "data" / "iML1515.json"


def load_model():
    import cobra
    from cobra.io import load_json_model, load_model as _load
    return load_json_model(str(LOCAL_MODEL)) if LOCAL_MODEL.exists() else _load("iML1515")


def set_conditions(model, glucose_uptake=10.0, o2_uptake=20.0):
    """mmol/gDW/h. Exchange lower bound = -uptake."""
    model.reactions.get_by_id(GLC).lower_bound = -glucose_uptake
    model.reactions.get_by_id(O2).lower_bound = -o2_uptake
    model.objective = BIOMASS
    return model


def run_fba(model) -> dict:
    sol = model.optimize()
    return {"status": sol.status, "growth_1_h": sol.objective_value,
            "glc_uptake": sol.fluxes[GLC], "o2_uptake": sol.fluxes[O2],
            "trp_secretion": sol.fluxes[TRP]}


def trp_envelope(model, fractions=(1.0, 0.9, 0.8, 0.6, 0.4, 0.2, 0.0)) -> pd.DataFrame:
    """Max Trp secretion when growth is forced to a fraction of its maximum."""
    mu_max = model.slim_optimize()
    rows = []
    for f in fractions:
        with model:
            model.reactions.get_by_id(BIOMASS).lower_bound = f * mu_max
            model.objective = TRP
            sol = model.optimize()
            ok = sol.status == "optimal"
            trp = sol.objective_value if ok else float("nan")
            glc = -sol.fluxes[GLC] if ok else float("nan")
        rows.append({"growth_fraction": f, "growth_1_h": f * mu_max,
                     "trp_max_mmol_gDW_h": trp,
                     "trp_yield_mol_per_mol_glc": trp / glc if ok and glc > 0 else float("nan")})
    return pd.DataFrame(rows)


def bottlenecks(model, growth_fraction=0.5, top=15) -> dict:
    """Shadow prices (metabolites) and reduced costs (reactions) of the Trp-maximising
    solution at a fixed growth fraction. Large |value| = strong limiting constraint."""
    mu_max = model.slim_optimize()
    with model:
        model.reactions.get_by_id(BIOMASS).lower_bound = growth_fraction * mu_max
        model.objective = TRP
        sol = model.optimize()
        sp = sol.shadow_prices.abs().sort_values(ascending=False).head(top)
        rc = sol.reduced_costs.abs().sort_values(ascending=False).head(top)
    sp_df = pd.DataFrame({"metabolite": sp.index,
                          "name": [model.metabolites.get_by_id(i).name for i in sp.index],
                          "abs_shadow_price": sp.values})
    rc_df = pd.DataFrame({"reaction": rc.index,
                          "name": [model.reactions.get_by_id(i).name for i in rc.index],
                          "abs_reduced_cost": rc.values})
    return {"shadow_prices": sp_df, "reduced_costs": rc_df}


def main(outdir="outputs"):
    out = Path(__file__).resolve().parents[1] / outdir
    out.mkdir(exist_ok=True)
    model = set_conditions(load_model())
    print("FBA:", run_fba(model))
    env = trp_envelope(model)
    env.to_csv(out / "trp_envelope.csv", index=False)
    print(env.round(4).to_string(index=False))
    b = bottlenecks(model)
    b["shadow_prices"].to_csv(out / "bottleneck_shadow_prices.csv", index=False)
    b["reduced_costs"].to_csv(out / "bottleneck_reduced_costs.csv", index=False)
    print(b["shadow_prices"].head(10).to_string(index=False))


if __name__ == "__main__":
    main()
