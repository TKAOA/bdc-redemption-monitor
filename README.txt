Targeted amendment-exhibit fix
1. Back up your GitHub repository files.
2. Copy filing_enrichment.py into the repository's scripts/ folder.
3. Put apply_bdc_exhibit_fix.py in the repository root and run: python apply_bdc_exhibit_fix.py
4. Commit the changed index.html, scripts/sec_scanner.py and new scripts/filing_enrichment.py to main.
5. Do NOT upload .bak files or change data/*.json or the working workflow.
6. Re-run GitHub Actions. The patch marks previously read tender amendments for a one-time reprocessing pass (up to 100 documents per scheduled run).

This is a narrow rule-based enrichment for investor-letter exhibits. It is not a universal solution to every tender-offer amendment. Verify every figure against its linked SEC filing. SEC fetch() continues to enforce 1.15-second request spacing.
