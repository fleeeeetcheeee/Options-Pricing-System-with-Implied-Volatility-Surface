-- Run from the repository root with sqlite3 -batch :memory: < this file.
.bail on
.import --csv data/raw/2022-07-01_options.csv quotes
.headers on
.mode csv
.separator , "\n"

WITH legs AS (
    SELECT substr(contract, 1, length(contract) - 15) AS root,
           expiration, settlement_time, CAST(strike AS REAL) AS strike,
           type, CAST(bid AS REAL) AS bid, CAST(ask AS REAL) AS ask,
           CAST(bid_size AS INTEGER) > 0 AND CAST(ask_size AS INTEGER) > 0 AS sized
    FROM quotes
    WHERE quote_date = '2022-07-01' AND expiration > quote_date
      AND style = 'E' AND root IN ('SPX', 'SPXW')
), strikes AS (
    SELECT root, expiration, settlement_time, strike, count(*) AS legs,
           count(*) = 2 AND count(DISTINCT type) = 2
               AND min(bid > 0 AND ask >= bid AND sized) AS usable,
           max(bid) FILTER (WHERE type = 'call') AS call_bid,
           max(ask) FILTER (WHERE type = 'call') AS call_ask,
           max(bid) FILTER (WHERE type = 'put') AS put_bid,
           max(ask) FILTER (WHERE type = 'put') AS put_ask
    FROM legs
    GROUP BY root, expiration, settlement_time, strike
)
SELECT root, expiration, settlement_time, sum(legs) AS contracts,
       count(*) AS listed_strikes, sum(usable) AS usable_pairs,
       min(strike) FILTER (WHERE usable) AS min_paired_strike,
       max(strike) FILTER (WHERE usable) AS max_paired_strike,
       count(*) FILTER (WHERE usable AND call_bid > put_ask) AS below_forward,
       count(*) FILTER (WHERE usable AND put_bid > call_ask) AS above_forward,
       count(*) FILTER (WHERE usable AND call_bid <= put_ask
                                 AND put_bid <= call_ask) AS ambiguous
FROM strikes
GROUP BY root, expiration, settlement_time
ORDER BY expiration, root;
