from models import CheckResult, Flag
from scorer import score_checks

W = {"trading": .25, "liquidity": .25, "contract": .2, "holders": .15, "deployer": .1, "socials": .05}


def chk(key, risk=None, status="ok", flags=()):
    return CheckResult(label=key, status=status, risk=risk if status == "ok" else None, weight=W[key],
                       summary="s", flags=list(flags))


def all_ok(risk):
    return {k: chk(k, risk) for k in W}


def test_all_failed_is_unknown_not_gas():
    s = score_checks({k: chk(k, status="error") for k in W})
    assert s.verdict == "unknown" and s.score is None and s.confidence == 0


def test_failed_checks_excluded_not_zero():
    checks = all_ok(80)
    checks["trading"] = chk("trading", status="error")
    checks["liquidity"] = chk("liquidity", status="unavailable")
    s = score_checks(checks)
    assert s.confidence == 0.5
    assert s.score == 80 and s.verdict == "ass"  # if they were 0 the score would be 40


def test_confidence_below_half_unknown():
    checks = {k: chk(k, status="error") for k in W}
    checks["trading"] = chk("trading", 0)
    checks["deployer"] = chk("deployer", 0)
    s = score_checks(checks)
    assert s.confidence == 0.35 and s.verdict == "unknown" and s.score is None


def test_critical_overrides_to_ass_with_floor():
    crit = Flag(severity="critical", check="trading", message="honeypot")
    checks = all_ok(0)
    checks["trading"] = chk("trading", 0, flags=[crit])
    s = score_checks(checks)
    assert s.verdict == "ass" and s.score == 80
    assert s.flags[0].severity == "critical" and "honeypot" in s.summary


def test_critical_even_with_low_confidence():
    crit = Flag(severity="critical", check="contract", message="freeze")
    checks = {k: chk(k, status="error") for k in W}
    checks["contract"] = chk("contract", 10, flags=[crit])
    s = score_checks(checks)
    assert s.verdict == "ass" and s.score >= 80


def test_thresholds():
    assert score_checks(all_ok(29)).verdict == "gas"
    assert score_checks(all_ok(30)).verdict == "caution"
    assert score_checks(all_ok(59)).verdict == "caution"
    assert score_checks(all_ok(60)).verdict == "ass"


def test_weighted_average_and_flag_order():
    checks = all_ok(0)
    checks["liquidity"] = chk("liquidity", 100, flags=[Flag(severity="info", check="liquidity", message="i")])
    checks["trading"] = chk("trading", 0, flags=[Flag(severity="warning", check="trading", message="w")])
    s = score_checks(checks)
    assert s.score == 30 and s.confidence == 1.0  # weighted average is 25; the warning floor lifts it to 30
    assert score_checks({**all_ok(0), "liquidity": checks["liquidity"]}).score == 25
    assert [f.severity for f in s.flags] == ["warning", "info"]


# ---------------------------------------------------------------- floors and summary
def warn(check="liquidity", msg="w", **kw):
    return Flag(severity="warning", check=check, message=msg, **kw)


def with_flags(risk, flags_by_check):
    checks = all_ok(risk)
    for k, fl in flags_by_check.items():
        checks[k] = chk(k, risk, flags=fl)
    return checks


def test_single_warning_floors_to_caution():
    s = score_checks(with_flags(0, {"liquidity": [warn(msg="Very thin liquidity ($9.5K)")]}))
    assert s.verdict == "caution" and s.score == 30


def test_two_warnings_floor_45_and_no_liquidity_alone_45():
    s = score_checks(with_flags(0, {"liquidity": [warn(), warn(msg="Pair created 6 h ago")]}))
    assert s.verdict == "caution" and s.score == 45
    s = score_checks(with_flags(0, {"liquidity": [warn(msg="No DEX liquidity found for this token on this chain.")]}))
    assert s.verdict == "caution" and s.score == 45


def test_floor_never_lowers_a_high_score():
    s = score_checks(with_flags(70, {"liquidity": [warn()]}))
    assert s.score == 70 and s.verdict == "ass"


def test_three_warnings_floor_to_ass():
    s = score_checks(with_flags(0, {"liquidity": [warn()], "holders": [warn("holders")], "trading": [warn("trading")]}))
    assert s.verdict == "ass" and s.score == 60
    assert score_checks(with_flags(0, {"liquidity": [warn()], "holders": [warn("holders")]})).score == 45


def test_no_liquidity_plus_another_warning_is_ass():
    nl = warn(msg="No DEX liquidity found for this token on this chain.")
    assert score_checks(with_flags(0, {"liquidity": [nl]})).score == 45
    s = score_checks(with_flags(0, {"liquidity": [nl], "holders": [warn("holders")]}))
    assert s.verdict == "ass" and s.score == 60


def test_flag_floor_for_creator_history():
    s = score_checks(with_flags(0, {"deployer": [warn("deployer", "Creator has deployed 3 other honeypot(s)", floor=60)]}))
    assert s.verdict == "ass" and s.score == 60


def test_discounted_and_recognised_warnings_do_not_floor():
    d = score_checks(with_flags(5, {"deployer": [warn("deployer", "old rug history", discounted=True)]}))
    assert d.verdict == "gas" and d.score == 5
    assert "old rug history" in d.summary and "no major red flags" not in d.summary
    rec = Flag(severity="info", check="trading", message="Recognised token (listed on Binance).")
    r = score_checks(with_flags(5, {"contract": [warn("contract", "owner can seize funds")], "trading": [rec]}))
    assert r.verdict == "gas" and r.score == 5
    assert all(f.severity != "warning" for f in r.flags) and any("seize" in f.message for f in r.flags)


def test_summary_built_from_top_flags():
    s = score_checks(with_flags(40, {"liquidity": [warn(msg="Very thin liquidity ($9.5K)"),
                                                   warn(msg="Pair created 6 h ago")]}))
    assert s.summary == f"Caution ({s.score}/100): very thin liquidity ($9.5K); pair created 6 h ago."


def test_summary_never_says_no_red_flags_with_a_warning():
    for risk in (0, 10, 29, 45, 70):
        for sev in ("warning", "critical"):
            fl = Flag(severity=sev, check="liquidity", message="Something bad")
            s = score_checks(with_flags(risk, {"liquidity": [fl]}))
            assert "no major red flags" not in s.summary and "Looks fine" not in s.summary
    assert "Looks fine" in score_checks(all_ok(5)).summary
    info = Flag(severity="info", check="socials", message="No socials")
    assert "Looks fine" in score_checks(with_flags(5, {"socials": [info]})).summary


def test_unknown_summary_stays_clear():
    s = score_checks({k: chk(k, status="error") for k in W})
    assert s.summary.startswith("Not enough data to judge")
