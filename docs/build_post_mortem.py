import re, sys, html
from reportlab.lib.pagesizes import letter
from reportlab.platypus import (BaseDocTemplate, PageTemplate, Frame, Paragraph, Spacer, Table,
    TableStyle, PageBreak, KeepTogether, Preformatted)
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib import colors
from reportlab.lib.units import inch

R='/home/user/buffett-engine/'
INK=colors.HexColor('#1f2328'); ACC=colors.HexColor('#1d4e89'); GRID=colors.HexColor('#c9ced6'); HEAD=colors.HexColor('#eef2f7')
base=ParagraphStyle('b',fontName='Helvetica',fontSize=9.6,leading=13.4,textColor=INK,spaceAfter=5)
st={
 'h1':ParagraphStyle('h1',parent=base,fontName='Helvetica-Bold',fontSize=17,leading=21,textColor=ACC,spaceBefore=6,spaceAfter=10),
 'h2':ParagraphStyle('h2',parent=base,fontName='Helvetica-Bold',fontSize=13.5,leading=17,textColor=ACC,spaceBefore=12,spaceAfter=6),
 'h3':ParagraphStyle('h3',parent=base,fontName='Helvetica-Bold',fontSize=11,leading=14,spaceBefore=8,spaceAfter=4),
 'h4':ParagraphStyle('h4',parent=base,fontName='Helvetica-Bold',fontSize=9.8,leading=13,spaceBefore=6,spaceAfter=3),
 'p':base,
 'li':ParagraphStyle('li',parent=base,leftIndent=14,bulletIndent=4,spaceAfter=2.5),
 'cell':ParagraphStyle('c',parent=base,fontSize=7.8,leading=9.6,spaceAfter=0),
 'cellb':ParagraphStyle('cb',parent=base,fontName='Helvetica-Bold',fontSize=7.8,leading=9.6,spaceAfter=0),
 'code':ParagraphStyle('code',parent=base,fontName='Courier',fontSize=7.6,leading=9.4),
}
def inline(t):
    t=html.escape(t,quote=False)
    t=re.sub(r'\*\*(.+?)\*\*',r'<b>\1</b>',t)
    t=re.sub(r'`([^`]+)`',r'<font face="Courier">\1</font>',t)
    t=re.sub(r'\[([^\]]+)\]\(([^)]+)\)',r'\1',t)
    t=re.sub(r'(?<![\w*])\*([^*\n]+?)\*(?![\w*])',r'<i>\1</i>',t)
    return t
W=letter[0]-1.5*inch
def table(rows):
    rows=[[c.strip() for c in r.strip().strip('|').split('|')] for r in rows]
    rows=[r for r in rows if not all(re.fullmatch(r':?-+:?',c) for c in r if c)]
    n=max(len(r) for r in rows); rows=[r+['']*(n-len(r)) for r in rows]
    keep=[i for i in range(n) if any(r[i] for r in rows)]; rows=[[r[i] for i in keep] for r in rows]; n=len(keep)
    lens=[max(min(len(r[i]),60) for r in rows)+3 for i in range(n)]
    tot=sum(lens); cw=[W*l/tot for l in lens]
    mn=W*0.075
    cw=[max(c,mn) for c in cw]; s=sum(cw); cw=[c*W/s for c in cw]
    data=[[Paragraph(inline(c),st['cellb' if i==0 else 'cell']) for c in r] for i,r in enumerate(rows)]
    t=Table(data,colWidths=cw,repeatRows=1)
    t.setStyle(TableStyle([('GRID',(0,0),(-1,-1),0.4,GRID),('BACKGROUND',(0,0),(-1,0),HEAD),
        ('VALIGN',(0,0),(-1,-1),'TOP'),('LEFTPADDING',(0,0),(-1,-1),3),('RIGHTPADDING',(0,0),(-1,-1),3),
        ('TOPPADDING',(0,0),(-1,-1),2),('BOTTOMPADDING',(0,0),(-1,-1),2)]))
    t.spaceAfter=7
    return [t]
def md(text,shift=0,maxrows=None):
    out=[]; lines=text.split('\n'); i=0; para=[]
    def flush():
        if para: out.append(Paragraph(inline(' '.join(para)),st['p'])); para.clear()
    while i<len(lines):
        l=lines[i]
        if l.startswith('---') and l.strip('- ')=='' : flush(); i+=1; continue
        if l.startswith('```'):
            flush(); i+=1; buf=[]
            while i<len(lines) and not lines[i].startswith('```'): buf.append(lines[i]); i+=1
            i+=1
            for b in buf: out.append(Paragraph(html.escape(b) or '&nbsp;',st['code']))
            continue
        m=re.match(r'^(#{1,4})\s+(.*)',l)
        if m:
            flush(); lv=min(len(m.group(1))+shift,4)
            out.append(Paragraph(inline(m.group(2)),st['h%d'%lv])); i+=1; continue
        if l.strip().startswith('|'):
            flush(); rows=[]
            while i<len(lines) and lines[i].strip().startswith('|'): rows.append(lines[i]); i+=1
            if maxrows and len(rows)>maxrows+2:
                extra=len(rows)-maxrows-2; rows=rows[:maxrows+2]
                out+=table(rows); out.append(Paragraph('<i>(%d further rows omitted; see the file in the repository)</i>'%extra,st['p']))
            else: out+=table(rows)
            continue
        m=re.match(r'^(\s*)([*-]|\d+\.)\s+(.*)',l)
        if m:
            flush(); ind=len(m.group(1)); txt=m.group(3); i+=1
            while i<len(lines) and lines[i].strip() and not re.match(r'^\s*([*-]|\d+\.)\s+',lines[i]) and not lines[i].strip().startswith(('|','#')) and lines[i].startswith('  '):
                txt+=' '+lines[i].strip(); i+=1
            b='•' if m.group(2) in '*-' else m.group(2)
            s=ParagraphStyle('x',parent=st['li'],leftIndent=14+ind*5,bulletIndent=4+ind*5)
            out.append(Paragraph(inline(txt),s,bulletText=b)); continue
        if not l.strip(): flush(); i+=1; continue
        para.append(l.strip()); i+=1
    flush(); return out

story=[]
body=open('body.md').read()
title,rest=body.split('\n',1)
story.append(Spacer(1,1.6*inch))
story.append(Paragraph('The Buffett Engine',ParagraphStyle('t',parent=base,fontName='Helvetica-Bold',fontSize=30,leading=36,textColor=ACC)))
story.append(Paragraph('A critical post-mortem: what was built, what was tested, and why nothing beat the S&amp;P 500',ParagraphStyle('t2',parent=base,fontSize=16,leading=22)))
story.append(Spacer(1,0.3*inch))
story.append(Paragraph('A research report for an outside reviewer, human or AI. Part I is the full record of every test; Part II is a deliberately critical review of the choices the engine made; Part III asks the reviewer specific questions. The appendices hold every raw result, the AI prompts and decision code, and the fund rules.',ParagraphStyle('t3',parent=base,fontSize=11,leading=15)))
story.append(Spacer(1,0.2*inch))
story.append(Paragraph('Prepared by Claude (Opus 5.5) for Jonathan Mooney, 20 December 2026. Covers work done 16-20 December 2026. Replaces the 38-page report of the same morning.',ParagraphStyle('t4',parent=base,fontSize=10,textColor=colors.HexColor('#555'))))
story.append(PageBreak())
story+=md(rest)

app=[('Appendix A. Raw result files',None,[
 ('A1. Large-cap screen today (Phase 1)','results/phase1_report.md',30),
 ('A2. Owner-earnings valuation today (Phase 2)','results/phase2_report.md',30),
 ('A3. Moat analyst and buy list (Phase 3)','results/phase3_report.md',30),
 ('A4. Survivorship-free S&P 500 backtest','results/backtest_summary.md',None),
 ('A5. Small-cap screens 2011-2025','results/smallcap_report.md',None),
 ('A6. Blinded small-cap deep read','results/blind_backtest.md',None),
 ('A7. Sharadar funnel and mechanical generals','results/sharadar_backtest.md',None),
 ('A8. Feature study and trap score','results/sharadar_features.md',None),
 ('A9. Shrinking cushion','results/sharadar_cushion.md',None),
 ('A10. DCF fixes','results/sharadar_dcf.md',None),
 ('A11. Blinded Partnership backtest (valid run)','results/blind_partnership.md',None),
 ('A12. Blinded Partnership backtest (first run, INVALID: look-ahead)','results/blind_partnership_v1_INVALID.md',None),
 ('A13. Pattern search, liquid universe','results/pattern_search.md',None),
 ('A14. Pattern search, tiny stocks','results/pattern_search_tiny.md',None),
 ('A15. Merger arbitrage and spin-offs','results/deals_backtest.md',None),
 ('A16. Cheap cannibals','results/cannibals.md',None),
 ('A17. Forecast scorecard (live, at launch)','results/scorecard.md',None),
 ('A18. Text changes and insider buying (Redline Stage 1)','results/redline_stage1.md',None),
 ('A19. Biotechs below net cash','results/cash_biotech.md',None),
 ('A20. Large-cap quality and momentum','results/quality_momentum.md',None),
 ('A21. Announcement-day merger arbitrage','results/deals_announcement.md',None),
 ('A22. AI redline pilot: leak audit','results/redline_pilot_audit.md',None),
 ('A23. AI redline pilot: results','results/redline_pilot.md',None),
 ('A24. AI redline pilot: hand spot-check','results/redline_pilot_spotcheck.md',None),
 ('A25. AI redline Stage 3: leak audit','results/redline_stage3_audit.md',None),
 ('A26. AI redline Stage 3: results','results/redline_stage3.md',None)]),
 ('Appendix B. Real-money bar, improvement backlog and versions',None,[('','paper/fund/IMPROVEMENT.md',None)]),
 ('Appendix C. Paper fund rules',None,[('C1. Ground rules','paper/fund/GROUND_RULES.md',None),('C2. Policy','paper/fund/policy.md',None)]),
]
CODE=[('E1. Phase 1 metrics and pass rules','buffett/metrics.py'),('E2. Phase 2 owner-earnings DCF','buffett/valuation.py'),
 ('E3. Phase 3 moat analyst prompt','buffett/analyzer.py'),('E4. Small-cap deep read: prompts, schemas and batch code','buffett/deepread.py'),
 ('E5. Partnership numbers: haircut NCAV, burn, dilution','buffett/graham.py'),('E6. Partnership AI: kill filter, analyst, bear case','buffett/partnership.py'),
 ('E7. AI redline extractor (pilot and Stage 3)','run_redline_pilot.py'),('E8. Paper fund config','paper/fund/config.json'),('E9. Paper fund engine (fills, costs, sells, benchmarks)','run_fund.py')]
for h,_,files in app:
    story.append(PageBreak()); story.append(Paragraph(h,st['h1']))
    if h.startswith('Appendix A'):
        story.append(Paragraph('Each file is reproduced as the code wrote it (headings shifted down a level). Numbers here are the source for the main text. The long ranked tables in A1-A3 are cut to their first rows.',st['p']))
    for sub,f,mx in files:
        if sub: story.append(Paragraph(sub,st['h2']))
        txt=open(R+f).read()
        txt=re.sub(r'^# .*\n','',txt,count=1) if sub else txt
        story+=md(txt,shift=2 if sub else 1,maxrows=mx)

story.append(PageBreak()); story+=md(open('appE.md').read())
story.append(PageBreak()); story+=md(open('appF.md').read())
story.append(PageBreak()); story.append(Paragraph('Appendix E. The decision code and AI prompts',st['h1']))
story.append(Paragraph('The exact rules the engine applied, reproduced from the repository on 20 December 2026, so a reviewer can check the critique in Part II against the code rather than the description. Long lines are wrapped.',st['p']))
codest=ParagraphStyle('pre',fontName='Courier',fontSize=6.6,leading=8.0,textColor=INK)
import textwrap
for sub,f in CODE:
    story.append(Paragraph(sub+' <font face="Courier" size="8">('+f+')</font>',st['h2']))
    lines=[]
    for ln in open(R+f).read().split('\n'):
        lines+= textwrap.wrap(ln,128,subsequent_indent='    ',replace_whitespace=False,drop_whitespace=False) or ['']
    for k in range(0,len(lines),60):
        story.append(Preformatted('\n'.join(lines[k:k+60]),codest))

def deco(c,d):
    if d.page==1: return
    c.saveState(); c.setFont('Helvetica',7.5); c.setFillColor(colors.HexColor('#777'))
    c.drawString(0.75*inch,0.5*inch,'The Buffett Engine: critical post-mortem, 20 Dec 2026')
    c.drawRightString(letter[0]-0.75*inch,0.5*inch,str(d.page)); c.restoreState()
doc=BaseDocTemplate(sys.argv[1],pagesize=letter,leftMargin=0.75*inch,rightMargin=0.75*inch,topMargin=0.7*inch,bottomMargin=0.8*inch,
    title='The Buffett Engine: a critical post-mortem',author='Claude for Jonathan Mooney')
doc.addPageTemplates([PageTemplate(frames=[Frame(doc.leftMargin,doc.bottomMargin,doc.width,doc.height,id='f')],onPage=deco)])
doc.build(story)
