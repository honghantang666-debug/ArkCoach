"""Offline demonstration learning, separate from input execution."""
import json, re, math, hashlib, random
from collections import Counter,defaultdict
import numpy as np
import core
from PIL import Image
KINDS='招募 刷新 升级 冻结 解冻 部署 换位 撤回 就绪 选策略 技能 等待'.split()
def check(ok,msg):
    if not ok:raise ValueError(msg)
def number(x,hi=999):
    check(type(x)==int and 0<=x<=hi,'请填写范围内的非负整数')
    return x
def tokens(s):
    check(type(s)==str and len(s)<=280,'输入过长')
    return [a for a in re.split(r'[，,、\s]+',s.strip()) if a]
def options(s):
    check(isinstance(s,str) and len(s)<=1600,'请精简候选清单')
    out=[]
    for line in s.splitlines():
        fields=tokens(line)
        if not fields:continue
        check(fields[0] in KINDS,'无法识别动作 '+fields[0])
        if len(fields)==1:fields+=['-', '0']
        check(len(fields)>=3 and re.fullmatch('[0-9]{1,3}',fields[2]),'按“动作 目标 费用 可选标签”填写，每行一个选项')
        k,n,p=fields[:3]
        check(not (k in ('招募','部署','换位','撤回','技能','选策略') and n=='-'),'请填干员或目标名称')
        check(not (k in ('刷新','升级') and len(tokens(line))==1),'请填写刷新或升级的费用，免费填 0')
        key=' '.join(fields[:3])
        check(all(x['key']!=key for x in out),'重复的候选请合并，同名不同目标请区分')
        out.append(dict(key=key,kind=k,name=n,price=int(p),tags=fields[3:]))
    check(1<=len(out)<=32,'请输入 1 至 32 行候选')
    return out
def parse_state(p):
    s={k:number(p[k],hi) for k,hi in [('cash',999),('round',99),('hp',999),('slots',99),('level',99),('timer',999)]}
    check(s['round']>0 and s['level']>0,'回合与调度中心等级从 1 起')
    for k in ['team','bench','needs']:
        tokens(p[k]);s[k]=p[k]
    s['list']=p['list'].strip()
    choices=options(s['list'])
    return s,[a for a in choices if a['price']<=s['cash']]
def features(s,a):
    k=a['kind'];n=a['name'];p=a['price']
    tags=set(a['tags']);team=tokens(s['team']);bench=tokens(s['bench']);needs=set(tokens(s['needs']))
    copies=team.count(n)+bench.count(n)
    base={'偏好':1,'回合':s['round']/15,'资金':min(2,s['cash']/10),'生命':min(2,s['hp']/20),
          '有空位':int(s['slots']>0),'候补数':min(1,len(bench)/5),'等级':s['level']/6,
          '剩余时间':min(s['timer']/90,2),'时间紧':int(s['timer']<15),'空仓':int(s['cash']==0)}
    f={k+'|'+x:v for x,v in base.items()}
    f.update({'费用':p/10,'免费':float(p==0),'花光':int(p>0 and p==s['cash']),
              '资金占比':p/max(1,s['cash']),'场上同名':int(n in team),'已有同名':int(copies>0),
              '已有两份':int(copies>=2),'符合需求':int(bool((tags|{n})&needs))})
    if n!='-':f[k+'|目标|'+n]=.65
    for t in tags:f[k+'|标签|'+t]=.65
    for t in needs:f[k+'|需求|'+t]=.4
    for t in set(team):f[k+'|场上|'+t]=.25
    return {k:v for k,v in f.items() if v}
def dot(w,f):return sum(w.get(k,0)*v for k,v in f.items())
def probs(w,x):
    z=[dot(w,f) for f in x];m=max(z)
    e=[math.exp(a-m) for a in z];return [v/sum(e) for v in e]
def fit(rows):
    # Conditional softmax. Normalize each step over the choices offered at that time.
    data=[]
    for r in rows:
        s,acts=parse_state(r['state'])
        data.append(([features(s,a) for a in acts],[a['key'] for a in acts].index(r['chosen'])))
    w=defaultdict(float);rng=random.Random(92)
    for epoch in range(24):
        rng.shuffle(data);rate=.11/(1+epoch*.15)
        for x,y in data:
            for j,(f,p) in enumerate(zip(x,probs(w,x))):
                g=rate*((j==y)-p)
                for k,v in f.items():w[k]+=g*v
        for k in w:w[k]*=.985
    return dict(w)
def rank(w,s,acts):
    if not w or not acts:return []
    X=[features(s,a) for a in acts]
    return sorted([dict(key=a['key'],score=round(p,6)) for a,p in zip(acts,probs(w,X))],key=lambda a:-a['score'])
def visual(root,r):
    im=core.image(root/r['id'],r['i']).resize((32,18),Image.Resampling.BOX)
    return np.asarray(im,dtype='uint8').reshape(-1)
def guess(X,kinds,v):
    if not len(X):return None
    dist=np.mean(abs(X.astype('f')-v),axis=1)/255
    idx=int(dist.argmin())
    return dict(kind=kinds[idx],error=round(float(dist[idx]),4),close=bool(dist[idx]<=.075))
def docs(root):
    for f in sorted(root.glob('*/tactics.json')):
        if (f.parent/'run.json').is_file():yield f.parent.name,core.load(f)
def fingerprint(root):
    h=hashlib.sha256()
    for sid,d in docs(root):
        h.update(sid.encode());h.update(json.dumps(d,sort_keys=True).encode())
    return h.hexdigest()
def train(root):
    train=[];test=[];byid={};outcome={}
    for sid,d in docs(root):
        mid=d['match']
        check(byid.setdefault(mid,d['split'])==d['split'],'同局的片段不能分属训练和验证，请统一分组')
        if d['result']!='未记录':
            check(outcome.setdefault(mid,d['result'])==d['result'],'同局有冲突的结局标注')
        for row in d['rows']:
            (train if d['split']=='训练' else test).append(dict(row,id=sid))
    check(train,'先保存至少一个训练局的决策')
    ranked=[r for r in train if r.get('state')]
    weights=fit(ranked) if ranked else {}
    X=np.stack([visual(root,r) for r in train]);kinds=[r['kind'] for r in train]
    pop=Counter(kinds).most_common(1)[0][0]
    stats=dict(train=len(train),complete=len(ranked),test=len(test),visual=0,hits=0,base=0,ordered=0,correct=0,
               matches=sum(v=='训练' for v in byid.values()),held=sum(v=='验证' for v in byid.values()),
               passed=list(outcome.values()).count('通关'),lost=list(outcome.values()).count('未通关'),errors=[])
    for r in test:
        g=guess(X,kinds,visual(root,r))
        stats['base']+=int(pop==r['kind'])
        stats['visual']+=int(g['close'])
        stats['hits']+=int(g['close'] and g['kind']==r['kind'])
        if r.get('state') and weights:
            s,acts=parse_state(r['state']);res=rank(weights,s,acts)
            stats['ordered']+=1
            clear=res[0]['score']>res[1]['score']
            if clear and res[0]['key']==r['chosen']:stats['correct']+=1
            elif len(stats['errors'])<15:
                stats['errors'].append(dict(id=r['id'],i=r['i'],actual=r['chosen'],pred=res[0]['key'] if clear else '并列'))
    import cards
    stats['ratings']=cards.after_training(root)
    stamp=fingerprint(root)
    vfile=root/'policy_visual.npz'
    tmp=root/'policy_visual.tmp'
    with tmp.open('wb') as f:np.savez_compressed(f,X=X,kinds=np.array(kinds),stamp=stamp)
    tmp.replace(vfile)
    core.save(root/'policy_rank.json',dict(stamp=stamp,weights=weights,stats=stats))
    return stats
def current(root):
    db=core.load(root/'policy_rank.json')
    if db and db['stamp']==fingerprint(root):return db
def handle(root,d,p):
    cmd=p['cmd'];m=core.load(d/'run.json');check(m and m['done'],'请先选择示范')
    fp=d/'tactics.json';doc=core.load(fp,dict(match=d.name,split='训练',result='未记录',rows=[]))
    if cmd=='tload':
        db=current(root)
        return dict(doc=doc,stats=db and db['stats'],n=len(m['frames']),times=m['frames'],moves=[a['i'] for a in m['actions']])
    if cmd=='texport':
        # No screenshot, executable path, raw gesture or user-chosen match name.
        groups={};ids={};rows=[]
        for sid,item in docs(root):
            mid=groups.setdefault(item['match'],len(groups)+1)
            ix=ids.setdefault(sid,len(ids)+1)
            times=core.load(root/sid/'run.json')['frames']
            rows.append(dict(match=mid,clip=ix,result=item['result'],split=item['split'],
                             rows=[dict(r,seconds=times[r['i']]) for r in item['rows']]))
        check(rows,'请先保存标注或归档')
        db=current(root)
        stats=None
        if db:
            stats=dict(db['stats'])
            stats['errors']=[dict(r,id=ids[r['id']]) for r in stats['errors']]
        return dict(format='ArkCoach.3.1',clips=rows,stats=stats)
    if cmd=='tfit':return train(root)
    i=number(p['i'],len(m['frames'])-1)
    if cmd=='tpredict':
        db=current(root);check(db,'标注有变化或尚未训练，请先训练本组')
        with np.load(root/'policy_visual.npz',allow_pickle=False) as z:
            check(str(z['stamp'])==db['stamp'],'请重新训练')
            g=guess(z['X'],z['kinds'].tolist(),visual(root,dict(id=d.name,i=i)))
        ranked=[]
        if p.get('state'):
            s,acts=parse_state(p['state']);check(acts,'目前没有资金足够的选项')
            ranked=rank(db['weights'],s,acts)
        return dict(visual=g,rank=ranked)
    check(cmd in ('tsave','tremove','tmeta'),'无此命令')
    if cmd=='tmeta':
        mid=p['match'].strip()
        check(re.fullmatch(r'[\w-]{1,64}',mid) and p['result'] in ('通关','未通关','未记录') and p['split'] in ('训练','验证'),'请检查对局名与分类，对局名可用中文、字母、数字、下划线和短横线')
        for sid,other in docs(root):
            if sid!=d.name and mid==other['match']:
                check(other['split']==p['split'],'这个对局已有其他片段，请使用相同的训练或验证分组')
                check('未记录' in (other['result'],p['result']) or other['result']==p['result'],'同一对局的结局应保持一致')
        doc.update(match=mid,result=p['result'],split=p['split'])
    else:
        doc['rows']=[r for r in doc['rows'] if r['i']!=i]
        if cmd=='tsave':
            row=dict(i=i)
            if p.get('state'):
                s,acts=parse_state(p['state'])
                check(len(acts)>=2,'完整决策至少需要两个资金足够的可选动作')
                a=next((a for a in acts if a['key']==p['chosen']),None)
                check(a,'所选动作不在清单中或当前资金不足')
                row.update(state=s,chosen=a['key'],kind=a['kind'])
            else:
                check(p['kind'] in KINDS,'请选择动作类型')
                row['kind']=p['kind']
            doc['rows'].append(row);doc['rows'].sort(key=lambda r:r['i'])
    core.save(fp,doc)
    return dict(doc=doc)
