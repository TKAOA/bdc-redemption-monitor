import re

NEWS_RULES=[
 ('tender offer ended',r'\b(?:tender|repurchase) offer (?:has )?(?:expired|terminated|completed|concluded)\b|\bexpiration of (?:the |its )?(?:tender|repurchase) offer\b'),
 ('no investors tendered shares',r'\bno shares (?:were )?(?:validly )?tendered\b|\bno (?:valid )?(?:tenders|repurchase requests)\b'),
 ('fund accepted no shares',r'\baccepted no shares\b|\bno shares (?:were )?accepted for (?:purchase|repurchase)\b'),
 ('repurchase results reported',r'\b(?:final|preliminary) results of (?:the |its )?(?:tender|repurchase) offer\b|\bresults of (?:the |its )?(?:tender|repurchase) offer\b'),
 ('fund changed offer terms',r'\b(?:amend(?:ed|ment)|extend(?:ed|sion)|increase(?:d)?|decrease(?:d)?)\b.{0,95}\b(?:tender|repurchase) offer\b|\b(?:tender|repurchase) offer\b.{0,95}\b(?:amend(?:ed|ment)|extend(?:ed|sion))\b'),
 ('new repurchase offer announced',r'\b(?:commenc(?:ed|es)|announc(?:ed|es)|initiated)\b.{0,100}\b(?:tender|repurchase) offer\b'),
 ('credit facility update',r'\b(?:entered into|amended|terminated|extended)\b.{0,100}\b(?:credit facility|revolving credit agreement|loan agreement)\b'),
 ('distribution announced',r'\b(?:declared|announced)\b.{0,90}\b(?:distribution|dividend)\b'),
 ('portfolio valuation update',r'\b(?:net asset value|NAV per share)\b.{0,100}\b(?:increased|decreased|declined|rose|fell)\b'),
 ('management or adviser change',r'\b(?:appointed|resigned|terminated|replaced)\b.{0,100}\b(?:director|officer|adviser|manager|chief executive|chief financial)\b')]

def repurchase_period_brief(text,filing_date):
 """Read period-labelled repurchase table rows; never infer a period from filing date."""
 from datetime import date
 rows=[]
 for m in ROW_RE.finditer(text):
  month,day,year,shares,pct,price,amount=m.groups()
  try:
   when=datetime.strptime(f'{month} {day} {year}','%B %d %Y').date()
   if when>date.fromisoformat(filing_date):continue
   if not 0<=float(pct)<=100:continue
   if int(shares.replace(',',''))<=0:continue
  except (ValueError,TypeError):continue
  context=text[max(0,m.start()-900):m.start()]
  if not re.search(r'share repurchases completed|shares repurchased|repurchase pricing date|percentage of outstanding shares repurchased',context,re.I):continue
  rows.append((when,shares,pct,price,amount))
 if not rows:return []
 # Latest reported repurchase period only; never merge 2025 and 2026 table rows.
 when,shares,pct,price,amount=max(rows,key=lambda r:r[0])
 return [(f'{when.strftime("%b %d, %Y")} repurchase period',f'{shares} shares repurchased ({pct}% of outstanding shares); price per share ${price}. Reported table amount: {amount} (units as filed).')]

def spot_news(text,form):
 """Evidence-backed headline candidates, with priority for actual outcomes."""
 sentences=re.split(r'(?<=[.!?])\s+(?=[A-Z0-9(])',text)
 results=[];seen=set()
 for headline,pattern in NEWS_RULES:
  for sentence in sentences:
   if not 25<=len(sentence)<=850:continue
   if not re.search(pattern,sentence,re.I):continue
   if headline in seen:break
   seen.add(headline);results.append((headline,sentence[:650]))
   break
 return results[:6]

def tender_result_evidence(text):
 """Flag 8-Ks with outcome language, not mere offer announcements."""
 parts=re.split(r'(?<=[.!?])\s+(?=[A-Z0-9(])',text)
 result=[]
 offer=re.compile(r'tender offer|repurchase offer|share repurchase offer|shares (?:validly )?tendered|repurchase requests?',re.I)
 outcome=re.compile(r'final results|results of (?:the |its )?(?:tender|repurchase)|(?:offer|tender) (?:has )?expired|(?:accepted|purchased|repurchased) (?:an aggregate of |approximately |no |[\d,]+)|no shares (?:were )?(?:validly )?tendered|(?:tendered|submitted) (?:an aggregate of |approximately |[\d,]+)',re.I)
 for i,part in enumerate(parts):
  context=' '.join(parts[max(0,i-1):min(len(parts),i+2)])
  if offer.search(context) and outcome.search(part):
   result.append(part[:650])
   if len(result)>=4:break
 return result

def quarterly_synopsis(text):
 """Evidence-first extractive synopsis, never an invented paraphrase."""
 segments=re.split(r'(?<=[.!?])\s+(?=[A-Z0-9(])',text)
 terms=(('repurchase activity',r'repurchase (?:offers?|requests?|program|of shares)|shares (?:were )?repurchased|shares tendered'),
        ('liquidity',r'liquidity|available borrowing capacity|cash and cash equivalents'),
        ('net asset value',r'net asset value|NAV per share'),
        ('portfolio and credit',r'non.accrual|portfolio investments|credit quality'))
 results=[]
 for label,pat in terms:
  for sentence in segments:
   sentence=sentence.strip()
   if not 45<=len(sentence)<=520:continue
   if not re.search(pat,sentence,re.I):continue
   if not re.search(r'\d|quarter|period|increase|decrease|unchanged|available|limited|sufficient',sentence,re.I):continue
   if sentence in [x[1] for x in results]:continue
   results.append((label,sentence));break
 return results[:4]
