"""Context-aware, evidence-backed repurchase-demand interpretation."""
import re

def interpret(text, form):
    if form not in ('8-K','SC TO-I','SC TO-I/A','SC TO-T','SC TO-T/A','10-Q','10-K'):
        return [], False
    sentences = re.split(r'(?<=[.!?])\s+(?=[A-Z])', re.sub(r'\s+', ' ', text))
    results=[]
    pending=any(re.search(r'(?:expects?|plans?|intends?) to announce (?:the )?(?:final )?results.{0,65}(?:later|future|subsequent)|final results.{0,55}(?:will be|to be) announced', s, re.I) for s in sentences)
    for s in sentences:
        if not re.search(r'repurchase requests?|redemption requests?',s,re.I): continue
        pct=re.search(r'(?:approximately|about|roughly|nearly)?\s*(\d{1,2}(?:\.\d+)?)\s*%\s+of (?:the )?(?:fund.s )?shares outstanding',s,re.I)
        decline=re.search(r'(?:declined|decreased|fell|eased|lower)',s,re.I)
        repeat=re.search(r'(?:re-tender|retender|previously unfulfilled|went unfulfilled)',s,re.I)
        if not (pct or decline or repeat): continue
        period=re.search(r'(?:fourth|third|second|first) quarter(?: of)?(?: 20\d{2})?|Q[1-4]\s*20\d{2}',s,re.I)
        headline='Repurchase demand update'
        if decline: headline='Repurchase requests declined'
        if pct: headline += f' to approximately {pct.group(1)}% of outstanding shares' if decline else f': {pct.group(1)}% of outstanding shares'
        if period: headline += f' ({period.group(0)})'
        detail=s[:230]
        metrics={'requested_percent':pct.group(1)+'%' } if pct else {}
        if decline: metrics['request_trend']='declining'
        results.append({'headline':headline,'detail':detail,'evidence':s[:550],'category':'tender','period':period.group(0) if period else None,'metrics':metrics,'review_required':True})
        if len(results)>=2: break
    for s in sentences:
        if re.search(r'(?:vast majority|most).{0,130}(?:re-tender|retender|unfulfilled)|(?:re-tender|retender).{0,100}(?:prior|previous)',s,re.I):
            results.append({'headline':'Previously unfulfilled requests reportedly resubmitted','detail':s[:230],'evidence':s[:550],'category':'tender','period':None,'metrics':{},'review_required':True})
            break
    if pending:
        evidence=next(s for s in sentences if re.search(r'(?:expects?|plans?|intends?) to announce (?:the )?(?:final )?results.{0,65}(?:later|future|subsequent)|final results.{0,55}(?:will be|to be) announced',s,re.I))
        results.append({'headline':'Final tender results pending','detail':evidence[:230],'evidence':evidence[:550],'category':'tender','period':None,'metrics':{'result_status':'pending'},'review_required':True})
    return results, pending

def clean_findings(findings, text, form):
    extra,pending=interpret(text,form)
    if pending:
        findings=[f for f in findings if not re.search(r'(?:tender results reported|repurchase results reported|tender results disclosed)',f.get('headline',''),re.I)]
    # Avoid duplicate BAT headline when demand is already explicitly interpreted.
    if extra:
        findings=[f for f in findings if not (f.get('headline','').lower() in ('new repurchase offer announced', 'tender results reported') and pending)]
    # The old BAT rules can misread future announcements as completed results.
    if pending:
        findings = [f for f in findings if not re.search(r'\b(?:results? reported|results? disclosed)\b', f.get('headline',''), re.I)
                    and not re.search(r'expects? to announce.{0,70}results', f.get('evidence',''), re.I)]
    return (extra+findings)[:10]
