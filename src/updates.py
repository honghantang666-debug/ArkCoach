"""Pull-only, private GitHub Releases channel for ArkCoach on Windows."""
import ctypes as ct, hashlib, json, os, re, shutil, subprocess, sys, tempfile, threading
import urllib.error, urllib.request, urllib.parse
from pathlib import Path

REPO='honghantang666-debug/ArkCoach'
RID='1513146752'
API='https://api.github.com/repos/'+REPO
FILES=frozenset('cards.html cards.py core.py desktop.py index.html main.py review.html selfcheck.py strategy.html tactics.py updates.py video_batch.py'.split())
MAX_FILE=2**20
def sha(b):return hashlib.sha256(b).hexdigest()
def number(v):
    if not isinstance(v,str) or not re.fullmatch(r'3\.\d{1,4}\.\d{1,4}',v):raise ValueError('版本不兼容，请使用新版安装器')
    return tuple(map(int,v.split('.')))
def parse(raw):
    m=json.loads(raw)
    number(m['version'])
    if m['repo']!=REPO or m['format']!=1 or set(m['files'])!=FILES:raise ValueError('清单或运行环境不兼容，请使用新版安装器')
    for f,item in m['files'].items():
        if not re.fullmatch('[0-9a-f]{64}',item['sha256']) or not 0<item['bytes']<=MAX_FILE:raise ValueError('更新清单有误')
    return m
def atomic(path,b):
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as f:
        temp=Path(f.name)
        try:f.write(b);f.flush();os.fsync(f.fileno())
        except Exception:f.close();temp.unlink(missing_ok=True);raise
    try:os.replace(temp,path)
    finally:temp.unlink(missing_ok=True)

def protect(data,encrypt):
    class Blob(ct.Structure):
        _fields_=[('n',ct.c_uint32),('data',ct.c_void_p)]
    buf=ct.create_string_buffer(data)
    src=Blob(len(data),ct.addressof(buf));dst=Blob()
    dll=ct.WinDLL('crypt32',use_last_error=True)
    fn=dll.CryptProtectData if encrypt else dll.CryptUnprotectData
    fn.argtypes=[ct.POINTER(Blob)]+[ct.c_void_p]*4+[ct.c_uint32,ct.POINTER(Blob)]
    if not fn(ct.byref(src),None,None,None,None,1,ct.byref(dst)):raise ValueError('Windows 凭据保护失败，请重新连接')
    try:return ct.string_at(dst.data,dst.n)
    finally:
        ct.memset(dst.data,0,dst.n)
        ct.windll.kernel32.LocalFree(ct.c_void_p(dst.data))

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*_):raise ValueError('仓库地址已更改，已停止访问')
def read(token,path,raw=False):
    if not re.fullmatch(r'github_pat_[a-zA-Z0-9_]{20,240}',token):raise ValueError('请使用 GitHub 细粒度令牌，仅授权 ArkCoach 内容读取')
    head={'Accept':'application/vnd.github.raw+json' if raw else 'application/vnd.github+json','User-Agent':'ArkCoach-Windows','Authorization':'Bearer '+token}
    req=urllib.request.Request(API+path,headers=head)
    try:
        with urllib.request.build_opener(NoRedirect).open(req,timeout=15) as res:
            b=res.read(MAX_FILE+1)
            if len(b)>MAX_FILE:raise ValueError('响应超出大小限制')
            return b if raw else json.loads(b)
    except urllib.error.HTTPError as e:
        raise ValueError({401:'令牌无效或已过期，请重新连接',403:'读取被拒绝，请核对权限或稍后再试',404:'未找到私有仓库、版本或文件，请核对 ArkCoach 的 Contents 读取权限'}.get(e.code,'GitHub 返回错误 '+str(e.code))) from None
    except OSError:raise ValueError('暂时无法连接 GitHub，离线功能可继续使用') from None

def content(token,tag,name):
    if name not in FILES|{'release.json'}:raise ValueError('更新文件不在许可范围内')
    return read(token,'/contents/src/'+name+'?ref='+urllib.parse.quote(tag,safe=''),True)
def latest(token):
    repo=read(token,'')
    if repo.get('private') is not True or str(repo['id'])!=RID or repo['full_name']!=REPO:raise ValueError('仓库身份或可见性变更，已停止更新')
    rel=read(token,'/releases/latest')
    tag=rel['tag_name']
    if rel['draft'] or rel['prerelease'] or not tag.startswith('v'):raise ValueError('仅支持正式版本')
    number(tag[1:])
    raw=content(token,tag,'release.json')
    m=parse(raw)
    if 'v'+m['version']!=tag:raise ValueError('版本标签与更新清单不一致')
    return raw,(rel.get('body') or '')[:900]

def check_dir(d):
    if d.is_symlink() or d.is_junction():raise ValueError('请使用本地原版程序目录')
    m=parse((d/'release.json').read_bytes())
    for name,item in m['files'].items():
        f=d/name
        if f.is_symlink() or not f.is_file() or sha(f.read_bytes())!=item['sha256']:
            raise ValueError(name+' 与安装版本不同，已停止覆盖')
    return m

def health(d):
    py=Path(sys.executable).with_name('python.exe') if os.name=='nt' else Path(sys.executable)
    r=subprocess.run([str(py),'-B','-X','utf8',str(d/'selfcheck.py')],cwd=d.parent,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=65,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    if r.returncode:raise ValueError('新版本离线自检未通过')
def swap(src,staged):
    old=check_dir(src)
    check_dir(staged)
    # Both directories live on the same volume. Keep the prior version for rollback.
    backup=Path(tempfile.mkdtemp(dir=src.parent,prefix='.ArkCoach-v'+old['version']+'-'))
    prev=backup/'src'
    src.rename(prev)
    try:
        staged.rename(src)
        check_dir(src)
        health(src)
        atomic(src.parent/'.ArkCoach-previous',backup.name.encode())
    except BaseException:
        if not staged.exists():src.rename(staged)
        prev.rename(src)
        raise

class Channel:
    def __init__(self,src,root):
        self.src=src
        self.secret=root/'github-read.dpapi'
        self.ignore=root/'github-skip.txt'
        self.local=parse((src/'release.json').read_bytes())
        self.guard=threading.RLock()
        self.pending=None
        self.state=dict(version=self.local['version'],connected=self.secret.exists(),note='已连接，等待检查' if self.secret.exists() else '连接后每次启动自动检查',active=False,new='',size=0,notes='',restart=False,skip=self.ignore.read_text('utf8') if self.ignore.exists() else '',previous='')
        try:self.state['previous']=check_dir(self.previous())['version']
        except Exception:pass
    def previous(self):
        name=(self.src.parent/'.ArkCoach-previous').read_text('ascii')
        if not re.fullmatch(r'\.ArkCoach-v3\.\d+\.\d+-[a-zA-Z0-9_-]+',name):raise ValueError('回退信息无效')
        par=self.src.parent/name
        if par.is_symlink() or par.is_junction():raise ValueError('无效的备份目录')
        return par/'src'
    def put(self,**data):
        with self.guard:self.state.update(data)
    def status(self):
        with self.guard:return self.state.copy()
    def command(self,cmd,p):
        with self.guard:
            if self.state['active'] or self.state['restart']:raise ValueError('请等待当前更新任务完成')
            if cmd=='up_forget':
                self.secret.unlink(missing_ok=True);self.pending=None
                self.put(connected=False,new='',notes='',note='本机令牌已删除')
            elif cmd=='up_skip':
                v=self.state['new']
                if v:
                    atomic(self.ignore,v.encode())
                    self.put(skip=v,note='已跳过自动提示，可手动安装')
            elif cmd in ('up_check','up_connect'):
                token=p.get('pat','').strip() if cmd=='up_connect' else ''
                if cmd=='up_connect' and not token:raise ValueError('请在本机输入只读令牌')
                self.pending=None
                self.put(active=True,note='正在检查 GitHub Releases…',new='',notes='')
                threading.Thread(target=self.probe,args=(token,),daemon=True).start()
            else:raise ValueError('未知更新命令')
            return self.status()
    def probe(self,newkey):
        try:
            token=newkey or protect(self.secret.read_bytes(),False).decode()
            raw,notes=latest(token)
            m=parse(raw)
            if newkey:atomic(self.secret,protect(token.encode(),True))
            self.put(connected=True)
            if number(m['version'])<=number(self.local['version']):
                self.put(note='已是最新正式版' if m['version']==self.local['version'] else '本机版本高于最新发布版')
            else:
                size=sum(e['bytes'] for f,e in m['files'].items() if e!=self.local['files'][f])
                self.pending=raw
                self.put(note='发现新版本 '+m['version'],new=m['version'],size=size,notes=notes)
        except ValueError as e:self.put(note=str(e)[:160])
        except Exception:self.put(note='无法读取更新信息，请检查网络和本机授权')
        finally:self.put(active=False)
    def apply(self,rollback,event):
        with self.guard:
            if self.state['active'] or self.state['restart']:raise ValueError('请稍后重试')
            raw=self.pending
            if not rollback and not raw:raise ValueError('请先检查更新')
            self.put(active=True,note='正在校验本机文件')
        try:
            old=check_dir(self.src)
            with tempfile.TemporaryDirectory(dir=self.src.parent,prefix='.ArkCoach-stage-') as tmp:
                d=Path(tmp)/'src';d.mkdir()
                if rollback:
                    prev=self.previous()
                    m=check_dir(prev)
                    raw=(prev/'release.json').read_bytes()
                else:
                    token=protect(self.secret.read_bytes(),False).decode()
                    m=parse(raw)
                    if number(m['version'])<=number(old['version']):raise ValueError('版本没有变化')
                    if latest(token)[0]!=raw:raise ValueError('发布内容已变更，请重新检查')
                for n,(name,meta) in enumerate(m['files'].items(),1):
                    if event.is_set():raise InterruptedError()
                    self.put(note=f'正在准备 {n} / {len(FILES)} · '+name)
                    if rollback:b=(prev/name).read_bytes()
                    elif old['files'][name]==meta:b=(self.src/name).read_bytes()
                    else:b=content(token,'v'+m['version'],name)
                    if len(b)!=meta['bytes'] or sha(b)!=meta['sha256']:raise ValueError('校验失败，已取消安装')
                    if name.endswith('.py'):compile(b,name,'exec')
                    (d/name).write_bytes(b)
                (d/'release.json').write_bytes(raw)
                if event.is_set():raise InterruptedError()
                self.put(note='安装并运行离线自检，请保持窗口打开')
                swap(self.src,d)
                self.put(restart=True,note='安装完成，正在重启')
        except InterruptedError:self.put(note='已取消，旧版仍可使用')
        except ValueError as e:self.put(note=str(e)[:180])
        except Exception:self.put(note='安装失败，请检查目录权限和网络，再重试')
        finally:self.put(active=False)
