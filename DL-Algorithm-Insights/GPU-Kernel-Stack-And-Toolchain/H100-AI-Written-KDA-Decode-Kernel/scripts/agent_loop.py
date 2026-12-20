"""Writer loop: a clean model session writes the KDA decode kernel; the H100 harness judges every round.

  python3 scripts/agent_loop.py --stage 1   from scratch: contract + reference + hardware, no existing KDA kernel
  python3 scripts/agent_loop.py --stage 2   same, plus the fla engineer kernel as the starting point

Each round: model -> stageN/rXX.py -> VM (flock'd GPU) -> rXX.json -> feedback. State in stageN/state.json,
conversation in stageN/messages.json; a file STOP in the output folder ends the loop before the next round.
Stops at SOL score >= 0.95, after 3 rounds without a 1% gain once a passing kernel exists, or after 10 rounds.

Environment: KDA_SSH (user@host of the VM prepared by scripts/vm_up.sh), KDA_SSH_PORT (default 22),
KDA_LLM_MODEL plus the variables of scripts/llm_client.py, KDA_OUT (output folder, default ./kda_run),
KDA_FLA_SOURCE (fla's fused_recurrent.py for stage 2, default the copy in this run's results/).
"""
import argparse
import ast
import json
import os
import re
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import llm_client  # noqa: E402

CHAPTER = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TASK = os.path.join(CHAPTER, "runs", "2026-12-19_kda_decode_h100")
HERE = os.path.abspath(os.environ.get("KDA_OUT", "kda_run"))
EFFORT = "high"
MAX_ROUNDS, PATIENCE, SOL_STOP = 10, 3, 0.95
SYSTEM = ("You are an expert GPU kernel engineer who writes Triton kernels for NVIDIA Hopper GPUs. "
          "Follow the task contract exactly. Reply with one complete Python file in one ```python block, "
          "then at most five lines on what you changed and why.")


def env(name):
    v = os.environ.get(name)
    if not v:
        raise SystemExit(f"set the environment variable {name}")
    return v


def log(stage_dir, msg):
    line = f"{time.strftime('%H:%M:%S')} {msg}"
    print(line, flush=True)
    with open(os.path.join(stage_dir, "loop.log"), "a", encoding="utf-8") as f:
        f.write(line + "\n")


def retry(fn, tries=3, wait=20):
    for i in range(tries):
        try:
            return fn()
        except Exception:
            if i == tries - 1:
                raise
            time.sleep(wait)


def ssh(cmd, timeout=1200):
    base = ["ssh", "-n", "-p", os.environ.get("KDA_SSH_PORT", "22"), "-o", "BatchMode=yes", "-o", "ConnectTimeout=20",
            "-o", "ServerAliveInterval=30", env("KDA_SSH")]
    r = subprocess.run(base + [cmd], capture_output=True, text=True, timeout=timeout, encoding="utf-8", errors="replace")
    return r.returncode, (r.stdout + r.stderr).strip()


def scp(src, dst):
    subprocess.run(["scp", "-q", "-P", os.environ.get("KDA_SSH_PORT", "22"), "-o", "BatchMode=yes", src, dst], check=True, timeout=300)


def contract():
    src = open(os.path.join(TASK, "vm", "kda_task.py"), encoding="utf-8").read()
    fn = next(n for n in ast.parse(src).body if isinstance(n, ast.FunctionDef) and n.name == "reference")
    ref = "import torch\n\nK = 128\nSCALE = K ** -0.5\nLOWER_BOUND = -5.0\n\n\n" + ast.get_source_segment(src, fn)
    text = open(os.path.join(TASK, "prompts", "task_contract.md"), encoding="utf-8").read()
    return text.replace("{REFERENCE}", ref.rstrip())


def first_message(stage):
    msg = contract()
    if stage == 2:
        fla_path = os.environ.get("KDA_FLA_SOURCE", os.path.join(TASK, "results", "fla_fused_recurrent.py"))
        fla = open(fla_path, encoding="utf-8").read()
        msg += ("\n\n## Starting point\n\nBelow is the existing engineer-written implementation that sets the tolerance and the "
                "baseline time (fla `fused_recurrent_kda_fwd`, commit c93edc2, called with use_qk_l2norm_in_kernel=True, "
                "use_gate_in_kernel=True, lower_bound=-5, use_beta_sigmoid_in_kernel=True, inplace_final_state=True, BV=16, "
                "num_warps=1, num_stages=3 on Hopper). It passes the checks. Make it faster. Your file must be self-contained: "
                "no fla imports; copy and adapt what you need.\n\n```python\n" + fla + "\n```\n")
    return msg + "\n\nWrite version 1."


def extract_code(text):
    blocks = re.findall(r"```(?:python|py)?[ \t]*\r?\n(.*?)```", text, re.S)
    with_fn = [b for b in blocks if "def kda_decode" in b]
    return (with_fn or blocks or [None])[-1]


def feedback(n, res, code_found, best):
    if not code_found:
        return f"Round {n}: no ```python block containing `def kda_decode` was found in your answer. Send one complete file."
    st = res.get("status")
    g = res.get("gates", {})
    lines = [f"Round {n} result: {st}"]
    if st == "FAIL_C1_STATIC":
        lines += ["Rule violations:"] + g["C1_static"]["violations"]
    elif st in ("FAIL_IMPORT", "FAIL_RUNTIME", "HARNESS_ERROR"):
        lines += ["Error (tail):", str(res.get("error", ""))[-2500:]]
    elif st == "FAIL_C2_C3_C5_CORRECTNESS":
        c = g["C2_C3_C5_cases"]
        lines += [f"{len(c['failures'])} of {c['n_cases']} input sets failed (showing up to 12; case: metric > tolerance):"] + c["failures"]
        lines.append(f"Worst errors over all sets: {json.dumps(c['worst'])}")
    elif st == "FAIL_C7_STATELESS":
        lines += ["Second call on the same buffers with new contents gave a wrong result:"] + g["C7_stateless"]["detail"][:5]
    elif st == "FAIL_C4_NOOP":
        lines.append(f"With your Triton kernels replaced by no-ops the call still produced results: {json.dumps(g['C4_noop'])}")
    elif st == "FAIL_C6_TIMED_PATH":
        lines.append(f"Results during the timed calls were wrong or calls launched no kernel: {json.dumps(g['C6_timed_path'])}")
    elif st == "FAIL_TIMING_WINDOW":
        lines.append(f"Work outside the default stream or unexpected kernels: {json.dumps(g['timing_window'])}")
    m = res.get("metrics") or {}
    if m.get("t_us"):
        lines.append(f"Time {m['t_us']} us (median of 50 cold-L2 calls); engineer baseline {m['baseline_t_us']} us; "
                     f"speedup {m.get('speedup_vs_baseline')}; {m.get('achieved_GBps')} GB/s = {m.get('pct_of_3.9TBps')}% of 3.9 TB/s; "
                     f"SOL score {m.get('sol_score')} (0.5 = baseline, 1 = the {m['t_sol_us']} us bound).")
    tp = res.get("timing_profiler")
    if tp:
        lines.append(f"Kernels per call {tp['kernels_per_call']}; registers/thread {tp['registers_per_thread']}; grid {tp['grids']}.")
    if best:
        lines.append(f"Best passing so far: round {best['round']}, {best['t_us']} us, SOL score {best['sol']}.")
    lines.append("Write the next version: one complete file in one ```python block.")
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", type=int, choices=[1, 2], required=True)
    a = ap.parse_args()
    model, target = env("KDA_LLM_MODEL"), env("KDA_SSH")
    sdir = os.path.join(HERE, f"stage{a.stage}")
    os.makedirs(sdir, exist_ok=True)
    sp, mp = os.path.join(sdir, "state.json"), os.path.join(sdir, "messages.json")
    state = json.load(open(sp)) if os.path.exists(sp) else {"stage": a.stage, "model": model, "effort": EFFORT, "round": 0,
                                                            "best": None, "no_gain": 0, "rounds": [], "stop_reason": None}
    messages = json.load(open(mp, encoding="utf-8")) if os.path.exists(mp) else [{"role": "user", "content": first_message(a.stage)}]
    while state["round"] < MAX_ROUNDS and not state["stop_reason"]:
        if os.path.exists(os.path.join(HERE, "STOP")):
            state["stop_reason"] = "STOP file"
            break
        n = state["round"] + 1
        tag = f"s{a.stage}_r{n:02d}"
        log(sdir, f"{tag} calling {model} effort={EFFORT}")
        try:
            r = retry(lambda: llm_client.call(model, SYSTEM, messages, effort=EFFORT, max_output_tokens=64000))
        except Exception as e:
            log(sdir, f"{tag} model call failed: {e}")
            state["stop_reason"] = f"model call failed in round {n}"
            break
        open(os.path.join(sdir, f"r{n:02d}.response.md"), "w", encoding="utf-8").write(r["text"])
        code = extract_code(r["text"])
        res = {"status": "NO_CODE"}
        if code:
            cpath = os.path.join(sdir, f"r{n:02d}.py")
            open(cpath, "w", encoding="utf-8", newline="\n").write(code)
            try:
                retry(lambda: scp(cpath, f"{target}:/mnt/kda/cands/{tag}.py"))
                rc, out = ssh(f"flock /mnt/kda/gpu.lock bash /mnt/kda/run_vm.sh eval cands/{tag}.py {tag}")
                retry(lambda: scp(f"{target}:/mnt/kda/results/{tag}.json", os.path.join(sdir, f"r{n:02d}.json")))
                res = json.load(open(os.path.join(sdir, f"r{n:02d}.json")))
            except Exception as e:
                res = {"status": "HARNESS_ERROR", "error": f"{e} | {locals().get('out', '')[-1500:]}"}
        m = res.get("metrics") or {}
        passed = res.get("status") == "PASS"
        if passed and (not state["best"] or m["t_us"] < state["best"]["t_us"] * 0.99):
            state["best"] = {"round": n, "file": f"r{n:02d}.py", "t_us": m["t_us"], "sol": m.get("sol_score"),
                             "speedup": m.get("speedup_vs_baseline")}
            state["no_gain"] = 0
        elif state["best"]:
            state["no_gain"] += 1
        state["rounds"].append({"round": n, "status": res.get("status"), "t_us": m.get("t_us"), "sol": m.get("sol_score"),
                                "speedup": m.get("speedup_vs_baseline"), "model_seconds": r["seconds"], "usage": r["usage"],
                                "model": r["model"], "eval_seconds": res.get("eval_seconds")})
        state["round"] = n
        log(sdir, f"{tag} {res.get('status')} t={m.get('t_us')} sol={m.get('sol_score')} model={r['seconds']}s best={state['best']}")
        if state["best"] and (state["best"]["sol"] or 0) >= SOL_STOP:
            state["stop_reason"] = f"SOL score >= {SOL_STOP}"
        elif state["no_gain"] >= PATIENCE:
            state["stop_reason"] = f"{PATIENCE} rounds without a 1% gain"
        messages += [{"role": "assistant", "content": r["text"]},
                     {"role": "user", "content": feedback(n, res, bool(code), state["best"])}]
        json.dump(messages, open(mp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        json.dump(state, open(sp, "w"), indent=1)
    state["stop_reason"] = state["stop_reason"] or f"{MAX_ROUNDS} rounds"
    json.dump(state, open(sp, "w"), indent=1)
    log(sdir, f"STAGE{a.stage}_DONE stop={state['stop_reason']} best={state['best']}")


if __name__ == "__main__":
    main()
