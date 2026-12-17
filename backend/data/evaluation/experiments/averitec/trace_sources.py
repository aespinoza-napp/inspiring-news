"""
Where the annotators' own pages are lost on AVeriTeC's balanced sample: in the
knowledge store, returned by the search, or read by the models. From backend/
(needs the dev store's zip; about 3 minutes):

    .venv/bin/python data/evaluation/experiments/averitec/trace_sources.py

A page counts as the annotators' when its address, without `www.` or the Web
Archive's prefix, is one of the claim's reference links. Results: source-trace.md.
"""
import sys,json,re,collections
sys.path.insert(0,'.')
from pathlib import Path
from urllib.parse import urlparse
from src.evaluation.knowledge_store import KnowledgeStore,ClaimIndex,_pages_of
def norm(u):
    m=re.match(r'https?://web\.archive\.org/web/[^/]+/(.*)',u)
    if m:u=m.group(1)
    if '://' not in u:u='http://'+u
    try:p=urlparse(u)
    except Exception:return u
    return re.sub(r'^www\.','',p.netloc.lower())+p.path.rstrip('/')
S=KnowledgeStore(Path('data/evaluation/averitec/raw/dev_knowledge_store.zip'))
R=[json.loads(l) for l in open('data/evaluation/runs/averitec_dev_balanced/llama3.2-3b-bench/1ee9810b5fa1/results.jsonl')]
out=[]
for r in R:
    idx=int(r['id'].rsplit('-',1)[1])
    raw=S.raw_pages(idx); ref={norm(u) for u in r['referenceEvidenceLinks']}
    pages=_pages_of(raw); ix=ClaimIndex(pages)
    inraw=any(norm(l.get('url') or '') in ref for l in raw)
    gold={p.url for p in pages if norm(p.url) in ref}
    def best(q,n=10000):
        for k,p in enumerate(ix.search(q,n),1):
            if p.url in gold:return k
        return None
    qr=[best(q['text']) for q in r['queries']]
    qr=[x for x in qr if x]
    cands={norm(c['url']):c for c in r['candidates']}
    c=[cands[g] for g in ref if g in cands]
    o=dict(id=r['id'],label=r['label'],pages=len(pages),raw=inraw,text=bool(gold),claimrank=best(r['claim']),qrank=min(qr) if qr else None,cand=bool(c),ranked=any(x['stoppedAt']=='ranked' for x in c),reasons=[x['reason'] for x in c])
    out.append(o)
n=len(out);f=lambda k:sum(1 for o in out if k(o))
print('claims',n,'mean pages',sum(o['pages'] for o in out)/n)
print('ref url in store',f(lambda o:o['raw']),'with text',f(lambda o:o['text']))
for k in (8,20,50,100,300):
    print('top',k,'by pipeline queries',f(lambda o:o['qrank'] and o['qrank']<=k),'by the claim itself',f(lambda o:o['claimrank'] and o['claimrank']<=k))
print('candidates',f(lambda o:o['cand']),'ranked',f(lambda o:o['ranked']))
print(collections.Counter(re.sub(r'\d+','N',x or 'ranked') for o in out for x in o['reasons']))
print('by label text/ranked',{L:(f(lambda o:o['label']==L and o['text']),f(lambda o:o['label']==L and o['ranked'])) for L in {o['label'] for o in out}})
