"""Reproduce the post-preprint structural analyses from archived MIMICS-I outputs."""
import csv
import gzip
import json
import math
from collections import defaultdict
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parents[1]
FIG4 = ROOT / "paper/figures/fig04"
DATA = ROOT / "data/analysis"
POL = ("HH", "HV", "VV")
TARGET = (100, 200, 300, 400)
PATHS = dict(zip(("DC", "DG", "CG", "GC", "GCG", "TG", "GT"),
                 ("direct_crown", "direct_ground", "ground_crown", "crown_ground",
                  "ground_crown_ground", "trunk_ground", "ground_trunk")))


def read_csv(path):
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rt", encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def write_csv(path, rows):
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def require(value, message):
    if not value:
        raise ValueError(message)


def directional(out):
    groups = defaultdict(dict)
    for r in read_csv(DATA / "fig03_stand_elasticities.csv.gz"):
        key = r["stand_id"], r["path"], r["polarization"]
        pair = groups[key]
        p, v = r["parameter"], float(r["elasticity"])
        require(p not in pair and math.isfinite(v), "Duplicate or non-finite Fig. 3 elasticity")
        pair[p] = v
    require(len(groups) == 6000, "Expected 500 stands × four returns × three polarizations")
    values = defaultdict(list)
    opposing = {"crown_only": 0, "height": 0, "thinning": 0}
    by_stand = defaultdict(dict)
    records = []
    for (sid, path, pol), e in sorted(groups.items()):
        require(len(e) == 9, f"Expected nine Fig. 3 elasticities in {sid}/{path}/{pol}")
        height = e["Htrunk"] + e["Hcrown"]
        d = {"crown_only": e["Hcrown"], "height": height,
             "thinning": e["Dtrunk"] - 1.605 * e["Nstem"] + (2 / 3) * height}
        records.append(dict(stand=sid, path=path, polarization=pol, **d))
        for direction, value in d.items():
            values[(direction, path, pol)].append(value)
        if pol == "HH":
            by_stand[sid][path] = d
    counts = []
    for (direction, path, pol), seq in sorted(values.items()):
        require(len(seq) == 500, "A directional group has fewer or more than 500 stands")
        counts.append(dict(direction=direction, path=path, polarization=pol,
                           positive=sum(x > 0 for x in seq), negative=sum(x < 0 for x in seq),
                           zero=sum(x == 0 for x in seq), median=median(seq),
                           minimum=min(seq), maximum=max(seq)))
    for returns in by_stand.values():
        for name in opposing:
            opposing[name] += returns["DC"][name] > 0 > max(returns["TG"][name], returns["GT"][name])
    require(opposing["height"] == 199 and opposing["crown_only"] == 500,
            "Recomputed HH opposing path counts differ from archive")
    lookup = {(r["direction"], r["path"], r["polarization"]): r["positive"] for r in counts}
    for direction, target in {"crown_only": (11,), "height": (291, 500, 500),
                              "thinning": (275, 447, 466)}.items():
        require(tuple(lookup[direction, "TOTAL", p] for p in POL[:len(target)]) == target,
                f"Direction count differs from archive: {direction}")
    write_csv(out / "directional_elasticities.csv", records)
    write_csv(out / "directional_counts.csv", counts)
    return opposing


def fixed_agb(out, fig4):
    # Baseline QC labels describe historical reference checks, not availability of first-order AD.
    status_rows = read_csv(DATA / "figc1_reference_status.csv")
    status = {(r["stand_id"], r["polarization"]): r["source_reference_status"] for r in status_rows}
    require(len(status) == len(status_rows) == len(fig4) == 300, "Expected 300 Fig. C1 records")
    require(len({r["stand_id"] for r in fig4}) == 100, "Expected 100 matched designs")
    rows, groups = [], defaultdict(list)
    for r in fig4:
        d, n = float(r["E_D"]), float(r["E_N"])
        record = dict(state=r["stand_id"], pol=r["polarization"], target=int(float(r["target_agb"])),
                      plot_diameter_cm=float(r["diameter_plot_cm"]), E_D=d, E_N=n,
                      fixed_agb_elasticity=d - 2*n,
                      source_reference_status=status[r["stand_id"], r["polarization"]])
        groups[(record["target"], record["pol"])].append(record)
        rows.append(record)
    counts = []
    for t in TARGET:
        for p in POL:
            a = groups[t, p]
            require(len(a) == 25, f"Expected 25 Fig. C1 designs for {p}/{t}")
            counts.append(dict(target=t, pol=p, n=len(a), positive_D=sum(r["E_D"] > 0 for r in a),
                               positive_N=sum(r["E_N"] > 0 for r in a),
                               positive_fixed=sum(r["fixed_agb_elasticity"] > 0 for r in a),
                               negative_fixed=sum(r["fixed_agb_elasticity"] < 0 for r in a),
                               opposite_to_D=sum(r["fixed_agb_elasticity"] * r["E_D"] < 0 for r in a)))
    require(tuple(r["opposite_to_D"] for r in counts if r["pol"] == "HH") == (9, 14, 6, 0),
            "HH sign reversal counts differ from archive")
    require(tuple(sum(r["negative_fixed"] for r in counts if r["pol"] == p) for p in POL) == (68, 86, 65),
            "Compensated response sign counts differ from archive")
    require(sum(v == "FAIL_PRESERVED" for v in status.values()) == 9, "Historical QC status is incomplete")
    write_csv(out / "fixed_agb_elasticities.csv", rows)
    write_csv(out / "fixed_agb_counts.csv", counts)
    return rows


def replay_native(out, fixed):
    archive = json.loads((DATA / "figc1_native_endpoints.json").read_text(encoding="utf-8"))
    fixed = {(r["state"], r["pol"]): r["fixed_agb_elasticity"] for r in fixed}
    require(len(archive["cases"]) == 4, "Expected four native designs")
    rows = []
    for case in archive["cases"]:
        sid = case["stand_id"]
        a, b, c = (case["endpoints"][k] for k in ("minus", "base", "plus"))
        width = math.log(c["diameter_cm"]) - math.log(a["diameter_cm"])
        require(width > 0, f"Invalid endpoint span for {sid}")
        mass0 = b["stem_density_m2"] * b["diameter_cm"]**2
        drift = max(abs(k["stem_density_m2"] * k["diameter_cm"]**2 / mass0 - 1) for k in (a, c))
        require(drift < 1e-7, f"Diameter-density mass proxy drift for {sid}")
        for pol in POL:
            fd = (math.log(c["linear_power"][pol]) - math.log(a["linear_power"][pol])) / width
            ad = fixed[sid, pol]
            error = abs(fd - ad)
            require(fd*ad > 0 and error < 0.0002 and error/abs(fd) < 0.002,
                    f"Archived native secant check failed: {sid}/{pol}")
            rows.append(dict(state=sid, pol=pol, native_fd=fd, ad=ad, abs_error=error,
                             relative_to_native=error/abs(fd), delta_log_d=width,
                             base_native_total=b["linear_power"][pol], relative_mass_proxy_drift=drift))
    write_csv(out / "fixed_agb_native_fd.csv", rows)
    return max(r["abs_error"] for r in rows), max(r["relative_to_native"] for r in rows)


def local_fit(x, target, span):
    distance = [abs(v - target) for v in x]
    h = sorted(distance)[int(span * len(x)) - 1]
    k = [max(0.0, 1 - (d/h)**3)**3 for d in distance]
    z = [value-target for value in x]
    s0, s1, s2 = math.fsum(k), math.fsum(a*b for a, b in zip(k, z)), math.fsum(a*b*b for a, b in zip(k, z))
    det = s0*s2 - s1*s1
    w = [a*(s2 - s1*b)/det for a, b in zip(k, z)]
    require(abs(math.fsum(w)-1) < 1e-12 and abs(math.fsum(a*b for a, b in zip(w, z))) < 1e-10,
            "Local intercept weights failed closure")
    return w, [v for v, a in zip(x, k) if a > 0]


def screen(out, fig4):
    geometries = {r["stand_sample_id"]: r for r in read_csv(ROOT / "data/stands500/stand_inputs.csv")}
    sources = sorted(read_csv(DATA / "fig02_pband_responses.csv"), key=lambda r: float(r["agb_Mg_ha"]))
    designs = {r["stand_id"]: r for r in read_csv(FIG4 / "matched_agb_100_inputs.csv")}
    require(len(sources) == len(geometries) == 500 and len(designs) == 100, "Incorrect screen inputs")
    require({r["stand_id"] for r in sources} == set(geometries) and
            all(r["band"] == "P" and float(r["theta_deg"]) == 35 for r in sources), "Incorrect Fig. 2 projection")
    matched_response = {(r["stand_id"], r["polarization"]): float(r["native_total_db"]) for r in fig4}
    require(len(matched_response) == 300, "Missing matched backscatter values")

    def score(group, sid, agb, d, h):
        pred = 50.874 * (1 - math.exp(-0.0420 * d**0.784))
        residual = abs(h - pred)/5.479
        return dict(group=group, stand_id=sid, agb_Mg_ha=agb, diameter_cm=d, total_height_m=h,
                    predicted_height_m=pred, absolute_residual_RSE=residual, in_domain=int(d >= 10),
                    one_RSE=int(d >= 10 and residual <= 1), two_RSE=int(d >= 10 and residual <= 2))

    ref = []
    for r in sources:
        sid = r["stand_id"]
        g = geometries[sid]
        require(float(g["param.trunk.size_pdf_mode"]) == 0, f"Not fixed-diameter mode: {sid}")
        h = float(g["param.trunk.height_m"]) + float(g["param.forest.crown_height_m"])
        ref.append(score("reference", sid, float(r["agb_Mg_ha"]), float(g["param.trunk.diameter_cm"]), h))
    matched = [score("matched", sid, float(g["target_agb_Mg_ha"]), float(g["trunk_diameter_cm"]),
                     float(g["clear_bole_height_m"]) + float(g["crown_thickness_m"]))
               for sid, g in designs.items()]
    require(tuple(sum(r[k] for r in ref) for k in ("one_RSE", "two_RSE")) == (387, 500)
            and all(r["one_RSE"] for r in matched), "Height–diameter membership count differs from archive")
    write_csv(out / "screen_membership.csv", ref + matched)
    paths, support, spreads = [], [], []
    archive = {(r["polarization"],r["pathway"]):float(r["delta_linear"])
               for r in read_csv(ROOT / "paper/figures/fig02/fitted_pathway_changes_300_to_430.csv")}
    for mode in ("full", "one_RSE", "two_RSE"):
        ids = [i for i, r in enumerate(ref) if mode == "full" or r[mode]]
        x = [ref[i]["agb_Mg_ha"] for i in ids]
        for span in (0.20, 0.25, 0.30):
            weights = []
            for endpoint in (300.0, 430.0):
                require(x[0] < endpoint < x[-1], "Endpoint outside fitted support")
                w, local = local_fit(x, endpoint, span)
                weights.append(w)
                support.append(dict(screen=mode, span=span, endpoint=endpoint, ensemble_n=len(x),
                                    ensemble_min=x[0], ensemble_max=x[-1], n_left=sum(v < endpoint for v in local),
                                    n_right=sum(v > endpoint for v in local), positive_kernel=len(local),
                                    local_min=local[0], local_max=local[-1], effective_n=1/math.fsum(v*v for v in w)))
            for p in POL:
                field_fits = []
                for name, field in PATHS.items():
                    power = [10**(float(sources[i][f"{p.lower()}_{field}_db"])/10) for i in ids]
                    field_fits.append((name, *[math.fsum(a*b for a, b in zip(w, power)) for w in weights]))
                field_fits.append(("Total", math.fsum(v[1] for v in field_fits), math.fsum(v[2] for v in field_fits)))
                for name, low, high in field_fits:
                    delta = high-low
                    if mode == "full" and span == 0.25:
                        require(abs(delta - archive[p,name]) < 1e-12, f"Fig. 2 reproduction differs: {p}/{name}")
                    paths.append(dict(screen=mode, span=span, polarization=p, pathway=name, fitted_300=low,
                                      fitted_430=high, delta_linear=delta, delta_times_1000=1000*delta))
        for t in TARGET:
            group = [r["stand_id"] for r in matched if r["agb_Mg_ha"] == t and (mode == "full" or r[mode])]
            for p in POL:
                values = [matched_response[sid, p] for sid in group]
                spreads.append(dict(screen=mode, target_agb=t, polarization=p, n=len(values), minimum_db=min(values),
                                    maximum_db=max(values), range_db=max(values)-min(values)))
    fitted = {r["polarization"]: round(r["delta_linear"], 5) for r in paths
              if r["screen"] == "one_RSE" and r["span"] == 0.25 and r["pathway"] == "Total"}
    require(fitted == {"HH": -0.01319, "HV": 0.00502, "VV": 0.01790}, "Screened endpoints differ from paper")
    require(round(spreads[0]["range_db"], 2) == 3.39, "HH range differs from manuscript")
    write_csv(out / "screen_path_contrasts.csv", paths)
    write_csv(out / "screen_endpoint_support.csv", support)
    write_csv(out / "screen_matched_ranges.csv", spreads)
    return fitted


def draw_figure(out, rows, portable_fonts):
    import matplotlib
    matplotlib.use("Agg")
    from matplotlib import pyplot as plt, font_manager
    font = "DejaVu Sans" if portable_fonts else "Times New Roman"
    font_manager.findfont(font, fallback_to_default=False)
    colors, markers = ("#175A83", "#377FA0", "#75A5B9", "#C96832"), ("o", "s", "^", "D")
    with plt.rc_context({"font.family": font, "font.size": 10, "svg.fonttype": "path" if portable_fonts else "none",
                         "pdf.fonttype": 42, "axes.spines.top": False, "axes.spines.right": False}):
        fig, axes = plt.subplots(1, 3, figsize=(7.5, 2.78), sharey=True)
        for i, (ax, p) in enumerate(zip(axes, POL)):
            ax.axhline(0, lw=.65, color=".35", ls="--", zorder=1)
            for t, color, marker in zip(TARGET, colors, markers):
                group = [r for r in rows if (r["target"], r["pol"]) == (t, p)]
                ax.scatter([r["plot_diameter_cm"] for r in group], [r["fixed_agb_elasticity"] for r in group],
                           s=12, marker=marker, color=color, label=str(t), linewidths=0, zorder=2)
            ax.set_title(f"({chr(97+i)}) {p}", loc="left", fontsize=11)
            ax.set_xlim(12, 46)
            ax.set_xticks([15, 25, 35, 45])
            ax.tick_params(length=3)
        axes[0].set_ylabel("Fixed-AGB diameter elasticity")
        axes[0].set_yticks([-.5, 0, .5, 1])
        axes[0].set_ylim(-.83, 1.56)
        fig.supxlabel("Trunk diameter (cm)", y=.185, fontsize=10)
        handles, labels = axes[0].get_legend_handles_labels()
        fig.legend(handles, labels, loc="lower center", bbox_to_anchor=(.5, -.005), ncol=4,
                   frameon=False, handletextpad=.3, columnspacing=1.15, title="Target AGB (Mg·ha⁻¹)",
                   fontsize=9, title_fontsize=9)
        fig.subplots_adjust(left=.105, right=.98, bottom=.33, top=.91, wspace=.12)
        for ext in ("png", "pdf", "svg"):
            fig.savefig(out / f"Figure_C1.{ext}", dpi=600, facecolor="white")
        plt.close(fig)


def reproduce(out, plot=False, portable_fonts=False):
    out.mkdir(parents=True, exist_ok=True)
    fig4 = read_csv(FIG4 / "elasticities.csv")
    opposing = directional(out)
    fixed = fixed_agb(out, fig4)
    largest_abs, largest_rel = replay_native(out, fixed)
    fitted = screen(out, fig4)
    if plot:
        draw_figure(out, fixed, portable_fonts)
    summary = {"hh_direct_crown_up_and_trunk_ground_paths_down": opposing,
               "fixed_agb_native_secants": {"comparisons": 12, "sign_matches": 12,
                                             "max_abs_error": largest_abs, "max_rel_error": largest_rel},
               "one_RSE_reference_stands": 387, "two_RSE_reference_stands": 500,
               "one_RSE_matched_designs": 100, "one_RSE_total_linear_change_300_to_430": fitted,
               "new_forward_simulations": 0}
    (out / "revision_summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(f"Reproduced revised structural analyses from archived inputs: {out.relative_to(ROOT)}")
    return summary
