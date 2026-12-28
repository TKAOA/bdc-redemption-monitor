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

def _from_exhibit(text):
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
 if any(x.get('metrics',{}).get('estimated_fulfillment') for x in existing):return existing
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
