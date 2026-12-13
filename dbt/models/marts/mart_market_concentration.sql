-- Herfindahl-Hirschman index (sum of squared percentage shares, 0 to 10,000) and the leader's share, by
-- market and quarter. Above 2,500 is what competition authorities usually call highly concentrated.
select
    as_of,
    market,
    round(sum(share_pct * share_pct)) as hhi,
    max(share_pct) as leader_share_pct,
    (array_agg(entity order by share_pct desc))[1] as leader,
    (array_agg(share_pct order by share_pct desc))[2] as second_share_pct,
    (array_agg(entity order by share_pct desc))[2] as second,
    count(*) filter (where share_pct > 0) as players,
    min(source) as source
from {{ ref('mart_market_shares') }}
group by 1, 2
