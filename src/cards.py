"""Read complete annotations only. Group and match are the units of comparison."""
from collections import defaultdict
import tactics as t
import core
def canonical(name):
    # The old handbook contained only the medic form.
    return '阿米娅（医疗）' if name=='阿米娅' else name

def extract(root):
    grouped=defaultdict(list); results=defaultdict(set); splits=defaultdict(set)
    for sid,d in t.docs(root):
        mid=d['match'];splits[mid].add(d['split'])
        if d['result'] in ['通关','未通关']: results[mid].add(d['result'])
        for r in d['rows']:
            if not r.get('state'):continue
            s,acts=t.parse_state(r['state'])
            if not 1<=s['round']<=15:continue
            chosen=next((a for a in acts if a['key']==r['chosen']),None)
            if not chosen:continue
            own=set(map(canonical,t.tokens(s['team'])+t.tokens(s['bench'])))
            for n in {canonical(a['name']) for a in acts if a['kind']=='招募'}:
                dup='追同名' if n in own else '首抓'
                action='抓了' if chosen['kind']=='招募' and canonical(chosen['name'])==n else '跳过'
                grouped[mid,n,dup].append((s['round'],sid,r['i'],action))
    rows=[];skipped=0
    for (mid,name,dup),events in sorted(grouped.items()):
        if not results[mid]:continue
        if len(results[mid])!=1 or len(splits[mid])!=1:
            skipped+=1;continue
        earliest={}
        for rd,sid,i,a in sorted(events):
            earliest.setdefault(sid,(rd,i,a))
        rd=min(e[0] for e in earliest.values())
        first=[(sid,i,a) for sid,(n,i,a) in earliest.items() if n==rd]
        if len({x[2] for x in first})>1:
            skipped+=1;continue
        sid,i,a=first[0]
        rows.append(dict(id=sid,i=i,game=mid,n=name,dup=dup,take=a,round=rd,split=next(iter(splits[mid])),won=next(iter(results[mid]))))
    return rows,skipped
# Score the first affordable decision for each card per match and ownership state.
# Do not feed validation outcomes or the previous rating back into the estimate.
def catalog():
    import json
    from pathlib import Path
    html=Path(__file__).with_name('cards.html').read_text('utf8')
    cards,_=json.JSONDecoder().raw_decode(html.split('const DATA=',1)[1])
    return cards

def curve(row):
    # Roles overlap. A second use must never dilute a specialist or double count.
    return list(map(max,zip(*row[3].values())))

def base_scores():
    return {row[0]:curve(row)[0] for row in catalog()}

def estimate(base,rows):
    # Each bucket holds [buy n, buy wins, pass n, pass wins].
    buckets=[[0]*4 for _ in range(3)]
    for r in rows:
        if r['split']!='训练':continue
        b=buckets[0 if r['round']<=4 else 1 if r['round']<=9 else 2]
        i=0 if r['take']=='抓了' else 2
        b[i]+=1;b[i+1]+=int(r['won']=='通关')
    overlap=0;weighted=0.
    for n,w,m,v in buckets:
        k=min(n,m)
        if k:overlap+=k;weighted+=k*(w/n-v/m)
    raw=12*weighted/(overlap+10) if overlap>=5 else 0.
    delta=(1 if raw>=0 else -1)*min(10,int(abs(raw)+.500000001))
    score=min(100,max(0,base+delta))
    return dict(base=base,score=score,adjust=delta,delta=score-base,overlap=overlap,
                gap=round(100*weighted/overlap,1) if overlap else None,
                take=sum(b[0] for b in buckets),skip=sum(b[2] for b in buckets))

def review(root,manual):
    auto,skipped=extract(root)
    meta={};bad=set()
    for _,d in t.docs(root):
        k=d['match'].strip()
        split,won=meta.get(k,(d['split'],'未记录'))
        if split!=d['split'] or (won!='未记录' and d['result'] not in (won,'未记录')):bad.add(k)
        meta[k]=(split,d['result'] if won=='未记录' else won)
    for r in manual:
        k=r['game'].strip()
        if k in meta and (meta[k][0]!=r['split'] or meta[k][1] not in ('未记录',r['won'])):bad.add(k)
        meta[k]=(r['split'],r['won'])
    curves={row[0]:curve(row) for row in catalog()}
    bases={n:values[0] for n,values in curves.items()}
    grouped=defaultdict(list)
    merged={}
    for r in auto+manual:
        name=canonical(r['n']);match=r['game'].strip()
        if name in bases and match not in bad:merged[match,name,r['dup']]=r
    for r in merged.values():
        grouped[r['n'],r['dup'],0].append(r)
        grouped[r['n'],r['dup'],1 if r['round']<=4 else 2 if r['round']<=9 else 3].append(r)
    scores={dup:[{name:estimate(base,grouped[name,dup,i]) for name,base in bases.items()} for i in range(4)] for dup in ('首抓','追同名')}
    for name,values in curves.items():
        for profiles in scores.values():
            for m in profiles:
                item=m[name]
                item['byTurn']=[min(100,max(0,x+item['adjust'])) for x in values]
    # Profile 4 is a stitched curve. Recompute per phase after fitting,
    # never transfer late-game outcomes to opening decisions.
    for profiles in scores.values():
        profiles.append({name:[profiles[1 if i<4 else 2 if i<9 else 3][name]['byTurn'][i]
                               for i in range(15)] for name in curves})
    return dict(auto=auto,skipped=skipped,conflicts=sorted(bad),scores=scores)

def after_training(root):
    data=core.load(root/'pick_history.json',dict(rev=0,rows=[]))
    report=review(root,data['rows'])
    scores=report['scores']
    # Keep a reproducible snapshot inside this group without match names or frames.
    summary={}
    for dup,profiles in scores.items():
        items=profiles[0]
        by_phase=[sum(x['overlap']>=5 for x in m.values()) for m in profiles[1:4]]
        summary[dup]=dict(byPhase=by_phase,total=len(items),ready=sum(x['overlap']>=5 for x in items.values()),
                          changes=[dict(name=n,**x) for n,x in items.items() if x['delta']])
    core.save(root/'card_scores.json',dict(format=4,scores=scores,manualRev=data['rev']))
    return summary

def handle(root,p):
    path=root/'pick_history.json'
    data=core.load(path,dict(rev=0,rows=[]))
    if p['cmd']=='cardload':
        data['rows']=[dict(r,n=canonical(r['n'])) for r in data['rows']]
        return dict(data,**review(root,data['rows']))
    t.check(p.get('rev')==data['rev'],'记录已变动，请刷新页面后再保存')
    rows=p['rows'];seen=set();ids={}
    t.check(type(rows)==list and len(rows)<=20000,'请分批记录')
    for r in rows:
        t.check(set(r)=={'game','n','dup','round','split','take','won'},'记录字段无效')
        t.check(all(isinstance(r[k],str) and 0<len(r[k].strip())<=64 for k in ('game','n')) and type(r['round'])==int and 1<=r['round']<=15,'对局名或回合无效')
        t.check(r['dup'] in ['追同名','首抓'] and r['split'] in ['训练','验证'] and r['take'] in ['抓了','跳过'] and r['won'] in ['通关','未通关'],'对局值无效')
        r['n']=canonical(r['n'])
        key=r['game'].strip(),r['n'],r['dup'];pair=r['split'],r['won']
        t.check(key not in seen and ids.setdefault(key[0],pair)==pair,'重复或互相矛盾的对局')
        seen.add(key)
    new=dict(rev=data['rev']+1,rows=rows)
    core.save(path,new)
    return dict(new,**review(root,rows))
