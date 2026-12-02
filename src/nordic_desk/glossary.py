"""One glossary for the Guide panel on every page (design round 6).
Plain words first, then the formula as MathML, then how to read the number. Past data only; nothing here promises a result."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Term:
    name: str
    plain: str            # what it is, in one or two plain sentences
    read: str             # how to read the number
    formula: str = ""     # MathML inside <math>, or empty when there is no formula


@dataclass(frozen=True)
class Guide:
    intro: str
    terms: tuple[Term, ...]
    methods: tuple[Term, ...] = ()   # the models and methods behind the page's numbers, "How it is calculated"


def i(x: str) -> str:
    return f"<mi>{x}</mi>"


def sub(base: str, s: str) -> str:
    return f"<msub><mi>{base}</mi><mi>{s}</mi></msub>"


def frac(a: str, b: str) -> str:
    return f"<mfrac><mrow>{a}</mrow><mrow>{b}</mrow></mfrac>"


def txt(x: str) -> str:
    return f"<mtext>{x}</mtext>"


VOL = Term("Volatility", "How much the value swings in a normal year. It measures the roughness of the ride, not whether the result is good.",
           "Higher means bigger swings both up and down. 15% means a typical year has moved roughly 15% around its average.",
           f"<mi>σ</mi><mo>=</mo><mi>std</mi><mo>(</mo>{sub('r', 'day')}<mo>)</mo><mo>×</mo><msqrt><mn>252</mn></msqrt>")
BETA = Term("Beta", "How strongly something moves with the US market (SPY, a fund that follows the 500 largest US companies), both in euros.",
            "1 means it has moved like the market, below 1 calmer, above 1 stronger. A beta of 0.9 means a 10% market fall came with about 9%.",
            f"<mi>β</mi><mo>=</mo>{frac('<mi>cov</mi><mo>(</mo>' + sub('r', 'stock') + '<mo>,</mo>' + sub('r', 'SPY') + '<mo>)</mo>', '<mi>var</mi><mo>(</mo>' + sub('r', 'SPY') + '<mo>)</mo>')}")
SPY = Term("SPY", "A fund that follows the S&P 500, the 500 largest US companies. It is the yardstick the desk compares against.",
           "Beating SPY means doing better than simply holding the whole US market.")
WORST = Term("Worst fall", "The deepest drop from a high point during the past year.",
             "−30% means the value at some point stood 30% below its earlier peak. Falls like this have happened; they can happen again.",
             f"<mi>min</mi><mo>(</mo>{frac(txt('value'), txt('running peak'))}<mo>−</mo><mn>1</mn><mo>)</mo>")
PP = Term("pp (percentage points)", "The plain difference between two percentages.",
          "14.2% → 13.1% is −1.1 pp, not −1.1%. Used so changes in a percentage are not mixed up with percent of a percent.")
VERDICT = Term("Verdict", "A fixed-rule entry signal for the next 6–12 months: Good entry, Stretched or Wait. It comes from the price trend and how far the price is above its average.",
               "Good entry: trend up and not stretched. Stretched: trend up but far above its average. Wait: no entry signal (downtrend or unclear). It is not a forecast, an order or advice.")
EXP12 = Term("Expected 12 m", "The desk's estimate of the next twelve months, built from the long-run market return, analyst targets and the price signals.",
             "It is a central estimate with wide error, not a promise. A dash or “not enough history” means there is too little data to estimate.")
ONCOST = Term("On cost", "Your gain or loss compared with what you paid for the holdings.", "+20% means the holdings are worth 20% more than the amount paid.")

EWMA = Term("EWMA", "A way to estimate how jumpy the market is now: yesterday's swing counts most and each earlier day counts 94% as much as the day after it. It reacts fast to calm and to storms.",
            "It updates every day. Its weakness is that it only looks backward.",
            "<msubsup><mi>σ</mi><mi>t</mi><mn>2</mn></msubsup><mo>=</mo><mn>0.94</mn><mo>×</mo><msubsup><mi>σ</mi><mrow><mi>t</mi><mo>−</mo><mn>1</mn></mrow><mn>2</mn></msubsup><mo>+</mo><mn>0.06</mn><mo>×</mo><msubsup><mi>r</mi><mrow><mi>t</mi><mo>−</mo><mn>1</mn></mrow><mn>2</mn></msubsup>")
GARCH = Term("GARCH-t", "A model of how volatility behaves: big swings tend to follow big swings and calm follows calm. The “t” means it allows fatter tails than a bell curve, so rare big moves are not treated as nearly impossible.",
             "It is refitted monthly. Its estimate of next month's swing is one of four shown side by side.")
BOOT = Term("Block bootstrap", "A replay of history: it draws blocks of real past days at random, with replacement, and strings them into thousands of possible futures. Keeping days in blocks keeps the way bad days cluster.",
            "It assumes the future is built from the same kinds of days as the past 500 days, nothing new.")
REGIME = Term("Markov regimes", "A model with two states of the market, calm and stormy, and a chance of switching between them. It reports how likely the stormy state is right now.",
              "A high probability of the stormy state means recent days have looked like past turbulent periods.")
BESTCAL = Term("Best-calibrated model", "The page tests each model on the past: how often did a day lose more than the model's 95% line? It should be about 1 day in 20. The model closest to that is shown first.",
               "“Best calibrated” means it has described past risk best, not that it will describe the future best.")
KUPIEC = Term("Kupiec and Christoffersen tests", "Two checks of a risk model. Kupiec asks whether days beyond the 95% line happened about 5% of the time. Christoffersen asks whether those days came in clusters.",
              "A p-value is a score from 0 to 1. Under 0.05 means the model likely misjudges risk. Above 0.05 means no evidence against it, which is not proof it is right.")
LINE95 = Term("95% line and range", "The line is the loss that a normal day should beat 19 days in 20. The next-month range is the span in which the model expects about 19 out of 20 outcomes.",
              "About 1 in 20 outcomes lands outside, so a worse result is possible.")
BL = Term("Black–Litterman", "A way to build target weights that starts from what the whole market holds (weighted by company size), then nudges each stock toward the desk's own 12-month expected return.",
          "The result is a compromise between “hold the market” and “trust the views”. Trusting the views fully is shown as a separate sensitivity.")
LW = Term("Ledoit–Wolf covariance", "A steadier estimate of how stocks move together. Raw estimates from one or two years of data are noisy, so this pulls them toward a simple average pattern.",
          "It keeps the optimiser from betting on chance relationships in a short history.")
BUYONLY = Term("Buy-only split", "A division of new money that moves the mix toward target weights without selling anything.",
               "Selling would be shown as “would sell” for information only.")
COMBINED = Term("Combined expected return", "The estimate blends the available pieces (the market's long-run return, the analyst target, the price signals) equally, then pulls the result halfway toward the market's long-run return. Simple blends have held up better than any single predictor in studies.",
                "Because it leans toward the market anchor, extreme estimates are moderated.")
VOLSIZE = Term("Volatility sizing", "Putting a bit less into a stock right now when it is far jumpier than usual, and a bit more when calm.",
               "A rule of thumb from studies of factor funds; for single stocks it is a heuristic that the desk checks on history.")
POINTINTIME = Term("Point-in-time back-test", "A test of a rule using only what was known on each past day, never later data. It avoids looking into the future.",
                   "A good past record does not promise a future one.")
DRIFT = Term("Stated yearly return", "The yearly return that the simulated paths are centred on. Your own history would be too lucky or unlucky to use directly, so the paths are shifted to this stated number (7% by default) and then scaled by the share of money actually invested.",
             "Change it and the whole fan moves; the width stays the same.")

PAGES: dict[str, Guide] = {
    "Today": Guide("What the front page says and how to read it. Everything is from past prices at the last US close.", (
        Term("Overnight", "How much your holdings gained or lost since the previous US close, in euros.", "A small plus or minus on most days is normal."),
        ONCOST, SPY, VERDICT, EXP12,
        Term("Currency effect", "The part of the overnight change that came only from the EUR/USD rate, because US stocks are priced in dollars.",
             "A stronger euro lowers the euro value of US holdings and a weaker euro raises it."))),
    "Desk": Guide("Your watchlist and holdings in one table, and how to compare them. Stock prices are in US dollars; portfolio values are in euros.", (
        VERDICT, EXP12, VOL, BETA, WORST, SPY,
        Term("52-week position", "Where today's price sits between the lowest and highest close of the past year.", "0% is at the low, 100% at the high."),
        Term("Effective holdings", "How many equal-sized positions your weights are worth.", "Ten holdings with one huge position can act like only three.",
             f"<mi>N</mi><mo>=</mo>{frac('<mn>1</mn>', '<mo>∑</mo>' + '<msubsup><mi>w</mi><mi>i</mi><mn>2</mn></msubsup>')}"))),
    "Impact": Guide("What adding or selling something would do to your mix, using past prices in euros.", (
        VOL, BETA,
        Term("Correlation", "Whether a holding moves together with the rest of your mix.", "1 means together, 0 unrelated, below 0 in opposite directions. Low is what diversifies.",
             f"<mi>ρ</mi><mo>=</mo>{frac('<mi>cov</mi><mo>(</mo>' + i('a') + '<mo>,</mo>' + i('b') + '<mo>)</mo>', sub('σ', 'a') + sub('σ', 'b'))}"),
        Term("Risk share", "How much of the portfolio's swings each holding causes. The shares add up to 100%.",
             "A holding with 20% of the money and 40% of the risk causes more than its size.",
             f"<mtext>risk share</mtext><mo>=</mo>{frac(sub('w', 'i') + '<mo>×</mo>' + txt('its co-movement with the mix'), '<msubsup><mi>σ</mi><mi>p</mi><mn>2</mn></msubsup>')}"),
        Term("Effective holdings", "How many equal-sized positions your weights are worth.", "Higher means the money is spread more evenly.",
             f"<mi>N</mi><mo>=</mo>{frac('<mn>1</mn>', '<mo>∑</mo>' + '<msubsup><mi>w</mi><mi>i</mi><mn>2</mn></msubsup>')}"),
        WORST, PP), methods=(EWMA, GARCH, REGIME, BOOT, BESTCAL, KUPIEC, LINE95)),
    "Ideas": Guide("Candidate stocks and funds, each with what it would do to your mix. These are ideas to study, not recommendations.", (
        Term("Realistic upside", "The gap between the analysts' average price target and today's price, trimmed when the targets look stretched.",
             "Analysts are often optimistic; treat it as one input."),
        Term("Buy and sell thresholds", "Prices where the analysts' average target is far above (buy threshold) or below (sell threshold) today's price.",
             "A crossed threshold is a reason to look again, not an order."),
        VOL, BETA,
        Term("Technology share", "The part of your money in technology companies.", "The desk flags a share above the cap you set, 50% by default."),
        Term("Revenue and net income", "Revenue is what the company sold; net income is what is left after all costs and taxes.", "Rising numbers over several years show a growing business."))),
    "Analysis": Guide("One page per stock: price chart, signals and a verdict. The rules are fixed and written down; nothing is fitted to the past.", (
        VERDICT, EXP12,
        Term("200-day average", "The average closing price over the last 200 trading days.", "Price above it is an uptrend; below it, a downtrend."),
        Term("RSI", "A 0–100 reading of how fast the price has risen or fallen lately.", "Above 70 is often called overbought (rose quickly), below 30 oversold (fell quickly). Neither predicts a turn.",
             f"<mi>RSI</mi><mo>=</mo><mn>100</mn><mo>−</mo>{frac('<mn>100</mn>', '<mn>1</mn><mo>+</mo>' + txt('average gain ÷ average loss'))}"),
        Term("Bollinger bands", "A band around the 20-day average, two standard deviations wide.", "A price near the upper band is high relative to the last month; near the lower band, low."),
        Term("Fall from peak", "How far the price is below its highest close of the past year.", "−54% means the price has halved from its peak and then some."),
        VOL), methods=(POINTINTIME,)),
    "Forecasts": Guide("Expected return per stock, how past calls scored, and lump sum versus spreading. Estimates with wide error, not promises.", (
        EXP12, SPY,
        Term("Anchor", "The long-run starting point for expected return: the market's own return, before the stock's special signals.", "The page then adds analyst targets and price signals on top."),
        Term("95% range", "The span in which about 19 of 20 outcomes fell in the simulation.", "Roughly 1 in 20 outcomes lands outside it, so a worse result is still possible."),
        Term("Median", "The middle outcome: half the simulated results are above it, half below.", "It is not the most likely outcome, and results can land well away from it."),
        Term("Lump sum vs spreading", "Investing all at once versus in equal parts over months.", "Lump sum has ended ahead more often in history; spreading can feel calmer."),
        PP), methods=(COMBINED, VOLSIZE, POINTINTIME)),
    "Goal": Guide("A range of possible futures for your portfolio, built by reshuffling its own past in blocks. A range, not a forecast.", (
        Term("Fan chart", "A set of simulated paths drawn as bands: the widest band holds 9 in 10 paths, the inner band the middle half, the line the middle path.",
             "Read the band width first; it shows how uncertain the future is."),
        Term("Middle path", "The path where half of the simulated results end higher and half lower.", "It is a midpoint, not a target or a promise."),
        Term("Goal chance", "The share of simulated paths that reach your target by your year.", "60% means 6 of 10 simulated paths reached it. Four did not."),
        Term("Drawdown", "The largest fall from a peak along a path.", "A 36% drawdown turns €1,000 into about €640 before any recovery."),
        Term("Back-test", "A check of how often the past ranges contained what actually happened.", "Near the stated share (90% for the wide band) means the method is honest."),
        SPY), methods=(BOOT, DRIFT, KUPIEC, POINTINTIME)),
    "Allocation": Guide("A basket of money split across your holdings and ideas. Nothing is bought here; it is a way to compare mixes.", (
        Term("Now → after", "Your mix today compared with the mix after the basket's amounts are added.", "Look at which of the four numbers moved and by how much."),
        VOL,
        Term("Expected return", "The model's central estimate for the mix over twelve months.", "A wide-error estimate, not a promise."),
        Term("Technology share", "The part of the mix in technology companies, compared with the cap.", "Above the cap means more concentrated in one sector than you decided."),
        Term("Largest weight", "The biggest single holding's share of the mix.", "A large single weight makes the mix depend on one company."),
        Term("Model's split", "A buy-only division of new money that moves the mix toward its target weights.", "It never sells; it only decides where new money goes.")), methods=(BL, LW, BUYONLY)),
    "Import": Guide("Bring your holdings in from Nordnet. The files are read on your own computer and are not sent anywhere.", (
        Term("Portfolio report (PDF)", "The report you download from Nordnet that lists what you hold.", "It gives positions, quantities and values on the report date."),
        Term("Transactions export (CSV)", "A file of your deposits and withdrawals.", "It lets the desk compute your own return over time."),
        Term("Ticker", "The short code of a stock or fund, such as AAPL.", "Pick or type the right one when the desk cannot match a name."),
        Term("Value and cash", "Value is what the positions were worth on the report date; cash is money not invested.", "Check these against your Nordnet account before saving."))),
}
