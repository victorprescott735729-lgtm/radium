"""Small, dependency-free demonstrator for synthetic OER polarization data."""
import argparse
import csv
import json
import math
from dataclasses import asdict, dataclass
from pathlib import Path

NERNST_25C_V = 0.05916
HEADER = ["potential_V", "current_A"]


def finite(value, name):
    try:
        result = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{name} must be numeric") from exc
    if not math.isfinite(result):
        raise ValueError(f"{name} must be finite")
    return result


@dataclass(frozen=True)
class Config:
    area_cm2: float
    reference: str
    input_ir_state: str
    target_mA_cm2: float
    ph: float | None = None
    ref_vs_she_V: float | None = None
    ru_ohm: float = 0.0
    ir_fraction: float = 0.0
    equilibrium_V: float = 1.23

    def validate(self):
        for name in ("area_cm2", "target_mA_cm2", "ru_ohm", "ir_fraction", "equilibrium_V"):
            finite(getattr(self, name), name)
        if self.area_cm2 <= 0 or self.target_mA_cm2 <= 0:
            raise ValueError("area and target current density must be positive")
        if self.ru_ohm < 0 or not 0 <= self.ir_fraction <= 1:
            raise ValueError("Ru must be nonnegative; correction fraction must lie in [0, 1]")
        if self.input_ir_state not in {"uncorrected", "already-corrected"}:
            raise ValueError("specify input iR correction status")
        if self.input_ir_state == "already-corrected" and self.ir_fraction != 0:
            raise ValueError("refusing to re-correct already compensated input")
        if self.reference == "SHE-offset":
            finite(self.ph, "pH")
            finite(self.ref_vs_she_V, "reference offset vs SHE")
        elif self.reference == "RHE":
            if self.ph is not None or self.ref_vs_she_V is not None:
                raise ValueError("no pH or reference offset is allowed for RHE input")
        else:
            raise ValueError("reference must be RHE or SHE-offset")
        return self

    def rhe_shift(self):
        return 0.0 if self.reference == "RHE" else self.ref_vs_she_V + NERNST_25C_V * self.ph


def read_csv(path):
    result = []
    with Path(path).open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames != HEADER:
            raise ValueError(f"expected exactly these CSV columns in SI units: {HEADER}")
        for n, row in enumerate(reader, 2):
            if None in row:
                raise ValueError(f"unexpected extra field on CSV line {n}")
            result.append((finite(row[HEADER[0]], f"line {n} potential"),
                           finite(row[HEADER[1]], f"line {n} current")))
    if len(result) < 2:
        raise ValueError("at least two data rows are required")
    return result


def calculate(raw, cfg):
    cfg.validate()
    rows = []
    for e, i in raw:
        e, i = finite(e, "potential"), finite(i, "current")
        j = 1000 * i / cfg.area_cm2
        rhe = e + cfg.rhe_shift()
        drop = cfg.ir_fraction * i * cfg.ru_ohm
        corrected = rhe - drop
        row = {
            "potential_V_input": e,
            "current_A": i,
            "j_mA_cm2": j,
            "E_RHE_V_before_additional_ir": rhe,
            "additional_ir_drop_V": drop,
            "E_RHE_V_after_additional_ir": corrected,
            "eta_mV_after_additional_ir": 1000 * (corrected - cfg.equilibrium_V),
        }
        for name, value in row.items():
            finite(value, name)
        rows.append(row)
    if len(rows) < 2:
        raise ValueError("at least two data rows are required")
    return rows


def target_point(rows, target, equilibrium):
    """Find a unique measured or linearly interpolated target; never extrapolate."""
    target = finite(target, "target current density")
    j = [r["j_mA_cm2"] for r in rows]
    equal = [math.isclose(v, target, rel_tol=1e-12, abs_tol=1e-12) for v in j]
    candidates = [(k, k, 0.0) for k, match in enumerate(equal) if match]
    for k, (left, right) in enumerate(zip(j, j[1:])):
        if not equal[k] and not equal[k+1] and min(left, right) < target < max(left, right):
            candidates.append((k, k+1, (target-left)/(right-left)))
    if len(candidates) != 1:
        return {"status": "not_reached" if not candidates else "ambiguous",
                "target_j_mA_cm2": target, "candidate_count": len(candidates),
                "E_RHE_V_before_additional_ir": None, "E_RHE_V_after_additional_ir": None,
                "eta_mV_after_additional_ir": None}
    a, b, w = candidates[0]
    def interpolate(key):
        return rows[a][key] + w * (rows[b][key] - rows[a][key])
    before = interpolate("E_RHE_V_before_additional_ir")
    after = interpolate("E_RHE_V_after_additional_ir")
    return {"status": "measured" if a == b else "interpolated",
            "target_j_mA_cm2": target, "candidate_count": 1,
            "input_row_indices_zero_based": [a, b],
            "E_RHE_V_before_additional_ir": before,
            "E_RHE_V_after_additional_ir": after,
            "eta_mV_after_additional_ir": 1000 * (after - equilibrium)}


def plot_svg(rows, target, cfg):
    """Two potential-vs-current-density curves; trace order is preserved."""
    W, H = 760, 510
    left, right, top, bottom = 94, 726, 76, 414
    xs = [r[key] for r in rows for key in
          ("E_RHE_V_before_additional_ir", "E_RHE_V_after_additional_ir")]
    ys = [r["j_mA_cm2"] for r in rows]
    def limits(values):
        low, high = min(values), max(values)
        pad = (high-low)*0.07 if high != low else max(abs(low)*0.05, 0.05)
        return low-pad, high+pad
    xmin, xmax = limits(xs)
    ymin, ymax = limits(ys)
    def X(x): return left + (right-left)*(x-xmin)/(xmax-xmin)
    def Y(y): return bottom - (bottom-top)*(y-ymin)/(ymax-ymin)
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">',
        '<rect width="100%" height="100%" fill="white"/>',
        '<g font-family="Arial,sans-serif" fill="#182b36">',
        '<text x="94" y="29" font-size="20" font-weight="bold">OER polarization · synthetic dataset</text>',
        '<text x="94" y="48" font-size="12" fill="#536b78">Geometric current density; acquired row order preserved</text>',
    ]
    for k in range(6):
        x = xmin + (xmax-xmin)*k/5
        y = ymin + (ymax-ymin)*k/5
        xx, yy = X(x), Y(y)
        out += [
            f'<line x1="{xx:.2f}" y1="{top}" x2="{xx:.2f}" y2="{bottom}" stroke="#e2e8eb"/>',
            f'<line x1="{left}" y1="{yy:.2f}" x2="{right}" y2="{yy:.2f}" stroke="#e2e8eb"/>',
            f'<text x="{xx:.2f}" y="{bottom+22}" font-size="12" text-anchor="middle">{x:.4g}</text>',
            f'<text x="{left-10}" y="{yy+4:.2f}" font-size="12" text-anchor="end">{y:.4g}</text>',
        ]
    out += [
        f'<rect x="{left}" y="{top}" width="{right-left}" height="{bottom-top}" fill="none" stroke="#526775"/>',
        '<text x="410" y="473" text-anchor="middle" font-size="14">Potential / V vs RHE</text>',
        '<text transform="translate(24 245) rotate(-90)" text-anchor="middle" font-size="14">j / mA cm⁻²</text>',
    ]
    existing = ymin <= cfg.target_mA_cm2 <= ymax
    if existing:
        yy = Y(cfg.target_mA_cm2)
        out.append(f'<line x1="{left}" y1="{yy:.2f}" x2="{right}" y2="{yy:.2f}" stroke="#91a1a9" stroke-dasharray="4 5"/>')
    curves = [
        ("E_RHE_V_before_additional_ir", "#728390", "Before extra iR", ' stroke-dasharray="6 4"'),
        ("E_RHE_V_after_additional_ir", "#087f80", "After extra iR", ""),
    ]
    for idx, (key, color, label, dash) in enumerate(curves):
        pts = " ".join(f'{X(r[key]):.2f},{Y(r["j_mA_cm2"]):.2f}' for r in rows)
        out.append(f'<polyline points="{pts}" fill="none" stroke="{color}" stroke-width="2.6"{dash}/>')
        x0 = 96 + idx*170
        out += [f'<line x1="{x0}" x2="{x0+27}" y1="64" y2="64" stroke="{color}" stroke-width="2.6"{dash}/>',
                f'<text x="{x0+32}" y="68" font-size="12">{label}</text>']
    if target["status"] in {"measured", "interpolated"}:
        x, y = X(target["E_RHE_V_after_additional_ir"]), Y(cfg.target_mA_cm2)
        out.append(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="5" fill="#087f80" stroke="white" stroke-width="1.5"/>')
        out.append(f'<text x="94" y="495" font-size="12">Target: {cfg.target_mA_cm2:g} mA/cm² · η = {target["eta_mV_after_additional_ir"]:.2f} mV ({target["status"]})</text>')
    else:
        out.append(f'<text x="94" y="495" font-size="12">Target: {cfg.target_mA_cm2:g} mA/cm² · {target["status"]}</text>')
    return "\n".join(out + ["</g></svg>"])


def run(source, destination, cfg):
    source, destination = Path(source), Path(destination)
    if destination.exists():
        raise FileExistsError("output directory exists; choose a new path (no overwrite)")
    rows = calculate(read_csv(source), cfg)
    result = target_point(rows, cfg.target_mA_cm2, cfg.equilibrium_V)
    summary = {
        "demonstrator": True,
        "assumptions": ["25 C nominal RHE conversion", "anodic current positive",
                        "geometric surface area", "constant additional iR correction is simplified; not validated for real dynamic measurements"],
        "parameters": asdict(cfg), "row_count": len(rows), "target": result,
    }
    destination.mkdir(parents=True, exist_ok=False)
    with (destination/"processed.csv").open("x", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    (destination/"summary.json").write_text(json.dumps(summary, indent=2, allow_nan=False)+"\n", encoding="utf-8")
    (destination/"lsv.svg").write_text(plot_svg(rows, result, cfg), encoding="utf-8")
    return summary


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("input", type=Path)
    p.add_argument("output_dir", type=Path)
    p.add_argument("--area-cm2", type=float, required=True)
    p.add_argument("--reference", choices=["RHE", "SHE-offset"], required=True)
    p.add_argument("--input-ir-state", choices=["uncorrected", "already-corrected"], required=True)
    p.add_argument("--target", type=float, required=True, help="mA/cm^2")
    p.add_argument("--ph", type=float)
    p.add_argument("--ref-vs-she-v", type=float)
    p.add_argument("--ru-ohm", type=float, default=0.0)
    p.add_argument("--ir-fraction", type=float, default=0.0)
    p.add_argument("--equilibrium-v", type=float, default=1.23)
    a = p.parse_args()
    cfg = Config(a.area_cm2, a.reference, a.input_ir_state, a.target, a.ph,
                 a.ref_vs_she_v, a.ru_ohm, a.ir_fraction, a.equilibrium_v)
    try:
        print(json.dumps(run(a.input, a.output_dir, cfg), indent=2, allow_nan=False))
    except (ValueError, OSError, OverflowError) as exc:
        p.exit(2, f"error: {exc}\n")


if __name__ == "__main__":
    main()
