"""
placement_sim.py -- Monte Carlo study of KV-cache backup placement under failures.

QUESTION
    When workers (or whole machines) crash, what share of the interrupted requests
    ALSO lose their backup, so they must be recomputed from scratch?
    And how evenly is the recovery work spread over the surviving workers?

MODEL (deliberately simple, stated so it can be defended in the viva)
    - n_machines machines, each with k workers (one worker = one GPU) -> N = n_machines * k.
    - Each worker serves r requests. Every request has exactly ONE backup on another worker.
    - Workers are numbered machine by machine: worker w lives on machine w // k.

PLACEMENT POLICIES
    any_other       backup on a uniformly random worker other than the serving worker
                    (may be on the same machine).
    least_loaded    backup on the other worker currently holding the fewest backups, ties
                    broken at random. A SIMPLIFIED stand-in for LUMEN's load-aware placement:
                    "load" here = number of backups held, not LUMEN's real load signal.
                    LUMEN also excludes only the serving worker, not its machine.
    fixed_neighbor  backup always on worker (w + 1) mod N, i.e. a ring, DejaVu-style.
                    With this numbering the neighbour is on the same machine for
                    (k - 1) out of every k workers.
    machine_aware   like least_loaded, but candidates must be on a DIFFERENT machine.

FAILURE MODES
    worker   f distinct workers fail, chosen uniformly at random.
    machine  f distinct machines fail, taking down all k workers on each.

METRICS (per trial; we report mean and 95% CI over trials)
    lost_backup_frac    (# interrupted requests whose backup holder also failed)
                        / (# interrupted requests)
    recovery_imbalance  among surviving workers, max rescued requests on one worker
                        divided by the even share (rescued / survivors). 1.0 = perfectly even.

SANITY CHECKS (closed form, used by --check)
    worker failures, any_other:      expected lost = (f - 1) / (N - 1)
    machine failures, any_other:     expected lost = (k - 1 + k * (f - 1)) / (N - 1)
    machine failures, machine_aware: expected lost = k * (f - 1) / (N - k)
    e.g. N = 64, f = 16 worker failures -> 15 / 63 = 0.238, matching LUMEN's 23.8%.

USAGE
    python sim/placement_sim.py --check                 # verify against closed forms
    python sim/placement_sim.py                         # full sweep -> results/sim/*.csv
"""

import argparse
import csv
import math
import os
import random
import statistics
import subprocess
import sys
from datetime import date

POLICIES = ["any_other", "least_loaded", "fixed_neighbor", "machine_aware"]


def place_backups(policy, n_machines, k, r, rng):
    """Return holder[w][i] = worker holding the backup of request i served by worker w."""
    n = n_machines * k
    holder = [[None] * r for _ in range(n)]

    if policy == "any_other":
        for w in range(n):
            for i in range(r):
                h = rng.randrange(n - 1)
                holder[w][i] = h if h < w else h + 1
        return holder

    if policy == "fixed_neighbor":
        for w in range(n):
            for i in range(r):
                holder[w][i] = (w + 1) % n
        return holder

    if policy in ("least_loaded", "machine_aware"):
        load = [0] * n
        order = [(w, i) for w in range(n) for i in range(r)]
        rng.shuffle(order)  # requests arrive in random order
        for w, i in order:
            if policy == "least_loaded":
                cands = [c for c in range(n) if c != w]
            else:
                m = w // k
                cands = [c for c in range(n) if c // k != m]
            best = min(load[c] for c in cands)
            choice = rng.choice([c for c in cands if load[c] == best])
            holder[w][i] = choice
            load[choice] += 1
        return holder

    raise ValueError(f"unknown policy {policy}")


def fail(mode, f, n_machines, k, rng):
    """Return the set of failed worker ids."""
    n = n_machines * k
    if mode == "worker":
        return set(rng.sample(range(n), f))
    if mode == "machine":
        dead = rng.sample(range(n_machines), f)
        return {m * k + j for m in dead for j in range(k)}
    raise ValueError(f"unknown mode {mode}")


def one_trial(policy, mode, f, n_machines, k, r, rng):
    n = n_machines * k
    holder = place_backups(policy, n_machines, k, r, rng)
    failed = fail(mode, f, n_machines, k, rng)

    interrupted = 0
    lost = 0
    rescued_on = [0] * n
    for w in failed:
        for i in range(r):
            interrupted += 1
            h = holder[w][i]
            if h in failed:
                lost += 1
            else:
                rescued_on[h] += 1

    survivors = [w for w in range(n) if w not in failed]
    rescued = interrupted - lost
    if rescued > 0 and survivors:
        even_share = rescued / len(survivors)
        imbalance = max(rescued_on[w] for w in survivors) / even_share
    else:
        imbalance = float("nan")
    return lost / interrupted, imbalance


def mean_ci(xs):
    xs = [x for x in xs if not math.isnan(x)]
    if not xs:
        return float("nan"), float("nan")
    m = statistics.fmean(xs)
    if len(xs) < 2:
        return m, 0.0
    half = 1.96 * statistics.stdev(xs) / math.sqrt(len(xs))
    return m, half


def run(policy, mode, f, n_machines, k, r, trials, seed):
    rng = random.Random(seed)
    lost, imb = [], []
    for _ in range(trials):
        a, b = one_trial(policy, mode, f, n_machines, k, r, rng)
        lost.append(a)
        imb.append(b)
    lm, lh = mean_ci(lost)
    im, ih = mean_ci(imb)
    return lm, lh, im, ih


def expected_lost(policy, mode, f, n_machines, k):
    """Closed-form expectation where one exists (None otherwise)."""
    n = n_machines * k
    if mode == "worker" and policy in ("any_other",):
        return (f - 1) / (n - 1)
    if mode == "machine" and policy == "any_other":
        return (k - 1 + k * (f - 1)) / (n - 1)
    if mode == "machine" and policy == "machine_aware":
        return k * (f - 1) / (n - k)
    if mode == "machine" and policy == "fixed_neighbor":
        # neighbour of the last worker on a failed machine is on the next machine
        # inside a failed machine, k-1 of k neighbours are siblings (always lost);
        # the last worker's neighbour is lost only if the next machine also failed.
        p_next_failed = (f - 1) / (n_machines - 1) if n_machines > 1 else 0.0
        return ((k - 1) + p_next_failed) / k
    return None


def git_hash():
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "--short", "HEAD"], stderr=subprocess.DEVNULL
        ).decode().strip()
    except Exception:
        return "nogit"


def check(trials, seed):
    """Compare simulated means with closed forms. Exit non-zero on a large mismatch."""
    cases = [
        ("any_other", "worker", 16, 32, 2),
        ("least_loaded", "worker", 16, 32, 2),
        ("machine_aware", "worker", 16, 32, 2),
        ("any_other", "machine", 1, 8, 8),
        ("machine_aware", "machine", 1, 8, 8),
        ("any_other", "machine", 2, 8, 8),
        ("machine_aware", "machine", 2, 8, 8),
        ("fixed_neighbor", "machine", 1, 8, 8),
    ]
    ok = True
    print(f"{'policy':15} {'mode':8} {'f':>3} {'N':>4} {'k':>2}  sim_mean   expected")
    for policy, mode, f, nm, k in cases:
        lm, lh, _, _ = run(policy, mode, f, nm, k, r=8, trials=trials, seed=seed)
        exp = expected_lost(policy, mode, f, nm, k)
        note = ""
        if exp is not None:
            # allow 4 CI half-widths + small absolute slack
            if abs(lm - exp) > 4 * lh + 0.01:
                ok = False
                note = "  <-- MISMATCH"
        print(f"{policy:15} {mode:8} {f:>3} {nm*k:>4} {k:>2}  {lm:.4f}   "
              f"{'-' if exp is None else f'{exp:.4f}'}{note}")
    print("CHECK PASSED" if ok else "CHECK FAILED")
    return ok


def sweep(out_dir, trials, seed, r):
    os.makedirs(out_dir, exist_ok=True)
    tag = date.today().isoformat()
    commit = git_hash()
    rows = []

    # Sweep A: fixed cluster size N = 64, vary workers per machine k and failures.
    for k in (2, 4, 8):
        nm = 64 // k
        for mode in ("worker", "machine"):
            if mode == "worker":
                f_values = [1, 2, 4, 8, 16]
            else:
                f_values = [f for f in (1, 2, 3, 4) if f < nm]
            for f in f_values:
                for policy in POLICIES:
                    lm, lh, im, ih = run(policy, mode, f, nm, k, r, trials, seed)
                    rows.append(dict(
                        n_workers=nm * k, workers_per_machine=k, n_machines=nm,
                        failure_mode=mode, failures=f, policy=policy,
                        lost_backup_mean=round(lm, 5), lost_backup_ci95=round(lh, 5),
                        imbalance_mean=round(im, 4), imbalance_ci95=round(ih, 4),
                        expected_lost=(None if expected_lost(policy, mode, f, nm, k) is None
                                       else round(expected_lost(policy, mode, f, nm, k), 5)),
                        requests_per_worker=r, trials=trials, seed=seed, git=commit,
                    ))
                print(f"done k={k} mode={mode}", file=sys.stderr)

    path = os.path.join(out_dir, f"{tag}_placement_sweep.csv")
    with open(path, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    print(f"wrote {path} ({len(rows)} rows)")
    return path


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true", help="verify against closed-form expectations")
    ap.add_argument("--trials", type=int, default=400)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--requests-per-worker", type=int, default=8)
    ap.add_argument("--out", default="results/sim")
    a = ap.parse_args()
    if a.check:
        sys.exit(0 if check(a.trials, a.seed) else 1)
    sweep(a.out, a.trials, a.seed, a.requests_per_worker)


if __name__ == "__main__":
    main()
