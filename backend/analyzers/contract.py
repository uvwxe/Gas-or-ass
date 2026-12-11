"""Contract: ownership and privileged capabilities (EVM) / mint+freeze authority (Solana)."""
from __future__ import annotations

from context import DataContext, SourceError
from models import CheckResult

from .base import (ZERO_ADDRS, Flags, creator_rug_risk, failed, flag01, gather_sources, is_trusted, result, src_explorer,
                   src_goplus, src_honeypot, src_rugcheck)

CHECK = "contract"


def _short(a: str) -> str:
    return a if len(a) < 14 else f"{a[:6]}…{a[-4:]}"


async def analyze(ctx: DataContext) -> CheckResult:
    return await (_solana(ctx) if ctx.chain.kind == "solana" else _evm(ctx))


async def _evm(ctx: DataContext) -> CheckResult:
    data, errs = await gather_sources(gp=ctx.goplus(), hp=ctx.honeypot())
    sources = [src_goplus(ctx), src_honeypot(ctx), src_explorer(ctx)]
    if not data:
        return failed(CHECK, errs, sources)
    gp, hp = data.get("gp") or {}, data.get("hp") or {}
    fl, ev = Flags(CHECK), []
    trusted = is_trusted(gp)
    disc = 0.4 if trusted else 1.0
    risk = 0.0

    renounced = None
    if gp and "owner_address" in gp:
        owner = (gp.get("owner_address") or "").lower()
        renounced = owner in ZERO_ADDRS
        ev.append(("Owner", "renounced (zero address)" if renounced else _short(owner)))
        if not renounced:
            risk += 10 * disc
    else:
        ev.append(("Owner", "unknown"))

    def cap(key, label, pts, warn_msg=None, only_active_owner=False):
        nonlocal risk
        v = flag01(gp, key)
        if v is None:
            return
        ev.append((label, "yes" if v else "no"))
        if v:
            p = pts
            if only_active_owner and renounced:
                p = pts * 0.2
            risk += p * disc
            if warn_msg:
                fl.warn(warn_msg)

    if gp:
        cap("is_open_source", "Source code verified", 0)  # evidence only; handled below
        if flag01(gp, "is_open_source") is False:
            risk += 35
            fl.warn("Contract source code is not verified: its behaviour cannot be audited.")
        cap("is_proxy", "Upgradeable proxy", 20, "Contract is an upgradeable proxy: logic can change after you buy.")
        cap("is_mintable", "Mintable", 25, "Owner can mint new tokens (supply can be diluted).", True)
        cap("is_blacklisted", "Has blacklist function", 15, "Contract can blacklist addresses from trading.")
        cap("hidden_owner", "Hidden owner", 35, "Hidden owner: ownership may be controlled despite looking renounced.")
        cap("selfdestruct", "Can self-destruct", 30, "Contract can self-destruct.")
        cap("external_call", "Makes external calls", 5)
        if flag01(gp, "can_take_back_ownership"):
            ev.append(("Can take back ownership", "yes"))
            fl.crit("Contract can take back ownership after it was renounced.")
            risk = max(risk, 90)
        elif flag01(gp, "can_take_back_ownership") is False:
            ev.append(("Can take back ownership", "no"))
        if flag01(gp, "owner_change_balance"):
            ev.append(("Owner can change balances", "yes"))
            if trusted and not renounced:
                fl.warn("Owner can modify balances (e.g. seize blacklisted funds); token is " + ", ".join(trusted) + ".")
                risk += 20 * disc
            elif renounced:
                fl.warn("Contract has balance-changing functions, though the owner is renounced.")
                risk += 10
            else:
                fl.crit("Owner can change holders' balances.")
                risk = max(risk, 90)
        elif flag01(gp, "owner_change_balance") is False:
            ev.append(("Owner can change balances", "no"))
        if trusted:
            fl.info("Recognised token (" + ", ".join(trusted) + "): capability risks are discounted.")
    elif hp:
        cc = hp.get("contractCode") or {}
        ev.append(("Source code verified", "yes" if cc.get("openSource") else "no"))
        if cc.get("openSource") is False:
            risk += 35
            fl.warn("Contract source code is not verified.")
        if cc.get("isProxy"):
            risk += 20
            fl.warn("Contract is an upgradeable proxy.")
        ev.append(("Note", "GoPlus unavailable: ownership powers unchecked"))
        risk += 15  # incomplete picture

    # Optional Etherscan V2 evidence (needs ETHERSCAN_API_KEY).
    try:
        es = await ctx.etherscan_source()
        verified = bool(es.get("ABI")) and "not verified" not in str(es.get("ABI")).lower()
        ev.append(("Etherscan verified", "yes (" + (es.get("ContractName") or "?") + ")" if verified else "no"))
        if str(es.get("Proxy")) == "1":
            ev.append(("Etherscan proxy implementation", _short(es.get("Implementation") or "?")))
    except SourceError as e:
        ev.append(("Etherscan verification", e.reason if "unavailable" in e.reason else f"unavailable ({e.reason})"))

    if errs:
        ev.append(("Unavailable sources", ", ".join(e.source for e in errs)))
    if any(f.severity == "critical" for f in fl.items):
        summary = "Owner holds dangerous powers over balances or ownership."
    elif risk < 15:
        summary = "No dangerous owner privileges found." if renounced is not False else "Owner is active but no risky capabilities were found."
    else:
        summary = ("Owner renounced" if renounced else "Owner still active") + "; see flags for the privileged functions found."
    return result(CHECK, "ok", summary, risk, ev, sources, fl.items)


async def _solana(ctx: DataContext) -> CheckResult:
    data, errs = await gather_sources(gp=ctx.goplus(), rc=ctx.rugcheck())
    sources = [src_goplus(ctx), src_rugcheck(ctx), src_explorer(ctx)]
    if not data:
        return failed(CHECK, errs, sources)
    gp, rc = data.get("gp") or {}, data.get("rc") or {}
    fl, ev = Flags(CHECK), []
    risk = 0.0

    def authority(rc_key, gp_key):
        """(known, address-or-None). Set if any source reports an authority."""
        known, addr = False, None
        if rc and rc_key in rc:
            known = True
            addr = rc.get(rc_key) or None
        g = gp.get(gp_key) if gp else None
        if isinstance(g, dict) and "status" in g:
            known = True
            if str(g["status"]) == "1":
                auths = g.get("authority") or []
                a = auths[0].get("address") if auths and isinstance(auths[0], dict) else None
                addr = addr or a or "set"
        return known, addr

    k, mint = authority("mintAuthority", "mintable")
    if k:
        ev.append(("Mint authority", f"ACTIVE ({_short(mint)})" if mint else "revoked"))
        if mint:
            fl.warn("Mint authority is still active: new tokens can be minted at any time.")
            risk += 50
    k, freeze = authority("freezeAuthority", "freezable")
    if k:
        ev.append(("Freeze authority", f"ACTIVE ({_short(freeze)})" if freeze else "revoked"))
        if freeze:
            fl.crit("Freeze authority is still active: the authority can freeze your tokens so you cannot sell.")
            risk = max(risk, 95)
    if gp:
        for key, label, pts, crit in [("balance_mutable_authority", "Balance can be changed by authority", 0, True),
                                      ("closable", "Token account closable by authority", 30, False),
                                      ("transfer_fee_upgradable", "Transfer fee upgradable", 20, False),
                                      ("default_account_state_upgradable", "Default account state upgradable", 20, False)]:
            g = gp.get(key)
            if isinstance(g, dict) and "status" in g:
                on = str(g["status"]) == "1"
                ev.append((label, "yes" if on else "no"))
                if on and crit:
                    fl.crit("An authority can change token balances.")
                    risk = max(risk, 95)
                elif on:
                    fl.warn(label + ".")
                    risk += pts
        mm = gp.get("metadata_mutable")
        if isinstance(mm, dict) and "status" in mm:
            ev.append(("Metadata mutable", "yes" if str(mm["status"]) == "1" else "no"))
            if str(mm["status"]) == "1":
                risk += 5
    if rc:
        for r in rc.get("risks") or []:
            lvl = r.get("level")
            nm = r.get("name") or "Risk"
            if creator_rug_risk(r):
                continue  # scored by the deployer check
            if "liquidity" in nm.lower():
                ev.append(("RugCheck warning", nm))
                continue  # scored by the liquidity check; do not count the same problem twice
            if lvl == "danger":
                fl.warn(f"RugCheck: {nm}" + (f" ({r['value']})" if r.get("value") else "") + ".")
                risk += 20
                ev.append(("RugCheck danger", nm))
            elif lvl == "warn":
                ev.append(("RugCheck warning", nm))
        tp = rc.get("tokenProgram")
        if tp:
            ev.append(("Token program", "Token-2022" if str(tp).startswith("TokenzQ") else "SPL Token"))
    trusted = is_trusted(gp, rc)
    if trusted:
        fl.info("Recognised token (" + ", ".join(trusted) + ").")
    if errs:
        ev.append(("Unavailable sources", ", ".join(e.source for e in errs)))
    if freeze:
        summary = "Freeze authority is active: your tokens can be frozen."
    elif mint:
        summary = "Mint authority is active: supply can be inflated."
    else:
        summary = "Mint and freeze authorities are revoked."
    return result(CHECK, "ok", summary, risk, ev, sources, fl.items)
