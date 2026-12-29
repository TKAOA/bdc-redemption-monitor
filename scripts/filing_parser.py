"""Evidence-first SEC filing parser. All values are candidates, not verified final results."""
import re
from datetime import datetime
from html.parser import HTMLParser
from html import unescape
PARSER_VERSION=11
class Text(HTMLParser):
    def __init__(self):super().__init__();self.parts=[];self.skip=0
    def handle_starttag(self,tag,attrs):
        if tag in ('script','style'):self.skip+=1
        if tag in ('p','div','tr','td','li','br','h1','h2','h3'):self.parts.append(' ')
    def handle_endtag(self,tag):
        if tag in ('script','style'):self.skip=max(0,self.skip-1)
        if tag in ('p','div','tr','td','li','br','h1','h2','h3'):self.parts.append(' ')
    def handle_data(self,data):
        if not self.skip:self.parts.append(data)
def html_text(content):
    p=Text();p.feed(content.decode('utf-8','replace'))
    return re.sub(r'\s+',' ',unescape(' '.join(p.parts))).strip()
MONTHS=r'(?:January|February|March|April|May|June|July|August|September|October|November|December)'
DATE=re.compile(r'\b'+MONTHS+r'\s+\d{1,2},?\s+20\d{2}\b',re.I)
ROW=re.compile(r'\b(December|March|June|September)\s+(30|31),?\s+(20\d{2})\s*(?:\(\d+\))?\s+([\d,]+)\s+(\d{1,2}(?:\.\d+)?)\s*%\s+\$?\s*([\d,.]+)\s+\$?\s*([\d,]+)',re.I)
ITEM=re.compile(r'\bItem\s+(1\.01|1\.02|2\.02|2\.03|5\.02|7\.01|8\.01)\b',re.I)
ITEM_NAMES={'1.01':'material agreement disclosed','1.02':'agreement termination disclosed','2.02':'financial results furnished','2.03':'financial obligation disclosed','5.02':'leadership change disclosed','7.01':'regulation FD disclosure furnished','8.01':'other corporate event disclosed'}
EVENTS=[
 ('no shares tendered',r'\bno shares (?:were |have been )?(?:validly )?tendered\b|\bno (?:valid )?(?:tenders|repurchase requests)\b','result'),
 ('no shares accepted',r'\baccepted no shares\b|\bno shares (?:were )?accepted for (?:purchase|repurchase)\b','result'),
 ('tender offer expired',r'\b(?:tender|repurchase) offer (?:has )?expired\b|\bexpiration of (?:the |its )?(?:tender|repurchase) offer\b','result'),
 ('tender results reported',r'\b(?:final|preliminary) results of (?:the |its )?(?:tender|repurchase) offer\b','result'),
 ('tender terms changed',r'\b(?:amended|extended) (?:the |its )?(?:tender|repurchase) offer\b','offer'),
 ('credit facility updated',r'\b(?:entered into|amended|extended|terminated)\b.{0,95}\b(?:credit facility|credit agreement)\b','corporate'),
 ('distribution announced',r'\b(?:declared|announced)\b.{0,90}\b(?:dividend|distribution)\b','corporate'),
]
# Extract only when number is attached to a defined action; never pick the first number in a table.
NUM=r'([\d][\d,]*(?:\.\d+)?)'
SHARE_PATTERNS=[
 ('requested_shares',re.compile(r'(?:an aggregate of |approximately |total of )?'+NUM+r'\s+(?:common )?shares\s+(?:were |have been )?(?:validly )?(?:tendered|submitted|requested)',re.I)),
 ('requested_shares',re.compile(r'(?:shareholders|investors)\s+(?:validly )?tendered\s+(?:an aggregate of |approximately )?'+NUM+r'\s+(?:common )?shares',re.I)),
 ('repurchased_shares',re.compile(r'(?:repurchased|purchased|accepted for (?:purchase|repurchase))\s+(?:an aggregate of |approximately )?'+NUM+r'\s+(?:common )?shares',re.I)),
 ('repurchased_shares',re.compile(NUM+r'\s+(?:common )?shares\s+(?:were |have been )?(?:repurchased|purchased|accepted for (?:purchase|repurchase))',re.I)),
]
OFFER_LIMIT=re.compile(r'(?:offer(?:ing)? to repurchase|up to|maximum of|not more than)[^.;]{0,110}?(\d+(?:\.\d+)?)\s*%\s+of\s+(?:the |our |its )?(?:outstanding|common|shares|net asset value|NAV)',re.I)
NAV_VALUE=re.compile(r'(?:aggregate (?:purchase price|net asset value)|total purchase price|net asset value of (?:the )?shares (?:repurchased|purchased))[^.;]{0,80}?\$\s*([\d,.]+)\s*(million|billion|thousand)?',re.I)
EXPIRATION=re.compile(r'(?:offer (?:will )?expir(?:e|es|ed)|expiration date|offer expiration|tender deadline)[^.;]{0,90}',re.I)

def finding(headline,detail,evidence,category='tender',period=None,metrics=None):
    return {'headline':headline,'detail':detail[:230],'evidence':evidence[:550],'category':category,'period':period,'metrics':metrics or {},'review_required':True}

def parse(content,form,filing_date):
    text=html_text(content)
    if len(text)<80:raise ValueError('SEC document contained insufficient readable text')
    if form in ('10-Q','10-K'):
        rows=[]
        for m in ROW.finditer(text):
            preceding=text[max(0,m.start()-900):m.start()]
            if not re.search(r'share repurchases completed|repurchase pricing date|shares repurchased',preceding,re.I):continue
            try:
                period=datetime.strptime(' '.join(m.group(i) for i in (1,2,3)),'%B %d %Y').date()
                if period.isoformat()>filing_date or float(m.group(5))>100:continue
            except ValueError:continue
            rows.append((period,m))
        if not rows:return []
        period,m=max(rows,key=lambda x:x[0])
        metrics={'repurchased_shares':m.group(4),'repurchased_percent':m.group(5)+'%','price_per_share':'$'+m.group(6),'reported_amount':m.group(7)+' (units as filed)'}
        return [finding('repurchases for '+period.strftime('%b %d, %Y'),f'{m.group(4)} shares repurchased ({m.group(5)}% of outstanding shares) at ${m.group(6)} per share.',m.group(0),'repurchase',period.isoformat(),metrics)]
    sentences=re.split(r'(?<=[.!?])\s+(?=[A-Z0-9(])',text)
    events=[];seen=set()
    for title,pattern,category in EVENTS:
        for sentence in sentences:
            if 25<len(sentence)<750 and re.search(pattern,sentence,re.I):
                events.append(finding(title,sentence,sentence,category))
                seen.add(title);break
    # Strongest qualitative outcome first, with a short factual line.
    metrics={};sources={}
    for sentence in sentences:
        if not 30<len(sentence)<750:continue
        if not re.search(r'tender|repurchas|offer|NAV|purchase price',sentence,re.I):continue
        if re.search(r'\bno shares (?:were |have been )?(?:validly )?tendered\b',sentence,re.I):
            metrics['requested_shares']='0';sources['requested_shares']=sentence
        if re.search(r'\baccepted no shares\b|\bno shares (?:were )?accepted\b',sentence,re.I):
            metrics['repurchased_shares']='0';sources['repurchased_shares']=sentence
        for label,pat in SHARE_PATTERNS:
            m=pat.search(sentence)
            if m and label not in metrics:metrics[label]=m.group(1);sources[label]=sentence
        m=OFFER_LIMIT.search(sentence)
        if m and 'offer_limit_percent' not in metrics:metrics['offer_limit_percent']=m.group(1)+'%';sources['offer_limit_percent']=sentence
        m=NAV_VALUE.search(sentence)
        if m and 'purchase_value' not in metrics:metrics['purchase_value']='$'+m.group(1)+((' '+m.group(2)) if m.group(2) else ' (units as filed)');sources['purchase_value']=sentence
        m=EXPIRATION.search(sentence)
        if m and 'expiration_date' not in metrics:
            date=DATE.search(sentence[m.start():m.end()+70])
            if date:metrics['expiration_date']=date.group(0);sources['expiration_date']=sentence
    if form in ('SC TO-I','SC TO-T') and not any(x['headline']=='tender offer filed' for x in events):
        events.insert(0,finding('tender offer filed','New tender offer disclosed. Review the terms and dates below.','SEC Form '+form,'offer'))
    if metrics:
        order=['requested_shares','repurchased_shares','offer_limit_percent','purchase_value','expiration_date']
        detail=' · '.join(k.replace('_',' ')+': '+metrics[k] for k in order if k in metrics)
        evidence=' '.join(dict.fromkeys(sources.values()))[:550]
        events.insert(0,finding('repurchase figures disclosed · review',detail,evidence,'tender',None,metrics))
    if not events and form in ('SC TO-I','SC TO-T'):
        events=[finding('tender offer filed','New tender-offer filing. Specific terms were not reliably extracted; review the original SEC document.','Form '+form,'offer')]
    if not events and form in ('SC TO-I/A','SC TO-T/A'):
        events=[finding('tender offer amended','Amendment filed. The change or outcome was not reliably extracted; review the original SEC document.','Form '+form,'tender')]
    if not events and form=='8-K':
        m=ITEM.search(text)
        if m:events=[finding(ITEM_NAMES[m.group(1)]+' · item '+m.group(1),'See the SEC filing for event details.','SEC Form 8-K item '+m.group(1),'corporate')]
    return events[:3]

def results_8k(findings):
    confirmed_results = {
        "no shares tendered",
        "no shares accepted",
        "zero tender requests reported",
        "tender results disclosed",
    }

    for finding in findings:
        headline = finding.get("headline", "").strip().lower()

        if headline in confirmed_results:
            return True

    return False
    
# BAT_REFERENCE_ADAPTER_V1
from bat_reference_extract import spot_news as _bat_spot_news, quarterly_synopsis as _bat_quarterly_synopsis, tender_result_evidence as _bat_tender_results
_original_parse = parse

def parse(content, form, filing_date):
    findings = _original_parse(content, form, filing_date)
    text = html_text(content) if isinstance(content, bytes) else str(content)
    existing = {f.get('headline', '').lower() for f in findings}
    additions = []
    for headline, evidence in _bat_spot_news(text, form):
        if headline.lower() not in existing and evidence.strip():
            additions.append(finding(headline, evidence[:260], evidence[:650], 'corporate'))
            existing.add(headline.lower())
    if form in ('10-Q', '10-K'):
        for label, evidence in _bat_quarterly_synopsis(text):
            if label.lower() not in existing and evidence.strip():
                additions.append(finding(label, evidence[:260], evidence[:650], 'quarterly'))
                existing.add(label.lower())
    if form == '8-K':
        for evidence in _bat_tender_results(text):
            headline = 'tender results disclosed'
            if headline not in existing:
                additions.insert(0, finding(headline, evidence[:260], evidence[:650], 'result'))
                existing.add(headline)
    return (findings + additions)[:8]


# OPTION1_INTERPRETER_V1
from redemption_interpreter import clean_findings as _interpret_findings
_before_option1_parse = parse

def parse(content, form, filing_date):
    findings = _before_option1_parse(content, form, filing_date)
    text = html_text(content) if isinstance(content, bytes) else str(content)
    return _interpret_findings(findings, text, form)

# Context-aware result classification supersedes the older keyword-only classifier.
_prior_results_8k = results_8k
def results_8k(findings):
    return any(f.get('category') == 'result' and f.get('headline') not in ('tender results reported', 'tender results disclosed')
               or f.get('headline') in ('tender results disclosed', 'tender results reported') and
                  not any(x.get('headline') == 'Final tender results pending' for x in findings)
               or f.get('metrics', {}).get('requested_percent') for f in findings)

# Remove administrative Schedule TO headings from the news feed.
_before_heading_cleanup = parse
def parse(content, form, filing_date):
    findings = _before_heading_cleanup(content, form, filing_date)
    if form in ('SC TO-I/A', 'SC TO-T/A'):
        findings = [f for f in findings if not (
            f.get('headline','').lower() in ('fund changed offer terms','repurchase results reported')
            and ('SCHEDULE TO' in f.get('evidence','').upper() or 'check the following box' in f.get('evidence','').lower())
        )]
    return findings

# AMENDMENT_GUARD_V1: substantive evidence before administrative headings
from amendment_guard import clean as _clean_amendment
_before_amendment_guard = parse
def parse(content, form, filing_date):
    findings = _before_amendment_guard(content, form, filing_date)
    if form in ('SC TO-I/A', 'SC TO-T/A'):
        return _clean_amendment(findings, html_text(content) if isinstance(content, bytes) else str(content))
    return findings

# ZERO_TENDER_GUARD_V1
from zero_tender_guard import refine as _refine_zero_tenders
_previous_zero_parse = parse
def parse(content, form, filing_date):
    findings = _previous_zero_parse(content, form, filing_date)
    text = html_text(content) if isinstance(content, bytes) else str(content)
    return _refine_zero_tenders(findings, text, form)
