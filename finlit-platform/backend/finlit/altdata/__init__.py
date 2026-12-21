"""Task #826 (FinLit AI plan A9): official alternate data, by month, linked to the industries each figure describes.

  series.py          the catalog: each series, its unit, its family (source) and the Learn industries it describes
  store.py           alt_point (a value per series and month, never overwritten: a new value supersedes the old) and alt_source (each family's state)
  readers/gst.py     GST collections: the GST Network's monthly release (gross, domestic, imports, refunds, net), checked by its own sums
  readers/vehicles.py vehicle registrations: FADA's monthly retail release (VAHAN's registrations by category), checked by the categories' sum
  readers/amfi.py    mutual fund flows: AMFI's monthly industry report, already stored by FinLit (mf_industry_months)
  readers/cea.py     power (task #894): CEA's monthly generation (npp.gov.in, GWh, by fuel class), installed capacity (npp.gov.in, MW, by mode and
                     sector) and peak demand (cea.nic.in), each found at its monthly address and checked by its own sums
  readers/upi.py     UPI: NPCI (robots.txt), PIB (403), the Department of Financial Services (no answer) and RBI ("unauthorised") refuse: recorded
  job.py             the nightly `alt-data` job
  api.py             /api/alt-data, /api/alt-data/series/{key}, /api/alt-data/industry/{doc_id}
"""
