"""Shared zero-tender result interpretation; no fund-name rules."""
import re

ZERO = re.compile(r'\b(?:no|zero)\s+(?:(?:valid|validly|duly)\s+)?(?:shares|units|tenders|repurchase requests)\b.{0,65}?(?:tendered|received|submitted|under|pursuant)|\b(?:received|reported)\s+no\s+(?:valid\s+)?(?:tenders|repurchase requests)\b|\b(?:total of|aggregate of)\s+zero\s+(?:shares|units)\s+(?:were\s+)?(?:validly\s+)?tendered', re.I)
NO_PURCHASE = re.compile(r'\b(?:will not|does not intend to|shall not|won.t)\s+(?:purchase|repurchase|accept)\s+any\s+(?:shares|units)\b', re.I)
BOILERPLATE = re.compile(r'check the (?:appropriate|following) boxes?|rule 13e-4|rule 13d-2|schedule 13d|kirkland\s*&\s*ellis|tender offer first published', re.I)

def _sentences(text):
    return re.split(r'(?<=[.!?])\s+(?=[A-Z0-9(])', re.sub(r'\s+', ' ', text))

def refine(findings, text, form):
    if form not in ('SC TO-I/A','SC TO-T/A','SC TO-I','SC TO-T','8-K'):
        return findings
    sentences=_sentences(text)
    zero=next((s for s in sentences if ZERO.search(s) and not BOILERPLATE.search(s)),None)
    no_purchase=next((s for s in sentences if NO_PURCHASE.search(s) and not BOILERPLATE.search(s)),None)
    clean=[]
    for f in findings:
        title=f.get('headline','').lower()
        ev=f.get('evidence','')
        if BOILERPLATE.search(ev) and title in ('fund changed offer terms','tender terms changed','repurchase results reported','tender results reported'):
            continue
        if zero and title in ('tender offer amended','tender offer ended','repurchase figures disclosed · review') and not f.get('metrics'):
            continue
        clean.append(f)
    if zero:
        metrics={'requested_shares':'0'}
        if no_purchase:metrics['expected_purchase_shares']='0'
        # Preserve separately extracted expiration and offer limits, without confusing them with requests.
        for f in clean:
            for k in ('expiration_date','offer_limit_percent'):
                if k in f.get('metrics',{}):metrics[k]=f['metrics'][k]
        evidence=zero + (' '+no_purchase if no_purchase and no_purchase!=zero else '')
        detail='No shares or units were validly tendered.' + (' The issuer will not purchase any under this offer.' if no_purchase else '')
        clean=[f for f in clean if f.get('headline','').lower() not in ('no shares tendered','no investors tendered shares')]
        clean.insert(0,{'headline':'zero tender requests reported','detail':detail,'evidence':evidence[:550],
                        'category':'result','period':None,'metrics':metrics,'review_required':True})
    return clean
