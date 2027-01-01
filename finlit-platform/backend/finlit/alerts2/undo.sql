-- Takes the Alerts feature of task #958 out of the database again (migrations 370 and 371). Run by hand, after the switch alerts_v2 is off and after a backup:
-- what members added on the new page goes with it. The old table `alerts` was never changed, so the old page has every old alert.
BEGIN;
DROP TABLE IF EXISTS alert_weekly, alert_message_events, alert_messages, alert_events, alert_rule_state, alert_rules, alert_automatic, alert_settings, whatsapp_contacts,
    company_news, company_news_filings, community_posts, alert_options, alert_testers;
DELETE FROM feature_flags WHERE name = 'alerts_v2';
DELETE FROM schema_migrations WHERE version IN ('370_alerts_v2_switch', '371_alerts_v2_tables');
COMMIT;
