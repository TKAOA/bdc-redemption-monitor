"""Conservative, fund-agnostic tender amendment classification and evidence cleanup."""
import re

def _finding(headline, detail, evidence, metrics):
    return dict(headline=headline, detail=detail[:230], evidence=evidence[:550], category='tender', period=None, metrics=metrics, review_required=True)

def _sentences(text):
    return re.split(r'(?<=[.!?])\s+(?=[A-Z0-9(])', re.sub(r'\s+', ' ', text))

def extract(text):
    sents=_sentences(text)
    # Require a substantive action attached to the number, never infer demand from an offer limit.
    requested=None; intended=None; fulfillment=None; count=None; evidence=[]
    for s in sents:
        if re.search(r'Kirkland\s*&\s*Ellis|Date Tender Offer First Published|Check the (?:following )?box|SCHEDULE TO TENDER OFFER STATEMENT',s,re.I):
            continue
        if re.search(r'\b(?:tendered|repurchase requests|shares tendered)\b',s,re.I):
            m=re.search(r'(?:tendered|requests? (?:for|representing|equivalent to))[^.;]{0,140}?(\d+(?:\.\d+)?)\s*%\s+of\s+(?:the\s+)?(?:shares|units)\s+outstanding',s,re.I)
            if not m:
                m=re.search(r'(\d+(?:\.\d+)?)\s*%\s+of\s+(?:the\s+)?(?:outstanding\s+)?(?:shares|units)[^.;]{0,100}?(?:tendered|requested)',s,re.I)
            if m and requested is None: requested=m.group(1)+'%'; evidence.append(s)
            n=re.search(r'([\d,]{5,})\s+(?:shares|units)\s+(?:were\s+)?(?:duly\s+|validly\s+)?tendered',s,re.I)
            if n and count is None:count=n.group(1);evidence.append(s)
        if re.search(r'\b(?:intends? to accept|expects? to repurchase|will accept|estimated repurchases|repurchase approximately)\b',s,re.I):
            m=re.search(r'(\d+(?:\.\d+)?)\s*%\s+of\s+(?:the\s+)?(?:shares|units)\s+outstanding',s,re.I)
            if not m:m=re.search(r'(\d+(?:\.\d+)?)\s*%\s+of\s+(?:outstanding\s+)?(?:shares|units)',s,re.I)
            if m and intended is None:intended=m.group(1)+'%';evidence.append(s)
        if re.search(r'(?:fulfill|satisfy|repurchase|accept)',s,re.I):
            m=re.search(r'(\d+(?:\.\d+)?)\s*%\s+of\s+(?:the\s+)?(?:tender(?:ed)?|requested)\s+(?:shares|units|amounts|requests)',s,re.I)
            if m and fulfillment is None:fulfillment=m.group(1)+'%';evidence.append(s)
        if re.search(r'\ball\s+(?:valid\s+)?tenders\b.{0,80}\b(?:honor|accept|fulfill)|\bhonor\s+all\s+(?:valid\s+)?tenders',s,re.I):
            fulfillment='100%';evidence.append(s)
    if not any((requested,intended,fulfillment,count)):return []
    metrics={}
    if count:metrics['requested_shares']=count
    if requested:metrics['requested_percent']=requested
    if intended:metrics['expected_repurchase_percent']=intended
    if fulfillment:metrics['estimated_fulfillment']=fulfillment
    parts=[]
    if requested:parts.append('tender requests '+requested+' of outstanding shares/units')
    if count:parts.append(count+' shares/units tendered')
    if intended:parts.append('intended repurchases '+intended+' of outstanding shares/units')
    if fulfillment:parts.append('expected fulfillment '+fulfillment)
    return [_finding('preliminary tender activity disclosed','; '.join(parts)+'.',' '.join(dict.fromkeys(evidence)),metrics)]

def clean(findings,text):
    substantive=extract(text)
    bad=('Kirkland & Ellis','Date Tender Offer First Published','Check the following box','SCHEDULE TO TENDER OFFER STATEMENT')
    retained=[f for f in findings if not (any(b.lower() in f.get('evidence','').lower() for b in bad) and f.get('headline','').lower() in ('repurchase results reported','fund changed offer terms','tender results reported','tender offer amended'))]
    if substantive:
        retained=[f for f in retained if f.get('headline','').lower() not in ('tender offer amended','repurchase demand update: 5% of outstanding shares')]
        # Do not overwrite a substantive existing extraction; add only missing keys.
        existing_keys={k for f in retained for k in f.get('metrics',{})}
        if not all(k in existing_keys for k in substantive[0]['metrics']):retained.insert(0,substantive[0])
    return retained
