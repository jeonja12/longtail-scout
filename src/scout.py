#!/usr/bin/env python3
"""LongTail Scout : Solana token due diligence + new pool scout agent.
Data: CoinGecko Onchain API via GeckoTerminal (CoinGecko's onchain API)
      + CoinGecko API v3. Every figure in the memo traces to its API call.
Verdict rules (auditable, deterministic : same input, same verdict):
  DROP  : no Solana pools, or deepest pool liquidity < $10k, or 24h volume = $0 on deepest pool
  WATCH : liquidity $10k-$100k, or pool age < 7 days, or |24h price change| > 50%
  PASS  : none of the above triggered
With an Analyst plan key (COINGECKO_API_KEY) two more rules join in:
  WATCH : GeckoTerminal score under 30, fewer than 100 holders, or top 10 holders above 50% of supply
No API key required on the free tier; the key simply unlocks the deeper checks.
"""
import os, sys, json, urllib.request, datetime

GT = "https://api.geckoterminal.com/api/v2"
ATTR = "_On-chain data provided by [GeckoTerminal](https://www.geckoterminal.com) · Data provided by [CoinGecko](https://www.coingecko.com)_"
DISCLAIMER = "> ⚠️ Not financial advice. Market data can be volatile or inaccurate; LongTail Scout is a research tool and you are solely responsible for your own financial decisions."

def get(url):
    req = urllib.request.Request(url, headers={"Accept":"application/json","User-Agent":"longtail-scout/0.2"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)

def fnum(x):
    try: return float(x or 0)
    except Exception: return 0.0

PRO = "https://pro-api.coingecko.com/api/v3"

def pro_token_info(addr):
    """Analyst plan only: deeper token info from the CoinGecko Pro Onchain API."""
    key = os.environ.get("COINGECKO_API_KEY") or os.environ.get("COINGECKO_PRO_API_KEY")
    if not key: return None, None
    url = f"{PRO}/onchain/networks/solana/tokens/{addr}/info"
    req = urllib.request.Request(url, headers={"Accept":"application/json","User-Agent":"longtail-scout/0.3","x-cg-pro-api-key":key})
    try:
        with urllib.request.urlopen(req, timeout=30) as r: d = json.load(r)
    except Exception:
        return None, None
    return d.get("data",{}).get("attributes",{}), f"GET {url}"

def token_info(addr):
    d = get(f"{GT}/networks/solana/tokens/{addr}/info")
    return d.get("data",{}).get("attributes",{}), f"GET {GT}/networks/solana/tokens/{addr}/info"

def token_pools(addr):
    d = get(f"{GT}/networks/solana/tokens/{addr}/pools?page=1")
    pools=[]
    for p in d.get("data",[]):
        a=p["attributes"]
        pools.append({"name":a["name"],"address":a["address"],
                      "liquidity_usd":fnum(a.get("reserve_in_usd")),
                      "volume_24h_usd":fnum((a.get("volume_usd") or {}).get("h24")),
                      "created_at":a.get("pool_created_at"),
                      "price_change_24h":fnum((a.get("price_change_percentage") or {}).get("h24"))})
    pools.sort(key=lambda p:p["liquidity_usd"], reverse=True)  # deepest first, deterministic
    return pools[:5], f"GET {GT}/networks/solana/tokens/{addr}/pools"

def verdict(pools, now=None, pro=None):
    if not pools: return "DROP", ["no Solana DEX pools found"]
    now = now or datetime.datetime.now(datetime.timezone.utc)
    top = pools[0]; reasons=[]
    if top["liquidity_usd"] < 10000: reasons.append(f"deepest pool liquidity ${top['liquidity_usd']:,.0f} < $10k")
    if top["volume_24h_usd"] <= 0: reasons.append("deepest pool has $0 volume in 24h")
    if reasons: return "DROP", reasons
    watch=[]
    if top["liquidity_usd"] < 100000: watch.append(f"liquidity ${top['liquidity_usd']:,.0f} is in the $10k-$100k thin band")
    dates=[]
    for p in pools:
        if p["created_at"]:
            try: dates.append(datetime.datetime.fromisoformat(p["created_at"].replace("Z","+00:00")))
            except Exception: pass
    if dates:
        age=(now-min(dates)).days  # token's market age = its OLDEST live pool, not the newest pairing
        if age < 7: watch.append(f"token's oldest live pool is only {age}d old (< 7d)")
    if abs(top["price_change_24h"]) > 50: watch.append(f"24h price change {top['price_change_24h']:+.1f}% exceeds ±50%")
    if pro:
        score = pro.get("gt_score"); holders = pro.get("holders") or {}
        if score is not None and fnum(score) < 30: watch.append(f"GeckoTerminal score {fnum(score):.0f} is under 30")
        if holders.get("count") is not None and int(holders["count"]) < 100: watch.append(f"only {holders['count']} holders, under 100")
        top10 = fnum((holders.get("distribution_percentage") or {}).get("top_10"))
        if top10 > 50: watch.append(f"top 10 holders control {top10:.0f}% of supply, over 50%")
    if watch: return "WATCH", watch
    return "PASS", ["liquidity ≥ $100k, pool ≥ 7d old, 24h volume > $0, price move within ±50%"] + (["score, holders and concentration checks all quiet"] if pro else [])

def memo(addr):
    info, s1 = token_info(addr)
    pools, s2 = token_pools(addr)
    pro, s3 = pro_token_info(addr)
    v, reasons = verdict(pools, pro=pro)
    now = datetime.datetime.now(datetime.timezone.utc).isoformat()
    liq = pools[0]["liquidity_usd"] if pools else 0
    lines=[f"# Due diligence memo: {info.get('name','?')} ({info.get('symbol','?')})",
           f"_Generated {now} by LongTail Scout. Every figure traces to the CoinGecko API call listed._","",
           f"## Verdict: {v}"] + [f"• {r}" for r in reasons] + ["",
           f"• Token address (Solana): `{addr}`",
           f"• Website: {info.get('website_url') or 'n/a'}",
           f"• Description: {(info.get('description') or 'n/a')[:400]}",
           f"• Deepest pool liquidity: ${liq:,.0f}","", "## Top pools (deepest first)"]
    for p in pools:
        lines.append(f"• {p['name']} : liquidity ${p['liquidity_usd']:,.0f}, 24h vol ${p['volume_24h_usd']:,.0f}, 24h change {p['price_change_24h']:+.1f}%, created {p['created_at']}")
    if pro:
        holders = pro.get("holders") or {}
        top10 = fnum((holders.get("distribution_percentage") or {}).get("top_10"))
        lines += ["", "## Analyst plan checks (CoinGecko Pro API)",
                  f"• GeckoTerminal score: {fnum(pro.get('gt_score')):.1f} of 100",
                  f"• Holders: {holders.get('count')}, top 10 hold {top10:.1f}% of supply",
                  f"• Mint authority still active: {pro.get('mint_authority')}, freeze authority still active: {pro.get('freeze_authority')}"]
    lines += ["", "_Pool sample note is below; verdicts always state exactly which figures they used._",
              "", "_Pool sample: first page of the pools endpoint, sorted deepest-first. Verdicts state exactly which figures they used._",
              "", "## Sources (CoinGecko API)", f"• {s1}", f"• {s2}"] + ([f"• {s3}"] if s3 else []) + ["", DISCLAIMER, "", ATTR]
    return "\n".join(lines)

def new_pools(limit=20):
    d = get(f"{GT}/networks/solana/new_pools?page=1")
    out=[]
    for p in d.get("data",[])[:limit]:
        a=p["attributes"]
        liq=fnum(a.get("reserve_in_usd")); vol=fnum((a.get("volume_usd") or {}).get("h24"))
        verdict_txt = "DROP: thin liquidity" if liq<10000 else ("WATCH: new pool, thin band" if liq<100000 else "WATCH: new pool (<7d by definition)")
        out.append({"pool":a["name"],"created_at":a.get("pool_created_at"),"liquidity_usd":liq,"volume_24h_usd":vol,"verdict":verdict_txt})
    return out, f"GET {GT}/networks/solana/new_pools"

if __name__=="__main__":
    cmd=sys.argv[1] if len(sys.argv)>1 else "help"
    if cmd=="memo" and len(sys.argv)>2:
        print(memo(sys.argv[2]))
    elif cmd=="scout":
        rows,src=new_pools()
        print("# New pool scout brief : Solana\n")
        for r in rows: print(f"• {r['pool']} | liq ${r['liquidity_usd']:,.0f} | vol24h ${r['volume_24h_usd']:,.0f} | {r['created_at']} | {r['verdict']}")
        print(f"\nSource: {src}\n\n{DISCLAIMER}\n\n{ATTR}")
    else:
        print("usage: scout.py memo <solana-token-address> | scout.py scout")
