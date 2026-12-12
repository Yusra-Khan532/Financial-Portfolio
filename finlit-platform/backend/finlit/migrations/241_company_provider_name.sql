-- Task #657: the data provider's symbol list cuts company names at 35 characters ("Sri Lakshmi Saraswathi Textiles (Ar"). The import now completes
-- such a name from the depository's ISIN list (finlit/company_names.py) and keeps the provider's own name here, so every completed name can be
-- undone, the screener's copy first: UPDATE scores s SET name = c.provider_name, changed_at = now() FROM companies c WHERE c.symbol = s.symbol
-- AND c.provider_name IS NOT NULL AND s.name = c.name; then UPDATE companies SET name = provider_name, provider_name = NULL WHERE provider_name
-- IS NOT NULL. Empty for every other company.
ALTER TABLE companies ADD COLUMN IF NOT EXISTS provider_name text;
