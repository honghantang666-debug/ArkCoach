"""A local visual index, a learned dynamics head and a demonstration policy."""
from pathlib import Path
import json, os, time, math, threading, shutil, secrets, re, tempfile, urllib.parse
from PIL import Image
import numpy as np
import desktop as win
clock=time.monotonic
def load(p,default=None):
    return json.loads(p.read_text('utf8')) if p.exists() else default
def save(p,obj):
    tmp=p.with_suffix('.tmp')
    tmp.write_text(json.dumps(obj,ensure_ascii=False,indent=1),'utf8')
    os.replace(tmp,p)
def make(d,kind,title):
    d.mkdir(parents=True,exist_ok=False)
    (d/'frames').mkdir()
    return dict(kind=kind,title=title[:120],frames=[],actions=[],done=False)
def add(d,m,im,t):
    i=len(m['frames'])
    if i%64==0 and shutil.disk_usage(d).free<500*1024**2:raise ValueError('可用空间不足 500 MB，停止采集')
    if not i:m['aspect']=im.width/im.height
    im=im.convert('RGB').resize((640,360),Image.Resampling.BILINEAR)
    p=d/'frames'/('%06d.jpg'%i)
    im.save(p,quality=84)
    m['frames'].append(round(t,3))
    return i
def image(d,i):
    with Image.open(d/'frames'/('%06d.jpg'%i)) as im:return im.convert('RGB')
def view(im):
    return np.asarray(im.resize((48,27),Image.Resampling.BOX),dtype=np.float32)
def features(im):
    a=np.asarray(im.resize((12,7),Image.Resampling.BOX),dtype='f')/255
    return np.r_[a.mean(2).ravel(),a.mean((0,1))]
class Online:
    """Recursive least squares for a delta in the next frame. Memory: 87x87."""
    def __init__(self):
        self.P=np.eye(87)/.2
        self.W=np.zeros((87,87))
        self.X=[]
    def learn(self,im):
        y=features(im).astype('d')
        if self.X:
            x=self.X[-1]
            px=self.P@x
            gain=px/(1+x@px)
            self.W+=np.outer(gain,y-x-x@self.W)
            self.P-=np.outer(gain,px)
        self.X.append(y)
    def finish(self,d,m):
        if len(self.X)<2:raise ValueError('未录到足够画面，请保持前台窗口至少两秒')
        np.savez_compressed(d/'model.npz',features=np.asarray(self.X,dtype='f'),change=self.W.astype('f'))
        m['done']=True
        save(d/'run.json',m)
        return m
def build(d,m,report=lambda s:None,event=None):
    n=len(m['frames'])
    if n<2:raise ValueError('至少要有两张有效画面，请检查视频格式或录制时长')
    X=[]
    for i in range(n):
        if i%100==0:
            if event and event.is_set():raise InterruptedError
            report(f'正在学习画面变化　{i} / {n}')
        X.append(features(image(d,i)))
    X=np.stack(X)
    x=X[:-1];y=X[1:]-x
    w=np.linalg.solve(x.T@x+np.eye(x.shape[1])*.2,x.T@y)
    # This is a model of scene transitions, NOT a policy inferred from a mouse-free video.
    np.savez_compressed(d/'model.npz',features=X,change=w.astype('f'))
    if event and event.is_set():raise InterruptedError
    m['done']=True
    save(d/'run.json',m)
    return m
def similar(d,i):
    with np.load(d/'model.npz',allow_pickle=False) as f:
        x=f['features'];v=x[i];pred=np.clip(v+v@f['change'],0,1)
        gap=np.mean(abs(x-pred),axis=1)
        near=np.mean(abs(x-v),axis=1)
        j=int(np.argmin(gap))
        near[max(0,i-2):i+3]=np.inf
        return {'next':j,'like':int(np.argmin(near)) if np.isfinite(near).any() else None}
def line(sx,sy,ex,ey,sec):
    if not all(math.isfinite(z) and 0<=z<1 for z in (sx,sy,ex,ey)):raise ValueError('坐标超出画面')
    sec=min(3,max(.08,float(sec)))
    steps=max(1,round(sec*50))
    return [[sec*i/steps,sx+(ex-sx)*i/steps,sy+(ey-sy)*i/steps] for i in range(steps+1)]
def validateGesture(path):
    if not 2<=len(path)<=1400 or path[0][0]!=0 or not 0<path[-1][0]<=12:raise ValueError('手势不完整或持续过久')
    prev=0
    for tm,x,y in path:
        if not (prev<=tm<=12 and 0<=x<1 and 0<=y<1):raise ValueError('手势坐标或时序无效')
        prev=tm
def act(m,i,path,source):
    validateGesture(path)
    m['actions']=[a for a in m['actions'] if a['i']!=i]
    m['actions'].append(dict(i=i,path=path,source=source))
    m['actions'].sort(key=lambda a:a['i'])
def score(ref,cur,point):
    # Require coarse scene, local target vicinity and broad layout to agree.
    a=view(ref);b=view(cur)
    if b.std()<8 or a.std()<8:return 1.
    x,y=point
    delta=np.abs(a-b).mean(2)
    j,k=int(y*27),int(x*48)
    local=delta[max(0,j-2):j+3,max(0,k-3):k+4].mean()
    diff=np.abs(np.asarray(ref.resize((192,108)),dtype='f')-np.asarray(cur.resize((192,108)),dtype='f')).mean(2)
    dx,dy=int(x*192),int(y*108)
    precise=diff[max(0,dy-6):dy+7,max(0,dx-9):dx+10].mean()
    return float(max(delta.mean()/255,local/385,precise/510,diff.mean()/320))
def policy(d,m,cur,start=0):
    # One-nearest-neighbour visual policy. Limit search to next step in sequence mode.
    actions=m['actions']
    if not actions:return None
    if start is None:
        with np.load(d/'model.npz',allow_pickle=False) as f:x=f['features']
        costs=np.mean(abs(x[[a['i'] for a in actions]]-features(cur)),axis=1)
        candidates=[actions[k] for k in np.argsort(costs)[:6]]
    else:candidates=actions[start:start+1]
    hits=[]
    for a in candidates:
        ref=image(d,a['i'])
        cost=score(ref,cur,a['path'][0][1:])
        if math.dist(a['path'][0][1:],a['path'][-1][1:])>.025:cost=max(cost,score(ref,cur,a['path'][-1][1:]))
        hits.append((cost,a))
    return min(hits,key=lambda h:h[0]) if hits else None
def record(d,m,h,b,event,report):
    brain=Online()
    t0=clock();latest=[None];finished=threading.Event();errors=[]
    def sampler():
        try:
            while not finished.is_set() and not event.is_set():
                before=clock()
                im=win.grab(h,b);stamp=clock()
                i=add(d,m,im,stamp-t0)
                latest[0]=(stamp,i)
                brain.learn(image(d,i))
                finished.wait(max(0,.20-(clock()-before)))
        except Exception as e:errors.append(e);finished.set()
    worker=threading.Thread(target=sampler,daemon=True);worker.start()
    points=[];held=win.pressed(1);previous=-1;current=None;lastStatus=0;skipped=0
    try:
        while not finished.is_set() and not win.stop(event) and clock()-t0<7200:
            if win.front()!=h or win.bounds(h)!=b:break
            now=clock();down=win.pressed(1)
            if now-lastStatus>.55:
                report(f"边玩边学　{int(now-t0)} 秒 · {len(brain.X)} 帧 · {len(m['actions'])} 个手势 · F10 结束")
                lastStatus=now
            if down or held:
                x,y=win.pos()
                if not win.inside(b,x,y) or not win.owned(h,(x,y)):break
                if down and not held:
                    current=latest[0]
                    if current and (current[0]<=previous or now-current[0]>.65):current=None
                    start=now;points=[]
                if current:
                    tm=round(now-start,4)
                    if tm>12:current=None;points=[]
                    elif not points or tm-points[-1][0]>=.015 or not down:
                        points.append([tm,(x-b[0])/b[2],(y-b[1])/b[3]])
                if not down and held:
                    if current and len(points)>1 and points[-1][0]>0:act(m,current[1],points,'mouse')
                    else:skipped+=1
                    current=None;points=[];previous=now
            held=down;time.sleep(.006)
    finally:
        finished.set();worker.join()
    m['skipped']=skipped
    save(d/'run.json',m)
    if errors and len(m['frames'])<2:raise errors[0]
    if errors:m['endReason']=str(errors[0])
    return brain.finish(d,m)
def ingest(d,m,path,event,report):
    import cv2
    # Do not interpret playlist text or a device name as a local video.
    with open(path,'rb') as f: head=f.read(64)
    if not (head[4:8]==b'ftyp' or head[:4] in (b'RIFF',b'\x1aE\xdf\xa3') or head[4:8] in (b'moov',b'mdat',b'wide')):raise ValueError('文件不是支持的视频容器，请用 MP4、MKV、WebM 或 AVI')
    cap=cv2.VideoCapture(str(path),cv2.CAP_FFMPEG,[cv2.CAP_PROP_N_THREADS,2])
    try:
        if not cap.isOpened():raise ValueError('未能打开视频，请使用 H.264 MP4')
        fps=cap.get(cv2.CAP_PROP_FPS)
        if not (1<=fps<=300):raise ValueError('无法识别帧率')
        total=int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0);idx=0
        stride=max(1,round(fps))
        while idx<fps*7200 and cap.grab():
            if event.is_set():raise InterruptedError
            if idx%stride==0:
                ok,frame=cap.retrieve()
                if ok:
                    add(d,m,Image.fromarray(cv2.cvtColor(frame,cv2.COLOR_BGR2RGB)),idx/fps)
                if len(m['frames'])%8==0:report(f"解析视频　已取 {len(m['frames'])} 帧 · {round(100*idx/total) if total>0 else '?'}%")
            idx+=1
        m['seconds']=round(idx/fps,2)
        m['truncated']=bool(total>idx+fps*3)
    finally:cap.release()
    return build(d,m,report,event)
def fetch(url,folder,event,report,height=1080):
    from yt_dlp import YoutubeDL
    from yt_dlp.utils import DownloadError
    import urllib.request,ipaddress,socket
    def allowed(s):
        u=urllib.parse.urlsplit(s)
        if u.scheme!='https' or not u.hostname or u.username or u.password or u.port not in (None,443):raise ValueError('只接受 HTTPS 公开网址')
        if not all(ipaddress.ip_address(a[4][0]).is_global for a in socket.getaddrinfo(u.hostname,443)):raise ValueError('不支持本地地址')
        return u
    u=allowed(url)
    limit=2*1024**3
    if u.path.lower().endswith(('.mp4','.webm','.mkv','.mov','.avi')):
        class Redirect(urllib.request.HTTPRedirectHandler):
            def redirect_request(self,req,fp,code,msg,headers,newurl):
                allowed(newurl)
                return super().redirect_request(req,fp,code,msg,headers,newurl)
        out=folder/('clip'+Path(u.path).suffix)
        with urllib.request.build_opener(Redirect).open(url,timeout=22) as stream,out.open('wb') as f:
            while not event.is_set():
                data=stream.read(512*1024)
                if not data:break
                if shutil.disk_usage(folder).free<600*1024**2:raise ValueError("磁盘空间不足")
                f.write(data)
                if f.tell()>limit:raise ValueError('网址视频超过 2 GiB，请直接选择本地文件')
                report('下载视频　%.1f MB'%(f.tell()/1e6))
        if event.is_set():raise InterruptedError
        return out
    if not (u.hostname in ('bilibili.com','www.bilibili.com','m.bilibili.com') and re.match(r'^/video/(?:BV[A-Za-z0-9]+|av\d+)',u.path)):
        raise ValueError('请粘贴 B 站完整视频页地址或 HTTPS 视频文件直链。短链接请在浏览器打开后复制完整地址。')
    def hook(s):
        if event.is_set():raise InterruptedError
        n=s.get('downloaded_bytes') or 0
        if n>limit:raise ValueError('视频超过下载上限')
        if shutil.disk_usage(folder).free<600*1024**2:raise ValueError('磁盘空间不足')
        report('读取公开视频　%.1f MB'%(n/1e6))
    opts=dict(compat_opts={'no-certifi'},format=f'bestvideo[height<={height}][ext=mp4]/best[height<={height}][ext=mp4]/bestvideo[height<={height}]/best[height<={height}]/worstvideo/worst',
        noplaylist=True,playlist_items='1',cachedir=False,outtmpl=str(folder/'clip.%(ext)s'),socket_timeout=15,retries=1,
        quiet=True,no_warnings=True,progress_hooks=[hook],max_filesize=limit,restrictfilenames=True,noprogress=True)
    try:
        with YoutubeDL(opts) as y:y.download([url])
    except ValueError:raise
    except Exception:
        if event.is_set():raise InterruptedError
        raise ValueError('网页未返回可读取的视频。若你能正常播放授权视频，请选“播放中学习”或使用本地文件。')
    files=[f for f in folder.glob('clip.*') if f.suffix in ('.mp4','.mkv','.webm','.mov','.avi')]
    if not files:raise ValueError('未找到公开视频流，请改用本地 MP4')
    return files[0]
def watch(d,m,event,report):
    h,whole,box,identity=win.boxForVideo(event,report)
    brain=Online()
    t0=clock()
    while clock()-t0<7200 and not win.stop(event):
        if not win.matches(h,identity) or not win.visibleBox(h,whole):break
        t=clock()
        im=win.ImageGrab.grab(bbox=box,all_screens=True)
        if win.front()!=h or not win.matches(h,identity):break
        i=add(d,m,im,t-t0)
        brain.learn(image(d,i))
        report('正在学习所选画面 · %d 帧 · F10 结束'%len(m['frames']))
        while clock()-t<1 and not win.stop(event):
            if win.front()!=h:break
            time.sleep(.02)
    return brain.finish(d,m)
