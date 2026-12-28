"""Shared evidence-first tender disclosure interpretation; fund-agnostic."""
import re

PCT = r'(\d{1,3}(?:\.\d+)?)\s*%'
FOOT = r'(?:\s*\(\d+\))?'

def _finding(headline, detail, evidence, metrics, category='tender'):
    return {'headline':headline,'detail':detail[:230],'evidence':evidence[:550],
            'category':category,'period':None,'metrics':metrics,'review_required':True}

def extract(text):
    """Extract only explicit contextual figures; don't infer final amounts."""
    text=re.sub(r'\s+',' ',text).strip()
    if not text:return []
    # Segment into sentences, retaining context and original wording.
    sentences=re.split(r'(?<=[.!?])\s+(?=[A-Z])',text)
    findings=[]
    for i,s in enumerate(sentences):
        if len(s)>1200:continue
        low=s.lower()
        if 'repurchas' not in low and 'tender' not in low and 'redemption' not in low:continue
        context=' '.join(sentences[i:i+4])[:1800]
        # Demand as percentage of outstanding shares or units.
        demand=re.search(r'(?:tender|repurchase|redemption) requests?[^.;]{0,135}?(?:approximately|about|roughly)?\s*'+PCT+FOOT+r'\s+of\s+(?:the\s+)?(?:shares|units) outstanding',context,re.I)
        # Some issuers invert phrase order: requests representing X% of units.
        if not demand:
            demand=re.search(r'(?:tender|repurchase|redemption) requests?[^.;]{0,135}?(?:approximately|about|roughly)?\s*'+PCT+FOOT+r'\s+of\s+outstanding\s+(?:shares|units)',context,re.I)
        # Dollar-denominated tender requests and fulfillment are common in investor letters.
        request_value=re.search(r'(?:repurchase|redemption|tender) requests?[^.;]{0,135}?(?:estimated|approximately|about|of|to)\s*\$([\d,.]+)\s*(billion|million)',context,re.I)
        if not request_value:
            request_value=re.search(r'(?:repurchase|redemption|tender) requests?[^.;]{0,140}?\$([\d,.]+)\s*(billion|million)',context,re.I)
        fulfill_value=re.search(r'(?:will|expects? to)\s+(?:fulfill|repurchase|honor)[^.;]{0,110}?\$([\d,.]+)\s*(billion|million)',context,re.I)
        fulfill_pct=re.search(r'(?:estimated to be|approximately|about)\s*'+PCT+r'\s+of\s+shares\s+requested',context,re.I)
        decline=re.search(PCT+r'\s+decline from (?:the )?prior period',context,re.I)
        streak=re.search(r'(?:declined|decreased|fell|eased)[^.;]{0,65}?(?:second|third|fourth) consecutive quarter|(?:declined|decreased|fell|eased) for the (?:second|third|fourth) consecutive quarter',context,re.I)
        honor=re.search(r'\b(?:will|expects? to)\s+honor\s+all\s+tenders\b|\b100%\s+of\s+(?:eligible\s+)?(?:tender|repurchase) requests\s+(?:will be|were)\s+(?:honored|fulfilled)\b',context,re.I)
        fulfilled=re.search(r'(?:approximately\s*)?'+PCT+FOOT+r'\s+of\s+(?:each investor.s\s+)?(?:tender|repurchase) requests?\s+(?:will be\s+|expected to be\s+)?fulfilled',context,re.I)
        accepted=re.search(r'accepted for purchase\s+(?:approximately\s*)?'+PCT+FOOT+r'\s+of\s+(?:the\s+)?(?:shares|units)',context,re.I)
        repurchase=re.search(r'(?:repurchases? (?:are|were|will be) estimated to be|estimated (?:quarterly|fourth quarter|q[1-4]) repurchases? (?:of|at)|(?:fourth|third|second|first) quarter repurchases? are estimated to be)\s*(?:approximately\s*)?'+PCT+FOOT+r'\s+of\s+(?:shares|units) outstanding',context,re.I)
        if not repurchase:
            repurchase=re.search(r'(?:approximately\s*)?'+PCT+FOOT+r'\s+of\s+outstanding\s+(?:shares|units)'+FOOT+r'\s+(?:will be|were|are expected to be)\s+repurchased',context,re.I)
        pending=re.search(r'(?:final\s+(?:dollar\s+)?(?:value|amount|results|number)[^.;]{0,115}?(?:will be|to be|expected to be)\s+disclosed|(?:expects?|plans?)\s+to announce\s+(?:the\s+)?final results|(?:will|expects? to)\s+disclose\s+(?:the\s+)?final\s+(?:dollar\s+)?(?:value|amount|results))',context,re.I)
        repeated=re.search(r'(?:over two thirds|more than two.thirds|vast majority|most)[^.;]{0,160}?(?:previously|prior|re.tender|prorated|unfulfilled)',context,re.I)
        if not any((demand,request_value,fulfill_value,fulfill_pct,decline,streak,honor,fulfilled,accepted,repurchase,pending,repeated)):continue
        metrics={}
        if demand:metrics['requested_percent']=demand.group(1)+'%'
        if request_value:metrics['requested_value']='$'+request_value.group(1)+' '+request_value.group(2).lower()
        if fulfill_value:metrics['expected_repurchase_value']='$'+fulfill_value.group(1)+' '+fulfill_value.group(2).lower()
        if fulfill_pct:metrics['estimated_fulfillment']=fulfill_pct.group(1)+'%'
        if decline:metrics['request_decline_percent']=decline.group(1)+'%'
        if repurchase:metrics['estimated_repurchase_percent']=repurchase.group(1)+'%'
        if fulfilled:metrics['estimated_fulfillment']=fulfilled.group(1)+'%'
        if accepted:metrics['accepted_percent']=accepted.group(1)+'%'
        if honor:metrics['expected_fulfillment']='all tenders' if re.search(r'will|expects?',honor.group(),re.I) else '100% disclosed'
        if pending:metrics['final_status']='pending'
        if repeated:metrics['repeat_requests']='substantial previously unfulfilled/prorated requests'
        parts=[]
        if demand:parts.append('repurchase requests '+metrics['requested_percent']+' of outstanding shares/units')
        if request_value:parts.append('estimated repurchase requests '+metrics['requested_value'])
        if fulfill_value:parts.append('expected repurchases '+metrics['expected_repurchase_value'])
        if fulfill_pct:parts.append('estimated fulfillment '+metrics['estimated_fulfillment'])
        if decline:parts.append('down '+metrics['request_decline_percent']+' from prior period')
        if streak:parts.append('declined for consecutive quarters')
        if repurchase:parts.append('estimated repurchases '+metrics['estimated_repurchase_percent']+' of outstanding shares/units')
        if fulfilled:parts.append('estimated fulfillment '+metrics['estimated_fulfillment'])
        if accepted:parts.append('accepted '+metrics['accepted_percent']+' of tendered shares/units')
        if honor:parts.append('all tenders to be honored' if re.search(r'will|expects?',honor.group(),re.I) else 'all tenders honored')
        if pending:parts.append('final results or amounts pending')
        if repeated:parts.append('previously unfulfilled requests noted')
        if request_value and fulfill_value:headline='repurchase requests '+metrics['requested_value']+'; expected repurchases '+metrics['expected_repurchase_value']
        elif demand and decline:headline='repurchase requests declined to '+metrics['requested_percent']
        elif repurchase and honor:headline='estimated repurchases '+metrics['estimated_repurchase_percent']+'; all tenders to be honored'
        elif demand:headline='repurchase requests '+metrics['requested_percent']+' of outstanding shares/units'
        elif accepted:headline='tender acceptance disclosed'
        elif honor:headline='all tender requests to be honored'
        elif repurchase:headline='estimated repurchases '+metrics['estimated_repurchase_percent']
        elif pending:headline='final tender figures pending'
        else:headline='tender activity update'
        # Keep the excerpt anchored to the substantive claim, not SEC exhibit headings.
        anchor=re.search(r'(?:repurchase|redemption|tender) requests?\s+(?:declined|fell|decreased|representing|for|of)|(?:fourth|third|second|first) quarter repurchases? are estimated|(?:will|expects? to)\s+honor\s+all\s+tenders',context,re.I)
        evidence=context[max(0,anchor.start()-35):] if anchor else context
        findings.append(_finding(headline,'; '.join(parts)+'.',evidence,metrics))
        if len(findings)>=20:break
    # Rank by quantified financial disclosure, then remove redundant windows.
    findings.sort(key=lambda f: (3*bool(f['metrics'].get('requested_value')) + 3*bool(f['metrics'].get('expected_repurchase_value')) + 2*bool(f['metrics'].get('requested_percent')) + 2*bool(f['metrics'].get('estimated_fulfillment')) + len(f['metrics'])),reverse=True)
    unique=[]
    for f in findings:
        keys=set(f['metrics'])
        if any(keys <= set(x['metrics']) for x in unique):continue
        unique.append(f)
    return unique[:4]

def merge(findings,text):
    extra=extract(text)
    if not extra:return findings
    # Substantive evidence wins over boilerplate and old keyword-based false positives.
    drop={'tender offer amended','fund changed offer terms','repurchase results reported',
          'tender results reported','tender results disclosed'}
    retained=[f for f in findings if not (f.get('headline','').lower() in drop and (f.get('headline','').lower() in ('tender offer amended','fund changed offer terms') or 'expects to announce' in f.get('evidence','').lower() or 'check the following box' in f.get('evidence','').lower()))
              and not (f.get('evidence','').lower().startswith('form sc to') and f.get('headline','').lower().startswith('tender'))]
    return (extra+retained)[:8]
