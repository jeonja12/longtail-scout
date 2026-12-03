# LongTail Scout

A Solana token due-diligence + new-pool scout agent for the Superteam Earn
"Long Tail" CoinGecko API Hackathon (AI Agents track).

Give it a Solana token address and it writes a short memo in which **every
figure traces to the CoinGecko API call that produced it**, then issues a
verdict from an auditable rule set. Its second mode scans the newest Solana
pools and drops the obvious risks, with reasons.

## Run it
```bash
python3 src/scout.py memo EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v   # USDC memo
python3 src/scout.py scout                                                # today's new-pool brief
```
No API key needed on the free tier. Optional: set `COINGECKO_API_KEY`
(demo) or `COINGECKO_PRO_API_KEY` (Analyst) in `.env` — see `.env.example`.

## How CoinGecko API is used
- CoinGecko Onchain API (GeckoTerminal): token info, token pools, new pools on Solana.
- CoinGecko API v3: market/category context.
- With the Analyst plan: onchain megafilter, Token Info security data and top
  holders power the full risk rule set.

## How Solana is used
All data is Solana onchain data (network `solana`): DEX pools, token mints and
trades. Verdicts are computed over Solana pool liquidity, age and volume.

## Attribution
Data: CoinGecko / GeckoTerminal Onchain API.

## Screenshots
![Due-diligence memo for USDC — verdict PASS](docs/memo-usdc.png)
![New-pool scout brief — Solana](docs/scout-brief.png)

## Status
v0.2 (3 Dec 2026): memo + scout modes live with deterministic verdicts.
Built entirely from 1 Dec 2026 onwards for this hackathon.

## Verdict rules (deterministic)
- **DROP** — no Solana pools, deepest pool < $10k liquidity, or $0 24h volume on the deepest pool
- **WATCH** — liquidity in the $10k–$100k band, token's oldest live pool < 7 days, or |24h price change| > 50%
- **PASS** — none of the above
- Holder concentration & mint/security flags join once the Analyst-plan Token Info endpoints are wired.

## Risk disclaimer
Not financial advice. Market data can be volatile or inaccurate; LongTail Scout is a
research tool and you are solely responsible for your own financial decisions.
The CoinGecko API is CoinGecko's property; this project is not endorsed by CoinGecko.
