import math
import time
from io import StringIO
from datetime import date
import requests
import pandas as pd
import yfinance as yf


def sec_map(email):
    r = requests.get('https://www.sec.gov/files/company_tickers.json', headers={'User-Agent': f'GrahamScanner {email}'}, timeout=20)
    r.raise_for_status()
    return {x['ticker'].upper().replace('.', '-'): str(x['cik_str']).zfill(10) for x in r.json().values()}


def split_history(ticker):
    """Return (ISO effective date, ratio) pairs for every stock split Yahoo Finance reports for ticker."""
    s = yf.Ticker(ticker).splits
    return [(d.date().isoformat(), float(r)) for d, r in s.items() if float(r) > 0]


def split_factor(filed, splits):
    """Return the product of split ratios effective after a filing date, i.e. the divisor that restates its per-share values to today's share count."""
    factor = 1.0
    for effective, ratio in splits:
        if effective > filed:
            factor *= ratio
    return factor


def annual_eps(facts, splits=()):
    """Extract up to 10 annual EPS values per fiscal year, restated for splits effective after each filing."""
    gaap = facts.get('facts', {}).get('us-gaap', {})
    for tag in ('EarningsPerShareDiluted', 'EarningsPerShareBasicAndDiluted', 'EarningsPerShareBasic'):
        records = gaap.get(tag, {}).get('units', {}).get('USD/shares', [])
        chosen = {}
        for r in records:
            if r.get('form') not in ('10-K','10-K/A') or not all(k in r for k in ('start','end','val','filed')):
                continue
            days = (date.fromisoformat(r['end']) - date.fromisoformat(r['start'])).days
            if not 350 <= days <= 380:
                continue
            yr = int(r['end'][:4])
            if yr not in chosen or r['filed'] > chosen[yr]['filed']:
                chosen[yr] = r
        if chosen:
            return {y: float(chosen[y]['val']) / split_factor(chosen[y]['filed'], splits) for y in sorted(chosen)[-10:]}
    return {}


def sec_eps(ticker, mapping, email, splits=None):
    cik = mapping.get(ticker.upper().replace('.', '-'))
    if not cik:
        return {}
    if splits is None:
        splits = split_history(ticker)
    time.sleep(.2)
    r = requests.get(f'https://data.sec.gov/api/xbrl/companyfacts/CIK{cik}.json', headers={'User-Agent': f'GrahamScanner {email}'}, timeout=20)
    r.raise_for_status()
    return annual_eps(r.json(), splits)


def number(x):
    try:
        x = float(x)
        return x if math.isfinite(x) else None
    except (TypeError, ValueError):
        return None


def evaluate(ticker, info, history, minimum_margin=0):
    price = number(info.get('currentPrice') or info.get('regularMarketPrice'))
    eps, book, pe, pb, cr, div = [number(info.get(k)) for k in ('trailingEps','bookValue','trailingPE','priceToBook','currentRatio','dividendYield')]
    valid = all(x is not None and x > 0 for x in (price, eps, book))
    g = math.sqrt(22.5*eps*book) if valid else None
    margin = 100*(g-price)/g if g else None
    years = sorted(history)[-10:]
    complete = len(years)==10 and years == list(range(years[0], years[0]+10)) and all(number(history[y]) is not None for y in years)
    vals = [history[y] for y in years] if complete else []
    first = sum(vals[:3])/3 if complete else None
    growth = 100*(sum(vals[-3:])/3-first)/first if first is not None and first>0 else None
    checks = {
        'Positive EPS and book value': None if eps is None or book is None else eps>0 and book>0,
        'Current ratio ≥ 2': None if cr is None else cr>=2,
        '10 consecutive profitable years': all(v>0 for v in vals) if complete else None,
        'Currently pays dividends': None if div is None else div>0,
        '10-year EPS growth ≥ 33.3%': None if growth is None else growth>=33.3,
        'P/E ≤ 15': None if pe is None else 0<pe<=15,
        'P/B ≤ 1.5 or P/E × P/B ≤ 22.5': None if pb is None or pe is None else pb>0 and pe>0 and (pb<=1.5 or pe*pb<=22.5),
        'Price below Graham Number': None if margin is None else margin>0,
    }
    score = sum(v is True for v in checks.values())
    qualifies = margin is not None and margin>0 and margin>=minimum_margin
    signal = 'GREEN' if qualifies and score>=7 else 'YELLOW' if qualifies and score>=5 else 'RED' if valid else 'N/A'
    return dict(ticker=ticker,name=info.get('longName',ticker),price=price,graham_number=g,margin=margin,score=score,signal=signal,checks=checks,history=history,growth=growth,pe=pe,pb=pb,current_ratio=cr,sector=info.get('sector','Unknown'))


def sp500():
    r=requests.get('https://en.wikipedia.org/wiki/List_of_S%26P_500_companies',headers={'User-Agent':'Mozilla/5.0'},timeout=20)
    r.raise_for_status()
    return pd.read_html(StringIO(r.text))[0]['Symbol'].str.replace('.','-',regex=False).tolist()
