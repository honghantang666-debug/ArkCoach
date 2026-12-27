"""Bounded, per-group URL import. Never persist signed input URLs."""
import hashlib, re, shutil, tempfile, threading, time, secrets
from urllib.parse import urlsplit, urlunsplit, parse_qs
from concurrent.futures import ThreadPoolExecutor, wait
from pathlib import Path
import core, desktop

def identify(url):
    if len(url)>8192 or re.search(r'[\s\\\x00-\x1f]',url):
        raise ValueError('请每行粘贴一个完整地址，勿附加标题或空格')
    u=urlsplit(url)
    if u.scheme!='https' or not u.hostname or u.username is not None or u.password is not None or u.port not in (None,443):
        raise ValueError('需要公开 HTTPS 地址')
    match=re.fullmatch(r'/video/(BV[A-Za-z0-9]{10}|av[0-9]+)/?',u.path)
    if match and u.hostname in ('bilibili.com','www.bilibili.com','m.bilibili.com'):
        vid=match[1]
        part=parse_qs(u.query,keep_blank_values=True).get('p',['1'])[-1]
        if not re.fullmatch('[0-9]{1,5}',part) or int(part)<1:raise ValueError('分 P 编号无效')
        return 'https://www.bilibili.com/video/'+vid+'/?p='+str(int(part)),vid+' · P'+str(int(part))
    if not u.path.lower().endswith(('.mp4','.webm','.mkv','.mov','.avi')):
        raise ValueError('请用 B 站完整 BV / av 地址或 HTTPS 视频直链，短链接须先展开')
    return urlunsplit(('https',u.hostname,u.path,u.query,'')),u.hostname[:50]+' · '+u.path.split('/')[-1][:45]

class Batch:
    def __init__(self,group,urls,workers,height):
        if not isinstance(urls,list) or not 1<=len(urls)<=50 or not all(isinstance(s,str) for s in urls):
            raise ValueError('每批请提交 1 到 50 行视频地址')
        if workers not in (1,2,3,4) or height not in (480,720,1080):raise ValueError('并发数或画质设置无效')
        self.group=group
        self.workers=int(workers)
        self.height=int(height)
        self.guard=threading.Lock()
        self.decode=threading.BoundedSemaphore(2)
        self.rows=[]
        self.urls=list(urls)
        self.keys={}
        self.token=secrets.token_hex(8)
        seen=set()
        for i,line in enumerate(urls):
            row=dict(name='第 '+str(i+1)+' 行',stage='等待',info='')
            self.rows.append(row)
            try:
                url,name=identify(line.strip())
                self.urls[i]=url
                self.keys[i]=key=hashlib.sha256(url.encode()).hexdigest()
                row.update(name=name)
                if key in seen:row.update(stage='跳过',info='本批重复')
                seen.add(key)
            except ValueError as exc:row.update(stage='失败',info=str(exc)[:120])
    def retry(self):
        with self.guard:
            return [self.urls[i] for i,r in enumerate(self.rows) if r['stage'] in ('失败','取消')]
    def set(self,i,**kw):
        with self.guard:self.rows[i].update(kw)
    def snapshot(self):
        with self.guard:rows=[dict(row) for row in self.rows]
        stages=[r['stage'] for r in rows]
        counts=[(s,stages.count(s)) for s in ('完成','失败','跳过','取消')]
        n=sum(x for _,x in counts)
        msg=f'视频队列 {n}/{len(rows)}'+''.join(f'　{s} {x}' for s,x in counts if x)
        return dict(rows=rows,count=n,summary=msg,token=self.token,workers=self.workers,height=self.height)
    def one(self,i,root,event):
        d=None
        try:
            if event.is_set():raise InterruptedError
            if shutil.disk_usage(root).free<1024**3:raise ValueError('可用空间不足 1 GiB')
            self.set(i,stage='读取',info='正在连接')
            with tempfile.TemporaryDirectory(dir=root.parent.parent) as tmp:
                src=core.fetch(self.urls[i],Path(tmp),event,lambda v:self.set(i,info=v),height=self.height)
                if event.is_set():raise InterruptedError
                self.set(i,stage='待解析',info='已下载')
                with self.decode:
                    if event.is_set():raise InterruptedError
                    self.set(i,stage='解析',info='正在打开视频')
                    folder=root/(time.strftime('%Y%m%d_%H%M%S_')+secrets.token_hex(3))
                    m=core.make(folder,'视频',self.rows[i]['name'])
                    d=folder
                    m['source_key']=self.keys[i]
                    core.ingest(d,m,src,event,lambda v:self.set(i,info=v))
            self.complete(i,d,m)
        except Exception as e:
            if d is not None and (d/'run.json').exists():
                self.complete(i,d,m,' · 请检查临时文件清理')
                return
            if d is not None:shutil.rmtree(d,ignore_errors=True)
            if event.is_set() or isinstance(e,InterruptedError):self.set(i,stage='取消',info='未入库')
            else:
                reason=str(e) if isinstance(e,(ValueError,OSError)) else '读取异常，请检查格式或改用本地文件'
                self.set(i,stage='失败',info=re.sub(r'https?://\S+','[网址]',reason)[:160])
    def complete(self,i,d,m,note=''):
        self.set(i,stage='完成',id=d.name,info=str(len(m['frames']))+' 帧'+(' · 仅部分解码' if m.get('truncated') else '')+note)
    def run(self,root,event):
        existing={}
        for f in root.glob('*/run.json'):
            m=core.load(f,{})
            if m.get('done') and m.get('source_key'):existing[m['source_key']]=f.parent.name
        with ThreadPoolExecutor(max_workers=self.workers,thread_name_prefix='video') as pool:
            jobs=[]
            for i,key in self.keys.items():
                if self.rows[i]['stage']!='等待':continue
                if key in existing:self.set(i,stage='跳过',info='本组已导入',id=existing[key])
                else:jobs.append(pool.submit(self.one,i,root,event))
            while wait(jobs,timeout=.1).not_done:
                if desktop.WIN:desktop.stop(event)
            for j in jobs:j.result()
        snap=self.snapshot()
        return snap['summary'],next((r['id'] for r in snap['rows'] if r['stage']=='完成'),'')
