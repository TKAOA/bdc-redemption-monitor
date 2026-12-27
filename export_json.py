import json
from pathlib import Path
root=Path(__file__).resolve().parents[1]/'data'
data=json.loads((root/'filings.json').read_text(encoding='utf-8'))
for feed in ('offers','results','quarterly'):
    subset={'updated_at':data['updated_at'],'filings':[r for r in data['filings'] if feed in r['feeds']]}
    (root/(feed+'.json')).write_text(json.dumps(subset,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
