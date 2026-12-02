# Short display names

Problem: Yahoo long names ("... Manufacturing Company Limited", "... Sector UCITS ETF USD (Acc)") ran over the next
column in the Analysis list and made funds look alike once cut.

Design:
- `names.short_name(name, ticker)` drops legal forms (Inc., Corporation, Company, Limited, plc, Oyj, Abp, AB (publ),
  ASA, N.V., S.A., SE, AG, Holding(s)) and a leading "The"; for funds it drops "UCITS ETF", "ETF", "Fund", currency
  codes, share classes and the word "Sector", and writes "Information Technology" as "IT", "Emerging Markets" as "EM".
  It never returns an empty name.
- `config/names.toml` `[names]` maps a ticker to an own short name and wins over the rules.
- Tables and cards show the short name; the full name stays as the `title` hover and on the stock's own page.
- CSS safety net: the Analysis name link is one line with an ellipsis, so a name the rules cannot shorten stays in
  its cell.

Used on: Analysis list (desktop table and phone list), Desk watch table, Ideas cards, Forecasts tables, Today holdings.
Checked at 1280 and 390 px with invented long names.
