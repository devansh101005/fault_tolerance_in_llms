"""
calib_from_e1.py -- turn E1's summary into the calibration table that sim/recovery_sim.py reads
(columns length, recompute_ms, gpu_hit_ms).

    length        n + g of E1's `recompute` rows with g = --g (gbps 0, no layer-by-layer): the
                  request sent n + g tokens with nothing loaded, so this is T_rec(n + g)
    recompute_ms  E1's mean over seeds (ms)
    gpu_hit_ms    fixed overhead O. E1 has no "KV already on the GPU" row, so O is taken from the
                  5 Oct restore-vs-recompute summary (gpu_hit_ms at its shortest length) -- stated
                  in the output file name's LOG entry, never typed in by hand.

USAGE
    python sim/calib_from_e1.py --e1 results/lab/2026-11-27_e1_summary.csv \
        --overhead-from results/lab/2026-10-05_rvr2_1.5b_summary.csv --out results/sim/2026-11-27_calib_e1_1.5b.csv
"""

import argparse
import csv


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--e1", required=True)
    ap.add_argument("--overhead-from", required=True, help="rvr summary with a gpu_hit_ms column")
    ap.add_argument("--g", type=int, default=32)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()

    with open(a.overhead_from, encoding="utf-8") as fh:
        hits = sorted((int(r["length"]), float(r["gpu_hit_ms"])) for r in csv.DictReader(fh))
    overhead = hits[0][1]
    with open(a.e1, encoding="utf-8") as fh:
        rows = [r for r in csv.DictReader(fh) if r["condition"] == "recompute" and int(r["g"]) == a.g
                and float(r["gbps"]) == 0 and r["layerwise"] == "False"]
    out = [{"length": int(r["length"]) + a.g, "recompute_ms": float(r["ms"]), "gpu_hit_ms": overhead,
            "runs": r["runs"], "source": f"E1 recompute n={r['length']} g={a.g}"} for r in rows]
    out.sort(key=lambda r: r["length"])
    with open(a.out, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(out[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(out)
    print(f"wrote {a.out}: {len(out)} points, overhead {overhead} ms from {a.overhead_from} (length {hits[0][0]})")


if __name__ == "__main__":
    main()
