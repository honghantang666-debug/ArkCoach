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
WAVES={"炽焰源石虫":["元素",1,2,"灼热源石虫、炽焰源石虫"],
"御4":["飞行",1,2,"妖怪、妖怪MKII"],
"远眺":["飞行",1,2,"妖怪、妖怪MKII"],
"护障":["飞行",1,2,"妖怪、妖怪MKII"],
"法术大师A1":["飞行",1,2,"“萨科塔之翼”、妖怪MKII"],
"“萨科塔之眼”":["飞行",1,2,"“萨科塔之翼”、妖怪MKII"],
"深池暗影术师":["折射",1,2,"深池侦察犬、深池方阵步兵"],
"护障·P":["飞行",1,2,"妖怪、御4"],
"俗心":["频次",1,2,"磨砻、俗心"],
"雅气":["频次",1,3,"磨砻、雅气"],
"明鉴":["频次",1,3,"磨砻、俗心"],
"深池重甲卫士":["折射",1,3,"深池侦察兵、深池方阵步兵"],
"深池逐火精锐战士":["频次",1,3,"深池逐火战士、深池逐火战士"],
"高级军用猎狗":["特异",1,3,"猎狗pro、军用猎狗"],
"山海众头目":["隐匿",1,3,"宿主士兵、隐形弩手"],
"冰原卫法者":["致命",1,3,"雪怪小队、冰爆源石虫·α"],
"控潮术师":["元素",1,3,"潜水员、码头水手"],
"变异巨岩蛛":["复苏",1,3,"变异沙地兽、变异岩蛛"],
"萨卡兹枯朽战车":["持续",1,3,"萨卡兹枯朽战士、萨卡兹枯朽战士组长"],
"粉碎攻坚手":["特异",1,3,"宿主士兵、步兵"],
"节日爵士乐手":["隐匿",1,3,"宿主士兵、隐形弩手"],
"深池伙友卫队":["折射",1,3,"深池侦察兵、深池重甲卫士"],
"逐腐兽":["持续",1,3,"萨卡兹枯朽战士、萨卡兹枯朽战士组长"],
"弧光锋卫":["特异",1,3,"Dor-1号失败品、莱茵生命防卫科高级成员"],
"萨卡兹子裔集恨者":["复苏",1,3,"萨卡兹子裔战士、萨卡兹子裔补给车"],
"拳师囚犯":["特异",1,3,"普通囚犯、老练囚犯"],
"萨卡兹子裔链术师":["复苏",1,3,"萨卡兹子裔工匠、萨卡兹子裔补给车"],
"重犯":["特异",1,4,"普通囚犯、老练囚犯"],
"残党乐团管乐家":["致命",1,4,"残党乐团圆号手、残党乐团鼓手"],
"扶桥老手":["隐匿",1,4,"寻险水手、架桥船工"],
"深溟巢涌者":["持续",1,4,"单核掠食者、异光体掠食者"],
"蕴核饲育者":["复苏",1,4,"单核掠食者、诡核集养者"],
"萨卡兹子裔责罚者":["复苏",1,4,"萨卡兹子裔战士、萨卡兹子裔轰击者"],
"“投石机”":["致命",1,4,"访问团新兵、“喷射罐”"],
"萨卡兹大剑组长":["特异",1,4,"萨卡兹刀兵、萨卡兹大剑手"],
"帝国炮火先兆者":["飞行",2,2,"妖怪、妖怪MKII"],
"重弩突袭者":["隐匿",2,2,"潜伏者、隐形弩手组长"],
"法术大师A2":["飞行",2,2,"妖怪MKII、寒霜"],
"假想敌：骨刺":["隐匿",2,2,"业余竞演者、隐形弩手组长"],
"访问团强攻冠军":["隐匿",2,2,"访问团新兵、隐形弩手组长"],
"威龙":["飞行",2,2,"妖怪、妖怪MKII"],
"身观":["频次",2,2,"磨砻、俗心"],
"假想敌：影役":["隐匿",2,2,"宿主士兵、隐形弩手组长"],
"集团军重型火炮":["持续",2,2,"萨卡兹枯朽战士组长、萨卡兹枯朽战士组长"],
"守墓石像":["折射",2,2,"深池侦察队长、深池方阵指挥官"],
"假想敌：再生":["频次",2,2,"俗心、雅气"],
"冰原御法者":["致命",2,2,"雪怪小队、冰爆源石虫·α"],
"家族灭迹人":["隐匿",2,2,"业余竞演者、隐形弩手组长"],
"深池逐火护卫":["频次",2,2,"深池逐火战士、深池逐火精锐战士"],
"掠海漂移体":["元素",2,2,"骨海漂流体、骨海漂流体"],
"萨卡兹王庭军精锐术师":["元素",2,3,"萨卡兹王庭军战士、萨卡兹王庭军精锐战士"],
"深池重甲卫士队长":["折射",2,3,"深池侦察队长、深池方阵指挥官"],
"山海众秘使":["隐匿",2,3,"萨卡兹枯朽辟路前锋、隐形弩手组长"],
"灼藤":["元素",2,3,"卷心籽、灼藤"],
"领潮员":["元素",2,3,"潜水员、码头水手长"],
"访问团持盾者":["特异",2,3,"访问团新兵、访问团老兵"],
"沉沙":["频次",2,3,"磨砻、俗心"],
"萨卡兹穿刺手":["特异",2,3,"萨卡兹刀兵、萨卡兹大剑组长"],
"战线推进者":["致命",2,3,"速射轻弩手、重弩突袭者"],
"元核孽生者":["元素",2,3,"底海滑动者、富营养的滑动者"],
"变异巨岩蛛α":["复苏",2,3,"变异沙地兽α、变异岩蛛α"],
"弧光镜卫":["特异",2,3,"Dor-1号失败品、莱茵生命防卫科高级成员"],
"疯狂的逐腐兽":["持续",2,3,"萨卡兹枯朽战士、萨卡兹枯朽战士组长"],
"假想敌：黑云":["飞行",2,3,"妖怪MKII、威龙"],
"注能魂灵法骸":["致命",2,3,"魂灵涡流、聚焦魂灵残迹"],
"假想敌：镜膜":["折射",2,3,"深池侦察队长、深池重甲卫士队长"],
"假想敌：镜眼":["折射",2,3,"假想敌：镜波、深池方阵指挥官"],
"寻路者信使":["致命",2,3,"寻路者狙击手、寻路者阵地破坏者"],
"巫王乐团管乐家":["致命",2,3,"巫王乐团圆号手、巫王乐团鼓手"],
"测试用动力装甲":["特异",2,3,"Dor-1号失败品、莱茵生命防卫科高级成员"],
"富营养的巢涌者":["持续",2,3,"异光体掠食者、异光体掠食者"],
"粹影魂灵法骸":["致命",2,3,"魂灵涡流、棱镜魂灵残迹"],
"萨卡兹子裔链术师组长":["复苏",2,3,"萨卡兹子裔工匠组长、萨卡兹子裔改装补给车"],
"弧光镜卫长":["特异",2,3,"Dor-α号失败品、Dor-β号复制体"],
"深池伙友卫队精英":["折射",2,3,"深池侦察队长、深池重甲卫士队长"],
"萨卡兹子裔集怒者":["复苏",2,3,"萨卡兹子裔战士组长、萨卡兹子裔改装补给车"],
"异光体饲育者":["复苏",2,3,"异光体掠食者、异光体集养者"],
"萨卡兹子裔寄生者":["复苏",2,3,"新生血裔、萨卡兹骸骨卫士长"],
"传奇重犯":["特异",2,3,"老练囚犯、强壮囚犯"],
"尖端萨卡兹枯朽战车":["持续",2,4,"萨卡兹枯朽战士组长、疯狂的逐腐兽"],
"假想敌：丛生":["致命",2,4,"联合政府军犬pro、狂暴凶豕兽"],
"“榴弹炮”":["致命",2,4,"访问团老兵、“喷爆罐”"],
"假想敌：蚀裂":["持续",2,4,"萨卡兹枯朽战士组长、疯狂的逐腐兽"],
"深池伙友影刃精英":["折射",2,4,"深池侦察犬、深池伙友卫队精英"],
"萨卡兹子裔惩戒者":["复苏",2,4,"萨卡兹子裔战士组长、萨卡兹子裔毁击者"],
"集团军中坚盾卫":["特异",2,4,"宿主士兵、宿主重装士兵"],
"马特奥的近卫":["致命",2,4,"联合政府军犬pro、速射劲弩手"],
"渎罪奇美拉":["特异",2,4,"萨卡兹枯朽辟路前锋、萨卡兹大剑手"],
"粉碎攻坚组长":["特异",2,4,"宿主重装士兵、宿主重装士兵"],
"重装五十夫长":["特异",2,4,"宿主士兵、重装侦察兵"],
"萨卡兹悖谬暴虐兵长":["特异",2,4,"萨卡兹枯朽辟路前锋、萨卡兹大剑手"],
"假想敌：淤困":["元素",2,4,"萨卡兹王庭军战士、萨卡兹王庭军精锐战士"],
"“左手”泰特斯·白杨":["复苏",2,4,"锋盔骑士团学徒、沸血骑士团精锐"],
"R14 假想敌：胄":["领袖",14,4,"配置生命 6,501,000 · 防御 1000 · 法抗 25"],
"R14 假想敌：铳":["领袖",14,4,"配置生命 3,037,500 · 防御 1100 · 法抗 60"],
"R14 假想敌：管":["领袖",14,4,"配置生命 6,615,000 · 防御 700 · 法抗 50"],
"R14 盐风主教昆图斯":["领袖",14,4,"配置生命 6,555,000 · 防御 500 · 法抗 40"],
"R14 阿利斯泰尔，帝国余晖":["领袖",14,4,"配置生命 5,827,500 · 防御 1030 · 法抗 20"],
"R14 “萨米的意志”":["领袖",14,4,"配置生命 6,666,000 · 防御 500 · 法抗 35"],
"R14 假想敌：械":["领袖",14,4,"配置生命 3,990,000 · 防御 600 · 法抗 30"],
"R14 假想敌：茧":["领袖",14,4,"配置生命 6,225,000 · 防御 800 · 法抗 30"],
"R14 假想敌：鳍":["领袖",14,4,"配置生命 3,465,000 · 防御 600 · 法抗 30"],
"R14 矩兽":["领袖",14,4,"配置生命 2,486,250 · 防御 1000 · 法抗 10"],
"R15 假想敌：胄":["领袖",15,5,"配置生命 10,773,000 · 防御 1200 · 法抗 30"],
"R15 假想敌：铳":["领袖",15,5,"配置生命 8,073,000 · 防御 1100 · 法抗 60"],
"R15 假想敌：管":["领袖",15,5,"配置生命 14,079,000 · 防御 700 · 法抗 50"],
"R15 假想敌：械":["领袖",15,5,"配置生命 8,229,375 · 防御 600 · 法抗 30"],
"R15 假想敌：茧":["领袖",15,5,"配置生命 10,644,750 · 防御 800 · 法抗 30"],
"R15 假想敌：鳍":["领袖",15,5,"配置生命 8,196,875 · 防御 600 · 法抗 30"]}
# Five-point, same-round relative strength. These are policy assumptions, not win probabilities.
CHECKS={
 '常规':'清杂速度和阻挡能否覆盖主路？','飞行':'对空输出和射程能否覆盖飞行路线？',
 '频次':'能否在漏怪前打够攻击次数？','元素':'元素损伤能否靠治疗、抵抗或快速击倒处理？',
 '持续':'续航能否撑完整波持续伤害？','隐匿':'有反隐或可靠的阻挡接敌手段吗？',
 '折射':'物理、真实伤害或其他有效输出够吗？','特异':'能否同时承受高压并击破高耐久目标？',
 '致命':'能否扛住或打断关键爆发？','复苏':'首轮击倒后还有阻挡和后续输出吗？',
 '领袖':'关键技能、单体输出和生存能否覆盖领袖阶段？'
}

def wave_state(p,rd):
    check(type(p)==dict and 1<=rd<=15,'请填写终极模拟第 1–15 回合')
    name=p.get('name','')
    check(isinstance(name,str) and (not name or name in WAVES),'请重选敌人')
    kind=p.get('kind')
    check(isinstance(kind,str) and kind in CHECKS,'请选择本回合敌人类型')
    if name:
        label,stage,_,_=WAVES[name]
        check(label==kind and (stage<=2 or stage==rd),'敌人和回合不符，请重新选择')
    check(kind!='领袖' or rd in (14,15),'请核对领袖回合')
    w=dict(name=name,kind=kind)
    for k in ('threat','farm','guard'):
        w[k]=number(p.get(k),5)
        check(w[k]>0,'请选敌方、叠层阵和保血阵的强度')
    for k in ('farmFit','guardFit'):
        w[k]=number(p.get(k),2)
    check(p.get('gain') in ('无','一般','关键'),'请选择本次叠层收益')
    w['gain']=p['gain']
    if p.get('loss') is not None:w['loss']=number(p['loss'])
    return w

def advise(rd,hp,w):
    number(rd,15);number(hp)
    check(hp>0,'请填写当前剩余生命')
    w=wave_state(w,rd)
    kind=w['kind'];pressure=w['threat']
    # A missing counter cannot be compensated by the scalar power rating.
    def margin(k):
        fit=w[k+'Fit']
        return -6 if fit==0 else w[k]-pressure-(fit==1)
    f,g=margin('farm'),margin('guard')
    reserve=1 if hp<=5 or rd>=13 or kind=='领袖' else 0
    loss=w.get('loss')
    def result(mode,reason):
        return dict(mode=mode,reason=reason,margin=[f,g],reserve=reserve,
                    check=CHECKS[kind],kind=kind,threat=pressure)
    if max(f,g)<0:
        return result('先补缺口','两套都不稳。'+('两套都缺处理手段，优先换对策位。' if max(f,g)==-6 else
          ('先用保血阵止损，再补输出或生存。' if g>=f else '叠层阵目前相对更稳，别盲换人，先补薄弱路。')))
    if loss is not None and loss>=hp:
        return result('上质量保血' if g>=0 else '先补缺口','叠层阵预计掉血已达到剩余生命，不能冒险。')
    if f==-6:
        return result('上质量保血','叠层阵缺少关键处理手段，先用能应对本波的阵容。')
    if g<0:
        if f<reserve or loss:return result('先补缺口','保血阵反而更弱，现有防线也缺少余量。先补对策，再谈叠层。')
        return result('保留叠层阵','叠层阵更能处理这波敌人。'+('本轮优先守住，不为未来层数换人。' if rd==15 else '保留当前优势。'))
    if rd==15 or w['gain']=='无':
        return result('保留叠层阵' if f>g and not loss else '上质量保血',
                      '没有后续回合收益，选本轮更稳的阵容。能立刻生效的层数计入本轮战力。')
    if loss:
        if loss==1 and hp>=10 and rd<=9 and w['gain']=='关键' and f>=-1 and kind!='领袖':
            return result('可贪关键层','预计只掉 1 血且能跨关键门槛。若掉血估计不可靠，改用保血阵。')
        return result('上质量保血','叠层阵预计会掉血，当前回合、血量或新增层数不足以支持冒险。')
    if f<0:return result('上质量保血','叠层阵低于本波要求。先补即战力，稳住再考虑换回叠层位。')
    if f<reserve:
        if g>f:return result('上质量保血','血量偏低或已经进入后期，选择余量更大的保血阵。')
        return result('先补缺口','两套都只够勉强应付，低血或后期需要多留一档余量。')
    if f==0 and g>f and w['gain']!='关键':
        return result('折中','叠层阵刚好够线。保留关键战力，只换一个非核心叠层位，换后再评估。')
    return result('优先叠层','叠层阵已达到本轮防守要求，保留能兑现收益的叠层位。')

def wave_features(s,k,tags):
    w=s.get('wave')
    if not w:return {}
    plan=advise(s['round'],s['hp'],w)
    out={}
    for key in [k]+['标签:'+t for t in sorted(tags)]:
        prefix='敌情|'+key+'|'
        out[prefix+w['kind']]=.6
        out[prefix+'威胁']=(w['threat']-3)/2
        out[prefix+'余量']=max(-2,min(2,plan['margin'][0]))/2
        out[prefix+plan['mode']]=.8
    return out

def parse_state(p):
    s={k:number(p[k],hi) for k,hi in [('cash',999),('round',99),('hp',999),('slots',99),('level',99),('timer',999)]}
    check(s['round']>0 and s['level']>0,'回合与调度中心等级从 1 起')
    for k in ['team','bench','needs']:
        tokens(p[k]);s[k]=p[k]
    s['list']=p['list'].strip()
    if 'wave' in p:
        check(s['hp']>0,'请填写剩余生命')
        s['wave']=wave_state(p['wave'],s['round'])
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
    f.update(wave_features(s,k,tags))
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

# Separate notebook: observations and alternate plans never become imitation labels.
def notebook(root,p):
    path=root/'rounds.json'
    db=core.load(path,dict(rev=0,entries=[]))
    cmd=p['cmd']
    if cmd=='roundload':return db
    check(p.get('rev')==db['rev'],'记录已变动，请重新载入存档')
    rows=db['entries']
    def short(s,n=64):
        check(isinstance(s,str) and len(s)<=n,'请缩短名称或备注')
        return s.strip()
    if cmd=='roundnew':
        game=short(p.get('game'))
        check(game,'请填写对局名，同一局沿用同一个名字')
        rd=number(p.get('round'),15);hp=number(p.get('hp'))
        check(hp>0 and len(rows)<1000,'请核对生命或另建训练组（每组最多 1000 个回合）')
        check(not any(r['game']==game and r['round']==rd for r in rows),'该局这回合已有存档，请选择原存档添加方案')
        wave=wave_state(p['wave'],rd)
        rows.insert(0,dict(key=db['rev']+1,game=game,round=rd,hp=hp,wave=wave,
                           context=short(p.get('context',''),600),plans=[]))
    else:
        row=next((x for x in rows if x['key']==p.get('key')),None)
        check(row is not None,'请先选择回合存档')
        if cmd=='rounddel':rows.remove(row)
        elif cmd=='roundplan':
            plans=row['plans']
            w=wave_state(p['wave'],row['round'])
            check(all(w[k]==row['wave'][k] for k in ('kind','name','threat')) and
                  (p['round'],p['hp'])==(row['round'],row['hp']),'敌情、生命或回合已改变，请先恢复起点')
            title=short(p['title'])
            check(title and len(plans)<20 and not any(a['title']==title for a in plans),'请给方案起不同的名字，每回合最多 20 个')
            plans.append(dict(title=title,wave=w))
        elif cmd=='rounddrop':
            i=number(p.get('index'),19)
            check(i<len(row['plans']),'找不到此方案')
            row['plans'].pop(i)
        else:raise ValueError('不支持的存档操作')
    db['rev']+=1
    core.save(path,db)
    return db

def robust_plan(rd,hp,w):
    plan=advise(rd,hp,w)
    # Alternate estimates are sensitivity checks, not win probabilities.
    variants=[]
    for level in range(max(1,w['threat']-1),min(5,w['threat']+1)+1):
        a=advise(rd,hp,dict(w,threat=level))
        variants.append(dict(level=level,mode=a['mode']))
    return dict(plan,variants=variants)
