"""Scheduled EDGAR ingestion; stores results in a static JSON file for GitHub Pages."""
import csv,json,os,time,urllib.request,urllib.error
from datetime import datetime,timezone,timedelta
from pathlib import Path
from filing_parser import parse,results_8k
from filing_enrichment import enrich_tender_amendment,PARSER_VERSION
ROOT=Path(__file__).resolve().parents[1]
DATA=ROOT/'data'
USER_AGENT=os.environ.get('SEC_USER_AGENT','').strip()
if not USER_AGENT or '@' not in USER_AGENT:raise SystemExit('Set SEC_USER_AGENT to a descriptive name and genuine contact email')
LAST=0.0
FORMS={'SC TO-I','SC TO-I/A','SC TO-T','SC TO-T/A','8-K','10-Q','10-K','6-K'}
CUTOFF=(datetime.now(timezone.utc).date()-timedelta(days=30)).isoformat()
MAX_DOCS=int(os.environ.get('MAX_DOCS','100'))

def fetch(url):
    global LAST
    pause=1.15-(time.monotonic()-LAST)
    if pause>0:time.sleep(pause)
    LAST=time.monotonic()
    req=urllib.request.Request(url,headers={'User-Agent':USER_AGENT,'Accept-Encoding':'identity','Accept':'application/json,text/html,*/*'})
    try:
        with urllib.request.urlopen(req,timeout=35) as r:
            if r.status!=200:raise RuntimeError('HTTP '+str(r.status))
            data=r.read(12_000_001)
            if len(data)>12_000_000:raise ValueError('SEC document over 12 MB cap')
            return data
    except urllib.error.HTTPError as e:
        raise RuntimeError(f'SEC HTTP {e.code} for {url}') from e

def main():
    funds=list(csv.DictReader((DATA/'funds.csv').open(encoding='utf-8',newline='')))
    output=DATA/'filings.json'
    try:previous=json.loads(output.read_text(encoding='utf-8'))
    except (FileNotFoundError,ValueError):previous={}
    records={r['accession']:r for r in previous.get('filings',[]) if r['filing_date']>=CUTOFF}
    errors=[]
    for i,f in enumerate(funds,1):
        print(f'discover {i}/{len(funds)} {f["name"]}',flush=True)
        try:
            submission=json.loads(fetch(f'https://data.sec.gov/submissions/CIK{int(f["cik"]):010d}.json'))
            recent=submission.get('filings',{}).get('recent',{})
            for accession,day,form,doc in zip(*(recent.get(k,[]) for k in ('accessionNumber','filingDate','form','primaryDocument'))):
                if day<CUTOFF or form not in FORMS:continue
                if accession in records:continue
                records[accession]={'accession':accession,'fund':f['name'],'cik':f['cik'],'form':form,'filing_date':day,'url':f'https://www.sec.gov/Archives/edgar/data/{int(f["cik"])}/{accession.replace("-","")}/{doc}','state':'queued','findings':[]}
        except Exception as e:errors.append({'fund':f['name'],'message':str(e)})
    def priority(r):
        form=r['form']
        return 0 if form in ('SC TO-I/A','SC TO-T/A') else 1 if form in ('SC TO-I','SC TO-T') else 2 if form=='8-K' else 3
    pending=sorted((r for r in records.values() if r['state']!='read' or r.get('parser_version',0)<PARSER_VERSION or (r['form'] in ('SC TO-I/A','SC TO-T/A') and r.get('exhibit_enrichment_version',0)<1)),key=lambda r:(priority(r),-int(r['filing_date'].replace('-',''))))
    for n,r in enumerate(pending[:MAX_DOCS],1):
        print(f'parse {n}/{min(MAX_DOCS,len(pending))} {r["form"]} {r["fund"]}',flush=True)
        try:
            r['findings']=parse(fetch(r['url']),r['form'],r['filing_date'])
            if r['form'] in ('SC TO-I/A','SC TO-T/A'):
                r['findings']=enrich_tender_amendment(r, r['findings'], fetch)
                r['exhibit_enrichment_version']=1
            r['state']='read';r['parser_version']=PARSER_VERSION;r.pop('error',None)
        except Exception as e:
            r['state']='error';r['error']=str(e)
    items=sorted(records.values(),key=lambda r:(r['filing_date'],r['accession']),reverse=True)
    for r in items:
        r['feeds']=(['offers'] if r['form'] in ('SC TO-I','SC TO-T') else ['results'] if r['form'] in ('SC TO-I/A','SC TO-T/A') else ['quarterly'])
        if r['form']=='8-K' and results_8k(r.get('findings',[])):r['feeds'].append('results')
    data={'updated_at':datetime.now(timezone.utc).isoformat(),'cutoff':CUTOFF,'fund_count':len(funds),'pending':sum(r['state']!='read' for r in items),'errors':errors,'filings':items}
    output.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(f'wrote {len(items)} filings; {data["pending"]} pending; {len(errors)} discovery errors')
    if errors and len(errors)==len(funds):raise SystemExit('All SEC company discovery requests failed; see data/filings.json errors')

if __name__=='__main__':main()
