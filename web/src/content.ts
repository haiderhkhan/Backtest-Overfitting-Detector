/** The fixed words of the page. No results here: every number comes from the API. */

export const PROJECT = 'Backtest Overfitting Detector'
export const QUESTION = 'How much should you trust this backtest?'
export const INTRO =
  'A backtest replays a trading idea on past prices. Try enough ideas and one will look great by luck alone. ' +
  'This page puts the best one through three checks. The ideas here are stock-picking rules for the Pakistan Stock Exchange.'

/** What each verdict means for someone who has never seen a backtest. */
export const VERDICT_MEANING: Record<string, string> = {
  PASS: 'All three checks passed. That is a good sign, not a promise.',
  CAUTION: 'Be careful with this result. No check failed, but at least one was weak or could not be worked out.',
  FAIL: 'Do not trust this result yet. At least one check says the winner could just be lucky, or did not stay consistent over time.',
}

/** `short` is the name the texts and tabs use, where they use one. `tab` holds the details. */
export const CARD_HELP: Record<string, { short?: string; tab: string; question: string; meaning: string }> = {
  dsr: {
    short: 'DSR',
    tab: 'dsr',
    question: 'Is it better than luck?',
    meaning:
      'Try enough strategies and one will look great by luck. This asks if the winner is better than that. ' +
      'Near 1, luck is an unlikely reason. Near 0, luck is enough to explain it.',
  },
  pbo: {
    short: 'PBO',
    tab: 'pbo',
    question: 'Did we pick a real winner?',
    meaning:
      'We pick the best strategy on one half of the history and look at it on the other half, again and again. ' +
      'This is how often it landed in the bottom half there. Near 0 is good. 0.5 is a coin flip.',
  },
  decay_ratio: {
    tab: 'walk-forward',
    question: 'Did it stay consistent?',
    meaning:
      'This compares how the winner did in one stretch of time with how it did right after. ' +
      '1 means it kept everything. Near 0 means the edge was gone. ' +
      'It is not a test on new data, because the winner was picked on the full history.',
  },
}

/** "How to read this": one line under the heading of every chart. */
export const CHART_HELP = {
  dsr: 'The second bar is what the luckiest of all those tries would reach with no skill at all. If the winner’s bar is shorter, luck alone could explain it.',
  pbo: 'Every bar counts splits. Left of the 0 line, the winner did worse than the middle strategy. The more bars on the left, the worse.',
  walk: 'Each pair is one stretch of time (grey) and the window right after it (blue). Blue about as high as grey, or higher, is good. Blue far below grey is bad. This is not a test on unseen data, because the winner was picked on the full history.',
  ledger: 'Every bar counts trials. The further right, the better they looked. The dashed line is the highest one, the one we would pick.',
}
export const LUCK_LINE = 'The best of many tries looks good partly by luck.'

export const STEPS = [
  {
    title: 'Log every try',
    text: 'Every version of the strategy is written down, good or bad. Showing only the best one hides how often we tried.',
  },
  {
    title: 'Correct for luck',
    text: 'Ask enough people to flip coins and one will look skilled. The more versions we tried, the higher the bar for the winner.',
  },
  {
    title: 'Test on unseen data',
    text:
      'Pick the best strategy on one half of history, then see how it does on the other half (the PBO check). ' +
      'Walk-forward is different: it only checks if the winner stayed consistent over time.',
  },
]

export const DOUBTS = [
  {
    title: '“Value” is only a stand-in.',
    text: 'There were no old company accounts to use. Here “value” means the share price fell the most over past years. That is a price pattern, not real value data.',
  },
  {
    title: 'The stock list is today’s list.',
    text: 'It holds companies that are still traded now. The ones that shrank or went bust are missing, so the past looks better than it was. This is survivorship bias.',
  },
  {
    title: 'Trading costs are rough.',
    text: 'They are one flat guess per trade, and some early runs had none. Trading shares that few people trade costs more than that.',
  },
  {
    title: 'So every result is an upper bound.',
    text: 'Real trading would most likely have done worse than the numbers on this page.',
  },
]

export const LIMITATIONS_URL =
  'https://github.com/haiderhkhan/Backtest-Overfitting-Detector/blob/main/docs/LIMITATIONS.md'

export const GLOSSARY = [
  {
    term: 'Overfitting',
    text: 'Tuning a strategy until it fits the past so well that it has learned the noise. It looks great on old data and fails on new data.',
  },
  {
    term: 'Sharpe ratio',
    text: 'Return compared with how bumpy the ride was. Higher is better. It can be weekly or annualized (scaled to a year), so always check which one you are reading.',
  },
  {
    term: 'DSR (Deflated Sharpe Ratio)',
    text: 'The chance that the winner’s Sharpe ratio is real, after allowing for how many strategies were tried.',
  },
  {
    term: 'PBO (Probability of Backtest Overfitting)',
    text: 'How often the strategy that was best on one half of the data landed in the bottom half on the other.',
  },
  {
    term: 'Walk-forward',
    text: 'Compare how the winner did in one stretch of time with the next stretch, then move on and repeat. This checks if it stayed consistent over time, not how it does on new data. The decay ratio says how much of the Sharpe was kept.',
  },
  {
    term: 'Survivorship bias',
    text: 'Looking only at companies that are still around. The ones that went bust are left out, so the past looks better than it was.',
  },
]
