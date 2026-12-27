"""Targeted in-place update for the GitHub BDC monitor. Run at repository root.
Preserves workflow, JSON data and existing parser. Creates .bak backups.
"""
from pathlib import Path
import re,shutil
root=Path.cwd()
scanner=root/'scripts/sec_scanner.py'
ui=root/'index.html'
if not scanner.is_file() or not ui.is_file():raise SystemExit('Run this from repository root containing scripts/sec_scanner.py and index.html')
s=scanner.read_text(encoding='utf-8')
needle="r['findings']=parse(fetch(r['url']),r['form'],r['filing_date'])"
if needle not in s and 'enrich_tender_amendment(' not in s:raise SystemExit('Scanner layout differs; no changes made. Upload the current scripts for a targeted fix.')
if needle in s:
 shutil.copy2(scanner,str(scanner)+'.bak')
 s=s.replace('from filing_parser import parse,results_8k','from filing_parser import parse,results_8k\nfrom filing_enrichment import enrich_tender_amendment')
 indent=re.search(r'(?m)^(\s*)'+re.escape(needle),s).group(1).split('\n')[-1]
 s=s.replace(needle,needle+'\n'+indent+"if r['form'] in ('SC TO-I/A','SC TO-T/A'):\n"+indent+"    r['findings']=enrich_tender_amendment(r, r['findings'], fetch)\n"+indent+"    r['exhibit_enrichment_version']=1")
 s=s.replace("if r['state']!='read' or r.get('parser_version',0)<PARSER_VERSION","if r['state']!='read' or r.get('parser_version',0)<PARSER_VERSION or (r['form'] in ('SC TO-I/A','SC TO-T/A') and r.get('exhibit_enrichment_version',0)<1)")
 s=s.replace("if r['state']!='read')","if r['state']!='read' or (r['form'] in ('SC TO-I/A','SC TO-T/A') and r.get('exhibit_enrichment_version',0)<1))")
 scanner.write_text(s,encoding='utf-8')
t=ui.read_text(encoding='utf-8')
shutil.copy2(ui,str(ui)+'.bak')
# Remove expandable evidence control, preserving source links and all summary cards.
# The two prior UI versions use different evidence-button implementations.
t=re.sub(r"if\(evidence\.length\)\{const button=el\('button','show evidence'.*?d\.append\(button,details\)\}","",t,flags=re.S)
t=re.sub(r"if\(f\.evidence&&f\.evidence!==f\.detail\)\{let btn=el\('button','show evidence'.*?b\.append\(btn,excerpt\)\}","",t,flags=re.S)
t=t.replace(".evidencebtn{margin:10px 0;font-size:13px}","")
# Defense in depth for any older variant of the button.
t=t.replace('</style>','.evidencebtn{display:none!important}</style>')
ui.write_text(t,encoding='utf-8')
print('Updated scanner and UI; backups saved with .bak suffix. GitHub workflow and JSON data unchanged.')
