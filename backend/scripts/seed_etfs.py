#!/usr/bin/env python3
"""Seed the tickers table with a curated list of popular US-listed ETFs.

SEC's company_tickers.json (the source for seed_universe) excludes ETFs —
they register as investment companies, not operating companies. This script
adds the most widely-traded ETFs across asset classes so the wider-universe
scoring has ETF cross-section.

Idempotent: re-runs upsert. After running, the next prices/fundamentals
backfill will pick these up automatically.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))

from portfolio_intel.db.repositories import tickers as ticker_repo

# Curated by category. Names are optional placeholders; enrich_universe.py
# fills in real metadata from yfinance.
ETFS: dict[str, str] = {
    # US broad market
    "SPY": "SPDR S&P 500 ETF",
    "IVV": "iShares Core S&P 500 ETF",
    "VOO": "Vanguard S&P 500 ETF",
    "VTI": "Vanguard Total Stock Market ETF",
    "ITOT": "iShares Core S&P Total US Stock Market ETF",
    "SCHB": "Schwab US Broad Market ETF",
    "SPLG": "SPDR Portfolio S&P 500 ETF",
    "RSP": "Invesco S&P 500 Equal Weight ETF",
    # US large/mid/small
    "IWB": "iShares Russell 1000 ETF",
    "IWM": "iShares Russell 2000 ETF",
    "IWP": "iShares Russell Mid-Cap Growth ETF",
    "IWS": "iShares Russell Mid-Cap Value ETF",
    "IJH": "iShares Core S&P Mid-Cap ETF",
    "IJR": "iShares Core S&P Small-Cap ETF",
    "VB": "Vanguard Small-Cap ETF",
    "VBR": "Vanguard Small-Cap Value ETF",
    "VBK": "Vanguard Small-Cap Growth ETF",
    "VO": "Vanguard Mid-Cap ETF",
    "VOE": "Vanguard Mid-Cap Value ETF",
    "VOT": "Vanguard Mid-Cap Growth ETF",
    "VV": "Vanguard Large-Cap ETF",
    # Style
    "VTV": "Vanguard Value ETF",
    "VUG": "Vanguard Growth ETF",
    "IVE": "iShares S&P 500 Value ETF",
    "IVW": "iShares S&P 500 Growth ETF",
    "MGV": "Vanguard Mega Cap Value ETF",
    "MGK": "Vanguard Mega Cap Growth ETF",
    "MGC": "Vanguard Mega Cap ETF",
    # Sector SPDRs + Vanguard
    "XLK": "Technology Select Sector SPDR",
    "XLF": "Financial Select Sector SPDR",
    "XLE": "Energy Select Sector SPDR",
    "XLV": "Health Care Select Sector SPDR",
    "XLY": "Consumer Discretionary Select Sector SPDR",
    "XLP": "Consumer Staples Select Sector SPDR",
    "XLI": "Industrial Select Sector SPDR",
    "XLU": "Utilities Select Sector SPDR",
    "XLB": "Materials Select Sector SPDR",
    "XLRE": "Real Estate Select Sector SPDR",
    "XLC": "Communication Services Select Sector SPDR",
    "VGT": "Vanguard Information Technology ETF",
    "VHT": "Vanguard Health Care ETF",
    "VFH": "Vanguard Financials ETF",
    "VDE": "Vanguard Energy ETF",
    "VCR": "Vanguard Consumer Discretionary ETF",
    "VDC": "Vanguard Consumer Staples ETF",
    "VIS": "Vanguard Industrials ETF",
    "VPU": "Vanguard Utilities ETF",
    "VAW": "Vanguard Materials ETF",
    "VNQ": "Vanguard Real Estate ETF",
    "VOX": "Vanguard Communication Services ETF",
    "IYW": "iShares US Technology ETF",
    "IYF": "iShares US Financials ETF",
    "IYH": "iShares US Healthcare ETF",
    # Tech / AI / semis
    "QQQ": "Invesco QQQ Trust",
    "QQQM": "Invesco NASDAQ 100 ETF",
    "SMH": "VanEck Semiconductor ETF",
    "SOXX": "iShares Semiconductor ETF",
    "IGV": "iShares Expanded Tech-Software Sector ETF",
    "XSD": "SPDR S&P Semiconductor ETF",
    "ARKK": "ARK Innovation ETF",
    "ARKW": "ARK Next Generation Internet ETF",
    "ARKQ": "ARK Autonomous Tech & Robotics ETF",
    "ARKG": "ARK Genomic Revolution ETF",
    "ARKF": "ARK Fintech Innovation ETF",
    "ARKX": "ARK Space Exploration ETF",
    "FTEC": "Fidelity MSCI Information Technology ETF",
    "ROBO": "ROBO Global Robotics & Automation ETF",
    "BOTZ": "Global X Robotics & AI ETF",
    "AIQ": "Global X AI & Technology ETF",
    "BUG": "Global X Cybersecurity ETF",
    "HACK": "ETFMG Prime Cyber Security ETF",
    "CLOU": "Global X Cloud Computing ETF",
    "FINX": "Global X FinTech ETF",
    "KOMP": "SPDR S&P Kensho New Economies",
    # Industry
    "ITA": "iShares US Aerospace & Defense ETF",
    "ITB": "iShares US Home Construction ETF",
    "JETS": "US Global Jets ETF",
    "KRE": "SPDR S&P Regional Banking ETF",
    "KBE": "SPDR S&P Bank ETF",
    "IBB": "iShares Biotechnology ETF",
    "XBI": "SPDR S&P Biotech ETF",
    "GDX": "VanEck Gold Miners ETF",
    "GDXJ": "VanEck Junior Gold Miners ETF",
    "URA": "Global X Uranium ETF",
    "NLR": "VanEck Uranium+Nuclear Energy ETF",
    "TAN": "Invesco Solar ETF",
    "ICLN": "iShares Global Clean Energy ETF",
    "LIT": "Global X Lithium & Battery Tech ETF",
    "DRIV": "Global X Autonomous & EV ETF",
    "KWEB": "KraneShares CSI China Internet ETF",
    # International / regional
    "EFA": "iShares MSCI EAFE ETF",
    "IEFA": "iShares Core MSCI EAFE ETF",
    "VEA": "Vanguard FTSE Developed Markets ETF",
    "VXUS": "Vanguard Total International Stock ETF",
    "VWO": "Vanguard FTSE Emerging Markets ETF",
    "IEMG": "iShares Core MSCI Emerging Markets ETF",
    "EEM": "iShares MSCI Emerging Markets ETF",
    "ACWI": "iShares MSCI ACWI ETF",
    "VEU": "Vanguard FTSE All-World ex-US ETF",
    "VT": "Vanguard Total World Stock ETF",
    # Country
    "EWJ": "iShares MSCI Japan ETF",
    "EWZ": "iShares MSCI Brazil ETF",
    "EWG": "iShares MSCI Germany ETF",
    "EWU": "iShares MSCI United Kingdom ETF",
    "INDA": "iShares MSCI India ETF",
    "FXI": "iShares China Large-Cap ETF",
    "MCHI": "iShares MSCI China ETF",
    "ASHR": "Xtrackers Harvest CSI 300 China A-Shares ETF",
    "EWY": "iShares MSCI South Korea ETF",
    "EWT": "iShares MSCI Taiwan ETF",
    # Bonds
    "AGG": "iShares Core US Aggregate Bond ETF",
    "BND": "Vanguard Total Bond Market ETF",
    "LQD": "iShares iBoxx $ Investment Grade Corporate Bond ETF",
    "HYG": "iShares iBoxx $ High Yield Corporate Bond ETF",
    "JNK": "SPDR Bloomberg High Yield Bond ETF",
    "TLT": "iShares 20+ Year Treasury Bond ETF",
    "IEF": "iShares 7-10 Year Treasury Bond ETF",
    "SHY": "iShares 1-3 Year Treasury Bond ETF",
    "TIP": "iShares TIPS Bond ETF",
    "BNDX": "Vanguard Total International Bond ETF",
    "EMB": "iShares JP Morgan USD Emerging Markets Bond ETF",
    "MUB": "iShares National Muni Bond ETF",
    "VGIT": "Vanguard Intermediate-Term Treasury ETF",
    "VGSH": "Vanguard Short-Term Treasury ETF",
    "VGLT": "Vanguard Long-Term Treasury ETF",
    "BIL": "SPDR Bloomberg 1-3 Month T-Bill ETF",
    "SGOV": "iShares 0-3 Month Treasury Bond ETF",
    "TFLO": "iShares Treasury Floating Rate Bond ETF",
    # Commodities & metals
    "GLD": "SPDR Gold Trust",
    "IAU": "iShares Gold Trust",
    "SLV": "iShares Silver Trust",
    "USO": "United States Oil Fund",
    "UNG": "United States Natural Gas Fund",
    "DBC": "Invesco DB Commodity Index Tracking Fund",
    "PDBC": "Invesco Optimum Yield Diversified Commodity Strategy",
    "PALL": "Aberdeen Standard Physical Palladium Shares",
    "PPLT": "Aberdeen Standard Physical Platinum Shares",
    # Crypto
    "IBIT": "iShares Bitcoin Trust",
    "FBTC": "Fidelity Wise Origin Bitcoin Fund",
    "GBTC": "Grayscale Bitcoin Trust",
    "ARKB": "ARK 21Shares Bitcoin ETF",
    "BITB": "Bitwise Bitcoin ETF",
    "HODL": "VanEck Bitcoin Trust",
    "ETHA": "iShares Ethereum Trust",
    "ETHE": "Grayscale Ethereum Trust",
    "BITO": "ProShares Bitcoin Strategy ETF",
    # Dividend / income
    "VYM": "Vanguard High Dividend Yield ETF",
    "SCHD": "Schwab US Dividend Equity ETF",
    "DGRO": "iShares Core Dividend Growth ETF",
    "NOBL": "ProShares S&P 500 Dividend Aristocrats ETF",
    "VIG": "Vanguard Dividend Appreciation ETF",
    "HDV": "iShares Core High Dividend ETF",
    "DVY": "iShares Select Dividend ETF",
    "JEPI": "JPMorgan Equity Premium Income ETF",
    "JEPQ": "JPMorgan Nasdaq Equity Premium Income ETF",
    "SPYI": "NEOS S&P 500 High Income ETF",
    "QYLD": "Global X NASDAQ 100 Covered Call ETF",
    "XYLD": "Global X S&P 500 Covered Call ETF",
    # Real estate
    "IYR": "iShares US Real Estate ETF",
    "SCHH": "Schwab US REIT ETF",
    "REZ": "iShares Residential & Multisector Real Estate ETF",
    # Factor
    "USMV": "iShares MSCI USA Min Vol Factor ETF",
    "VLUE": "iShares MSCI USA Value Factor ETF",
    "MTUM": "iShares MSCI USA Momentum Factor ETF",
    "QUAL": "iShares MSCI USA Quality Factor ETF",
    "SIZE": "iShares MSCI USA Size Factor ETF",
    "SPHQ": "Invesco S&P 500 Quality ETF",
    "MOAT": "VanEck Morningstar Wide Moat ETF",
    # Volatility / hedging
    "VIXY": "ProShares VIX Short-Term Futures ETF",
    "UVXY": "ProShares Ultra VIX Short-Term Futures ETF",
    "SVXY": "ProShares Short VIX Short-Term Futures ETF",
    # Leveraged / inverse (3x)
    "TQQQ": "ProShares UltraPro QQQ",
    "SQQQ": "ProShares UltraPro Short QQQ",
    "UPRO": "ProShares UltraPro S&P 500",
    "SPXU": "ProShares UltraPro Short S&P 500",
    "SOXL": "Direxion Daily Semiconductor Bull 3x",
    "SOXS": "Direxion Daily Semiconductor Bear 3x",
    "TMF": "Direxion Daily 20+ Year Treasury Bull 3x",
    "TMV": "Direxion Daily 20+ Year Treasury Bear 3x",
    "FAS": "Direxion Daily Financial Bull 3x",
    "FAZ": "Direxion Daily Financial Bear 3x",
    # Currency hedged
    "HEFA": "iShares Currency Hedged MSCI EAFE ETF",
    "HEDJ": "WisdomTree Europe Hedged Equity Fund",
    "DBEF": "Xtrackers MSCI EAFE Hedged Equity ETF",
    # Thematic
    "PAVE": "Global X US Infrastructure Development ETF",
    "IFRA": "iShares US Infrastructure ETF",
    "MJ": "ETFMG Alternative Harvest ETF",
    "BLOK": "Amplify Transformational Data Sharing ETF",
    "CIBR": "First Trust NASDAQ Cybersecurity ETF",
    "MILN": "Global X Millennials Thematic ETF",
    "ESPO": "VanEck Video Gaming and eSports ETF",
    "GAMR": "Wedbush ETFMG Video Game Tech ETF",
    "BETZ": "Roundhill Sports Betting & iGaming ETF",
}


def main() -> None:
    rows = [{"ticker": t, "name": name, "cik": None} for t, name in ETFS.items()]
    n = ticker_repo.bulk_upsert(rows)
    print(f"upserted {n} ETF tickers")
    # Tag is_etf for the rows we just added (bulk_upsert is generic)
    from portfolio_intel.db.client import get_db
    with get_db() as conn, conn.cursor() as cur:
        cur.execute(
            "UPDATE tickers SET is_etf = TRUE, in_universe = TRUE WHERE ticker = ANY(%s)",
            (list(ETFS.keys()),),
        )
        print(f"tagged {cur.rowcount} rows as ETFs in universe")


if __name__ == "__main__":
    main()
