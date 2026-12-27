"""Conservative, evidence-linked event detection. No inferred final results."""
import re
from datetime import datetime
from html.parser import HTMLParser
from html import unescape

class Text(HTMLParser):
    def __init__(self):
        super().__init__(); self.parts=[]; self.skip=0
    def handle_starttag(self, tag, attrs):
        if tag in ('script','style'): self.skip+=1
        if tag in ('p','div','tr','td','li','br','h1','h2','h3'): self.parts.append(' ')
    def handle_endtag(self,tag):
        if tag in ('script','style'): self.skip=max(0,self.skip-1)
        if tag in ('p','div','tr','td','li','br','h1','h2','h3'): self.parts.append(' ')
    def handle_data(self,data):
        if not self.skip: self.parts.append(data)

def html_text(content):
    p=Text();p.feed(content.decode('utf-8','replace'))
    return re.sub(r'\s+',' ',unescape(' '.join(p.parts))).strip()

RULES=[
 ('no shares tendered',r'\bno shares (?:were |have been )?(?:validly )?tendered\b|\bno (?:valid )?(?:tenders|repurchase requests)\b'),
 ('no shares accepted',r'\baccepted no shares\b|\bno shares (?:were )?accepted for (?:purchase|repurchase)\b'),
 ('tender offer expired',r'\b(?:tender|repurchase) offer (?:has )?expired\b|\bexpiration of (?:the |its )?(?:tender|repurchase) offer\b'),
 ('tender results reported',r'\b(?:final|preliminary) results of (?:the |its )?(?:tender|repurchase) offer\b'),
 ('tender terms amended',r'\b(?:amended|extended) (?:the |its )?(?:tender|repurchase) offer\b'),
 ('credit facility updated',r'\b(?:entered into|amended|extended|terminated)\b.{0,95}\b(?:credit facility|credit agreement)\b'),
 ('distribution announced',r'\b(?:declared|announced)\b.{0,90}\b(?:dividend|distribution)\b'),
]
ROW=re.compile(r'\b(December|March|June|September)\s+(30|31),?\s+(20\d{2})\s*(?:\(\d+\))?\s+([\d,]+)\s+(\d{1,2}(?:\.\d+)?)\s*%\s+\$?\s*([\d,.]+)\s+\$?\s*([\d,]+)',re.I)
ITEM=re.compile(r'\bItem\s+(1\.01|1\.02|2\.02|2\.03|5\.02|7\.01|8\.01)\b',re.I)
ITEM_NAMES={'1.01':'material agreement disclosed','1.02':'agreement termination disclosed','2.02':'financial results furnished','2.03':'financial obligation disclosed','5.02':'leadership change disclosed','7.01':'regulation FD disclosure furnished','8.01':'other corporate event disclosed'}

def parse(content, form, filing_date):
    text=html_text(content)
    if len(text)<80: raise ValueError('SEC document contained insufficient readable text')
    findings=[]
    if form in ('10-K','10-Q'):
        rows=[]
        for m in ROW.finditer(text):
            preceding=text[max(0,m.start()-900):m.start()]
            if not re.search(r'share repurchases completed|repurchase pricing date|shares repurchased',preceding,re.I):continue
            try:
                period=datetime.strptime(' '.join(m.group(i) for i in (1,2,3)),'%B %d %Y').date()
                if period.isoformat()>filing_date or float(m.group(5))>100:continue
            except ValueError:continue
            rows.append((period,m))
        if rows:
            period,m=max(rows,key=lambda x:x[0])
            findings.append({'headline':'repurchases for '+period.strftime('%b %d, %Y'), 'detail':f'{m.group(4)} shares repurchased; {m.group(5)}% of outstanding shares; ${m.group(6)} per share. Table amount: {m.group(7)} (units as filed).','evidence':m.group(0),'category':'repurchase','period':period.isoformat()})
        return findings
    sentences=re.split(r'(?<=[.!?])\s+(?=[A-Z0-9(])',text)
    for title,pattern in RULES:
        for sentence in sentences:
            if 25<len(sentence)<750 and re.search(pattern,sentence,re.I):
                findings.append({'headline':title,'detail':sentence[:230],'evidence':sentence[:500],'category':'tender' if 'tender' in title or 'shares' in title else 'corporate','period':None})
                break
    if not findings and form=='8-K':
        m=ITEM.search(text)
        if m:findings.append({'headline':ITEM_NAMES[m.group(1)]+' · item '+m.group(1),'detail':'Review the original filing for the event details.','evidence':'SEC 8-K item '+m.group(1),'category':'corporate','period':None})
    return findings[:3]

def results_8k(findings):
    return any(x['headline'] in ('no shares tendered','no shares accepted','tender offer expired','tender results reported') for x in findings)
