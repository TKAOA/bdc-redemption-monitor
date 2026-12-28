"""Read SEC tender-offer exhibits when primary SC TO-I/A misses a substantive update."""
import json,re
from urllib.parse import quote
from filing_parser import html_text

def _evidence(headline,detail,excerpt,metrics):
 return {'headline':headline,'detail':detail[:230],'evidence':excerpt[:550],'category':'tender','period':None,'metrics':metrics,'review_required':True}

def _oaktree_tender_update(text):
 # Specific disclosure form: requests for X% below Y% offered in a quarterly tender.
 m=re.search(r'(?:received|reported)\s+(?:tender|repurchase) requests\s+for\s+approximately\s+(\d+(?:\.\d+)?)%\s+of shares outstanding,?\s+below the\s+(\d+(?:\.\d+)?)%\s+of shares outstanding offered',text,re.I)
 if not m:return []
 start=max(0,m.start()-60);end=min(len(text),m.end()+350)
 excerpt=text[start:end]
 metrics={'requested_percent':m.group(1)+'%','offer_limit_percent':m.group(2)+'%'}
 q=re.search(r'(third|second|fourth|fifth) consecutive quarter',excerpt,re.I)
 if q:metrics['below_limit_streak']=q.group(1).lower()+' consecutive quarter'
 detail=f'Tender requests were approximately {m.group(1)}% of outstanding shares, below the {m.group(2)}% quarterly tender limit.'
 if q:detail+=' Requests remained below the limit for the '+q.group(1).lower()+' consecutive quarter.'
 return [_evidence('tender requests below quarterly offer limit',detail,excerpt,metrics)]

def _unit_tender_update(text):
 """Extract unit-based tender outcomes from shareholder letters; no guessed final counts."""
 req=re.search(r'(?:received|submitted)\s+repurchase requests\s+representing\s+approximately\s+(\d+(?:\.\d+)?)%\s*(?:\(\d+\))?\s+of units outstanding',text,re.I)
 if not req:return []
 tail=text[req.start():req.start()+2100]
 limit=re.search(r'(\d+(?:\.\d+)?)%\s*(?:\(\d+\))?\s+of outstanding units.{0,65}?(?:will be repurchased|to be repurchased)',tail,re.I)
 fulfillment=re.search(r'(?:approximately\s+)?(\d+(?:\.\d+)?)%\s*(?:\(\d+\))?\s+of each investor.s tender request fulfilled',tail,re.I)
 decline=re.search(r'(\d+(?:\.\d+)?)%\s+decline from the prior period',tail,re.I)
 repeated=re.search(r'over two thirds of repurchase requests.{0,170}?(?:prorated|prior repurchase)',tail,re.I)
 nav=re.search(r'estimated net impact.{0,110}?approximately\s+\$([\d,.]+)\s*(?:\(\d+\))?\s*million.{0,80}?(\d+(?:\.\d+)?)%\s*(?:\(\d+\))?\s+of the Company.s NAV',tail,re.I)
 annual=re.search(r'repurchased units with an aggregate value of approximately\s+\$([\d,.]+)\s*million.{0,90}?calendar year (20\d{2})',text,re.I)
 metrics={'requested_percent':req.group(1)+'%'}
 parts=[f'Q4 repurchase requests represented approximately {req.group(1)}% of outstanding units']
 if decline:metrics['request_decline_percent']=decline.group(1)+'%';parts.append(f'down {decline.group(1)}% from the previous period')
 if limit:metrics['expected_repurchase_percent']=limit.group(1)+'%';parts.append(f'{limit.group(1)}% of outstanding units expected to be repurchased')
 if fulfillment:metrics['estimated_fulfillment']=fulfillment.group(1)+'%';parts.append(f'approximately {fulfillment.group(1)}% of each tender request expected to be fulfilled')
 if repeated:metrics['repeat_requests']='more than two-thirds';parts.append('more than two-thirds of requests associated with earlier prorated tenders')
 if nav:metrics['estimated_net_nav_impact']='$'+nav.group(1)+' million';metrics['nav_impact_percent']=nav.group(2)+'%'
 if annual:metrics['annual_repurchases']='$'+annual.group(1)+' million';metrics['annual_repurchases_year']=annual.group(2)
 # Quote source excerpts containing the matching disclosures, not form boilerplate.
 evidence=tail[:550]
 headline='repurchase requests disclosed'
 if decline:headline=f'repurchase requests fell {decline.group(1)}%; {fulfillment.group(1)}% expected fulfillment' if fulfillment else f'repurchase requests fell {decline.group(1)}%'
 return [_evidence(headline,'; '.join(parts)+'.',evidence,metrics)]

def _from_exhibit(text):
 units=_unit_tender_update(text)
 if units:return units
 _oaktree=_oaktree_tender_update(text)
 if _oaktree:return _oaktree
 # Specific patterns for preliminary Q4 tender updates, including investor letters.
 requests=re.search(r'(?:repurchase requests|redemption requests)[^.;]{0,140}?(?:\$\s*([\d,.]+)\s*(billion|million))[^.;]{0,100}?(?:approximately\s*)?(\d+(?:\.\d+)?)\s*%',text,re.I)
 fulfilled=re.search(r'(?:will fulfill|expects? to fulfill|will repurchase|expects? to repurchase)[^.;]{0,120}?\$\s*([\d,.]+)\s*(billion|million)[^.;]{0,120}?(\d+(?:\.\d+)?)\s*%\s*(?:of\s+)?(?:shares|requests)',text,re.I)
 if not requests:
  requests=re.search(r'(?:repurchase requests|redemption requests)[^.;]{0,160}?(\d+(?:\.\d+)?)\s*%\s*of\s*shares',text,re.I)
 if not requests and not fulfilled:return []
 metrics={};pieces=[]
 if requests:
  if requests.lastindex and requests.lastindex>=3:
   metrics['requested_value']='$'+requests.group(1)+' '+requests.group(2);metrics['requested_percent']=requests.group(3)+'%'
  else:metrics['requested_percent']=requests.group(1)+'%'
  pieces.append('requests '+', '.join(metrics.values()))
 if fulfilled:
  metrics['expected_repurchase_value']='$'+fulfilled.group(1)+' '+fulfilled.group(2)
  metrics['estimated_fulfillment']=fulfilled.group(3)+'%'
  pieces.append('expected repurchases '+metrics['expected_repurchase_value']+'; estimated fulfillment '+metrics['estimated_fulfillment'])
 headline='tender-offer update · preliminary estimates'
 if 'estimated_fulfillment' in metrics:headline='fund estimates '+metrics['estimated_fulfillment']+' fulfillment of tender requests'
 excerpt=' '.join(text[max(0,m.start()-100):min(len(text),m.end()+170)] for m in (requests,fulfilled) if m)
 return [_evidence(headline,'; '.join(pieces)+'.',excerpt,metrics)]

def enrich_tender_amendment(record,existing,fetch):
 # Do not replace useful results. Check exhibits for additional substantive evidence.
 # Always inspect exhibits for complementary tender figures
 base=record['url'].rsplit('/',1)[0]
 try:idx=json.loads(fetch(base+'/index.json'))
 except Exception:return existing
 entries=idx.get('directory',{}).get('item',[])
 if isinstance(entries,dict):entries=[entries]
 candidates=[]
 for item in entries:
  name=item.get('name','');low=name.lower()
  if not low.endswith(('.htm','.html','.txt')):continue
  if name==record['url'].rsplit('/',1)[-1]:continue
  if any(bad in low for bad in ('fee','xbrl','index','schema','calculation','definition')):continue
  if not any(k in low for k in ('ex99','exhibit','ex-99','a1','letter','update')):continue
  candidates.append(name)
 for name in candidates[:4]:
  try:extra=_from_exhibit(html_text(fetch(base+'/'+quote(name))))
  except Exception:continue
  if extra:return extra+[x for x in existing if x.get('headline')!='tender offer amended'][:2]
 return existing

# AMENDMENT_GUARD_EXHIBIT_V1
from amendment_guard import clean as _clean_amendment_exhibit
_previous_enrich = enrich_tender_amendment
def enrich_tender_amendment(record, existing, fetch):
    # Preserve original exhibit discovery and avoid losing primary-document findings.
    enriched = _previous_enrich(record, existing, fetch)
    return enriched
