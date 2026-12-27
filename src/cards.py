"""Read complete annotations only. Group and match are the units of comparison."""
from collections import defaultdict
import tactics as t
import core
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
            own=set(t.tokens(s['team'])+t.tokens(s['bench']))
            for n in {a['name'] for a in acts if a['kind']=='招募'}:
                dup='追同名' if n in own else '首抓'
                action='抓了' if chosen['kind']=='招募' and chosen['name']==n else '跳过'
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
def handle(root,p):
    path=root/'pick_history.json'
    data=core.load(path,dict(rev=0,rows=[]))
    if p['cmd']=='cardload':
        auto,skipped=extract(root)
        return dict(data,auto=auto,skipped=skipped)
    t.check(p.get('rev')==data['rev'],'记录已变动，请刷新页面后再保存')
    rows=p['rows'];seen=set();ids={}
    t.check(type(rows)==list and len(rows)<=20000,'请分批记录')
    for r in rows:
        t.check(set(r)=={'game','n','dup','round','split','take','won'},'记录字段无效')
        t.check(all(isinstance(r[k],str) and 0<len(r[k].strip())<=64 for k in ('game','n')) and type(r['round'])==int and 1<=r['round']<=15,'对局名或回合无效')
        t.check(r['dup'] in ['追同名','首抓'] and r['split'] in ['训练','验证'] and r['take'] in ['抓了','跳过'] and r['won'] in ['通关','未通关'],'对局值无效')
        key=r['game'],r['n'],r['dup'];pair=r['split'],r['won']
        t.check(key not in seen and ids.setdefault(key[0],pair)==pair,'重复或互相矛盾的对局')
        seen.add(key)
    new=dict(rev=data['rev']+1,rows=rows)
    core.save(path,new)
    return dict(rev=new['rev'])
