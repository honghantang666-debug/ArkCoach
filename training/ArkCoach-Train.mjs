// ArkCoach independent offline trainer v1. Node 22/24, no npm dependencies.
// Place next to server/ in Stronghold-Protocol. CLI examples:
// node ArkCoach-Train.mjs train 10 solo 3 round
// node ArkCoach-Train.mjs train 5 coop 6 full
// node ArkCoach-Train.mjs rank 101 solo 3 round
// node ArkCoach-Train.mjs verify 0 solo 3 round
// 训练：每次增加 N 个开局。rank 仅看新种子首步排名。verify 重新计算并核对。
// 同一模式/回合/目标重复执行即续训。Ctrl+C 请求完成当前样本后退出。
// 样本按种子存为 ArkCoach-Runs/.../samples/*.json，兼容 3.10 回合对照。
// 第五个及其倍数种子只验证。模型是研究用首步偏好排序器，不会操作客户端。
import fs from 'node:fs';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {createHash,randomUUID} from 'node:crypto';
import {isDeepStrictEqual} from 'node:util';

const [cmd='train',n='5',mode='solo',rd='3',target='round']=process.argv.slice(2);
const count=Number(n),round=Number(rd),version='act3autochess@V3_1_1';
if(!['train','rank','verify'].includes(cmd)||!['solo','coop'].includes(mode)||
   !['round','full'].includes(target)||!Number.isInteger(round)||round<1||round>13||
   !Number.isInteger(count)||count<(cmd==='rank'?1:0)||count>(cmd==='rank'?4294967295:100000))
 throw Error('用法 node ArkCoach-Train.mjs train 新增种子数 solo或coop 目标回合1–13 round或full');
const home=path.dirname(fileURLToPath(import.meta.url));
const dir=path.join(home,'ArkCoach-Runs','v1-'+mode+'-R'+round+'-'+target);
const samples=path.join(dir,'samples'),latest=path.join(dir,'latest.json');
const modeId=mode==='solo'?'mode_single_20':'mode_multi_abyss';
const hash=x=>createHash('sha256').update(JSON.stringify(x)).digest('hex');
const read=p=>JSON.parse(fs.readFileSync(p,'utf8'));
function atomic(file,data){
 const temp=file+'.'+randomUUID()+'.tmp';
 try{
  fs.writeFileSync(temp,JSON.stringify(data,null,1),{flag:'wx',flush:!process.permission});
  fs.renameSync(temp,file);
 }finally{fs.rmSync(temp,{force:true})}
}
if(!fs.existsSync(path.join(home,'server','data.js')))throw Error('请将脚本放到网页版 Stronghold-Protocol 源码根目录，再用 Node 运行。');
const problems=[];
const logError=console.error;
console.error=(...args)=>{problems.push(String(args[0]));logError(...args)};
const {getVersionData,setData}=await import('./server/data.js');
const data=setData(getVersionData(version));
const bounds=await import('./shared/plugins/officialBounds.js');
bounds.installOfficialBounds(bounds.officialBoundsOf(data));
const {Match}=await import('./server/match/Match.js');
const {VirtualScheduler}=await import('./server/match/scheduler.js');
const {runMatch}=await import('./tools/ai/run-match.mjs');
if(problems.length||!data.config?.modes?.[modeId]||!data.chess||!data.enemies||!data.waves)
 throw Error('引擎或第三期下半数据不完整，已停止。');
const seats=Array.from({length:mode==='coop'?4:1},(_,i)=>({
 seat:i,playerId:'ai_'+i,name:'AI-'+i,isBot:true,connected:true
}));
const signature=createHash('sha256');
// Hash only the pinned runtime dependency set so extra tests on another machine are harmless.
const dependencies=JSON.parse(`{"server/match": ["Match.js", "PlayerState.js", "aiEconomy.js", "aiPlan.js", "bandCommandEffects.js", "bandCommands.js", "bandProgress.js", "board.js", "bondsMeta.js", "bot.js", "botAdaptive.js", "botBondGroups.js", "botEmotes.js", "botFormationCandidates.js", "botIoleta.js", "botIoletaPolicy.js", "botPrep.js", "botStrategies.js", "botStrategyContract.js", "builtinMeta.js", "choices.js", "dslMeta.js", "effectsMeta.js", "fields.js", "finalAssault.js", "gamedata.js", "itemProgress.js", "leaderRank.js", "llmGate.js", "llmRelease.js", "match/bossRounds.js", "match/clientCombat.js", "match/combat.js", "match/common.js", "match/infra.js", "match/intents.js", "match/messaging.js", "match/offers.js", "match/pause.js", "match/peek.js", "match/phases.js", "match/platform.js", "match/prep.js", "match/rehearsal.js", "match/reports.js", "match/settle.js", "match/setupVote.js", "match/spDraft.js", "match/testCommands.js", "match/unitePhase.js", "match/views.js", "match/watch.js", "operatorTraits.js", "player/acquire.js", "player/basics.js", "player/commands.js", "player/common.js", "player/diy.js", "player/economy.js", "player/items.js", "player/pieces.js", "player/placement.js", "player/prep.js", "player/round.js", "player/views.js", "pool.js", "preview.js", "results.js", "scheduler.js", "showTags.js", "testTrace.js", "unite.js", "waves.js"], "server/sim": ["Battle.js", "ai.js", "attack.js", "attack/calculation.js", "attack/effects.js", "attack/element.js", "attack/heal.js", "attack/health.js", "attack/helpers.js", "attack/hit.js", "attack/legacy.js", "attack/transfer.js", "battle/blocking.js", "battle/combat.js", "battle/deploy.js", "battle/displacement.js", "battle/economy.js", "battle/events.js", "battle/hooks.js", "battle/leaderHits.js", "battle/lifecycle.js", "battle/players.js", "battle/queries.js", "battle/spawns.js", "battle/status.js", "battle/summons.js", "battle/tiles.js", "battle/util.js", "body.js", "buffs.js", "constants.js", "content/bands.js", "content/bands/battle.js", "content/bands/commands.js", "content/bands/meta.js", "content/bonds.js", "content/bonds/addon.js", "content/bonds/addon/battle.js", "content/bonds/addon/meta.js", "content/bonds/core.js", "content/bonds/lethania.js", "content/bonds/regulation.js", "content/bonds/timers.js", "content/bosses.js", "content/choices.js", "content/devices.js", "content/dsl/bounds.js", "content/dsl/budget.js", "content/dsl/compile.js", "content/dsl/validate.js", "content/dsl/vocab.js", "content/enemies.js", "content/enemies/archetypes.js", "content/enemies/dot.js", "content/enemies/element.js", "content/enemies/fly.js", "content/enemies/helpers.js", "content/enemies/invisible.js", "content/enemies/leaders.js", "content/enemies/passengers.js", "content/enemies/reflection.js", "content/enemies/regulation.js", "content/enemies/special.js", "content/enemies/times.js", "content/extensions.js", "content/garrisons.js", "content/garrisons/battle.js", "content/garrisons/meta.js", "content/garrisons/regulation.js", "content/generic.js", "content/index.js", "content/items.js", "content/items/battle.js", "content/items/meta.js", "content/kits/index.js", "content/kits/ops/chess_char_1_01-inside.js", "content/kits/ops/chess_char_1_02-yak.js", "content/kits/ops/chess_char_1_03-leizi.js", "content/kits/ops/chess_char_1_04-udflow.js", "content/kits/ops/chess_char_1_05-vigna.js", "content/kits/ops/chess_char_1_06-vendla.js", "content/kits/ops/chess_char_1_07-prove.js", "content/kits/ops/chess_char_1_08-texas.js", "content/kits/ops/chess_char_1_09-caper.js", "content/kits/ops/chess_char_1_10-sunbr.js", "content/kits/ops/chess_char_1_11-skgoat.js", "content/kits/ops/chess_char_1_12-estell.js", "content/kits/ops/chess_char_1_13-podego.js", "content/kits/ops/chess_char_1_14-greyy.js", "content/kits/ops/chess_char_1_15-pithst.js", "content/kits/ops/chess_char_1_16-tinman.js", "content/kits/ops/chess_char_1_17-indigo.js", "content/kits/ops/chess_char_1_18-utage.js", "content/kits/ops/chess_char_1_19-wildmn.js", "content/kits/ops/chess_char_1_20-liskam.js", "content/kits/ops/chess_char_2_01-excu.js", "content/kits/ops/chess_char_2_02-silent.js", "content/kits/ops/chess_char_2_03-slchan.js", "content/kits/ops/chess_char_2_04-grabds.js", "content/kits/ops/chess_char_2_05-harold.js", "content/kits/ops/chess_char_2_06-papyrs.js", "content/kits/ops/chess_char_2_07-ghost.js", "content/kits/ops/chess_char_2_08-bubble.js", "content/kits/ops/chess_char_2_09-humus.js", "content/kits/ops/chess_char_2_10-rockr.js", "content/kits/ops/chess_char_2_11-kazema.js", "content/kits/ops/chess_char_2_12-gravel.js", "content/kits/ops/chess_char_2_13-tippi.js", "content/kits/ops/chess_char_2_14-flower.js", "content/kits/ops/chess_char_2_15-akkord.js", "content/kits/ops/chess_char_2_16-whitew.js", "content/kits/ops/chess_char_2_17-branch.js", "content/kits/ops/chess_char_2_18-ashlok.js", "content/kits/ops/chess_char_2_19-tinman.js", "content/kits/ops/chess_char_3_01-angel.js", "content/kits/ops/chess_char_3_02-ayer.js", "content/kits/ops/chess_char_3_03-swire.js", "content/kits/ops/chess_char_3_04-swire2.js", "content/kits/ops/chess_char_3_05-skadi.js", "content/kits/ops/chess_char_3_06-philae.js", "content/kits/ops/chess_char_3_07-forcer.js", "content/kits/ops/chess_char_3_08-mint.js", "content/kits/ops/chess_char_3_09-haini.js", "content/kits/ops/chess_char_3_10-pinecn.js", "content/kits/ops/chess_char_3_11-snhunt.js", "content/kits/ops/chess_char_3_12-blemsh.js", "content/kits/ops/chess_char_3_13-malist.js", "content/kits/ops/chess_char_3_14-slbell.js", "content/kits/ops/chess_char_3_15-vodfox.js", "content/kits/ops/chess_char_3_16-snakek.js", "content/kits/ops/chess_char_3_17-shotst.js", "content/kits/ops/chess_char_3_18-vulpis.js", "content/kits/ops/chess_char_3_19-vigil.js", "content/kits/ops/chess_char_3_20-kjera.js", "content/kits/ops/chess_char_3_21-archet.js", "content/kits/ops/chess_char_4_01-rmixer.js", "content/kits/ops/chess_char_4_02-mostma.js", "content/kits/ops/chess_char_4_03-kjera.js", "content/kits/ops/chess_char_4_04-ines.js", "content/kits/ops/chess_char_4_05-beewax.js", "content/kits/ops/chess_char_4_06-kroos2.js", "content/kits/ops/chess_char_4_07-bpipe.js", "content/kits/ops/chess_char_4_08-rosesa.js", "content/kits/ops/chess_char_4_09-mizuki.js", "content/kits/ops/chess_char_4_10-aroma.js", "content/kits/ops/chess_char_4_11-cathy.js", "content/kits/ops/chess_char_4_12-glady.js", "content/kits/ops/chess_char_4_13-gnosis.js", "content/kits/ops/chess_char_4_14-lionhd.js", "content/kits/ops/chess_char_4_15-reckpr.js", "content/kits/ops/chess_char_4_16-texas2.js", "content/kits/ops/chess_char_4_17-hsguma.js", "content/kits/ops/chess_char_4_18-mudrok.js", "content/kits/ops/chess_char_4_19-flamtl.js", "content/kits/ops/chess_char_4_20-fartth.js", "content/kits/ops/chess_char_4_21-plosis.js", "content/kits/ops/chess_char_4_22-svrash.js", "content/kits/ops/chess_char_4_23-gvial2.js", "content/kits/ops/chess_char_4_24-billro.js", "content/kits/ops/chess_char_4_25-cetsyr.js", "content/kits/ops/chess_char_4_26-bldsk.js", "content/kits/ops/chess_char_5_01-excu2.js", "content/kits/ops/chess_char_5_02-titi.js", "content/kits/ops/chess_char_5_03-blaze2.js", "content/kits/ops/chess_char_5_04-bldsk.js", "content/kits/ops/chess_char_5_05-ulpia.js", "content/kits/ops/chess_char_5_06-etlchi.js", "content/kits/ops/chess_char_5_07-surtr.js", "content/kits/ops/chess_char_5_08-horn.js", "content/kits/ops/chess_char_5_09-cetsyr.js", "content/kits/ops/chess_char_5_10-lisa.js", "content/kits/ops/chess_char_5_11-demkni.js", "content/kits/ops/chess_char_5_12-dusk.js", "content/kits/ops/chess_char_5_13-ghost2.js", "content/kits/ops/chess_char_5_14-svash2.js", "content/kits/ops/chess_char_5_15-thorn2.js", "content/kits/ops/chess_char_5_16-plosis.js", "content/kits/ops/chess_char_5_17-f12yin.js", "content/kits/ops/chess_char_5_18-gvial2.js", "content/kits/ops/chess_char_5_19-mlynar.js", "content/kits/ops/chess_char_5_20-aglina.js", "content/kits/ops/chess_char_5_21-sntlla.js", "content/kits/ops/chess_char_5_22-nymph.js", "content/kits/ops/chess_char_5_23-reckpr.js", "content/kits/ops/chess_char_6_01-lemuen.js", "content/kits/ops/chess_char_6_02-sbell2.js", "content/kits/ops/chess_char_6_03-yu.js", "content/kits/ops/chess_char_6_04-skadi2.js", "content/kits/ops/chess_char_6_05-pasngr.js", "content/kits/ops/chess_char_6_06-pepe.js", "content/kits/ops/chess_char_6_07-siege2.js", "content/kits/ops/chess_char_6_08-reed2.js", "content/kits/ops/chess_char_6_09-cello.js", "content/kits/ops/chess_char_6_10-nymph.js", "content/kits/ops/chess_char_6_11-mlyss.js", "content/kits/ops/chess_char_6_12-rosmon.js", "content/kits/ops/chess_char_6_13-angel2.js", "content/kits/ops/chess_char_6_14-lumen.js", "content/kits/ops/chess_char_6_15-qiubai.js", "content/kits/ops/chess_char_6_16-halo2.js", "content/kits/ops/chess_char_6_17-nearl2.js", "content/kits/ops/chess_char_6_18-whitw2.js", "content/kits/ops/chess_char_6_19-blkkgt.js", "content/kits/ops/chess_char_6_20-agoat2.js", "content/kits/ops/op-aglna2.js", "content/kits/ops/op-amgoat.js", "content/kits/ops/op-aphris.js", "content/kits/ops/op-ascln.js", "content/kits/ops/op-bgsnow.js", "content/kits/ops/op-cerber.js", "content/kits/ops/op-cgbird.js", "content/kits/ops/op-chen.js", "content/kits/ops/op-chen2.js", "content/kits/ops/op-chen3.js", "content/kits/ops/op-chyue.js", "content/kits/ops/op-clemnt.js", "content/kits/ops/op-closur.js", "content/kits/ops/op-cqbw.js", "content/kits/ops/op-crosly.js", "content/kits/ops/op-demetr.js", "content/kits/ops/op-dminon.js", "content/kits/ops/op-doroth.js", "content/kits/ops/op-ebnhlz.js", "content/kits/ops/op-gdglow.js", "content/kits/ops/op-haak.js", "content/kits/ops/op-haruka.js", "content/kits/ops/op-headb2.js", "content/kits/ops/op-helage.js", "content/kits/ops/op-heyak.js", "content/kits/ops/op-hodrer.js", "content/kits/ops/op-hsgma2.js", "content/kits/ops/op-huang.js", "content/kits/ops/op-ifrit.js", "content/kits/ops/op-irene.js", "content/kits/ops/op-ironmn.js", "content/kits/ops/op-jesca2.js", "content/kits/ops/op-judge.js", "content/kits/ops/op-kalts.js", "content/kits/ops/op-kalts2.js", "content/kits/ops/op-leizi2.js", "content/kits/ops/op-lessng.js", "content/kits/ops/op-lin.js", "content/kits/ops/op-ling.js", "content/kits/ops/op-lmlee.js", "content/kits/ops/op-logos.js", "content/kits/ops/op-mantra.js", "content/kits/ops/op-mcnist.js", "content/kits/ops/op-mgllan.js", "content/kits/ops/op-monstr.js", "content/kits/ops/op-morphs.js", "content/kits/ops/op-narant.js", "content/kits/ops/op-nasti.js", "content/kits/ops/op-necras.js", "content/kits/ops/op-nian.js", "content/kits/ops/op-oxi.js", "content/kits/ops/op-pallas.js", "content/kits/ops/op-phatm2.js", "content/kits/ops/op-phatom.js", "content/kits/ops/op-phenxi.js", "content/kits/ops/op-poca.js", "content/kits/ops/op-radian.js", "content/kits/ops/op-ray.js", "content/kits/ops/op-saga.js", "content/kits/ops/op-shining.js", "content/kits/ops/op-shu.js", "content/kits/ops/op-shwaz.js", "content/kits/ops/op-siege.js", "content/kits/ops/op-sleach.js", "content/kits/ops/op-slent2.js", "content/kits/ops/op-thorns.js", "content/kits/ops/op-thumpy.js", "content/kits/ops/op-tocka.js", "content/kits/ops/op-typhon.js", "content/kits/ops/op-veen.js", "content/kits/ops/op-vvana.js", "content/kits/ops/op-wang.js", "content/kits/ops/op-weedy.js", "content/kits/ops/op-wisdel.js", "content/kits/ops/op-zumama.js", "content/kits/ops/op-zuole.js", "content/kits/ops/standin-accast.js", "content/kits/ops/standin-acfend.js", "content/kits/ops/standin-acguad.js", "content/kits/ops/standin-acmedc.js", "content/kits/ops/standin-acnipe.js", "content/kits/ops/standin-acpion.js", "content/kits/ops/standin-acspec.js", "content/kits/ops/standin-acsupo.js", "content/kits/ops/standin-sharp2.js", "content/kits/ops/ver-acrbot.js", "content/kits/ops/ver-alga.js", "content/kits/ops/ver-amiya3.js", "content/kits/ops/ver-aosta.js", "content/kits/ops/ver-astesi.js", "content/kits/ops/ver-aurora.js", "content/kits/ops/ver-bdhkgt.js", "content/kits/ops/ver-bison.js", "content/kits/ops/ver-blackd.js", "content/kits/ops/ver-bluep.js", "content/kits/ops/ver-brigid.js", "content/kits/ops/ver-buildr.js", "content/kits/ops/ver-caledo.js", "content/kits/ops/ver-cammou.js", "content/kits/ops/ver-ceylon.js", "content/kits/ops/ver-chnut.js", "content/kits/ops/ver-christ.js", "content/kits/ops/ver-ctrail.js", "content/kits/ops/ver-cuttle.js", "content/kits/ops/ver-diy.js", "content/kits/ops/ver-ethan.js", "content/kits/ops/ver-fang2.js", "content/kits/ops/ver-fmout.js", "content/kits/ops/ver-folnic.js", "content/kits/ops/ver-frncat.js", "content/kits/ops/ver-frostl.js", "content/kits/ops/ver-glassb.js", "content/kits/ops/ver-glider.js", "content/kits/ops/ver-greyy2.js", "content/kits/ops/ver-halo.js", "content/kits/ops/ver-hbound.js", "content/kits/ops/ver-heidi.js", "content/kits/ops/ver-highmo.js", "content/kits/ops/ver-jaksel.js", "content/kits/ops/ver-ju.js", "content/kits/ops/ver-kaitou.js", "content/kits/ops/ver-kichi.js", "content/kits/ops/ver-leto.js", "content/kits/ops/ver-liesel.js", "content/kits/ops/ver-mantic.js", "content/kits/ops/ver-mberry.js", "content/kits/ops/ver-meteo.js", "content/kits/ops/ver-mitm.js", "content/kits/ops/ver-mm.js", "content/kits/ops/ver-nothin.js", "content/kits/ops/ver-pianst.js", "content/kits/ops/ver-pudd.js", "content/kits/ops/ver-quercu.js", "content/kits/ops/ver-robrta.js", "content/kits/ops/ver-savage.js", "content/kits/ops/ver-sidero.js", "content/kits/ops/ver-spikes.js", "content/kits/ops/ver-swllow.js", "content/kits/ops/ver-taraxa.js", "content/kits/ops/ver-turdus.js", "content/kits/ops/ver-varkis.js", "content/kits/ops/ver-waaifu.js", "content/kits/ops/ver-wanqin.js", "content/kits/ops/ver-zebra.js", "content/kits/shared/borrow.js", "content/kits/shared/injury.js", "content/kits/shared/lord.js", "content/kits/shared/summoner.js", "content/kits/shared/tier1.js", "content/kits/shared/tier2.js", "content/kits/shared/tier3.js", "content/kits/shared/tier4.js", "content/kits/shared/tier5.js", "content/kits/shared/tier6.js", "content/kits/shared/version.js", "content/regulation-bosses.js", "content/saltCannon.js", "content/support/index.js", "content/support/meta.js", "content/tokens.js", "content/traitMods.js", "detmath.js", "dir.js", "fear.js", "grid.js", "nodeData.js", "professions.js", "projectiles.js", "rehearsal.js", "rng.js", "simdata.js", "skills.js", "snapshot.js", "spec.js", "targeting.js", "units.js"], "shared": ["bondTimers.js", "commandDisplay.js", "constants.js", "diy.js", "diyBring.js", "garrisonUpgrades.js", "highGround.js", "i18n.js", "i18nPacks.js", "itemRules.js", "leaderOps.js", "loadoutRecord.js", "plugins/dataUtils.js", "plugins/errors.js", "plugins/identity.js", "plugins/limits.js", "plugins/manifest.js", "plugins/notices.js", "plugins/offers.js", "plugins/officialBounds.js", "plugins/rules.js", "plugins/skillSpec.js", "plugins/steps.js", "plugins/textNumber.js", "plugins/textPatterns.js", "plugins/theme.js", "potential.js", "protocol.js", "sha256.js", "standIn.js", "summonPlacement.js", "testMode.js", "versions.js"]}`);
for(const root of Object.keys(dependencies)){
 const base=path.join(home,root);
 for(const name of dependencies[root]){
  signature.update(name.replaceAll('\\','/')).update(fs.readFileSync(path.join(base,name),'utf8').replaceAll('\r\n','\n'))
 }
}
const config={format:1,version,mode,round,target,modeId,botRehearsal:0,
 engine:signature.digest('hex'),data:hash([data.config,data.waves,data.chess,data.enemies,data.items,data.bonds])};
const scope=hash(config);
const fingerprint=m=>hash({stage:m.stageId,pool:[...m.pool.entries],
 rng:['Setup','Shop','Waves','Draft','Bots','Meta'].map(k=>m['rng'+k].state()),
 players:m.order.map(p=>[p.privateView(),p.layers])});
function options(p,v){
 const actions=[{title:'AI 原计划',type:'base',price:0}];
 if(v.shop.refreshPrice<=v.funds)actions.push({title:'先刷新',type:'refresh',price:v.shop.refreshPrice});
 if(v.shop.level<v.shop.maxLevel&&v.shop.upgradePrice<=v.funds)actions.push({title:'先升级',type:'levelUp',price:v.shop.upgradePrice});
 v.shop.slots.forEach((s,slot)=>{
  if(!s||s.sold||s.price>v.funds)return;
  const rec=s.kind==='chess'?p.gd.chess(s.id):p.gd.item(s.id);
  actions.push({title:'先买 '+(rec?.name||s.id)+' #'+(slot+1),type:'buy',slot,id:s.id,
    kind:s.kind,price:s.price,tier:rec?.tier||0,role:rec?.profession||s.kind,
    fly:!!rec?.canHitFly,bonds:rec?.bonds||[]});
 });
 return actions;
}
function observe(m,p){
 const v=p.privateView();
 return {round,stage:m.stageId,hp:p.lp,funds:p.funds,level:v.shop.level,
  shop:v.shop.slots,board:v.board,hand:v.hand,temp:v.temp,layers:{...p.layers},
  enemies:v.nextEnemies,band:p.bandId,cap:v.deployCap,deployed:v.deployCount,
  teamHp:m.order.map(x=>x.lp),actions:options(p,v)};
}
async function play(seed,idx,record,preview=false){
 let start,out,skip,summary;
 const m=new Match({roomCode:'LAB1',mode,modeId,version,difficulty:'ABYSS',seed,data,
  seats:structuredClone(seats),scheduler:new VirtualScheduler(),botStrategy:'legacy',botRehearsal:0,
  botStrategySeats:{},clientCombat:false,send:()=>true,broadcast:()=>{},onEnd:x=>{summary=x}});
 try{
  const p=m.players.get('ai_0');m.start();
  await runMatch(m,()=>{
   if(summary||m.ended)return true;
   if(!start&&m.phase==='PREP'&&m.round===round){
    if(!p.alive||p.ready){skip='首席无法决策';return true}
    const stamp=fingerprint(m),state=observe(m,p);
    if(!idx){
     Object.assign(record,{start:stamp,state,hp:p.lp,funds:p.funds,options:state.actions.map(a=>a.title)});
    }
    if(record.start!==stamp||!isDeepStrictEqual(record.state.actions,state.actions))
     throw Error('同一种子的起点不一致，停止写入');
    if(preview)return true;
    start={loss:p.stats.lpLost,leaks:p.stats.leaks};
    const a=state.actions[idx];
    if(idx){
     const result=m._handleSeatIntent(p,{t:'g.'+a.type,...(a.type==='buy'?{slot:a.slot}:{})});
     if(result.error){skip=result.error;return true}
    }
   }
   if(start&&!out&&m.round===round&&m.phase==='SETTLE'){
    const r=m.lastResults.get(p.playerId);
    if(!r||r.synthetic)throw Error('结算缺失');
    const layers={};
    for(const k of new Set([...Object.keys(record.state.layers),...Object.keys(p.layers)])){
     const diff=(p.layers[k]||0)-(record.state.layers[k]||0);
     if(diff)layers[k]=diff;
    }
    out={index:idx,title:record.options[idx],loss:p.stats.lpLost-start.loss,leaks:p.stats.leaks-start.leaks,
      funds:p.funds,level:p.shop.level,alive:p.alive,unite:!!m.uniteResultView,layers};
    if(target==='round')return true;
   }
   return false;
  });
  if(m.errorCount||m.simErrors||m.dispatcher.errors||problems.length)throw Error('引擎异常，本开局不计分');
  if(skip||(!start&&summary&&!preview))return null;
  if(preview)return record.state;
  if(!out)throw Error('未到达指定常规回合结算');
  if(target==='full'){
   if(!summary||typeof summary.victory!=='boolean')throw Error('缺少终局结果');
   Object.assign(out,{won:summary.victory,hidden:!!summary.hiddenCleared,passed:summary.roundsPassed});
  }
  return out;
 }finally{m.dispose()}
}

// Fixed heuristic; the candidate's features contain only information visible before the action.
function utility(s,b){
 const gain=Object.values(b.layers).reduce((x,y)=>x+y,0);
 const hpWeight=s.hp<=5?6:s.hp<=12?4:2;
 const one=(b.alive?0:-60)-hpWeight*b.loss-.15*b.leaks+
  .09*Math.min(30,gain)+.2*b.funds+.7*(b.level-s.level);
 return target==='round'?one:100*Number(b.won)+25*Number(b.hidden)+b.passed+Math.max(-.95,Math.min(.95,one*.02));
}
function features(s,a){
 const flying=s.enemies.some(x=>x.fly),elite=s.enemies.some(x=>x.elite);
 const count=s.enemies.reduce((n,x)=>n+x.count,0);
 const k=a.type==='buy'?a.kind:a.type;
 const f={['action/'+k]:1,[k+'/hp']:Math.min(1,s.hp/30),[k+'/danger']:Number(s.hp<=10),
  [k+'/count']:Math.min(1,count/35),[k+'/elite']:Number(elite),[k+'/air']:Number(flying),
  [k+'/funds']:Math.min(1,s.funds/12),[k+'/level']:s.level/6,[k+'/board']:s.deployed/8,
  [k+'/free']:Number(a.price===0),cost:a.price/Math.max(s.funds,1)};
 if(a.id){
  f['card/'+a.id]=1;f['role/'+a.role]=1;f.antiAir=Number(a.fly&&flying);
  f.copy=Number([...s.board,...s.hand,...s.temp].some(x=>x?.id===a.id));
  f.tier=a.tier/6;f.active=a.bonds.filter(k=>s.layers[k]>0).length/3;
  f['role/'+a.role+'/low']=Number(s.hp<=10);
 }
 return f;
}
function predict(w,x){
 return Object.entries(x).reduce((v,[k,t])=>v+(w[k]||0)*t,0);
}
function ranked(w,s,branches){
 return branches.map(b=>({...b,score:predict(w,features(s,s.actions[b.index]))})).sort((a,b)=>b.score-a.score||a.index-b.index);
}
function learn(model,r){
 if(!r.state||r.branches.length<2){model.skipped++;return}
 if(r.split==='validation'){model.held++;return}
 const list=r.branches.map(b=>({u:b.utility,x:features(r.state,r.state.actions[b.index])}));
 const pairs=[];
 for(const a of list)for(const b of list)if(a.u>b.u+1e-6)pairs.push([a,b]);
 model.train++;
 if(!pairs.length){model.ties++;return}
 const w=model.weights,alpha=.18/(Math.sqrt(1+model.train/80)*pairs.length);
 for(const [a,b] of pairs){
  const diff=predict(w,a.x)-predict(w,b.x);
  const step=alpha/(1+Math.exp(diff));
  for(const [k,v] of Object.entries(a.x))w[k]=(w[k]||0)+step*v;
  for(const [k,v] of Object.entries(b.x))w[k]=(w[k]||0)-step*v;
 }
 model.pairs+=pairs.length;
}
function evaluate(model,held){
 let n=0,top=0,delta=0;
 for(const r of held){
  const best=Math.max(...r.branches.map(b=>b.utility));
  const worst=Math.min(...r.branches.map(b=>b.utility));
  if(best-worst<1e-6)continue;
  const first=ranked(model.weights,r.state,r.branches)[0];
  n++;top+=Number(first.utility>=best-1e-6);delta+=first.utility-r.branches[0].utility;
 }
 return {informative:n,top,meanUtilityVsAI:n?delta/n:null};
}
async function generate(seed){
 const r={format:'ark-round-1',version,mode,difficulty:'ABYSS',round,seed,scope,
  target,split:seed%5===0?'validation':'train',branches:[]};
 for(let index=0;index<(r.options?.length??1);index++){
  const b=await play(seed,index,r);
  if(!b){if(!index)break;continue}
  b.utility=Number(utility(r.state,b).toFixed(6));
  r.branches.push(b);
 }
 return r;
}
const sampleFile=i=>path.join(samples,String(i).padStart(9,'0')+'.json');
function initial(){return {config,scope,seeds:0,train:0,skipped:0,held:0,ties:0,pairs:0,branches:0,weights:{}}}
function ingest(m,r,held){
 if(r.scope!==scope||r.seed!==m.seeds+1||r.split!==(r.seed%5===0?'validation':'train'))throw Error('样本编号或环境不一致');
 if(r.branches.some(b=>b.utility!==Number(utility(r.state,b).toFixed(6))))throw Error('样本收益不一致');
 learn(m,r);m.seeds++;m.branches+=r.branches.length;
 if(r.split==='validation'&&r.branches.length>=2)held.push(r);
}
function resume(){
 const model=initial(),held=[];
 const names=fs.readdirSync(samples).filter(n=>/^\d+\.json$/.test(n)).sort();
 for(const name of names){
  const f=sampleFile(model.seeds+1);
  if(path.basename(f)!==name)throw Error('样本缺失，请先还原原目录');
  ingest(model,read(f),held);
 }
 model.validation=evaluate(model,held);
 if(fs.existsSync(latest)){
  const prev=read(latest);
  if(prev.scope!==scope||prev.seeds>model.seeds)throw Error('旧模型与当前引擎或样本不一致，请备份再更换训练目录');
  if(prev.seeds===model.seeds&&!isDeepStrictEqual(prev,model))throw Error('模型与重算结果不一致，请核对文件');
 }
 return {model,held};
}
function summary(m){
 console.log('开局',m.seeds,'分支',m.branches,'训练组',m.train,'有效偏好对',m.pairs,
  '全平',m.ties,'跳过',m.skipped,'验证组',m.held,'有差异的验证组',m.validation.informative,
  '命中最高收益',m.validation.top,'相比原 AI 平均收益差',m.validation.meanUtilityVsAI?.toFixed(3)??'样本不足');
}
async function main(){
 if(cmd!=='train'&&!fs.existsSync(latest))throw Error('请先运行 train 生成模型');
 fs.mkdirSync(samples,{recursive:true});
 const lock=path.join(dir,'train.lock');
 if(cmd==='train'){
  try{fs.writeFileSync(lock,String(process.pid),{flag:'wx'})}
  catch(e){if(e.code!=='EEXIST')throw e;throw Error('同目录已有任务。若上次强制关机，请确认进程已结束，再移除 '+lock)}
 }
 try{
  const {model,held}=resume();
  console.log('训练目录',dir);summary(model);
  if(cmd==='verify'){
   if(!isDeepStrictEqual(model,read(latest)))throw Error('检查点落后，请用 train 0 重建');
   console.log('核对通过。样本重算与保存的模型完全一致。');return
  }
  if(cmd==='rank'){
   if(!model.pairs)throw Error('尚无有效偏好样本');
   const state=await play(count,0,{},true);
   if(!state)throw Error('没有到达目标休整期，请换种子');
   const choices=state.actions.map((a,i)=>({title:a.title,index:i}));
   console.log('首步偏好分，越高越优先。只按资金筛选，实际可执行性以引擎为准。');
   for(const b of ranked(model.weights,state,choices))console.log(b.score.toFixed(4),b.title);
   return
  }
  let stop=false;
  process.on('SIGINT',()=>{stop=true;console.log('当前种子完成后停止。')});
  if(model.seeds)atomic(latest,model);
  for(let j=0;j<count&&!stop;j++){
   const seed=model.seeds+1;
   console.log('开始种子',seed,'·',modeId,'· R'+round,'·',target);
   const r=await generate(seed),file=sampleFile(seed);
   if(fs.existsSync(file))throw Error('已有同号样本，拒绝覆盖');
   atomic(file,r);
   ingest(model,r,held);
   model.validation=evaluate(model,held);
   atomic(latest,model);
   if(seed%10===0)atomic(path.join(dir,'model-'+seed+'.json'),model);
   summary(model);
   await new Promise(resolve=>setImmediate(resolve));
  }
 }finally{if(cmd==='train')fs.rmSync(lock,{force:true})}
}
await main();
