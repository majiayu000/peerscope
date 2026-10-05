import json
import pathlib
import random
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
S = ROOT / "skills" / "peerscope" / "scripts"


def run(*args):
    return subprocess.run([sys.executable, *map(str, args)], capture_output=True, text=True)


def make_round(tmp, stage=2, confirmed=True, peers=10):
    r = run(S / "init_workspace.py", tmp / "ws", "--stage", stage, "--name", "demo", "--date", "20261005")
    assert r.returncode == 0, r.stderr
    st = tmp / "ws" / "state.json"
    s = json.loads(st.read_text())
    s["premise"]["confirmed"] = confirmed
    s["premise"]["confirmed_by"] = "user" if confirmed else ""
    s["peers"] = [f"p{i}" for i in range(peers)]
    st.write_text(json.dumps(s))
    rd = tmp / "ws" / "rounds" / f"20261005-s{stage}"
    (rd / "00-README.md").write_text("# demo\n覆盖率：候选 10 个\n没做到：无\n")
    (rd / "02-my-plan.md").write_text("# p\nplan\nmore\n")
    (rd / "01-competitor-research.md").write_text("# r\n## 关键事实核验\n- 导入：持平 [E4]\n- 安装：缺口 [E2]\n")
    (rd / "03-catchup-ledger.md").write_text(
        "# l\n| ID | a |\n|---|---|\n| G01 | 导入 | 部分 | X 支持 | 做 | 能导入 mp4 | - | must-match | M | P0 | todo |\n")
    return rd


def test_init_is_idempotent(tmp_path):
    make_round(tmp_path)
    r = run(S / "init_workspace.py", tmp_path / "ws", "--stage", 3, "--name", "demo", "--date", "20261006")
    out = json.loads(r.stdout)
    assert out["resumed"] and out["previous_rounds"] == ["20261005-s2"]
    assert json.loads((tmp_path / "ws" / "state.json").read_text())["premise"]["confirmed"] is True


def test_clean_round_passes(tmp_path):
    rd = make_round(tmp_path)
    r = run(S / "check_round.py", rd)
    assert r.returncode == 0, r.stdout


def test_unconfirmed_premise_fails(tmp_path):
    rd = make_round(tmp_path, confirmed=False)
    assert "前提卡未经用户确认" in run(S / "check_round.py", rd).stdout


def test_weak_lead_claim_fails(tmp_path):
    rd = make_round(tmp_path)
    (rd / "01-competitor-research.md").write_text("# r\n## 关键事实核验\n- 功能 A：我方优势 [E2]\n- x\n")
    out = run(S / "check_round.py", rd).stdout
    assert "needs E4+" in out


def test_negated_lead_claim_ok(tmp_path):
    rd = make_round(tmp_path)
    (rd / "01-competitor-research.md").write_text("# r\n## 关键事实核验\n- 不能说领先，不可验证 [E2]\n- x\n")
    assert run(S / "check_round.py", rd).returncode == 0


def test_perf_claim_needs_raw(tmp_path):
    rd = make_round(tmp_path)
    (rd / "01-competitor-research.md").write_text("# r\n## 关键事实核验\n- p99 延迟更快 2x [E5]\n- x\n")
    assert "no data" in run(S / "check_round.py", rd).stdout
    raw = rd / "eval" / "perf" / "raw" / "a"
    raw.mkdir(parents=True)
    (raw / "x.json").write_text(json.dumps({"product": "a", "scenario": "s", "load": 1, "concurrency": 1, "round": 1, "samples_ms": [1, 2]}))
    (rd / "eval" / "perf" / "PROTOCOL.md").write_text("状态：用户已确认\n## 胜出标准\n改善门槛 10%\n不能退步：错误率\n误差：区间重叠判持平\n")
    assert run(S / "check_round.py", rd).returncode == 0


def test_small_quality_eval_must_be_pilot(tmp_path):
    rd = make_round(tmp_path)
    q = rd / "eval" / "quality"
    q.mkdir(parents=True)
    (q / "PROTOCOL.md").write_text("x")
    (q / "all_metrics.csv").write_text("id,m\n" + "".join(f"{i},1\n" for i in range(5)))
    assert "pilot" in run(S / "check_round.py", rd).stdout
    (rd / "00-README.md").write_text("# demo\n覆盖率：候选 10 个（pilot）\n没做到：无\n")
    assert run(S / "check_round.py", rd).returncode == 0


def test_bench_summary_ratio(tmp_path):
    for p, mean in (("a", 10), ("b", 20)):
        d = tmp_path / p
        d.mkdir()
        for r in (1, 2, 3):
            (d / f"{r}.json").write_text(json.dumps({"product": p, "version": "1", "scenario": "e2e", "load": "1KB",
                                                    "concurrency": 4, "round": r, "samples_ms": [mean] * 50}))
    out = run(S / "bench_summary.py", tmp_path, "--baseline", "a").stdout
    assert "| b | 1 | 150 | 20.00" in out and "2.00x" in out


def test_ledger_requires_parity(tmp_path):
    rd = make_round(tmp_path)
    (rd / "03-catchup-ledger.md").write_text(
        "# l\nintro\n| G01 | 导入 | 部分 | X 支持 | 做 | 能导入 mp4 | - |  | M | P0 | todo |\n")
    assert "parity must be one of" in run(S / "check_round.py", rd).stdout


def test_old_9col_ledger_rejected(tmp_path):
    rd = make_round(tmp_path)
    (rd / "03-catchup-ledger.md").write_text("# l\nintro\n| G01 | a | b | c | d | e | - | P0 | todo |\n")
    assert "<11" in run(S / "check_round.py", rd).stdout


def test_popularity_claim_needs_d2(tmp_path):
    rd = make_round(tmp_path)
    (rd / "01-competitor-research.md").write_text("# r\n## 关键事实核验\n- 竞品 A 更受欢迎 [E2]\n- x\n")
    assert "needs [D2]+" in run(S / "check_round.py", rd).stdout
    (rd / "01-competitor-research.md").write_text("# r\n## 关键事实核验\n- 竞品 A 更受欢迎 [D2]\n- x\n")
    assert run(S / "check_round.py", rd).returncode == 0


def test_growth_round(tmp_path):
    make_round(tmp_path)
    r = run(S / "init_workspace.py", tmp_path / "ws", "--stage", "G", "--name", "demo", "--date", "20261007")
    assert r.returncode == 0, r.stderr
    st = json.loads((tmp_path / "ws" / "state.json").read_text())
    assert st["stage"] == 2 and "20261007-sG" in st["rounds"]
    rd = tmp_path / "ws" / "rounds" / "20261007-sG"
    assert (rd / "04-growth.md").exists() and not (rd / "03-catchup-ledger.md").exists()
    (rd / "00-README.md").write_text("# g\n覆盖率：候选 10 个\n没做到：无\n")
    assert run(S / "check_round.py", rd).returncode == 0, run(S / "check_round.py", rd).stdout


def test_snapshot_deltas():
    sys.path.insert(0, str(S))
    import adoption_stats as a
    prev = [{"metric": "stars", "window": "all-time", "value": 100, "fetched_at": "2026-10-01T00:00:00+00:00"}]
    cur = [{"metric": "stars", "window": "all-time", "value": 160, "fetched_at": "2026-10-04T00:00:00+00:00"},
           {"metric": "pushed_at", "window": "-", "value": "x", "fetched_at": "2026-10-04T00:00:00+00:00"}]
    out = {r["metric"]: r["value"] for r in a.snapshot_deltas(prev, cur)}
    assert out == {"stars_delta": 60, "stars_per_day": 20.0}


def test_build_report(tmp_path):
    rd = make_round(tmp_path)
    (rd / "media").mkdir()
    (rd / "media" / "a.png").write_bytes(b"\x89PNG")
    (rd / "report.json").write_text(json.dumps({"samples": [{"id": "s1", "title": "t", "tags": ["x"],
        "input": {"src": "media/a.png", "res": "1x1"},
        "variants": [{"name": "我方", "src": "media/a.png"}, {"name": "B", "src": "media/nope.png"}]}]}, ensure_ascii=False))
    r = run(S / "build_report.py", rd, "--copy-media")
    out = json.loads(r.stdout)
    assert out["missing_media"] == ["media/nope.png"]
    page = (rd / "report.html").read_text()
    assert 'id="cmp"' in page and "report_assets/s1/a.png" in page
    assert '<span class="v v-tie">持平</span>' in page and '<span class="ev ev-E4">E4</span>' in page


def test_plan_round(tmp_path):
    rd = make_round(tmp_path, confirmed=False)
    for f in ("01-competitor-research.md", "02-my-plan.md", "03-catchup-ledger.md"):
        (rd / f).unlink()
    (rd / "00-README.md").write_text("# plan\n覆盖率：候选 12 个\n待确认：Q1 基线仓库\n没做到：未实测\n## 关键事实核验\n")
    assert run(S / "check_round.py", rd).returncode == 1
    r = run(S / "check_round.py", rd, "--plan")
    assert r.returncode == 0, r.stdout
    assert "premise not confirmed" in r.stdout


def test_method_lines_not_verdicts(tmp_path):
    rd = make_round(tmp_path)
    (rd / "01-competitor-research.md").write_text("# r\n## 关键事实核验\n- 判定规则：差距 ≥10% 且区间不重叠才算优势\n- 判定 `优势/持平/缺口/不可验证`\n- x\n")
    assert run(S / "check_round.py", rd).returncode == 0


def test_assumed_premise_needs_disclosure(tmp_path):
    rd = make_round(tmp_path)
    st = tmp_path / "ws" / "state.json"
    s = json.loads(st.read_text())
    s["premise"]["confirmed_by"] = "assumed"
    st.write_text(json.dumps(s))
    assert "premise was assumed" in run(S / "check_round.py", rd).stdout
    (rd / "00-README.md").write_text("# demo\n本轮结论建立在以下假设上\n覆盖率：候选 10 个\n没做到：无\n")
    assert run(S / "check_round.py", rd).returncode == 0


def test_stage0_has_no_ledger(tmp_path):
    run(S / "init_workspace.py", tmp_path / "ws", "--stage", "0", "--name", "d", "--date", "20261005")
    assert not (tmp_path / "ws" / "rounds" / "20261005-s0" / "03-catchup-ledger.md").exists()


def test_keyword_does_not_bypass_evidence(tmp_path):
    # regression: "口径" anywhere used to skip the evidence check
    rd = make_round(tmp_path)
    (rd / "01-competitor-research.md").write_text("# r\n## 关键事实核验\n- 按统一口径，我们比竞品更快 2 倍 [E1]\n- x\n")
    out = run(S / "check_round.py", rd).stdout
    assert "needs E4+" in out or "needs [E5]" in out
    (rd / "01-competitor-research.md").write_text("# r\n## 关键事实核验\n- 判定规则：我们比竞品更快 2 倍就算优势 [E1]\n- x\n")
    assert run(S / "check_round.py", rd).returncode == 1


def test_assumed_unconfirmed_disclosed_passes(tmp_path):
    # regression: honest confirmed=false + confirmed_by=assumed + disclosure was rejected
    rd = make_round(tmp_path, confirmed=False)
    st = tmp_path / "ws" / "state.json"
    s = json.loads(st.read_text())
    s["premise"]["confirmed_by"] = "assumed"
    st.write_text(json.dumps(s))
    (rd / "00-README.md").write_text("# demo\n本轮结论建立在以下假设上\n覆盖率：候选 10 个\n没做到：无\n")
    r = run(S / "check_round.py", rd)
    assert r.returncode == 0, r.stdout


def test_self_confirmed_without_user_rejected(tmp_path):
    rd = make_round(tmp_path)
    st = tmp_path / "ws" / "state.json"
    s = json.loads(st.read_text())
    s["premise"]["confirmed_by"] = ""
    st.write_text(json.dumps(s))
    assert "confirmed_by is not 'user'" in run(S / "check_round.py", rd).stdout


def test_plan_init_has_no_empty_templates(tmp_path):
    run(S / "init_workspace.py", tmp_path / "ws", "--stage", "2", "--name", "d", "--date", "20261005", "--plan")
    rd = tmp_path / "ws" / "rounds" / "20261005-s2"
    assert sorted(p.name for p in rd.iterdir() if p.is_file()) == ["00-README.md"]


def test_ledger_only_for_deep_tier(tmp_path):
    run(S / "init_workspace.py", tmp_path / "a", "--stage", "1", "--name", "d", "--date", "20261005")
    assert not (tmp_path / "a" / "rounds" / "20261005-s1" / "03-catchup-ledger.md").exists()
    run(S / "init_workspace.py", tmp_path / "b", "--stage", "1", "--name", "d", "--date", "20261005", "--tier", "deep")
    assert (tmp_path / "b" / "rounds" / "20261005-s1" / "03-catchup-ledger.md").exists()


def test_fact_check_table_required(tmp_path):
    rd = make_round(tmp_path)
    (rd / "01-competitor-research.md").write_text("# r\n- 导入：持平 [E4]\n- x\n")
    assert "关键事实核验" in run(S / "check_round.py", rd).stdout


def test_plan_md_is_scanned(tmp_path):
    rd = make_round(tmp_path)
    (rd / "02-my-plan.md").write_text("# p\n- 我们比竞品更快 3 倍 [E1]\n- x\n")
    assert "02-my-plan.md:2" in run(S / "check_round.py", rd).stdout


def test_perf_protocol_needs_win_criteria(tmp_path):
    rd = make_round(tmp_path)
    (rd / "eval" / "perf").mkdir(parents=True)
    (rd / "eval" / "perf" / "PROTOCOL.md").write_text("# p\n只有场景\n")
    out = run(S / "check_round.py", rd).stdout
    assert "胜出标准" in out and "不能退步" in out and "误差处理" in out


def test_plan_round_needs_fact_check(tmp_path):
    rd = make_round(tmp_path, confirmed=False)
    for f in ("01-competitor-research.md", "02-my-plan.md", "03-catchup-ledger.md"):
        (rd / f).unlink()
    (rd / "00-README.md").write_text("# plan\n覆盖率：候选 12 个\n待确认：Q1\n没做到：未实测\n")
    assert "关键事实核验" in run(S / "check_round.py", rd, "--plan").stdout
    (rd / "00-README.md").write_text("# plan\n覆盖率：候选 12 个\n待确认：Q1\n没做到：未实测\n## 关键事实核验\n")
    assert run(S / "check_round.py", rd, "--plan").returncode == 0
