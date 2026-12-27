"""Offline synthetic check. Never captures the user's screen or sends input."""
import os,sys,tempfile,threading
from pathlib import Path
os.environ['OPENBLAS_NUM_THREADS']='1'
os.environ['OPENCV_FFMPEG_CAPTURE_OPTIONS']='protocol_whitelist;file'
print('ArkCoach | 本机离线自检 · 不截图、不操作游戏')
print('Python',sys.version.split()[0],sys.platform)
import desktop, core, numpy as np, cv2
from PIL import Image
from yt_dlp import YoutubeDL
from yt_dlp.version import __version__ as yt
print('NumPy',np.__version__,' OpenCV',cv2.__version__,' yt-dlp',yt)
with tempfile.TemporaryDirectory() as temp:
    root=Path(temp)
    clip=root/'demo.avi'
    v=cv2.VideoWriter(str(clip),cv2.CAP_FFMPEG,cv2.VideoWriter_fourcc(*'MJPG'),5.,(320,180))
    if not v.isOpened():raise RuntimeError('视频编码器未加载')
    for i in range(20):
        a=np.zeros((180,320,3),np.uint8)
        a[20:120,25+i*7:125+i*7]=[25,155,220]
        v.write(a)
    v.release()
    d=root/'sample'
    m=core.make(d,'视频','测试')
    core.ingest(d,m,clip,threading.Event(),print)
    assert len(m['frames'])==4
    im=core.image(d,1)
    core.act(m,1,core.line(.2,.3,.7,.3,.45),'manual')
    assert core.policy(d,m,im)[0]<.01
    assert core.policy(d,m,Image.new('RGB',im.size))[0]>.05
    online=core.Online()
    for i in range(4):online.learn(core.image(d,i))
    with np.load(d/'model.npz') as store:
        np.testing.assert_allclose(online.W,store['change'],atol=.0001)
    print('通过 · 视频解码、训练、增量学习、动作匹配及陌生画面拒绝')
    # Exercise the packaged queue without network, desktop access, or permanent data.
    from video_batch import Batch
    import shutil
    queue_dir=root/'groups'/'g-check'
    queue_dir.mkdir(parents=True)
    urls=['https://example.org/a.avi','https://example.org/b.avi','https://example.org/a.avi']
    fetch_original=core.fetch
    def local_copy(url,folder,event,report,height):
        return Path(shutil.copyfile(clip,folder/'local.avi'))
    try:
        core.fetch=local_copy
        q=Batch('check',urls,2,720)
        q.run(queue_dir,threading.Event())
        assert [r['stage'] for r in q.snapshot()['rows']]==['完成','完成','跳过']
        assert len(list(queue_dir.glob('*/model.npz')))==2
        print('通过 · 双路视频导入、独立建模和重复过滤')
    finally:
        core.fetch=fetch_original
import tactics
data=[]
for tag,chosen in [('治疗','招募 甲 2'),('阻挡','招募 乙 2')]:
    state=dict(round=2,hp=16,cash=3,slots=1,level=2,timer=30,team='',bench='',needs=tag,
               list='招募 甲 2 治疗\n招募 乙 2 阻挡\n升级 - 6\n就绪')
    data.append(dict(state=state,chosen=chosen))
weights=tactics.fit(data*3)
for row in data:
    s,acts=tactics.parse_state(dict(row['state'],list='招募 丁 2 阻挡\n招募 丙 2 治疗\n升级 - 6\n就绪'))
    assert len(acts)==3
    assert tactics.rank(weights,s,acts)[0]['key']==('招募 丙 2' if s['needs']=='治疗' else '招募 丁 2')
print('通过 · 模拟候选排序、费用和需求变化')
w=dict(kind='飞行',farm=4,guard=5,farmFit=2,guardFit=2,threat=3,gain='一般')
assert tactics.advise(6,16,w)['mode']=='优先叠层'
assert tactics.advise(6,16,dict(w,farmFit=0))['mode']=='上质量保血'
assert tactics.advise(6,16,dict(w,threat=5,guardFit=0))['mode']=='先补缺口'
assert tactics.advise(6,4,dict(w,threat=4))['mode']=='上质量保血'
assert tactics.advise(15,16,w)['mode']=='上质量保血'
assert len(tactics.WAVES)==109
cases=[]
for fit,chosen in [(2,'招募 甲 2'),(0,'招募 乙 2')]:
    sample=dict(state,wave=dict(w,farmFit=fit),needs='',list='招募 甲 2 叠层\n招募 乙 2 保血')
    cases.append(dict(state=sample,chosen=chosen))
for item in cases:
    st,acts=tactics.parse_state(item['state'])
    assert tactics.rank(tactics.fit(cases*3),st,acts)[0]['key']==item['chosen']
print('通过 · 敌情判断、回合风险和敌情特征学习')
import cards
with tempfile.TemporaryDirectory() as tmp:
    root=Path(tmp)
    base=cards.base_scores()
    catalog=cards.catalog()
    assert len(base)==len(catalog)==220
    from collections import Counter
    assert Counter(r[4] for r in catalog)=={'常规卡':142,'隐藏卡':2,'自选候选':67,'系统原型':9}
    assert Counter(r[1] for r in catalog if r[4]=='常规卡')=={1:20,2:24,3:26,4:27,5:25,6:20}
    for row in catalog:
        assert row[3] and set(row[3])<={'即战力','叠层','经济','输出终端','辅助'}
        assert all(len(v)==15 and all(type(n)==int and 0<=n<=100 for n in v) for v in row[3].values())
    assert cards.canonical('阿米娅') in base
    opening=cards.review(root,[])['scores']['首抓'][0]
    mirror=next(r for r in cards.catalog() if r[0]=='镜匠')
    assert set(mirror[3])=={'即战力'} and not mirror[7]
    assert opening['锏']['byTurn'][-1]>opening['锏']['byTurn'][0]
    assert opening['老鲤']['byTurn'][-1]<opening['老鲤']['byTurn'][0]
    assert base['摆渡人']<50
    curve=opening['镜匠']['byTurn']
    assert base['镜匠']==curve[0] and mirror[3]['即战力']==curve
    assert len(curve)==15 and curve[0]==96 and curve[-1]==60
    assert all(a>b for a,b in zip(curve,curve[1:]))
    name=min(base,key=base.get)
    picks=[dict(game='test'+str(i),n=name,dup='首抓',split='训练' if i<10 else '验证',
                round=2,take='抓了' if i%10<5 else '跳过',won='通关' if 5<=i<15 else '未通关') for i in range(20)]
    report=cards.handle(root,dict(cmd='cardsave',rows=picks,rev=0))
    assert report['scores']['首抓'][0][name]['delta']==-4
    assert report['scores']['追同名'][0][name]['delta']==0
    assert cards.after_training(root)==cards.after_training(root)
    assert not cards.estimate(85,picks[1:])['delta']
    print('通过 · 全卡重评、对照门槛和验证局隔离')
with tempfile.TemporaryDirectory() as tmp:
    import tactics as t
    root=Path(tmp)
    src=dict(round=4,hp=10,wave=dict(kind='常规',farm=3,guard=4,threat=3,farmFit=2,guardFit=2,gain='一般'))
    origin=t.notebook(root,dict(cmd='roundnew',rev=0,game='A',**src))
    alt=dict(src,wave=dict(src['wave'],farmFit=0))
    change=dict(cmd='roundplan',key=origin['entries'][0]['key'],rev=1,title='换位',**alt)
    saved=t.notebook(root,change)
    assert saved['entries'][0]['wave']['farmFit']==2
    assert saved['entries'][0]['plans'][0]['wave']['farmFit']==0
    for invalid in (change,dict(change,rev=2,hp=8,title='错位')):
        try:t.notebook(root,invalid)
        except ValueError:pass
        else:raise RuntimeError('无效方案未拒绝')
    assert t.notebook(root,dict(cmd='roundload'))==saved
    assert len(t.robust_plan(4,10,src['wave'])['variants'])==3
    late=[dict(r,n='镜匠',round=12) for r in picks]
    adjusted=cards.review(root,late)['scores']['首抓'][4]['镜匠']
    assert adjusted[:9]==curve[:9] and adjusted[14]==curve[14]-4
    assert not list(t.docs(root))
    print('通过 · 回合恢复、分支隔离、冲突拒绝与分段重评')
print('自检完毕。此测试不验证外部模拟器或游戏客户端。')
