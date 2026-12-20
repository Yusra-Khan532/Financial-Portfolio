-- Task #793 (FinLit AI plan C5, part 2): the switch for BSE's own announcement list, for the companies FinLit lists only on BSE (no NSE code),
-- read by the filing-feed check through the server's exchange relay when BSE refuses the server, each missing filing added to the feed (then
-- given its line like any other). Off until the team switches it on (Console > Data health > Feature switches). Its own file: migration 278
-- (part 1, merged with #1789) runs once per database, so a row added to it would never reach a database that already ran it. Running this
-- twice does nothing (ON CONFLICT DO NOTHING).
INSERT INTO feature_flags (name, enabled) VALUES ('filing_feed_bse', false) ON CONFLICT (name) DO NOTHING;
