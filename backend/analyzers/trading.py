"""Trading: honeypot simulation, taxes, transfer restrictions."""
from __future__ import annotations

from context import DataContext
from models import CheckResult

from .base import (Flags, failed, flag01, gather_sources, is_trusted, num, pct, result, src_goplus,
                   src_honeypot, src_rugcheck)

CHECK = "trading"


async def analyze(ctx: DataContext) -> CheckResult:
    if ctx.chain.kind == "solana":
        return await _solana(ctx)
    return await _evm(ctx)


async def _evm(ctx: DataContext) -> CheckResult:
    data, errs = await gather_sources(gp=ctx.goplus(), hp=ctx.honeypot())
    sources = [src_goplus(ctx), src_honeypot(ctx)]
    if not data:
        return failed(CHECK, errs, sources)
    gp, hp = data.get("gp") or {}, data.get("hp") or {}
    fl = Flags(CHECK)
    ev: list[tuple[str, str]] = []
    trusted = bool(is_trusted(gp))

    risk = 0.0
    honeypot = False
    if hp:
        sim_ok = hp.get("simulationSuccess")
        is_hp = bool((hp.get("honeypotResult") or {}).get("isHoneypot"))
        reason = (hp.get("honeypotResult") or {}).get("honeypotReason")
        ev.append(("honeypot.is simulation", "failed to simulate" if sim_ok is False
                   else ("HONEYPOT" + (f" ({reason})" if reason else "") if is_hp else "buy and sell succeeded")))
        honeypot = honeypot or is_hp
    if gp:
        gp_hp = flag01(gp, "is_honeypot")
        ev.append(("GoPlus honeypot flag", "yes" if gp_hp else "no" if gp_hp is not None else "n/a"))
        honeypot = honeypot or bool(gp_hp)
    if honeypot:
        fl.crit("Confirmed honeypot: simulated trades show you cannot sell this token.")
        risk = 100

    sim = (hp.get("simulationResult") or {}) if hp else {}
    buy = [t for t in (num(sim.get("buyTax")), (num(gp.get("buy_tax")) or 0) * 100 if num(gp.get("buy_tax")) is not None else None) if t is not None]
    sell = [t for t in (num(sim.get("sellTax")), (num(gp.get("sell_tax")) or 0) * 100 if num(gp.get("sell_tax")) is not None else None) if t is not None]
    buy_tax, sell_tax = (max(buy) if buy else None), (max(sell) if sell else None)
    ev.append(("Buy tax", pct(buy_tax)))
    ev.append(("Sell tax", pct(sell_tax)))
    if sell_tax is not None and sell_tax >= 50:
        fl.crit(f"Sell tax is {sell_tax:.0f}%: most of any sale is taken.")
        risk = 100
    elif sell_tax is not None and sell_tax >= 10:
        fl.warn(f"High sell tax ({sell_tax:.0f}%).")
    if buy_tax is not None and buy_tax >= 10 and buy_tax < 50:
        fl.warn(f"High buy tax ({buy_tax:.0f}%).")
    tax_risk = min(100, 3 * max(sell_tax or 0, buy_tax or 0))

    if flag01(gp, "cannot_sell_all"):
        fl.crit("Contract does not allow selling your full balance (cannot_sell_all).")
        risk = 100
    extra = 0.0
    restrictions = [
        ("cannot_buy", "Buying is disabled", 40, True),
        ("personal_slippage_modifiable", "Owner can set a custom tax per wallet", 40, True),
        ("transfer_pausable", "Owner can pause all transfers", 25, False),
        ("slippage_modifiable", "Owner can change buy/sell taxes", 20, False),
        ("trading_cooldown", "Trading cooldown between trades", 10, False),
        ("anti_whale_modifiable", "Owner can change max transaction/holding limits", 10, False),
    ]
    for key, msg, pts, warn in restrictions:
        v = flag01(gp, key)
        if v is None:
            continue
        ev.append((msg, "yes" if v else "no"))
        if v:
            extra += pts
            if warn:
                fl.warn(msg + ".")
    if trusted:
        extra *= 0.4
        fl.info("Recognised token (" + ", ".join(is_trusted(gp)) + "): capability risks are discounted.")
    risk = 100 if risk >= 100 else min(100, tax_risk + extra)

    if errs:
        ev.append(("Unavailable sources", ", ".join(e.source for e in errs)))
    summary = _summary(honeypot, sell_tax, buy_tax, extra)
    return result(CHECK, "ok", summary, risk, ev, sources, fl.items)


def _summary(honeypot, sell_tax, buy_tax, extra) -> str:
    if honeypot:
        return "Honeypot: selling is blocked."
    if sell_tax is not None and sell_tax >= 50:
        return f"Sell tax of {sell_tax:.0f}% makes this effectively unsellable."
    taxes = f"Buy tax {pct(buy_tax)}, sell tax {pct(sell_tax)}"
    return taxes + (", with owner-controlled trading restrictions." if extra else "; no honeypot detected.")


async def _solana(ctx: DataContext) -> CheckResult:
    data, errs = await gather_sources(gp=ctx.goplus(), rc=ctx.rugcheck())
    sources = [src_goplus(ctx), src_rugcheck(ctx)]
    if not data:
        return failed(CHECK, errs, sources)
    gp, rc = data.get("gp") or {}, data.get("rc") or {}
    fl = Flags(CHECK)
    ev: list[tuple[str, str]] = []
    risk = 0.0

    fee = num((rc.get("transferFee") or {}).get("pct")) if rc else None
    if fee is None and gp:
        tf = gp.get("transfer_fee") or {}
        cur = tf.get("current_fee_rate") if isinstance(tf, dict) else None
        fee = num((cur or {}).get("fee_rate")) if isinstance(cur, dict) else None
    ev.append(("Transfer fee", pct(fee)))
    if fee is not None and fee >= 50:
        fl.crit(f"Token-2022 transfer fee is {fee:.0f}%: most of every transfer is taken.")
        risk = 100
    elif fee is not None and fee >= 5:
        fl.warn(f"Transfer fee of {fee:.1f}% on every transfer.")
        risk = max(risk, min(100, fee * 3))
    if gp:
        if str(gp.get("non_transferable")) == "1":
            fl.crit("Token is non-transferable: it cannot be sold.")
            risk = 100
        hooks = gp.get("transfer_hook") or []
        ev.append(("Transfer hook", "present" if hooks else "none"))
        if hooks:
            fl.warn("Token runs a custom transfer hook program that can restrict transfers.")
            risk = max(risk, 40)
        if str(gp.get("default_account_state")) == "2":
            fl.warn("New token accounts start frozen by default.")
            risk = max(risk, 60)
        ev.append(("Non-transferable", "yes" if str(gp.get("non_transferable")) == "1" else "no"))
    if rc:
        ev.append(("RugCheck rugged flag", "yes" if rc.get("rugged") else "no"))
        if rc.get("rugged"):
            fl.crit("RugCheck marks this token as rugged.")
            risk = 100
    trusted = is_trusted(gp, rc)
    if trusted:
        fl.info("Recognised token (" + ", ".join(trusted) + ").")
    if errs:
        ev.append(("Unavailable sources", ", ".join(e.source for e in errs)))
    summary = ("Transfers are restricted; see flags." if risk >= 40 else
               f"Transfer fee {pct(fee)}; no transfer restrictions found.")
    return result(CHECK, "ok", summary, risk, ev, sources, fl.items)
