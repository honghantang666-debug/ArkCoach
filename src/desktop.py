"""Visible foreground client only. No process modification or background input."""
import ctypes as c
from ctypes import wintypes as w
from pathlib import Path
import time, os, math, threading
from PIL import ImageGrab
from ctypes import byref
WIN=os.name=='nt'
if WIN:
    u=c.WinDLL('user32',use_last_error=True)
    k=c.WinDLL('kernel32',use_last_error=True)
    def api(dll,name,restype,*argtypes):
        f=getattr(dll,name);f.restype=restype;f.argtypes=argtypes;return f
    H=w.HWND;P=c.POINTER
    front=api(u,'GetForegroundWindow',H)
    getRect=api(u,'GetClientRect',w.BOOL,H,P(w.RECT))
    screen=api(u,'ClientToScreen',w.BOOL,H,P(w.POINT))
    pointer=api(u,'GetCursorPos',w.BOOL,P(w.POINT))
    key=api(u,'GetAsyncKeyState',c.c_short,c.c_int)
    pointWindow=api(u,'WindowFromPoint',H,w.POINT)
    top=api(u,'GetAncestor',H,H,w.UINT)
    pidOf=api(u,'GetWindowThreadProcessId',w.DWORD,H,P(w.DWORD))
    openProc=api(k,'OpenProcess',w.HANDLE,w.DWORD,w.BOOL,w.DWORD)
    pathOf=api(k,'QueryFullProcessImageNameW',w.BOOL,w.HANDLE,w.DWORD,w.LPWSTR,P(w.DWORD))
    close=api(k,'CloseHandle',w.BOOL,w.HANDLE)
    getText=api(u,'GetWindowTextW',c.c_int,H,w.LPWSTR,c.c_int)
    nameOf=api(u,'GetClassNameW',c.c_int,H,w.LPWSTR,c.c_int)
    cursor=api(u,'SetCursorPos',w.BOOL,c.c_int,c.c_int)
    send=api(u,'mouse_event',None,w.DWORD,w.DWORD,w.DWORD,w.DWORD,c.c_size_t)
    focus=api(u,'SetForegroundWindow',w.BOOL,H)
    visible=api(u,'IsWindowVisible',w.BOOL,H)
    try:api(u,'SetProcessDpiAwarenessContext',w.BOOL,c.c_void_p)(c.c_void_p(-4))
    except AttributeError:u.SetProcessDPIAware()
def windows():
    if not WIN:raise ValueError('录制、打开游戏和操作功能需要 Windows 10/11 x64')
def pressed(code):return bool(key(code)&0x8000)
def pos():
    p=w.POINT()
    if not pointer(byref(p)):raise ValueError('无法读取光标')
    return p.x,p.y
def target(h):
    p=w.DWORD()
    pidOf(h,byref(p));ph=openProc(0x1000,False,p.value)
    if not ph:raise ValueError('无法读取前台程序路径，请确认游戏在普通用户权限下运行')
    buf=c.create_unicode_buffer(32768);n=w.DWORD(len(buf))
    try:
        if not pathOf(ph,0,buf,byref(n)):raise ValueError('未找到窗口的程序路径')
        path=buf.value
    finally:close(ph)
    nameOf(h,buf,len(buf));cls=buf.value;getText(h,buf,len(buf))
    return dict(exe=path,cls=cls,title=buf.value)
def matches(h,binding):
    if not h or not binding:return False
    try:
        info=target(h)
        return info['exe'].casefold()==binding['exe'].casefold() and info['cls']==binding['cls'] and info['title']==binding['title']
    except (ValueError,OSError):return False
def bounds(h):
    r=w.RECT();p=w.POINT()
    if not getRect(h,byref(r)) or not screen(h,byref(p)) or r.right<300 or r.bottom<150:raise ValueError('窗口太小或已最小化')
    return p.x,p.y,r.right,r.bottom
def inside(box,x,y):
    l,t,W,T=box
    return l<=x<l+W and t<=y<t+T
def xy(box,x,y):
    l,t,W,T=box
    return l+min(W-1,round(W*x)),t+min(T-1,round(T*y))
def owned(h,pt):return top(pointWindow(w.POINT(*pt)),2)==h
def visibleBox(h,b):
    return front()==h and bounds(h)==b and all(owned(h,xy(b,x,y)) for x in (.04,.50,.96) for y in (.04,.50,.96))
def grab(h,b):
    if not visibleBox(h,b):raise ValueError('窗口移位、被遮挡或失焦，已停止')
    l,t,W,T=b
    im=ImageGrab.grab(bbox=(l,t,l+W,t+T),all_screens=True).convert('RGB')
    if front()!=h or bounds(h)!=b:raise ValueError('截取时切换了窗口')
    return im
def verify(info):
    text=(Path(info['exe']).stem+' '+info['title']).casefold()
    if not any(s in text for s in ['明日方舟','arknights','arknight','鹰角','hypergryph','launcher','hgly','hg laun']):raise ValueError('未识别为明日方舟或鹰角启动器。请在正确窗口按 F8。')
    if Path(info['exe']).stem.casefold() in ['chrome','msedge','firefox','explorer','brave','opera','vivaldi','iexplore','cmd','powershell','applicationframehost']:raise ValueError('不能绑定浏览器或系统窗口')
def stop(event):
    if event.is_set() or pressed(0x79) or pressed(27):event.set();return True
    return False
def waitF8(event,bind=None,launcher=False):
    windows()
    end=time.monotonic()+120
    while time.monotonic()<end:
        if stop(event):raise InterruptedError
        if pressed(0x77):
            h=front();info=target(h);verify(info)
            if bind and not matches(h,bind):raise ValueError('前台与已绑定窗口不一致，已取消')
            if not launcher and not any(s in (Path(info['exe']).stem+' '+info['title']).casefold() for s in ['arknight','明日方舟']):raise ValueError('请在游戏实际窗口按 F8')
            b=bounds(h)
            pt=pos()
            while pressed(0x77):
                if stop(event):raise InterruptedError
                time.sleep(.01)
            if not visibleBox(h,b):raise ValueError('请确保窗口完整可见')
            import winsound
            winsound.MessageBeep()
            return h,b,info,pt
        time.sleep(.016)
    raise ValueError('等待 F8 超时')
def findWindow(binding):
    windows()
    if matches(front(),binding):return front()
    found=[]
    @c.WINFUNCTYPE(w.BOOL,w.HWND,w.LPARAM)
    def check(h,x):
        if visible(h) and matches(h,binding):found.append(h)
        return True
    u.EnumWindows(check,0)
    if len(found)==1:
        focus(found[0]);return found[0]
    return None
def shell(path):
    windows()
    if not path or not Path(path).is_file() or Path(path).suffix.lower() not in ('.exe','.lnk'):raise ValueError('请选择已安装的官方启动程序或明日方舟快捷方式')
    os.startfile(path,'open',cwd=str(Path(path).parent))
def pick():
    windows()
    class Dialog(c.Structure):
        _fields_=[('size',w.DWORD),('owner',w.HWND),('inst',w.HINSTANCE),('filter',w.LPCWSTR),('custom',w.LPWSTR),('nc',w.DWORD),('idx',w.DWORD),('file',w.LPWSTR),('n',w.DWORD),('ft',w.LPWSTR),('nt',w.DWORD),('init',w.LPCWSTR),('title',w.LPCWSTR),('flags',w.DWORD),('offset',w.WORD),('ext',w.WORD),('de',w.LPCWSTR),('data',w.LPARAM),('hook',c.c_void_p),('template',w.LPCWSTR),('res',c.c_void_p),('res2',w.DWORD),('ex',w.DWORD)]
    d=Dialog();d.size=c.sizeof(d);d.owner=front()
    buf=c.create_unicode_buffer(32768);d.file=c.cast(buf,w.LPWSTR);d.n=len(buf);d.idx=1
    d.filter='启动程序或快捷方式\0*.exe;*.lnk\0\0';d.title='选择平时使用的明日方舟或鹰角启动程序';d.flags=0x1000|0x800|8|0x100000
    if c.windll.comdlg32.GetOpenFileNameW(byref(d)):
        if Path(buf.value).suffix.lower() in ('.exe','.lnk'):return buf.value
        raise ValueError('请选择 .exe 或 .lnk 文件')
    return ''
def gesture(h,b,points,event,identity):
    if not matches(h,identity) or not visibleBox(h,b) or pressed(1):raise ValueError('目标窗口已变更或鼠标正在使用')
    def check(pt):
        if stop(event):raise InterruptedError
        if front()!=h or bounds(h)!=b or not inside(b,*pt) or not owned(h,pt):raise ValueError('操作目标发生变化，已停止')
    start=xy(b,*points[0][1:]);check(start)
    if not cursor(*start):raise ValueError('系统拒绝移动鼠标')
    time.sleep(.055);check(start)
    if math.dist(pos(),start)>4:raise ValueError('鼠标被接管')
    send(2,0,0,0,0)
    try:
        t0=time.monotonic();last=start
        for tm,x,y in points[1:]:
            p=xy(b,x,y)
            while time.monotonic()-t0<tm:
                check(last)
                if math.dist(pos(),last)>12:raise ValueError('检测到手动移动鼠标，已停止')
                time.sleep(.006)
            check(p)
            if not cursor(*p):raise ValueError('移动鼠标失败')
            last=p
        check(last)
    finally:send(4,0,0,0,0)
def boxForVideo(event,report):
    windows()
    corners=[]
    for name in ['左上角','右下角']:
        report('在播放窗口把光标移到视频'+name+'内侧，按 F8。不要框选任何其他内容。')
        deadline=time.monotonic()+150
        while not pressed(0x77):
            if stop(event):raise InterruptedError
            if time.monotonic()>deadline:raise ValueError('选择播放区域超时')
            time.sleep(.015)
        h=front()
        if not corners:ref=h;whole=bounds(h)
        pp=pos()
        if h!=ref or not owned(h,pp) or not inside(whole,*pp):raise ValueError('请在同一播放窗口内框选')
        corners.append(pp)
        while pressed(0x77):
            if stop(event):raise InterruptedError
            time.sleep(.01)
        import winsound
        winsound.MessageBeep()
    (x,y),(r,b)=corners
    if r-x<300 or b-y<160:raise ValueError('区域太小或角点顺序有误')
    return ref,whole,(x,y,r+1,b+1),target(ref)
