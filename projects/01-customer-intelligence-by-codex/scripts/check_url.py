"""One bounded live ingestion check. No credentials, no model request."""
import json
from app.evidence import fetch_text
from app import store
try:
    text, url, digest = fetch_text('https://example.com')
    result = {'checked_at':store.now(),'url':url,'status':'passed','text_characters':len(text),'response_hash':digest,'scope':'Single static public HTML page only; does not establish support for other sites.'}
except Exception as error:
    result = {'checked_at':store.now(),'status':'failed','error_type':type(error).__name__,'scope':'No credentials or remote response body logged.'}
(store.ROOT/'outputs'/'url-check.json').write_text(json.dumps(result,indent=2))
print(json.dumps(result))
