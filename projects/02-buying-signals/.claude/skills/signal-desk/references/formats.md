# File formats

candidates.json: {"rows": [{"type": "hiring_outbound|sales_leader_hiring|funding", "title", "company", "domain", "domain_source", "country", "location", "source_url", "fetch_tool", "fetched_at", "posted_at", "board_status": "open|unverified", "source", "remote", "stage", "query", "note"}]}

extraction.json: {"accounts": [{"domain", "snapshot": "evidence/<file>.md", "source_url", "hook": "<5-12 verbatim words>", "fit": [{"rule", "quote"}], "classes": [{"code", "quote"}], "signals": [{"source_url" | "signal_id", "quote", "tools": [], "tools_quote"}]}]}

skeptic.json: {"reviews": [{"domain", "verdict": "keep|downgrade|drop", "signal_ids": [], "reason_code", "note"}]}

angles.json: {"angles": [{"domain", "angle_id", "reason"}]}
