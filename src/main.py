import os,sys
from pathlib import Path
SRC=Path(__file__).resolve().parent
ROOT=Path(os.environ.get('LOCALAPPDATA',str(Path.home())))/'ArkCoach3'
ROOT.mkdir(parents=True,exist_ok=True)
if sys.stdout is None:sys.stdout=open(ROOT/'status.log','a',encoding='utf8')
if sys.stderr is None:sys.stderr=sys.stdout
os.environ['OPENBLAS_NUM_THREADS']='1'
os.environ['OPENCV_FFMPEG_CAPTURE_OPTIONS']='protocol_whitelist;file'
import traceback,webbrowser,subprocess,threading,time,tempfile,secrets,json,re,shutil
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
try:
    import core as c
    import desktop as w
    from video_batch import Batch
    import updates
except Exception:
    traceback.print_exc();sys.stderr.flush()
    if os.name=='nt':
        import ctypes
        ctypes.windll.user32.MessageBoxW(None,'程序组件加载失败，请完整解压。详见 '+str(ROOT/'status.log'),'ArkCoach',16)
    raise
CFG=ROOT/'settings.json'
cfg=c.load(CFG,{'group':'终极模拟-四人-序列I'})
channel=updates.Channel(SRC,ROOT)
batch=None
event=threading.Event()
state=dict(busy=False,message='准备就绪',type='idle',last='',progress=0)
lock=threading.RLock()
clock=time.monotonic
last_seen=clock()
def report(text):state['message']=text
def root():
    p=ROOT/'groups'/('g-'+cfg['group'])
    p.mkdir(parents=True,exist_ok=True)
    return p
def path(s):
    if not re.fullmatch(r'\d{8}_\d{6}_[a-f0-9]{6}',s):raise ValueError('请先选一条示范')
    return root()/s
def summary(s,m):
    return dict(id=s,title=m['title'],kind=m['kind'],n=len(m['frames']),actions=len(m['actions']),done=m['done'],seconds=round(m['frames'][-1]) if m['frames'] else 0)
def library():
    rows=[]
    for f in sorted(root().glob('*/run.json'),reverse=True):
        m=c.load(f)
        if m['done']:rows.append(summary(f.parent.name,m))
    return rows
def new(kind,name):
    d=root()/(time.strftime('%Y%m%d_%H%M%S_')+secrets.token_hex(3))
    return d,c.make(d,kind,name)
def finish(d,m):
    state['last']=d.name
    report(f"学习结束　{len(m['frames'])} 个画面，{len(m['actions'])} 条动作。"+(f"跳过 {m.get('skipped',0)} 个没有清晰前帧的手势。" if m['kind']=='真人' else '可继续在画面上标注动作。')+m.get('endReason','')+(' 视频未全部解码。' if m.get('truncated') else ''))
def confirm_game(h,info):
    if cfg.get('launcher') and cfg['launcher']['title']==info['title'] and cfg['launcher']['exe']==info['exe']:raise ValueError('这是启动器，请进入游戏再绑定。')
    if not cfg.get('game'):
        cfg['game']=info;c.save(CFG,cfg)
def launch(wait=False):
    w.windows()
    g=cfg.get('game');l=cfg.get('launcher')
    h=w.findWindow(g) if g else None
    if h and (not wait or h==w.front()):return h
    if not h:
        file=cfg.get('open') or (l or g or {}).get('exe')
        if not file:raise ValueError('请先选择程序或绑定游戏')
        report('正在打开已选的启动程序')
        w.shell(file)
        if not wait and not l:return None
    sent=False;t=clock()
    report('等待已绑定的游戏窗口。若启动器未自动进入游戏，请手动点击开始。F10 取消。')
    while clock()-t<150:
        if w.stop(event):raise InterruptedError
        h=w.front()
        if g and w.matches(h,g):return h
        if not sent and l and w.matches(h,l) and clock()-t>1.5:
            b=w.bounds(h)
            if (b[2],b[3])==tuple(l['size']):
                im=w.grab(h,b);ref=c.image(ROOT/'launcher',0)
                p=l['point']
                if c.score(ref,im,p)<.038:
                    w.gesture(h,b,c.line(*p,*p,.1),event,l)
                    sent=True
                    report('已按示范点击启动器。等待游戏，登录与更新需手动完成。')
                    if not wait:return None
        time.sleep(.35)
    raise ValueError('等待游戏超时。请手动打开后重试。')
def play(d,m,mode,limit):
    g=cfg.get('game')
    if not g:raise ValueError('请先在国服游戏内绑定窗口')
    if not m['actions']:raise ValueError('这里还没有可执行动作。请先录制操作或在视频上标注。')
    if mode=='launch':
        h=launch(True);b=w.bounds(h)
        report('已找到游戏。请在 5 秒内就位，F10 取消')
        for i in range(50):
            if w.stop(event):raise InterruptedError
            time.sleep(.1)
    else:
        report('切回游戏，在示范起始画面按 F8。F10 取消。')
        h,b,_,_=w.waitF8(event,g)
    if abs(b[2]/b[3]/m['aspect']-1)>.035:raise ValueError('窗口宽高比与示范不符。请使用相同显示比例并去除录像黑边。')
    start=clock();last=start;prev=0;done=0
    for idx,a in enumerate(m['actions'][:limit]):
        c.validateGesture(a['path'])
        delay=0 if not idx else max(.22,m['frames'][a['i']]-prev-m['actions'][idx-1]['path'][-1][0])
        if delay>120:raise ValueError('两步之间超过两分钟，请分段教学')
        due=last+delay;passed=0
        while True:
            if w.stop(event):raise InterruptedError
            if w.front()!=h or w.bounds(h)!=b:raise ValueError('游戏已失焦或移动，停止执行')
            if clock()-start>3600:raise ValueError('已达到本轮一小时上限')
            if clock()<due:
                time.sleep(.025);continue
            frame=w.grab(h,b)
            cost,_=c.policy(d,m,frame,idx)
            passed=passed+1 if cost<=.054 else 0
            report(f"第 {idx+1} 步　画面误差 {cost:.3f} · 限值 0.054 · F10 急停")
            if passed>=2:break
            if clock()-due>(120 if idx==0 and mode=='launch' else 18):raise ValueError(f'第 {idx+1} 步画面不匹配。已停止，未跳过或盲点。')
            time.sleep(.14)
        if mode=='dry':
            report(f"首步匹配成功，误差 {cost:.3f}。未发出鼠标操作。");return
        if w.stop(event):raise InterruptedError
        if not w.matches(h,g):raise ValueError('窗口标识改变，已停止')
        w.gesture(h,b,a['path'],event,g)
        prev=m['frames'][a['i']];last=clock();done+=1
        report(f'已发送 {done} 步 · F10 急停')
    report(f'本次已发送 {done} 步。请确认游戏结果。')
def job(cmd,p):
    try:
        if cmd in ('bind','link','record'):
            islink=cmd=='link'
            report('把光标放在启动器的开始游戏按钮上，按 F8。' if islink else '切到游戏实际画面，按 F8 开始。F10 取消。')
            h,b,info,mouse=w.waitF8(event,cfg.get('game') if cmd=='record' else None,islink)
            if islink:
                if not w.inside(b,*mouse) or not w.owned(h,mouse):raise ValueError('光标不在启动器内')
                if cfg.get('game') and w.matches(h,cfg['game']):raise ValueError('请选择鹰角启动器，不要选择游戏窗口')
                info.update(size=list(b[2:]),point=[(mouse[0]-b[0])/b[2],(mouse[1]-b[1])/b[3]])
                folder=ROOT/'launcher'/'frames';folder.mkdir(parents=True,exist_ok=True)
                w.grab(h,b).resize((640,360)).save(folder/'000000.jpg',quality=92)
                cfg['launcher']=info;c.save(CFG,cfg);report('启动按钮已记住。下次只在相同启动器和相似画面点击一次。')
            elif cmd=='bind':
                if cfg.get('launcher') and w.matches(h,cfg['launcher']):raise ValueError('正在选择启动器，请进入游戏再绑定')
                cfg['game']=info;c.save(CFG,cfg);report('已绑定 '+info['title'])
            else:
                confirm_game(h,info)
                d,m=new('真人',p.get('name') or time.strftime('示范 %m-%d %H:%M'))
                finish(d,c.record(d,m,h,b,event,report))
        elif cmd=='batch':
            message,last=batch.run(root(),event)
            state.update(message=message,last=last)
        elif cmd=='watch':
            w.windows()
            url=p.get('url','').strip()
            if url:
                import urllib.parse
                parsed=urllib.parse.urlsplit(url)
                if parsed.scheme!='https' or not parsed.hostname or parsed.username or parsed.password:raise ValueError('请输入 HTTPS 页面地址或留空')
                webbrowser.open(url)
            d,m=new('视频',time.strftime('播放画面 %m-%d %H:%M'))
            finish(d,c.watch(d,m,event,report))
        elif cmd in ('video','url'):
            with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
                if cmd=='url':
                    report('读取公开链接，不调用浏览器登录信息')
                    src=c.fetch(p['url'].strip(),Path(tmp),event,report)
                else:
                    src=Path(p['uploaded'])
                if event.is_set():raise InterruptedError
                d,m=new('视频',p.get('name') or '视频示范')
                finish(d,c.ingest(d,m,src,event,report))
        elif cmd=='play':
            d=path(p['id']);m=c.load(d/'run.json')
            if p['mode'] not in ('dry','launch','current'):raise ValueError('未知执行模式')
            play(d,m,p['mode'],max(1,min(150,int(p.get('limit',5)))))
        elif cmd=='launch':
            launch();report('已请求打开游戏。若仍在启动器，请手动完成更新或登录。')
        elif cmd=='choose':
            name=w.pick()
            if name:
                cfg['open']=name;c.save(CFG,cfg)
            report('启动路径已保存' if name else '没有更改启动路径')
    except InterruptedError:report('已停止。未执行剩余步骤。')
    except Exception as e:
        report('已停止 · '+str(e)[:280]);traceback.print_exc()
    finally:
        if cmd=='video':
            try:Path(p['uploaded']).unlink(missing_ok=True)
            except OSError:pass
        if 'd' in locals() and cmd in ('video','url','watch') and not (d/'run.json').exists():shutil.rmtree(d,ignore_errors=True)
        state.update(busy=False,type='idle')
def start(cmd,p):
    state.update(busy=True,type=cmd,message='正在准备',last='')
    event.clear()
    threading.Thread(target=job,args=(cmd,p),daemon=True).start()
def dispatch(p):
    global batch
    cmd=p['cmd']
    if cmd=='stop':event.set();return {}
    if cmd=='status':
        out=dict(state,config=dict(cfg))
        if batch:
            out['batch']=batch.snapshot()
            if out['type']=='batch':out['message']=('正在停止 · ' if event.is_set() else '')+out['batch']['summary']
        return out
    if cmd=='up_status':return channel.status()
    if cmd.startswith('up_'):
        if state['busy']:raise ValueError('请等当前任务结束后再更新')
        if cmd in ('up_apply','up_back'):
            if channel.status()['active']:raise ValueError('请等检查完成')
            state.update(busy=True,type='updating',message='程序更新中，请保持窗口打开')
            event.clear()
            def update_job():
                channel.apply(cmd=='up_back',event)
                result=channel.status()
                if result['restart']:
                    time.sleep(1.6)
                    server.shutdown()
                else:state.update(busy=False,type='idle',message=result['note'])
            threading.Thread(target=update_job,daemon=True).start()
            return {}
        return channel.command(cmd,p)
    if cmd in ('waveinfo','waveplan'):
        import tactics
        if cmd=='waveinfo':return dict(waves=tactics.WAVES,checks=tactics.CHECKS)
        return tactics.robust_plan(p.get('round'),p.get('hp'),p.get('wave'))
    if cmd in ('roundload','roundnew','rounddel','roundplan','rounddrop'):
        import tactics
        if cfg['group']!=p.get('group'):raise ValueError('训练组已切换，请刷新')
        return tactics.notebook(root(),p)
    if cmd in ('cardload','cardsave'):
        import cards
        if cfg['group']!=p.get('group'):raise ValueError('训练组已切换，请刷新')
        return cards.handle(root(),p)
    if cmd in ('tload','tfit','tpredict','tsave','tremove','tmeta','texport'):
        import tactics
        if state['busy']:raise ValueError('请等当前任务结束后再使用决策训练')
        if p.get('group')!=cfg['group']:raise ValueError('主窗口已切换组，请重新打开决策训练')
        return tactics.handle(root(),path(p['id']),p)
    if cmd=='list':return {'runs':library(),'groups':sorted(x.name[2:] for x in (ROOT/'groups').glob('g-*') if x.is_dir())}
    if cmd=='detail':
        d=path(p['id']);m=c.load(d/'run.json')
        return dict(summary(d.name,m),times=m['frames'],marks=[dict(i=a['i'],start=a['path'][0],end=a['path'][-1],source=a['source']) for a in m['actions']])
    if cmd=='similar':
        d=path(p['id']);i=int(p['i']);m=c.load(d/'run.json');out=c.similar(d,i)
        if p.get('teacher'):
            other=path(p['teacher']);teach=c.load(other/'run.json')
            if other!=d and teach['actions']:
                hit=c.policy(other,teach,c.image(d,i),None)
                if hit:
                    cost,a=hit
                    out['match']={'cost':round(cost,4),'i':a['i'],'start':a['path'][0],'end':a['path'][-1]}
        return out
    if state['busy']:raise ValueError('请等当前任务结束或点击停止')
    if cmd in ('batch','retry_batch'):
        if cmd=='retry_batch':
            if not batch or p.get('token')!=batch.token or batch.group!=cfg['group']:raise ValueError('队列已更改，请刷新')
            urls=batch.retry()
        else:urls=p.get('urls')
        batch=Batch(cfg['group'],urls,p.get('workers',3),p.get('height',720))
        start('batch',{})
        return {}
    if cmd in ('bind','record','url','watch','play','link','choose','launch'):
        start(cmd,p);return {}
    if cmd=='forget':
        cfg.pop('launcher',None);(ROOT/'launcher/frames/000000.jpg').unlink(missing_ok=True);c.save(CFG,cfg);return {}
    if cmd=='group':
        if not re.fullmatch(r'[一-鿿A-Za-z0-9_-]{1,45}',p['name']):raise ValueError('组名请用中文、字母、数字、短横线或下划线')
        batch=None
        cfg['group']=p['name'];c.save(CFG,cfg);root();state['last']='';return {}
    if cmd in ('label','unlabel','copy'):
        d=path(p['id']);m=c.load(d/'run.json');i=int(p['i'])
        if not 0<=i<len(m['frames']):raise ValueError('帧号超出范围')
        if cmd=='unlabel':m['actions']=[a for a in m['actions'] if a['i']!=i]
        elif cmd=='copy':
            other=path(p['teacher']);hit=c.policy(other,c.load(other/'run.json'),c.image(d,i),None)
            if not hit or hit[0]>.08:raise ValueError('画面差异过大，请直接标注')
            c.act(m,i,hit[1]['path'],'transfer')
        else:c.act(m,i,c.line(*map(float,p['coords']),float(p['time'])),'manual')
        c.save(d/'run.json',m);return {}
    if cmd=='folder':os.startfile(str(root()));return {}
    if cmd=='exit':return {}
    raise ValueError('无此操作')
token='/'+secrets.token_hex(24)+'/'
class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def send(self,data,mime='application/json',code=200):
        if isinstance(data,dict):data=json.dumps(data,ensure_ascii=False).encode()
        self.send_response(code);self.send_header('Content-Type',mime)
        self.send_header('Content-Length',str(len(data)));self.send_header('Cache-Control','no-store')
        self.send_header('X-Frame-Options','DENY');self.send_header('Referrer-Policy','no-referrer')
        self.send_header('X-Content-Type-Options','nosniff');self.end_headers();self.wfile.write(data)
    def do_GET(self):
        if self.path==token+'cards':
            return self.send((SRC/'cards.html').read_bytes(),'text/html; charset=utf-8')
        if self.path==token+'strategy':
            return self.send((SRC/'strategy.html').read_bytes(),'text/html; charset=utf-8')
        if self.path==token or self.path==token+'review':
            return self.send((SRC/('index.html' if self.path==token else 'review.html')).read_bytes(),'text/html; charset=utf-8')
        if self.path.startswith(token+'pic/'):
            try:
                _,sid,i=self.path[len(token):].split('/')
                return self.send((path(sid)/'frames'/('%06d.jpg'%int(i))).read_bytes(),'image/jpeg')
            except (ValueError,OSError):pass
        self.send_error(404)
    def do_POST(self):
        global last_seen
        if self.headers.get('Origin')!=origin or self.path not in (token+'api',token+'video'):return self.send_error(403)
        try:
            n=int(self.headers['Content-Length']);last_seen=clock()
            if self.path==token+'video':
                if not 0<n<=8*1024**3:raise ValueError('请选小于 8 GiB 的视频')
                with lock:
                    if state['busy']:raise ValueError('已有任务运行')
                    state.update(busy=True,type='upload',message='正在复制到本机临时目录');event.clear()
                try:
                    if shutil.disk_usage(ROOT).free<n+1024**3:raise ValueError('磁盘空间不足')
                    with tempfile.NamedTemporaryFile(dir=ROOT,suffix='.mp4',delete=False) as f:
                        while n:
                            if event.is_set():raise ValueError('已取消导入')
                            block=self.rfile.read(min(n,1024**2))
                            if not block:raise ValueError('文件传输中断')
                            f.write(block);n-=len(block)
                    from urllib.parse import unquote
                    start('video',dict(uploaded=f.name,name=unquote(self.headers.get('X-Name',''))[:100]))
                    return self.send({})
                except Exception:
                    if 'f' in locals():Path(f.name).unlink(missing_ok=True)
                    state.update(busy=False,type='idle',message='文件未导入');raise
            if not 0<n<=8*1024**2 or self.headers.get('Content-Type')!='application/json':raise ValueError('请求无效')
            p=json.loads(self.rfile.read(n))
            with lock:result=dispatch(p)
            self.send(result)
            if p.get('cmd')=='exit':server.shutdown()
        except Exception as e:self.send({'error':str(e)[:240]},code=400)
def run():
    if os.name=='nt':
        import ctypes as ct
        create=ct.WinDLL('kernel32',use_last_error=True).CreateMutexW
        create.argtypes=[ct.c_void_p,ct.c_int,ct.c_wchar_p]
        create.restype=ct.c_void_p
        mutex=create(None,False,'Local\\ArkCoach3_Single')
        if mutex and ct.get_last_error()==183:
            ct.windll.user32.MessageBoxW(None,'ArkCoach 已在运行。如已关闭窗口，请等约两分钟再打开。','ArkCoach',64)
            return
    global origin,server,last_seen
    root()
    server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
    origin='http://127.0.0.1:'+str(server.server_port)
    def idle():
        global last_seen
        while True:
            time.sleep(2)
            if clock()-last_seen>80 and state['type'] in ('play','launch','record','bind','link','watch'):event.set()
            if not state['busy'] and clock()-last_seen>125:server.shutdown();return
    threading.Thread(target=idle,daemon=True).start()
    if '--test' in sys.argv:print(origin+token,flush=True)
    else:
        if channel.secret.exists():channel.command('up_check',{})
        edge=next((f for f in (Path(os.getenv(k,''))/'Microsoft/Edge/Application/msedge.exe' for k in ['ProgramFiles(x86)','ProgramFiles']) if f.is_absolute() and f.is_file()),None)
        try:
            if not edge:raise OSError()
            subprocess.Popen([str(edge),'--app='+origin+token,'--window-size=1240,850'])
        except OSError:webbrowser.open(origin+token)
    server.serve_forever();server.server_close()
    if channel.status()['restart'] and os.name=='nt':
        close=ct.windll.kernel32.CloseHandle
        close.argtypes=[ct.c_void_p]
        if mutex:close(mutex)
        subprocess.Popen([str(SRC.parent/'ArkCoach.exe')],cwd=SRC.parent)
if __name__=='__main__':
    try:run()
    except Exception as e:
        traceback.print_exc();sys.stderr.flush()
        if w.WIN:w.c.windll.user32.MessageBoxW(None,str(e),'ArkCoach',16)
        raise
