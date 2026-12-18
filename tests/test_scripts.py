import json
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
S = ROOT / "skills" / "peerscope" / "scripts"


def run(*args):
    return subprocess.run([sys.executable, *map(str, args)], capture_output=True, text=True)


def init(tmp, *extra, stage="2", date="20261005"):
    r = run(S / "init_workspace.py", tmp / "ws", "--stage", stage, "--name", "demo", "--date", date, *extra)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def test_init_is_idempotent_and_keeps_premise(tmp_path):
    init(tmp_path)
    st = tmp_path / "ws" / "state.json"
    s = json.loads(st.read_text())
    s["premise"].update(confirmed=True, confirmed_by="user")
    st.write_text(json.dumps(s))
    out = init(tmp_path, stage="3", date="20261006")
    assert out["resumed"] and out["previous_rounds"] == ["20261005-s2"]
    assert json.loads(st.read_text())["premise"]["confirmed_by"] == "user"


def test_resume_quick_round_keeps_tier_without_seeding_templates(tmp_path):
    init(tmp_path, "--tier", "quick")
    out = init(tmp_path)
    rd = tmp_path / "ws" / "rounds" / "20261005-s2"
    assert sorted(p.name for p in rd.iterdir() if p.is_file()) == ["00-README.md"]
    assert out["tier"] == "quick"
    state = json.loads((tmp_path / "ws" / "state.json").read_text())
    assert state["tiers"]["20261005-s2"] == "quick"


def test_resume_deep_round_keeps_path_specific_tier(tmp_path):
    init(tmp_path, "--tier", "deep")
    assert init(tmp_path)["tier"] == "deep"


def test_explicit_tier_overrides_saved_tier_but_new_round_defaults(tmp_path):
    init(tmp_path, "--tier", "quick")
    assert init(tmp_path, "--tier", "deep")["tier"] == "deep"
    rd = tmp_path / "ws" / "rounds" / "20261005-s2"
    assert (rd / "03-catchup-ledger.md").exists()
    assert init(tmp_path, date="20261006")["tier"] == "standard"


def test_stage0_has_no_ledger(tmp_path):
    init(tmp_path, stage="0")
    assert not (tmp_path / "ws" / "rounds" / "20261005-s0" / "03-catchup-ledger.md").exists()


def test_ledger_only_for_deep_tier(tmp_path):
    init(tmp_path, stage="1")
    assert not (tmp_path / "ws" / "rounds" / "20261005-s1" / "03-catchup-ledger.md").exists()
    r = run(S / "init_workspace.py", tmp_path / "deep", "--stage", "1", "--name", "d", "--date", "20261005", "--tier", "deep")
    assert r.returncode == 0
    assert (tmp_path / "deep" / "rounds" / "20261005-s1" / "03-catchup-ledger.md").exists()


def test_plan_init_has_no_empty_templates(tmp_path):
    init(tmp_path, "--plan")
    rd = tmp_path / "ws" / "rounds" / "20261005-s2"
    assert sorted(p.name for p in rd.iterdir() if p.is_file()) == ["00-README.md"]


def test_growth_round_keeps_main_stage(tmp_path):
    init(tmp_path)
    init(tmp_path, stage="G", date="20261007")
    st = json.loads((tmp_path / "ws" / "state.json").read_text())
    assert st["stage"] == 2 and "20261007-sG" in st["rounds"]
    assert (tmp_path / "ws" / "rounds" / "20261007-sG" / "04-growth.md").exists()


def test_scan_claims_lists_strong_claims_and_never_fails(tmp_path):
    rd = tmp_path / "r"
    rd.mkdir()
    (rd / "01-x.md").write_text("# t\n- 我们比竞品更快 2 倍 [E1]\n- 普通描述\n- 用户更喜欢我们\n- 不能说领先\n- 所以没有对任何一家下“优势”的判定\n- 相差超过 7 天的有 3 条\n")
    r = run(S / "scan_claims.py", rd)
    assert r.returncode == 0
    assert "01-x.md:2" in r.stdout and "01-x.md:4" in r.stdout
    assert "01-x.md:3" not in r.stdout and "01-x.md:6" not in r.stdout and "01-x.md:7" not in r.stdout


def test_bench_summary_ratio(tmp_path):
    for p, mean in (("a", 10), ("b", 20)):
        d = tmp_path / p
        d.mkdir()
        for r in (1, 2, 3):
            (d / f"{r}.json").write_text(json.dumps({"product": p, "version": "1", "scenario": "e2e", "load": "1KB",
                                                    "concurrency": 4, "round": r, "samples_ms": [mean] * 50}))
    out = run(S / "bench_summary.py", tmp_path, "--baseline", "a").stdout
    assert "| b | 1 | 150 | 20.00" in out and "2.00x" in out


def test_snapshot_deltas():
    sys.path.insert(0, str(S))
    import adoption_stats as a
    prev = [{"metric": "stars", "window": "all-time", "value": 100, "fetched_at": "2026-10-01T00:00:00+00:00"}]
    cur = [{"metric": "stars", "window": "all-time", "value": 160, "fetched_at": "2026-10-04T00:00:00+00:00"},
           {"metric": "pushed_at", "window": "-", "value": "x", "fetched_at": "2026-10-04T00:00:00+00:00"}]
    out = {r["metric"]: r["value"] for r in a.snapshot_deltas(prev, cur)}
    assert out == {"stars_delta": 60, "stars_per_day": 20.0}


def test_retry_recovers_from_transient_errors():
    sys.path.insert(0, str(S))
    import adoption_stats as a
    calls = {"n": 0}

    def flaky():
        calls["n"] += 1
        if calls["n"] < 3:
            raise RuntimeError("EOF")
        return "ok"

    assert a.retry(flaky, attempts=3, base_delay=0) == "ok" and calls["n"] == 3


def test_build_report(tmp_path):
    init(tmp_path)
    rd = tmp_path / "ws" / "rounds" / "20261005-s2"
    (rd / "00-README.md").write_text("# demo\n- 导入：持平 [E4]\n")
    (rd / "media").mkdir()
    (rd / "media" / "a.png").write_bytes(b"\x89PNG")
    (rd / "report.json").write_text(json.dumps({"samples": [{"id": "s1", "title": "t", "tags": ["x"],
        "input": {"src": "media/a.png", "res": "1x1"},
        "variants": [{"name": "我方", "src": "media/a.png"}, {"name": "B", "src": "media/nope.png"}]}]}, ensure_ascii=False))
    out = json.loads(run(S / "build_report.py", rd, "--copy-media").stdout)
    assert out["missing_media"] == ["media/nope.png"]
    page = (rd / "report.html").read_text()
    assert 'id="cmp"' in page and "report_assets/s1/a.png" in page
    assert '<span class="v v-tie">持平</span>' in page and '<span class="ev ev-E4">E4</span>' in page


def test_hn_voc_flatten_and_usage():
    sys.path.insert(0, str(S))
    import hn_voc
    tree = {"children": [{"id": 1, "author": "a", "text": "<p>Hello &amp; bye</p>", "children": [{"id": 2, "author": "b", "text": "", "children": []}]}]}
    assert list(hn_voc.flatten(tree)) == [(1, 0, "a", "Hello & bye")]
    assert hn_voc.item_url(40662121) == "https://news.ycombinator.com/item?id=40662121"
    assert run(S / "hn_voc.py").returncode == 2


def test_check_report_flags_unforwardable_and_unbacked_absence(tmp_path):
    bad = tmp_path / "bad.md"
    bad.write_text(
        "明细数据随工作区存档。\n"
        "依据：config.rs#L33；HN 48644899。\n"
        "路径 /Users/x/peerscope/a.md\n"
        "[src](https://github.com/o/r/blob/main/src/a.rs#L3)\n"
        "两家都没有 dry-run（读过源码）。\n"
        "| 能力 | 查过没有（只看了官方说明） |\n"
        "边界见 `docs/gateway/budget.md`；依据 README#L57；更正：ECC 也拦，正文已改。\n"
        "| 口碑 | HN 搜索 | D1 |\n"
        "#### P2 以后再定（skip-proposed）\n"
        "| 可嵌入库 | 有 | 查过没有 |\n"
    )
    r = run(S / "check_report.py", bad)
    assert r.returncode == 1
    for want in ("指向读者拿不到", "源码引用没有链接", "HN 编号", "本机路径", "没固定到 commit", "absence",
                 "只看 README", "仓库内路径", "流程术语", "证据等级代号", "没写查了哪里"):
        assert want in r.stdout, want


def test_check_report_accepts_linked_and_backed_text(tmp_path):
    good = tmp_path / "good.md"
    good.write_text(
        "见 01-competitor-research.md 第二部分。\n"
        "[config.rs#L33](https://github.com/o/r/blob/0123abc/src/config.rs#L33)；"
        "[HN 48644899](https://news.ycombinator.com/item?id=48644899)。\n"
        "拦截 `cat ~/.ssh/id_rsa`（同机实测）。\n"
        "两家都没有 dry-run（查过两家 install 子命令源码，搜 `dry`）。\n"
        "```\n/tmp/x\n```\n"
    )
    r = run(S / "check_report.py", good)
    assert r.returncode == 0, r.stdout
