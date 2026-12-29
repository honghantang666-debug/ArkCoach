#@title ArkCoach 专项续训 · R14 生存与超额对数 DPS（先执行原笔记本的准备单元）
import torch, numpy as np
import math
from zoneinfo import ZoneInfo
ENV=dict(os.environ,ECON_MODE='mode_multi_abyss',ECON_SH_ENV=str(BIN),SH_MAP_FEAT='1',
    ECON_OFFER_FEAT='1',ECON_MERGE_FEAT='1',ECON_OFFER_WAIT='1',SH_ITEM_ROW='1',
    SH_NO_AUTOSELL='1',SH_OFFER_LOCK='1',ECON_NO_ITEM_SELL='1',SH_DEV_FIXES='all',
    SH_REAL_FIXES='all,-solomove',SH_COCOON_FIX='1',SH_LIVE_LAYERS='all',ECON_CMD_CAND='1',
    ECON_ROLL_RM='1',ECON_SAVE_EVERY='1',ECON_EVAL_GAMES='4',ECON_EVAL_EVERY='8',
    ECON_UPD_FRAC='0.35',ECON_LR='0.000003',ECON_MB='96',ECON_EPOCHS='2',CUDA_VISIBLE_DEVICES='',
    OMP_NUM_THREADS='2',MKL_NUM_THREADS='2',OPENBLAS_NUM_THREADS='1',RAYON_NUM_THREADS='2',
    TORCH_FORCE_WEIGHTS_ONLY_LOAD='1')
raw=call('bash','-c','source ./env.sh && env -0',env=ENV)
ENV.update(dict(v.split('=',1) for v in raw.split('\0') if '=' in v))
assert ENV['ECON_MODE']=='mode_multi_abyss' and Path(ENV['ECON_GEN_RS']).name=='placement-v0.2.0.genrs'
SPEC=json.loads(Path(str(WEIGHT)+'.json').read_text())
assert SPEC['kind']=='attn' and [SPEC[k] for k in ['d','layers','heads','ffn']]==[128,3,4,512]
flat=np.fromfile(WEIGHT,dtype='<f4')
assert np.isfinite(flat).all()
pos=0
sd={}
for k,shape in SPEC['tensors']:
    end=pos+math.prod(shape)
    if k!='off':sd[k]=torch.from_numpy(flat[pos:end].copy().reshape(shape))
    pos=end
assert pos==len(flat) and 'ldyn.weight' in sd and 'emb.weight' in sd
INIT=ROOT.parent/'alpha-init.pt'
torch.save({'net':sd},INIT)
print('已转入 AlphaArk',WEIGHT.name,'·',len(flat),'个参数 · 站位',Path(ENV['ECON_GEN_RS']).name,flush=True)
def jst():return datetime.datetime.now(ZoneInfo('Asia/Tokyo')).isoformat(timespec='seconds')

import fcntl, csv, collections
HOME=Path('/content/ArkCoach-Focus-v2')
HOME.mkdir(exist_ok=True)
lock10=(HOME/'run.lock').open('a')
fcntl.flock(lock10,fcntl.LOCK_EX|fcntl.LOCK_NB)
try:
    resume=HOME/'focus-resume.zip'
    # 只续接已完成的专项训练，避免因网盘断开而重跑历史。
    import io, re, uuid
    RUN_ID='focus10-restart-20261229-v2'
    ORIGINAL='fa77c54169cd020f367a4aef6d7dd8d0d2fb16576614db1da9a4f6d7f507f68b'
    EXPECTED={'band_bonus','band_fund','band_amiya','band_takecare','band_mess','band_protect'}
    def sha_file(path):
        h=hashlib.sha256()
        with path.open('rb') as f:
            for block in iter(lambda:f.read(2**20),b''):
                h.update(block)
        return h.hexdigest()
    
    def inspect_zip(path, digest=None, check_model=True):
        if digest is not None and sha_file(path)!=digest:
            raise ValueError('文件摘要不一致')
        with zipfile.ZipFile(path) as z:
            assert z.testzip() is None and len(z.namelist())==len(set(z.namelist()))
            m=json.loads(z.read('arkcoach.json'))
            i=m['iteration']
            assert set(m['updates'])==EXPECTED and m['pin']==PIN
            assert m['weights']==json.loads((ROOT.parent/'weights.json').read_text())
            assert i>=213 and m['training_matches']==i*4
            history=[json.loads(t) for t in z.read('coop/duo.jsonl').splitlines()]
            assert len(history)==i and all(r['it']==k and len(r['roll'])==4 for k,r in enumerate(history))
            if i==213:
                assert sha_file(path)==ORIGINAL
            else:
                assert m['run_id']==RUN_ID and m['experiment']=='focus10-v1'
                assert m['focus_games']==4*(i-213) and 0<m['focus_seconds']<=36000
                rows=list(csv.DictReader(io.StringIO(z.read('stacks.csv').decode('utf-8-sig'))))
                assert len(rows)==m.get('recorded_games',m['focus_games'])
                assert len({r['种子'] for r in rows})==len(rows)
                for k,r in enumerate(history[213:]):
                    assert r['teacher_hash']==history[0]['teacher_hash']
                    assert set(r['updated'])=={'band_mess','band_protect'}
                    for j,g in enumerate(r['roll']):
                        row=rows[k*4+j]
                        assert int(row['种子'])==g['seed'] and row['已更新模型']=='1'
            for b in EXPECTED:
                assert z.getinfo('coop/'+b+'_cur').file_size>0
                data=z.read('coop/'+b+'/state.pt')
                if check_model:
                    ck=torch.load(io.BytesIO(data),map_location='cpu',weights_only=True)
                    assert ck['iter']+1==i and ck['opt']['state'] and ck['net']
                    assert all(torch.isfinite(x).all() for x in ck['net'].values())
        return m
    
    def require_drive():
        # 防止挂载掉线后误写入本地的同名空目录。
        if not os.path.ismount(MOUNT) or not (MOUNT/'MyDrive').is_dir():
            raise OSError('Google Drive 未挂载或已断开，无法确认云端存档')
    
    def write_checked(src,dst,digest):
        require_drive()
        if dst.exists() and sha_file(dst)==digest:return
        tmp=dst.with_name('.'+uuid.uuid4().hex+'.part')
        with src.open('rb') as a,tmp.open('wb') as b:
            shutil.copyfileobj(a,b,2**20)
            b.flush()
            try:os.fsync(b.fileno())
            except OSError as exc:
                # 部分 Drive 挂载不支持 fsync，仍必须关闭后重新打开并校验文件。
                if exc.errno not in (22,38,95):raise
        require_drive()
        if sha_file(tmp)!=digest:raise OSError('临时文件读回失败')
        tmp.replace(dst)
        if sha_file(dst)!=digest:raise OSError('正式文件读回失败')
    
    def cloud_save(src,kind):
        # 先校验新档再轮换。起点、最终结果不参与轮换。
        digest=sha_file(src)
        m=inspect_zip(src,digest)
        dst=VAULT/(f"{kind}-{m['iteration']:07d}-{digest}.zip")
        for attempt in range(3):
            try:
                write_checked(src,dst,digest)
                inspect_zip(dst,digest)
                print('Drive 读回校验通过',jst(),dst.name,flush=True)
                break
            except Exception as exc:
                print('⚠ 存档失败',jst(),repr(exc),'保留上次备份',flush=True)
                if attempt==2:raise
                time.sleep(5*(attempt+1))
        if kind=='round':
            good=0
            for other in sorted(VAULT.glob('round-*.zip'),reverse=True):
                match=re.fullmatch(r'round-([0-9]{7})-([a-f0-9]{64})[.]zip',other.name)
                if not match:continue
                try:
                    if other!=dst:
                        old=inspect_zip(other,match[2],check_model=False)
                        assert old['iteration']==int(match[1])
                    good+=1
                    if good>3 and other!=dst and int(match[1])<m['iteration']:other.unlink()
                except Exception as exc:print('保留未确认的旧文件',other.name,repr(exc),flush=True)
        return dst
    
    def choose_archive():
        require_drive()
        candidates=[]
        errors=[]
        for p in [resume,*VAULT.glob('round-*.zip'),*VAULT.glob('result-*.zip')]:
            if not p.exists():continue
            try:
                with zipfile.ZipFile(p) as z:m=json.loads(z.read('arkcoach.json'))
                if m.get('run_id')==RUN_ID:
                    candidates.append((m['iteration'],m['focus_seconds'],p))
                else:raise ValueError('不属于本次训练')
            except Exception as exc:errors.append((p.name,str(exc)))
        for _,__,p in sorted(candidates,reverse=True):
            try:
                m=inspect_zip(p,None if p==resume else p.stem.split('-')[-1])
            except Exception as exc:
                errors.append((p.name,str(exc)))
                continue
            if errors:print('⚠ 跳过无效存档',errors,flush=True)
            if m['focus_seconds']>=36000:raise RuntimeError('十小时训练已完成，拒绝重复运行')
            if m['iteration']<262:raise RuntimeError('缺少第 262 轮或更新的有效存档，停止续训')
            if p==resume:cloud_save(p,'round')
            return p
        raise RuntimeError('未找回有效续训包，禁止回退重训。'+str(errors))
    
    MOUNT=Path('/content/drive')
    if not os.path.ismount(MOUNT):
        from google.colab import drive
        drive.mount(str(MOUNT))
    require_drive()
    VAULT=MOUNT/'MyDrive'/'ArkCoach-Colab'/RUN_ID
    VAULT.mkdir(parents=True,exist_ok=True)
    script=Path('/content/ark10_v2.py')
    write_checked(script,VAULT/script.name,sha_file(script))
    archive=choose_archive()
    print('本次恢复来源',archive.name,flush=True)
except BaseException:
    lock10.close()
    raise
with zipfile.ZipFile(archive) as z:
    meta=json.loads(z.read('arkcoach.json'))
    assert meta['pin']==PIN and meta['weights']==json.loads((ROOT.parent/'weights.json').read_text())
    if meta['iteration']>213:assert meta['experiment']=='focus10-v1'
    assert z.testzip() is None
    for q in z.namelist():
        assert (HOME/q).resolve().is_relative_to(HOME) and (q.startswith('coop/') or q in ['weights.json','arkcoach.json','stacks.csv'])
    z.extractall(HOME)
for band in meta['updates']:
    ck10=torch.load(HOME/'coop'/band/'state.pt',weights_only=True,map_location='cpu')
    assert ck10['iter']+1==meta['iteration'] and ck10['opt']['state']
del ck10
print('已恢复六网与优化器，起点',meta['iteration'],'累计',meta['training_matches'],flush=True)

#@title ⑥ 六策略引擎 · ①②后运行本格，再执行⑦。跳过③④⑤
# ArkCoach extensions to Archettto/alpha-ark (GPL-3.0-or-later).
assert 'ENV' in globals() and not getattr(globals().get('duo_worker'),'is_alive',lambda:False)()
root6=ROOT/'engine/src'
def patch6(file,edits):
    source=call('git','show',PIN+':engine/src/'+file+'.rs')+'\n'
    for a6,b6 in edits:
        assert source.count(a6)==1,(file,a6,source.count(a6))
        source=source.replace(a6,b6)
    (root6/(file+'.rs')).write_text(source)
for f6,v6 in [('env','PORTED_BANDS'),('econ/team','TM_BANDS')]:
    patch6(f6,[(v6+': [&str; 6]',v6+': [&str; 8]'),('"band_jesica", "band_damaztic"];','"band_jesica", "band_damaztic", "band_mess", "band_protect"];')])
methods6='''
    fn ark_can(&self,id:&str)->bool {
        self.round>=4 && self.gate().is_ok() && self.command_skill().is_some_and(|s| s["effectId"].as_str()==Some(id) && self.command_reason(s).is_none())
    }
    fn ark_paid(&mut self,id:&str) {
        let record=self.command.as_mut().unwrap().records.iter_mut().find(|v|v.effect_id==id).unwrap();
        assert_eq!(record.used,0);record.used+=1;record.total_used+=1;
        self.after_spend(0.0,"command");self.recompute();
    }
    fn ark_transform(&mut self,u:u32)->bool {
        if !self.ark_can("aceffect_band_112"){return false;}
        let Some(l)=self.find(u) else{return false};
        let tier=(self.d.chess_tier(self.at(l).id)+1).min(6);
        let Some(id)=self.roll_chess(6,Some(tier),None,None,false,&[]) else{return false};
        if self.chess_excluded(id){return false;}
        assert_eq!(self.d.chess_tier(id),tier);
        let mut old=self.detach(l);self.remove_tokens_of(u);self.return_copies(&mut old);
        for it in old.items{self.stow(it,true,None);}
        self.check_item_merges(false);self.acquire_chess(id,"transform",true,false);
        self.ark_paid("aceffect_band_112");true
    }
    fn ark_gap(&self)->Option<(usize,f64)> {
        if !self.ark_can("aceffect_band_94"){return None;}
        let m=self.command_marks.iter().find(|m|m.get("arkLowest").is_some())?;
        let loss=self.lp-m["hp"].as_f64()?;
        if loss>0.0{Some((m["arkLowest"].as_u64()? as usize,loss))}else{None}
    }
    fn ark_guard(&mut self)->bool {
        let Some((target,loss))=self.ark_gap() else{return false};
        self.lp-=loss;self.stats.lp_lost+=loss;self.add_funds(loss.min(10.0));
        self.command_marks.push(json!({"arkPrepRound":self.round,"arkHeal":target,"amount":loss}));
        self.ark_paid("aceffect_band_94");true
    }
'''
patch6('econ/cands',[
('    Command }','    Command, Quintus(u32), Guard }'),('Act::Command => "command"','Act::Quintus(_)=>"quintus",Act::Guard=>"guard",Act::Command => "command"'),
('Act::Sell(u) | Act::Bench(u) | Act::Field(u) | Act::Destroy(u) => json!', 'Act::Quintus(u) | Act::Sell(u) | Act::Bench(u) | Act::Field(u) | Act::Destroy(u) => json!'),
('    pub fn apply_cand(',methods6+'    pub fn apply_cand('),('Act::Command => match self.command_usable_no_target()', 'Act::Guard=>self.ark_guard(),Act::Quintus(u)=>self.ark_transform(*u),Act::Command => match self.command_usable_no_target()'),
('        // ECON_CMD_CAND: the command', '''        if cmd_cand(){if let Some((_,loss))=self.ark_gap(){
            let mut a=cand(T_CMD,Act::Guard); self.misc(&mut a,0.0,0.0,hand_free);
            a.dy[0]=(loss/40.0) as f32; a.dy[1]=(loss.min(10.0)/10.0) as f32;out.push(a);
        }}
        // ECON_CMD_CAND: the command'''),
('            out.push(c);\n        }\n        // the game refuses to sell', '''            if cmd_cand() && self.ark_can("aceffect_band_112") {
                let mut a=c.clone();a.t=T_CMD;a.act=Act::Quintus(p.uid);out.push(a);
            }
            out.push(c);
        }
        // the game refuses to sell''')])
patch6('coop',[
    # 直接保存每席的 bossDamage。场上四席共用同一段战斗时间。
    ('    pool: f64,', '''    pool: f64,
    raw_hp: [f64; SEATS],
    target_sec: f64,
    elapsed_sec: f64,'''),
    ('    let mut dmg = [0.0f64; SEATS];', '''    let mut dmg = [0.0f64; SEATS];
    let mut raw_hp = [0.0f64; SEATS];'''),
    ('dmg[i] = if bd.is_finite() { crate::jsmath::max(0.0, bd) / max_hp } else { 0.0 };',
     '''raw_hp[i] = if bd.is_finite() { crate::jsmath::max(0.0, bd) } else { 0.0 };
            dmg[i] = raw_hp[i] / max_hp;'''),
    ('dmg, pool: max_hp, kill }', '''dmg, pool: max_hp, kill, raw_hp, target_sec: lt,
        // 胜利计至击杀帧，失败计至战斗停止帧。换算到游戏倒计时使用的秒数。
        elapsed_sec: kill_tick.unwrap_or(ticks) as f64 * dt / scale }'''),
    ('            co.insert("hcDmgAll".into(), all(&hc));', '''            for (key, battle) in [("faBoss", &fa), ("hcBoss", &hc)] {
                let info = battle.as_ref().map(|v| json!({
                    "damage": v.raw_hp[i], "seconds": v.elapsed_sec,
                    "pool_hp": v.pool, "target_seconds": v.target_sec
                })).unwrap_or(Value::Null);
                co.insert(key.into(), info);
            }
            co.insert("hcDmgAll".into(), all(&hc));'''),
('    let draft = band_draft(&mut c, dup_b.as_deref());',"""
    // 每局从独立的伪随机序列抽第二名老师，不扰动模拟器的商店和战斗随机流。
    let mut z=(seed as u64).wrapping_add(0x9e3779b97f4a7c15);
    z=(z^(z>>30)).wrapping_mul(0xbf58476d1ce4e5b9);
    z=(z^(z>>27)).wrapping_mul(0x94d049bb133111eb);
    z^=z>>31;
    let teacher=["band_fund","band_amiya","band_takecare"][(z%3) as usize];
    let mut team=vec!["band_bonus".to_string(),teacher.to_string(),"band_mess".to_string(),"band_protect".to_string()];
    team.rotate_left(((z>>16)%4) as usize);
    let draft=band_draft(&mut c,Some(team.as_slice()));"""),
('        let mut pst: Vec<PrepSt>', '''        for &i in &alive {
            if c.seats[i].band_id.as_deref()!=Some("band_protect") || r<4 {continue;}
            if let Some(j)=alive.iter().copied().filter(|&j|j!=i).min_by(|&a,&b|c.seats[a].lp.total_cmp(&c.seats[b].lp).then(a.cmp(&b))){
                let hp=c.seats[j].lp;
                c.seats[i].command_marks.push(json!({"arkPrepRound":r,"arkLowest":j,"hp":hp}));
            }
        }
        let mut pst: Vec<PrepSt>'''),
('        if r == d.boss_round() { for &i in &alive { runs[i].fa_lp', '''        for &i in &alive {
            if let Some(m)=c.seats[i].command_marks.iter().find(|m|m.get("arkHeal").is_some() && m["arkPrepRound"]==json!(r)){
                let j=m["arkHeal"].as_u64().unwrap() as usize;let lost=m["amount"].as_f64().unwrap();
                let other=&mut c.seats[j];let cap=d.start_lp(other.band_id.as_deref().unwrap()) as f64;
                if other.alive {other.lp=(other.lp+lost).min(cap);}
            }
            c.seats[i].command_marks.retain(|m|m.get("arkPrepRound").is_none());
        }
        if r == d.boss_round() { for &i in &alive { runs[i].fa_lp'''),
('"coop": { "mode": d.mode_id, "seat": i,','''"coop": { "arkUses":g.command.as_ref().map(|c|c.records.iter().filter(|x|x.effect_id=="aceffect_band_112" || x.effect_id=="aceffect_band_94").map(|x|x.total_used).sum::<i64>()).unwrap_or(0),"mode": d.mode_id, "seat": i,'''),
('if matches!(act, Act::Field(_) | Act::Bench(_) | Act::Sell(_)','if matches!(act, Act::Quintus(_) | Act::Field(_) | Act::Bench(_) | Act::Sell(_)')])
print('昆图斯、献身护卫 · 编译中',jst(),flush=True)
build()
BIN6=BIN.with_name('sh_env_ark6');shutil.copy2(BIN,BIN6)
print('扩展 v2 编译成功',jst())
BANDS=['band_bonus','band_fund','band_amiya','band_takecare','band_mess','band_protect']
# 上游终局压缩关闭，避免对已经分段的奖励再次取对数。
ENV=dict(ENV,ECON_COMP='0',ECON_PHI='0',ECON_REAL_RW='1',SH_TEAM_BANDS='1',ECON_SH_ENV=str(BIN6),ECON_ROLL_TMP='')
import threading
BASE=Path('/content/ArkCoach-Focus-v2')
BASE.mkdir(exist_ok=True)
OUT=BASE/'coop'
shutil.copy2(ROOT.parent/'weights.json',BASE/'weights.json')
ENV=dict(ENV,ECON_EVAL_GAMES='2',ECON_EVAL_EVERY='4')
# ArkCoach modification to Archettto/alpha-ark (GPL-3.0-or-later).
ORIG=ROOT/'training/econ/full/attn/ppo_attn.py'
PPO=ORIG.with_name('ark_focus.py')
s=call('git','show',PIN+':training/econ/full/attn/ppo_attn.py')+'\n'
assert 'ArkCheckpoint ' not in s
start=s.index('def coop_main():')
end=s.index('if COOP_NETS:',start)
prefix,x,suffix=s[:start],s[start:end],s[end:]
# 上游说明描述的是原始训练目标。专项训练在 coop_main 内替换奖励。
prefix=prefix.replace("real_reward.py: 30 × its Hidden Core damage share","ArkCoach: personal R14 survival + Boss DPS with diminishing returns")
prefix=prefix.replace("""reward of a seat is real_reward.py's co-op reward: ECON_COOP_RW_SCALE (30) × its own share of the Hidden Core pool's HP
(real.coop.hcDmg).""","""reward of a seat is 5 for entering R14 alive plus 5 for meeting both personal DPS targets, with logarithmic bonuses above each target.""")
prefix=prefix.replace("    r_ = copy.deepcopy(n_)", """    r_ = copy.deepcopy(n_)
    # Mild student-only exploration temperature at initialization. Resume overrides this.
    with torch.no_grad(): n_.out[-1].weight.div_(1.05)""")
prefix=prefix.replace("COOP_BANDS = ['band_bonus', 'band_fund', 'band_amiya', 'band_takecare']",'COOP_BANDS = '+repr(BANDS)).replace("and b == 'band_fund':","and b in ('band_fund','band_mess','band_protect'):")
assert 'band_protect' in prefix and len(BANDS)==6
def edit(a,b):
    global x
    assert x.count(a)==1,a
    x=x.replace(a,b)
edit("    B = {b: coop_band", "    torch.manual_seed(42001)\n    B = {b: coop_band")
edit('    signal.signal(',r'''    global KLC
    import hashlib
    from pathlib import Path
    pairs=[(0,1),(2,3),(0,2),(1,3),(0,3),(1,2)]
    def duo_pair(i):
        return [COOP_BANDS[k] for k in pairs[i%6]]
    def digest(m):
        h=hashlib.sha256()
        for t in m.state_dict().values():h.update(t.detach().cpu().contiguous().numpy().tobytes())
        return h.hexdigest()
    assert all(x['start']==st for x in B.values())
    refs={b:digest(x['ref']) for b,x in B.items()}
    assert all(not p.requires_grad for x in B.values() for p in x['ref'].parameters())
    def students():
        return {b:digest(x['net']) for b,x in B.items()}
    classic=COOP_BANDS[:4]
    extra=COOP_BANDS[4:]
    def lineup(active):
        if active==extra:
            roster=['band_bonus',classic[1+(it//3)%3],*extra]
            offset=(it//3)%4
            return roster[offset:]+roster[:offset]
        assert set(active)<=set(classic)
        return classic
    def deploy(active):
        assert len(set(active))==2 and set(active)<=set(B)
        for b in B:export(B[b]['net' if b in active else 'ref'], B[b]['cur'])
        seats=lineup(active)
        if 'band_protect' in seats:
            assert active==extra and 'band_bonus' in seats and 'band_bonus' not in active
        return dict(nets_env(),ECON_COOP_BANDS=','.join(seats))
    def record(games,active,n):
        matches={}
        for g in games:
            assert not g.get('err') and g['real'].get('coop') and g.get('seed') is not None
            matches.setdefault(g['seed'],[]).append(g)
        assert len(matches)==n,(len(matches),n)
        rows=[]
        for seed,m in sorted(matches.items()):
            assert len(m)==4 and {g['band'] for g in m}==set(lineup(active))
            assert all(lineup(active)[g['real']['coop']['seat']]==g['band'] for g in m)
            row={'seed':seed,'student':active,'win':int(bool(m[0]['real'].get('win'))),'clear':int(bool(m[0]['real'].get('hcl')))}
            # 原伤害占比仅用于复盘。独立保存各席伤害、实战秒数、DPS 和训练奖励。
            row['reward_mode']='r14_dps_log_v2'
            row['boss_by_band']={g['band']:boss_score(g['real']) for g in m}
            for stage in ('r14','hidden'):
                times={v[stage]['seconds'] for v in row['boss_by_band'].values()}
                if len(times)!=1:raise ValueError(f'同场战斗计时不一致 {seed} {stage}')
            for g in m:
                if game_R(g)!=row['boss_by_band'][g['band']]['reward']:
                    raise RuntimeError('PPO 训练入口没有使用 DPS 奖励')
            row['alpha_bands']=[g['band'] for g in m if g['band'] not in active]
            if active==extra:
                assert 'band_bonus' in row['alpha_bands'] and 'band_protect' in active
                row['damage_by_band']={g['band']:[g['real']['coop']['faDmg'],g['real']['coop']['hcDmg']] for g in m}
                row['uses']={g['band']:g['real']['coop']['arkUses'] for g in m if g['band'] in extra}
                assert all(0<=v<=12 for v in row['uses'].values())
            rows.append(row)
        if active==extra:print('Duo skills | AlphaArk=复奏 + teammate | skill uses', {b:sum(q['uses'][b] for q in rows) for b in extra},flush=True)
        return rows
    def paired(i,active,n,base):
        data=[]
        for team in [active,[b for b in classic if b not in active]]:
            collect(tmpd('eval'),n,base,True,B[COOP_BANDS[0]]['cur'],deploy(team))
            eg=json.loads((Path(tmpd('eval'))/'games.json').read_text())['games']
            rows=record(eg,team,n)
            coop_stats(i,'eval',eg)
            data.append(rows)
        assert [r['seed'] for r in data[0]]==[r['seed'] for r in data[1]]
        return data[0]+data[1]
    def metric(rows):
        a,t,w,h=[sum(r[k] for r in rows) for k in ('ark','alpha','win','clear')]
        return dict(pairs=len(rows)//2,ratio=round(a/t,5) if t>1e-8 else None,
                    r14=round(w/len(rows),5),hidden=round(h/len(rows),5))
    journal=Path(runp)/'duo.jsonl'
    history=[json.loads(s) for s in journal.read_text().splitlines() if s.strip() and json.loads(s)['it']<st] if journal.exists() else []
    assert len(history)==st
    journal.write_text(''.join(json.dumps(r)+'\n' for r in history))
    statsfile=Path(runp)/'coop_stats.jsonl'
    if statsfile.exists():statsfile.write_text(''.join(s+'\n' for s in statsfile.read_text().splitlines() if s.strip() and json.loads(s)['it']<st))
    push=bool(history and history[-1]['push_next'])
    # 个人进入 R14 即得生存分。各 Boss 先独立计算达标率，再按阶段合并。
    SURVIVAL_POINTS, DPS_POINTS, EXCESS_SCALE = 5.0, 5.0, 0.25
    def boss_score(real):
        import math
        # 引擎只为 R14 在场席位写入 faLp，不能用队伍是否通关代替。
        survived = real['faLp'] is not None
        if real['coop']['seats'] != 4:
            raise ValueError('专项要求四席')
        def stage(key,reached):
            battle=real['coop'][key]  # 旧引擎没有该字段时必须停止，防止误用旧奖励。
            if battle is None:
                if reached:raise ValueError(f'{key} 缺少已进入战斗的计时')
                return dict(damage=0.,seconds=None,dps=0.,pool_hp=None,target_seconds=None,
                            target_dps=None,ratio=0.,score=0.)
            damage,seconds=float(battle['damage']),float(battle['seconds'])
            if not (math.isfinite(damage) and damage>=0 and math.isfinite(seconds) and seconds>0):
                raise ValueError(f'{key} 伤害或战斗时长异常')
            dps=damage/seconds
            if not math.isfinite(dps):raise ValueError(f'{key} DPS 异常')
            # 使用开战前确定的标准时间，不能用实际击杀时间作分母来定门槛。
            pool = float(battle['pool_hp'])
            limit = float(battle['target_seconds'])
            if not all(math.isfinite(v) and v > 0 for v in (pool,limit)):
                raise ValueError(f'{key} 血量或标准时长异常')
            target = pool / limit / 4
            if not math.isfinite(target) or target <= 0:
                raise ValueError(f'{key} DPS 门槛异常')
            ratio = dps / target
            if not math.isfinite(ratio):
                raise ValueError(f'{key} 达标率异常')
            score = ratio if ratio <= 1 else 1 + EXCESS_SCALE * math.log(ratio)
            return dict(damage=damage,seconds=seconds,dps=dps,pool_hp=pool,
                        target_seconds=limit,target_dps=target,ratio=ratio,score=score)
        fa=stage('faBoss',survived or real.get('win') or real.get('hid') or real.get('hcl'))
        hc=stage('hcBoss',real.get('hid') or real.get('hcl'))
        weighted=.30*fa['dps']+.70*hc['dps']
        survival_points = SURVIVAL_POINTS if survived else 0.
        dps_points = DPS_POINTS * (.30*fa['score'] + .70*hc['score']) if survived else 0.
        return dict(r14=fa,hidden=hc,weighted_dps=weighted,survived_r14=survived,
                    survival_points=survival_points,dps_points=dps_points,
                    reward=survival_points+dps_points)
    def duo_reward(real):
        return boss_score(real)['reward']
    real_reward.reward=duo_reward
    # 从 PPO 的实际入口验证奖励，旧引擎或错误接线不能继续更新权重。
    probe=dict(faLp=1.,win=True,hid=True,hcl=True,
               coop=dict(seats=4,faBoss=dict(damage=3000000,seconds=30,pool_hp=24000000,target_seconds=60),
                         hcBoss=dict(damage=12000000,seconds=30,pool_hp=48000000,target_seconds=60)))
    for share in (0.1,0.9):
        probe['coop'].update(faDmg=share,hcDmg=share)
        if not np.isclose(game_R(dict(real=probe)),10. + 3.5*EXCESS_SCALE*np.log(2.)):
            raise RuntimeError('超额 DPS 奖励自检失败')
    if game_R(dict(real=dict(probe,faLp=None))) != 0.:
        raise RuntimeError('提前淘汰的席位不应获得团队奖励')
    print('Duo ready: ArkCoach x2 / AlphaArk x2 | frozen', {b:v[:9] for b,v in refs.items()},flush=True)
'''+'    signal.signal(')
edit("        for b in COOP_BANDS: export(B[b]['net'], B[b]['cur'])\n        rdir",r'''        active=extra if it%3==0 else duo_pair((it//3)*2+it%3-1)
        KLC=.015 if push else .8
        before=students()
        audit=dict(it=it,stage='challenge' if push else 'learn',kl_weight=KLC,kl={},student=active)
        print('Duo iteration',it+1,audit['stage'],'ArkCoach',active,'AlphaArk',[b for b in lineup(active) if b not in active],flush=True)
        settings=deploy(active)
'''+'        rdir')
edit("False, B[COOP_BANDS[0]]['cur'], nets_env()", "False, B[COOP_BANDS[0]]['cur'], settings")
edit("        coop_stats(it, 'roll',", "        audit['roll']=record(R.meta['games'],active,GAMES)\n        coop_stats(it, 'roll',")
edit('            sel = np.nonzero', '            if b not in active: continue\n            sel = np.nonzero')
edit('            rw = [game_R', "            audit['kl'][b]=float(s_['klbc'])\n            rw = [game_R")
edit("hd = [((g.get('real') or {}).get('coop') or {}).get('hcDmg', 0.0) for g in gs]",
     "hd = [boss_score(g['real'])['hidden']['dps'] for g in gs]")
edit("fd = [((g.get('real') or {}).get('coop') or {}).get('faDmg', 0.0) for g in gs]",
     "fd = [boss_score(g['real'])['r14']['dps'] for g in gs]")
edit("hcDmg {np.mean(hd):.4f} faDmg {np.mean(fd):.4f}","hcDPS {np.mean(hd):.1f} faDPS {np.mean(fd):.1f}")
x=x[:x.index('        if EVAL_GAMES >')] + r'''        after=students()
        changed=[b for b in B if after[b]!=before[b]]
        assert set(changed)==set(active), (changed,active)
        audit.update(updated=changed,student_hash=after)
        if (it+1)%EVAL_EVERY==0 or it==1:
            prog(phase='eval',t_phase=time.time())
            # Alternate layouts independently of training, new seeds at each check.
            check=duo_pair((it+1)//EVAL_EVERY)
            audit['eval']=paired(it,check,EVAL_GAMES,9_200_000+it*100)
            window=([r for rec in history for r in rec.get('eval',[])]+audit['eval'])[-48:]
            score=metric(window)
            if score['pairs']>=12 and (score['ratio'] or 0)>=.95 and score['r14']>=.90 and score['hidden']>=.75: push=True
            audit['window']=score
            print('Duo cross-test',score,'next',('challenge' if push else 'learn'),flush=True)
        if active==extra and it%12==0:
            collect(tmpd('eval'),EVAL_GAMES,31_000_000+it*100,True,B[COOP_BANDS[0]]['cur'],deploy(extra))
            eg=json.loads((Path(tmpd('eval'))/'games.json').read_text())['games']
            audit['special_eval']=record(eg,extra,EVAL_GAMES)
            coop_stats(it,'special_eval',eg)
            print('Duo special eval',[(q['win'],q['clear'],q['uses']) for q in audit['special_eval']],flush=True)
        audit['push_next']=push
        assert refs=={b:digest(x['ref']) for b,x in B.items()}
        audit['teacher_hash']=refs
        print('Duo verified',changed,'teacher drift=0','KL',audit['kl'],flush=True)
        history.append(audit)
        with journal.open('a') as f:f.write(json.dumps(audit)+'\n')
''' + x[x.index('        for l in [line]'):]
edit("        if stopping:\n", "        print('ArkCheckpoint ',it+1,flush=True)\n        input()\n        if stopping:\n")
edit("    for b in COOP_BANDS: export(B[b]['net'], B[b]['cur'])",r'''    print('Duo final independent test',flush=True)
    held=[]
    for k in (0,2,4):
        held+=paired(it,duo_pair(k),4,52_000_000+k*100)
    assert refs=={b:digest(x['ref']) for b,x in B.items()}
    (Path(runp)/'held.json').write_text(json.dumps(dict(metrics=metric(held),games=held),indent=2))
    print('Duo final',metric(held),flush=True)
'''+"    for b in COOP_BANDS: export(B[b]['net'], B[b]['cur'])")
x=x.replace("coop reward × {real_reward.COOP_RW_SCALE:g} hcDmg","R14 survival + logarithmic excess DPS | 30% R14 + 70% hidden")
# 每次存档导出学生网络，避免把冻结教师误当作学生保存。
x=x.replace("        print('ArkCheckpoint '","        for b in COOP_BANDS: export(B[b]['net'], B[b]['cur'])\n        print('ArkCheckpoint '")
edit('        R = Roll(rdir, GPU_ROLL)', '''        issues=[g['err'] for g in json.loads((Path(rdir)/'games.json').read_text())['games'] if g.get('err')]
        if issues:raise RuntimeError(str(issues[:2])+Path(rdir+'.stderr').read_text()[-1200:])
        R = Roll(rdir, GPU_ROLL)''')
PPO.write_text(prefix+x+suffix)
compile(PPO.read_text(),str(PPO),'exec')

focus=PPO.read_text()
for a,b in [('    from pathlib import Path\n    pairs=[(0,1),(2,3),(0,2),(1,3),(0,3),(1,2)]\n    def duo_pair(i):\n        return [COOP_BANDS[k] for k in pairs[i%6]]\n', '    from pathlib import Path\n'), ("    extra=COOP_BANDS[4:]\n    def lineup(active):\n        if active==extra:\n            roster=['band_bonus',classic[1+(it//3)%3],*extra]\n            offset=(it//3)%4\n            return roster[offset:]+roster[:offset]\n        assert set(active)<=set(classic)\n        return classic\n", '    extra=COOP_BANDS[4:]\n'), ("        for b in B:export(B[b]['net' if b in active else 'ref'], B[b]['cur'])\n        seats=lineup(active)\n        if 'band_protect' in seats:\n            assert active==extra and 'band_bonus' in seats and 'band_bonus' not in active\n        return dict(nets_env(),ECON_COOP_BANDS=','.join(seats))\n", "        for b in B:export(B[b]['net' if b in active else 'ref'], B[b]['cur'])\n        assert active==extra\n        return nets_env()\n"), ("        for seed,m in sorted(matches.items()):\n            assert len(m)==4 and {g['band'] for g in m}==set(lineup(active))\n            assert all(lineup(active)[g['real']['coop']['seat']]==g['band'] for g in m)\n", "        for seed,m in sorted(matches.items()):\n            order=[g['band'] for g in sorted(m,key=lambda e:e['real']['coop']['seat'])]\n            assert sorted(g['real']['coop']['seat'] for g in m)==list(range(4))\n            assert len(set(order))==4 and set(extra+[classic[0]])<set(order)<=set(B)\n"), ("                assert all(0<=v<=12 for v in row['uses'].values())\n", "                assert all(0<=v<=12 for v in row['uses'].values())\n            row['roster']=order\n            row['stacks']={}\n            for g in m:\n                b=g['band']\n                if b not in extra:continue\n                real=g['real']\n                bonds=real['bonds']\n                assert len({t[0] for t in bonds})==len(bonds)\n                assert all(t[2]>=0 and np.isfinite(t[2]) for t in bonds)\n                by_round={str(v[0]):v[5] for v in real['lp'] if len(v)>=6}\n                assert by_round and all(v is not None for v in by_round.values())\n                row['stacks'][b]=dict(total=sum(t[2] for t in bonds),peak=max([t[2] for t in bonds] or [0]),\n                    by_round=by_round,bonds=bonds,seat=order.index(b)+1,end=real['round'],dead=real['dead'])\n"), ("        return rows\n    def paired(i,active,n,base):\n        data=[]\n        for team in [active,[b for b in classic if b not in active]]:\n            collect(tmpd('eval'),n,base,True,B[COOP_BANDS[0]]['cur'],deploy(team))\n            eg=json.loads((Path(tmpd('eval'))/'games.json').read_text())['games']\n            rows=record(eg,team,n)\n            coop_stats(i,'eval',eg)\n            data.append(rows)\n        assert [r['seed'] for r in data[0]]==[r['seed'] for r in data[1]]\n        return data[0]+data[1]\n    def metric(rows):\n        a,t,w,h=[sum(r[k] for r in rows) for k in ('ark','alpha','win','clear')]\n        return dict(pairs=len(rows)//2,ratio=round(a/t,5) if t>1e-8 else None,\n                    r14=round(w/len(rows),5),hidden=round(h/len(rows),5))\n", '        return rows\n'), ("    if statsfile.exists():statsfile.write_text(''.join(s+'\\n' for s in statsfile.read_text().splitlines() if s.strip() and json.loads(s)['it']<st))\n", "    if statsfile.exists():statsfile.write_text(''.join(s+'\\n' for s in statsfile.read_text().splitlines() if s.strip() and json.loads(s)['it']<st))\n    assert st>=213 and refs==history[-1]['teacher_hash'] and students()==history[-1]['student_hash'], 'checkpoint hash mismatch'\n"), ("        t0 = time.time(); prog(it=it, phase='wait', t_iter=t0, t_phase=t0, ep=0, mb=0)\n        active=extra if it%3==0 else duo_pair((it//3)*2+it%3-1)\n", "        t0 = time.time(); prog(it=it, phase='wait', t_iter=t0, t_phase=t0, ep=0, mb=0)\n        active=extra\n"), ("        audit=dict(it=it,stage='challenge' if push else 'learn',kl_weight=KLC,kl={},student=active)\n        print('Duo iteration',it+1,audit['stage'],'ArkCoach',active,'AlphaArk',[b for b in lineup(active) if b not in active],flush=True)\n", "        audit=dict(it=it,stage='challenge' if push else 'learn',kl_weight=KLC,kl={},student=active)\n"), ("        rdir = tmpd('roll')\n        info = collect(rdir, GAMES, 70_000_000 + it * 10_000, False, B[COOP_BANDS[0]]['cur'], settings)\n", "        rdir = tmpd('roll')\n        info = collect(rdir, GAMES, 82_000_000 + it * 10_000, False, B[COOP_BANDS[0]]['cur'], settings)\n"), ("        audit['roll']=record(R.meta['games'],active,GAMES)\n", "        audit['roll']=record(R.meta['games'],active,GAMES)\n        # 先保存对局，截止时即使该批尚未完成梯度更新，也能取回叠层。\n        tmp=Path(runp)/'recent.tmp'\n        tmp.write_text(json.dumps(dict(it=it,roll=audit['roll'])))\n        tmp.replace(Path(runp)/'recent.json')\n"), ("        audit.update(updated=changed,student_hash=after)\n        if (it+1)%EVAL_EVERY==0 or it==1:\n            prog(phase='eval',t_phase=time.time())\n            # Alternate layouts independently of training, new seeds at each check.\n            check=duo_pair((it+1)//EVAL_EVERY)\n            audit['eval']=paired(it,check,EVAL_GAMES,9_200_000+it*100)\n            window=([r for rec in history for r in rec.get('eval',[])]+audit['eval'])[-48:]\n            score=metric(window)\n            if score['pairs']>=12 and (score['ratio'] or 0)>=.95 and score['r14']>=.90 and score['hidden']>=.75: push=True\n            audit['window']=score\n            print('Duo cross-test',score,'next',('challenge' if push else 'learn'),flush=True)\n        if active==extra and it%12==0:\n            collect(tmpd('eval'),EVAL_GAMES,31_000_000+it*100,True,B[COOP_BANDS[0]]['cur'],deploy(extra))\n            eg=json.loads((Path(tmpd('eval'))/'games.json').read_text())['games']\n            audit['special_eval']=record(eg,extra,EVAL_GAMES)\n            coop_stats(it,'special_eval',eg)\n            print('Duo special eval',[(q['win'],q['clear'],q['uses']) for q in audit['special_eval']],flush=True)\n", '        audit.update(updated=changed,student_hash=after)\n'), ("            os.remove(os.path.join(runp, 'stop')); print(f'stop file: ending after iteration {it}', flush=True); break\n    print('Duo final independent test',flush=True)\n    held=[]\n    for k in (0,2,4):\n        held+=paired(it,duo_pair(k),4,52_000_000+k*100)\n    assert refs=={b:digest(x['ref']) for b,x in B.items()}\n    (Path(runp)/'held.json').write_text(json.dumps(dict(metrics=metric(held),games=held),indent=2))\n    print('Duo final',metric(held),flush=True)\n", "            os.remove(os.path.join(runp, 'stop')); print(f'stop file: ending after iteration {it}', flush=True); break\n")]:
    assert focus.count(a)==1,a
    focus=focus.replace(a,b)
compile(focus,str(PPO),"exec")
PPO.write_text(focus)
def training10():
    study=BANDS[4:]
    tags=dict(zip(BANDS,['复奏','小贾斯汀','阿米娅','华法琳','昆图斯','献身护卫']))
    specdir=ROOT/'third_party/Stronghold-Protocol/data/versions/act3autochess-v3_1_1'
    names={k:v.get('name',k) for k,v in json.loads((specdir/'bonds.json').read_text()).items()}
    status=BASE/'arkcoach.json'
    ledger=BASE/'stacks.csv'
    history=[json.loads(v) for v in (OUT/'duo.jsonl').read_text().splitlines()]
    assert len(history)==meta['iteration']>=213
    started=meta.get('focus_start') or jst()
    elapsed=meta.get('focus_seconds',0.)
    assert elapsed<36000
    t0=time.monotonic()
    deadline=t0+36000-elapsed
    eta=(datetime.datetime.now(ZoneInfo('Asia/Tokyo'))+datetime.timedelta(seconds=36000-elapsed)).isoformat(timespec='seconds')
    def used():return min(36000,elapsed+time.monotonic()-t0)
    print('十小时专项开始',started,'预计截止',eta,'已用秒数',round(elapsed),flush=True)
    files=[BASE/'weights.json',OUT/'duo.jsonl',status,OUT/'log.txt',OUT/'coop_stats.jsonl',ledger]
    files+=[OUT/b/'state.pt' for b in BANDS]+[OUT/(b+'_cur'+ext) for b in BANDS for ext in ('','.json')]
    def save(dest):
        tmp=dest.with_suffix('.part')
        with zipfile.ZipFile(tmp,'w',zipfile.ZIP_STORED) as z:
            for p in files:z.write(p,p.relative_to(BASE).as_posix())
        tmp.replace(dest)
    def writecsv(extra=None):
        seen=set()
        tmp=ledger.with_suffix('.tmp')
        with tmp.open('w',newline='',encoding='utf-8-sig') as f:
            w=csv.writer(f)
            head=['轮次','种子','已更新模型','教师1','教师2','席位顺序','R14通关','隐藏通关']
            for b in study:
                head.extend(tags[b]+k for k in ['终局总层数','单项最高','终局各盟约层数','技能次数','结束回合','提前淘汰','R14伤害占比','隐藏伤害占比']+[f'R{i}备战总层数' for i in range(1,16)])
            head.append('奖励版本')
            for b in study:
                head.extend(tags[b]+k for k in ['R14实际伤害','R14战斗秒数','R14DPS','隐藏实际伤害','隐藏战斗秒数','隐藏DPS','加权DPS','训练奖励',
                    '存活至R14','生存分','DPS分','R14目标DPS','R14达标率','隐藏目标DPS','隐藏达标率'])
            w.writerow(head)
            for rec in history[213:]+([extra] if extra else []):
                for g in rec['roll']:
                    assert g['seed'] not in seen and set(g['stacks'])==set(study)
                    seen.add(g['seed'])
                    other,=set(g['alpha_bands'])-{'band_bonus'}
                    row=[rec['it']+1,g['seed'],int(rec is not extra),'复奏',tags[other],'/'.join(tags[b] for b in g['roster']),g['win'],g['clear']]
                    for b in study:
                        a=g['stacks'][b]
                        detail=' / '.join(f'{names.get(k,k)} {n}' for k,t,n in a['bonds'])
                        row.extend([a['total'],a['peak'],detail,g['uses'][b],a['end'],int(a['dead']),*g['damage_by_band'][b]]+[a['by_round'].get(str(i),'') for i in range(1,16)])
                    row.append(g.get('reward_mode','legacy_share'))
                    for b in study:
                        score=g.get('boss_by_band',{}).get(b)
                        if score is None:
                            row.extend(['']*15)  # 历史局无逐局计时，不估算 DPS。
                            continue
                        for key in ('r14','hidden'):
                            row.extend(score[key][k] for k in ('damage','seconds','dps'))
                        row.extend([score['weighted_dps'],score['reward']])
                        row.extend([score.get(k,'') for k in ('survived_r14','survival_points','dps_points')])
                        for key in ('r14','hidden'):
                            row.extend([score[key].get(k,'') for k in ('target_dps','ratio')])
                    w.writerow(row)
        tmp.replace(ledger)
        return len(seen)
    last_cloud=None
    def checkpoint(rec):
        nonlocal last_cloud
        assert rec['it']==len(history) and rec['teacher_hash']==history[0]['teacher_hash']
        assert rec['student']==rec['updated']==study and len(rec['roll'])==4
        assert all(g['reward_mode']=='r14_dps_log_v2' and set(g['boss_by_band'])==set(g['roster']) for g in rec['roll'])
        assert {k for k in BANDS if rec['student_hash'][k]!=history[-1]['student_hash'][k]}==set(study)
        for b in BANDS:
            ck=torch.load(OUT/b/'state.pt',map_location='cpu',weights_only=True)
            assert ck['iter']==rec['it'] and all(torch.isfinite(v).all() for v in ck['net'].values())
        history.append(rec)
        n=writecsv()
        assert n==4*(len(history)-213)
        stats=json.loads((OUT/'coop_stats.jsonl').read_text().splitlines()[-1])
        assert stats['it']==rec['it'] and stats['games']==4
        games=[g for r in history[213:] for g in r['roll']]
        meta.setdefault('dps_first_round',rec['it']+1)
        meta.setdefault('r14_dps_log_first_round',rec['it']+1)
        meta.update(run_id=RUN_ID,experiment='focus10-v1',reward_mode='r14_dps_log_v2',iteration=len(history),training_matches=852+n,focus_games=n,
           focus_start=started,focus_seconds=used(),focus_budget=36000,updated=jst(),deadline_jst=eta,
           stage=rec['stage'],special_games=284+n,bonus_teacher_games=284+n,last_rollout=stats,
           updates={b:71+(len(history)-213 if b in study else 0) for b in BANDS},
           uses={b:base+sum(g['uses'][b] for g in games) for b,base in zip(study,[3191,407])},
           focus_avg={tags[b]:round(sum(g['stacks'][b]['total'] for g in games)/n,2) for b in study},
           teachers=dict(collections.Counter(tags[next(b for b in g['alpha_bands'] if b!='band_bonus')] for g in games)))
        status.write_text(json.dumps(meta,ensure_ascii=False,indent=2))
        save(resume)
        # 首轮立即上传。之后提前一轮检查，约每 15 分钟在完整轮次边界保存。
        if last_cloud is None or time.monotonic()-last_cloud>=830:
            stamp=time.monotonic()
            cloud_save(resume,'round')
            if last_cloud is None:
                marker=HOME/'started.txt'
                marker.write_text(started)
                write_checked(marker,VAULT/marker.name,sha_file(marker))
            last_cloud=stamp
        if len(history)<=216 or len(history)%5==0:
            print(jst(),len(history),'轮 | 冻结校验通过 | 新增',n,'局 | 均层',meta['focus_avg'],'| 最近4局 (种子,搭档,昆,护)',
              [(g['seed'],tags[next(b for b in g['alpha_bands'] if b!='band_bonus')],*[g['stacks'][b]['total'] for b in study]) for g in rec['roll']],flush=True)
    (OUT/'stop').unlink(missing_ok=True)
    args=[sys.executable,'-u',str(PPO),'--mode','multi_abyss','--coop-nets',str(INIT),str(OUT),'100000','4','2']
    proc=subprocess.Popen(args,cwd=ROOT,env=ENV,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,start_new_session=True)
    def stop10():
        if proc.poll() is None:
            try:os.killpg(proc.pid,signal.SIGKILL)
            except ProcessLookupError:pass
    timer=threading.Timer(max(0,deadline-time.monotonic()),stop10)
    timer.daemon=True
    timer.start()
    tail=collections.deque(maxlen=30)
    try:
        for line in proc.stdout:
            tail.append(line)
            if line.startswith(('Duo ready','ppo_attn --coop-nets:')):print(line.strip(),flush=True)
            if line.startswith('ArkCheckpoint '):
                checkpoint(json.loads((OUT/'duo.jsonl').read_text().splitlines()[-1]))
                if time.monotonic()>=deadline: break
                proc.stdin.write('ok\n');proc.stdin.flush()
        proc.wait()
        if time.monotonic()<deadline:raise RuntimeError(''.join(tail))
        with zipfile.ZipFile(resume) as z:
            assert z.testzip() is None
            z.extractall(BASE)
        try:last=json.loads((OUT/'recent.json').read_text())
        except (FileNotFoundError,json.JSONDecodeError):last={}
        pending=last if last.get('it')==len(history) else None
        if pending:files.append(OUT/'recent.json')
        meta.update(focus_seconds=36000,updated=jst(),recorded_games=writecsv(pending))
        status.write_text(json.dumps(meta,ensure_ascii=False,indent=2))
        save(BASE/'focus-results.zip')
        cloud_save(BASE/'focus-results.zip','result')
        write_checked(ledger,VAULT/'stacks.csv',sha_file(ledger))
        print('计时结束',jst(),'新增训练',meta['focus_games'],'逐局记录',meta['recorded_games'],'均层',meta['focus_avg'],flush=True)
    finally:
        timer.cancel()
        stop10()
        proc.wait()
try:
    training10()
except BaseException:
    print('⚠ 训练中止。请检查 Drive 最后一次成功读回的轮次。',flush=True)
    raise
finally:
    lock10.close()
