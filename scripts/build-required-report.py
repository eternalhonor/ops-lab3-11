#!/usr/bin/env python3
"""Build the report from actual course CSV/summary outputs; never edit raw data."""
import csv, hashlib, json, pathlib, re, subprocess
ROOT=pathlib.Path(__file__).resolve().parents[1]
R=ROOT/'runs'
state_file=ROOT/'data/required-state.json'
if not state_file.exists():state_file=R/'environment/final-state.json'
state=json.loads(state_file.read_text())
assert state['stage']=='measurements-complete', state
names=['a2-base','a2-q100','a2-q50','a2-limit60','a2-gmp1','a3-oom','a3-limit','a3-bounded','a3-calibrate20','a3-limit-retest',
       'b0-one','b1-fixed','b2-cpu','b2-qps','b3-sched','c1-stop','c2-default','c2-sensitive','c3-slow','c3-outlier','d1-naive','d1-graceful','d2-heal']
for name in names:
    assert (R/name/'steps.csv').exists(),name

def read(name,file):
    return (R/name/file).read_text()
def rows(name,file='steps.csv'):
    with open(R/name/file) as f:return list(csv.DictReader(f))
def allrow(name):
    return next(x for x in rows(name) if x['step']=='all')
def errors(name):
    return sum(int(allrow(name)[k]) for k in ('http_err','timeout','net_err'))
def summary(name):return read(name,'summary.md')
def injection_delay(name,action):
    for line in summary(name).splitlines():
        if not line.startswith('|'):continue
        cells=[x.strip() for x in line.strip('|').split('|')]
        if len(cells)==8 and cells[1]==action:return cells[4]
    return '-'
def metric(name):
    s=summary(name)
    gap=re.search(r'缺口共 (\d+) 秒',s)
    mins=re.search(r'实例·分钟（从创建算起，只计负载期间）：([\d.]+)',s)
    return int(gap[1]) if gap else 0,mins[1] if mins else '-'
def table(name,cols):
    return subprocess.check_output(['bash','scripts/table.sh','runs/'+name,*cols],cwd=ROOT,text=True)
def pred(name):return read(name,'prediction.txt').strip()
def quote(text):return '\n'.join('> '+x for x in text.splitlines())
def first_phase(name):return rows(name)[0]
def events(name,file='instances.csv'):
    start=float(first_phase(name)['start_unix'])*1000
    end=float(allrow(name)['end_unix'])*1000
    return [x for x in rows(name,file) if start<=float(x['unix_ms'])<=end]
def rollout_duration(name,version):
    marks=events(name,'marks.csv')
    start=next(float(x['unix_ms']) for x in marks if 'rollout' in x['target'])
    relevant=events(name)
    ready=[float(x['unix_ms']) for x in relevant if x['version']==version and x['event']=='ready']
    stopped=[float(x['unix_ms']) for x in relevant if x['version']!=version and x['event']=='stopped']
    end=max(ready+stopped)
    return (end-start)/1000

selection=json.loads(read('b-predictions','selection.json'))
b_prediction='b-predictions' if selection['repeated'] else 'b-predictions-initial'
host=read('environment','host.txt')
a_cols=['ok_rps','p50_ms','p99_ms','server_p99_ms','gomaxprocs','cg_limit_cores','cg_cpu_cores','throttle_ratio','throttled_s_per_s']
m_cols=['ok_rps','error_rate','p99_ms','inflight_avg','report_inflight_max','rss_max_mb','heap_max_mb','mem_current_max_mb','mem_limit_mb']
out=['# 实验3记录：第11组\n',
'## 1. 基本信息\n',
'仓库：https://github.com/eternalhonor/ops-lab3-11 。实验在华为云 ECS 上实际执行，日期以 `runs/` 的时间戳为准，未回填题面截止日期。仅完成必做 A～E。\n',
'第11组成员：524031910736 陈婧雯；523031910720 谭菁；524031910690 傅意超。\n',
'主机：2 vCPU、1775 MiB内存、无swap；Ubuntu 24.04.4 LTS、内核6.8.0-136-generic；cgroup v2，含cpu/memory/cpuset；Go1.26.9、Prometheus3.13.4、node_exporter1.12.1。完整原始信息见 `runs/environment/host.txt`。\n',
'分核：loadgen、lbd、scaler、Prometheus、node_exporter用核0，B/C/D实例用核1且CPUQuota=25%。A2按指导书允许实例使用0、1核，因此与压测机共享核0。Lab3使用独立Prometheus端口19090、独立TSDB `/dev/shm/lab3-prom`，不混用Lab2历史数据。\n',
'所有负载及汇总由原版 `scripts/run.sh`、`scripts/run3.sh`、`bin/lab3sum` 生成，预测在对应测量前写入 `runs/*/prediction.txt`；新增自动化脚本仅协调启动、注入与读取，不修改课程Go程序或测试。注入脚本仅增加 `--kill-whom=main`，原因及失败记录见第4节。数据采用MiB，1 MiB=1048576字节；比例列保持原始CSV口径。\n',
'主机完整输出（便于复核CPU型号、systemd和控制器）：\n```text\n'+host.strip()+'\n```\n',
'## 2. 配额、节流与OOM\n','### 2.1 A1 配额算术\n',
quote(pred('a1-burn'))+'\n']
for n in (1,2):out+=['```text\n'+read('a1-burn',f'burn-{n}.txt').strip()+'\n```\n']
out+=['1线程理论运行50 ms、被停50 ms，实测被停50.8 ms（偏差+0.8 ms）；2线程理论各运行25 ms、被停75 ms，实测74.9 ms（偏差−0.1 ms）。这里的实测来自上方burn输出，并不是从平均CPU利用率反推。\n',
'### 2.2 A2 节流与p99\n',quote(pred('a2-predictions'))+'\n',
f'基线每请求CPU {state["cpu_ms"]:.5f} ms，据此选择R={state["R"]}请求/秒，估计平均用量{state["cpu_ms"]*state["R"]/1000:.4f}核。来源：`runs/a2-base/red.csv` 的cpu_ms_per_req两阶段算术平均；最终参数另存 `runs/environment/final-state.json`。\n',
'节流比例（与 `deploy/queries-red.txt` 一致）：\n```promql\nsum(rate(cgroup_cpu_throttled_periods_total{job="enrolld"}[${window}])) / sum(rate(cgroup_cpu_periods_total{job="enrolld"}[${window}]))\n```\n']
for n in ['a2-base','a2-q100','a2-q50','a2-limit60','a2-gmp1']:
    out+=[f'**{n}**：`runs/{n}/steps.csv`、`red.csv`。\n',table(n,a_cols)+'\n']
out+=['基线每请求CPU为两个基线阶段的算术平均，仅用于选择到达率，不用于平均分位数。100%与50%的正式对照均使用同一95请求/秒和相同到达过程；各次p99均直接取客户端聚合行，没有对分位数求平均。\n',
'### 2.3 A3 OOM与两种改法\n',quote(pred('a3-predictions'))+'\n']
for n in ['a3-oom','a3-limit','a3-bounded','a3-calibrate20','a3-limit-retest']:
    out+=[f'**{n}**：`runs/{n}/steps.csv`、`red.csv`。\n',table(n,m_cols)+'\n']
avail=[float(r['mem_available_min_mb']) for r in rows('a3-oom','use.csv') if r.get('mem_available_min_mb')]
out+=[f'OOM实验各阶段主机可用内存最低值为{", ".join(f"{v:.2f}" for v in avail)} MiB，来源 `runs/a3-oom/use.csv` 的mem_available_min_mb；这些是阶段查询窗口而非OOM瞬间采样。结合下方内存cgroup的内核记录和Result=oom-kill，说明本次不能解释为整机内存耗尽。\n']
out+=['OOM证据：\n```text\n'+read('a3-oom','oom-evidence.txt')+'\n```\n',
'初次上限估计及校准：\n',quote(pred('a3-remedies'))+'\n',quote(pred('a3-recalibration'))+'\n',quote(pred('a3-limit-retest-parameters'))+'\n',
'初次192M估计低于原200M，实测仍失败，因此保留 `a3-limit` 作为估计失效证据，不把它报告成成功改进。OOM后Prometheus抓不到被杀进程，所以20/30阶段服务端空值表示缺测，绝不表示RSS为0。随后用512M只对20请求/秒重新校准，按实际峰值与GC修正值取大者、加10%余量后复测。并发改法保持200M、report-max=10，超出立即503；拒绝属于明确的背压成本。\n',
'## 3. 伸缩控制环\n','### 3.1 B0能力与测前预测\n',table('b0-one',['ok_rps','error_rate','p99_ms'])+'\n',quote(pred(b_prediction))+'\n'+f'测前预测来源：`runs/{b_prediction}/prediction.txt`；容量补测与是否重跑的记录见 `runs/b-predictions/selection.json`。\n',
quote(read('b-predictions','rounding-prediction.txt'))+'\n','### 3.2 同一630秒曲线的方案比较\n','|方案|原始目录|缺口秒数|全程错误数|峰值阶段p99 ms|实例·分钟|\n|---|---|---:|---:|---:|---:|\n']
for label,n in [('常驻4实例','b1-fixed'),('反应式CPU','b2-cpu'),('反应式QPS','b2-qps'),('定时+反应式','b3-sched')]:
    gap,mins=metric(n)
    error_count=errors(n)
    peak=next(x for x in rows(n) if x['step']=='3')
    out+=[f'|{label}|`runs/{n}/`|{gap}|{error_count}|{peak["p99_ms"]}|{mins}|\n']
if (ROOT/'figures/scaling.png').exists():out+=['![四种伸缩方案的实测时间线](figures/scaling.png)\n']
out+=['\n缺口按每秒有错误或成功请求p99>200 ms计算，与理论需求超过容量的定义有差别；实例·分钟按课程工具从创建时刻计算，只裁剪负载期间。成功请求p99不包含失败请求，必须同时看错误数。\n',
'### 3.3 CPU控制环实测\n']
bs=summary('b2-cpu')
out+=[bs[bs.index('## 实例'):].replace('## ','#### ')+'\n']
dec=events('b2-cpu','decisions.csv')
adds=[x for x in dec if x['action']!='none' and int(x['desired'])>int(x['current'])]
start=float(first_phase('b2-cpu')['start_unix'])*1000
if adds:
    t=(float(adds[0]['unix_ms'])-start)/1000
    out+=[f'爬升从t=120秒开始，首个扩容决策在t={t:.1f}秒，指标与决策合计延迟约{t-120:.1f}秒，来源 `runs/b2-cpu/decisions.csv`。拉镜像、启动到就绪以及总耗时直接见上方实例表；启动到就绪包含60秒预热和连续成功的健康检查，不能将其全部称为进程启动。\n']
life=events('b2-cpu')
created=next((e for e in life if e['event']=='created'),None)
if created:
    who=created['instance']; tc=float(created['unix_ms'])
    launched=next(e for e in life if e['instance']==who and e['event']=='started' and float(e['unix_ms'])>=tc)
    ready=next(e for e in life if e['instance']==who and e['event']=='ready' and float(e['unix_ms'])>=float(launched['unix_ms']))
    tl=float(launched['unix_ms']); tr=float(ready['unix_ms'])
    out+=['|控制环段|实测秒数|时间依据|\n|---|---:|---|\n',
          f'|指标与等待决策|{(tc-start)/1000-120:.1f}|t=120至首个created|\n',
          f'|拉镜像|{(tl-tc)/1000:.1f}|首个新增实例created至started|\n',
          f'|启动、预热与就绪检查|{(tr-tl)/1000:.1f}|started至首次ready|\n',
          f'|合计|{(tr-start)/1000-120:.1f}|爬升开始至首个新增实例首次ready|\n',
          '\n首次ready之后仍可能发生down/up，不能把首次就绪等同于稳定恢复。拉镜像实测含协调器轮询对20秒模拟延迟的取整；若预拉并去掉这段等待，理论可省约该段耗时，但本实验没有把模拟结果宣称为真实镜像下载性能。\n']
warm_events=events('b3-sched')
warm_created=[e for e in warm_events if e['event']=='created']
if warm_created:
    first=warm_created[0]; at=float(first['unix_ms'])
    rdy=next(e for e in warm_events if e['instance']==first['instance'] and e['event']=='ready' and float(e['unix_ms'])>=at)
    cold=(float(rdy['unix_ms'])-at)/1000
    origin=float(first_phase('b3-sched')['start_unix'])*1000
    out+=[f'定时方案首个新增实例在t={(at-origin)/1000:.1f}秒创建、t={(float(rdy["unix_ms"])-origin)/1000:.1f}秒首次就绪。按这次冷启动{cold:.1f}秒和最多15秒决策等待估算，定时阈值应不晚于t=120−{cold:.1f}−15={120-cold-15:.1f}秒，另应保留调度抖动余量；本组采用+20秒。来源为 `runs/b3-sched/instances.csv` 与meta.txt。\n']
cpu_errors=allrow('b2-cpu')
out+=[f'B2-CPU全程客户端超时{cpu_errors["timeout"]}个，HTTP错误{cpu_errors["http_err"]}个，状态码分布`{cpu_errors["codes"]}`；完整缺口与down/up事件见附录及 `lbd-events.csv`。\n',
'## 4. 故障注入\n',quote(pred('c-predictions'))+'\n',
'首次C1在systemctl向主进程发信号后，因向辅助进程发信号返回EINVAL而中止，原始记录保留在 `runs/c1-stop-failed/`。本机每个实例为单一Go进程，因此仅在inject.sh的SIGKILL、SIGSTOP、SIGCONT命令增加 `--kill-whom=main`；先用独立sleep服务验证暂停、恢复、停止，再从全新3实例池完整重跑C1及后续任务。信号种类、负载、判定程序均保持原要求。失败尝试不参与正式比较，未删改其输出。\n',
quote(pred('c-predictions-retry'))+'\n',
quote((R/'cd-extra-prediction.txt').read_text())+'\n',
f'C任务恒定到达率为2C，按实测取整。C3用C1开始后55秒时的30秒CPU速率窗口，即第一次注入前的数据：U={state["U"]:.6f}核，按round(U/0.85×100)并夹在1%～24%得到{state["slow_percent"]}%；来源 `runs/c1-stop/cpu-usage-query.json`。\n']
for n in ['c1-stop','c2-default','c2-sensitive','c3-slow','c3-outlier']:
    out+=[f'### {n}\n',table(n,['ok_rps','error_rate','p50_ms','p99_ms'])+'\n',summary(n).split('## 注入')[0].split('## 实例')[0].replace('# '+n,'')+'\n']
    if '## 注入' in summary(n):out+=['#### 注入与检出\n'+summary(n).split('## 注入',1)[1]+'\n']
out+=['### C3按后端的业务与健康证据\n\n|实验|backend|业务p99 ms（t=150的30秒窗口）|探针最小值（完整降配时段）|eligible（t=150）|\n|---|---|---:|---:|---:|\n']
for name in ['c3-slow','c3-outlier']:
    proof=json.loads(read(name,'backend-evidence.json'))['queries']
    health={x['metric']['backend']:x['value'][1] for x in proof['health_min_during_slow']['response']['data']['result']}
    eligible={x['metric']['backend']:x['value'][1] for x in proof['eligible']['response']['data']['result']}
    for x in proof['backend_p99_ms']['response']['data']['result']:
        who=x['metric']['backend']
        out+=[f"|{name}|{who}|{float(x['value'][1]):.2f}|{health.get(who,'-')}|{eligible.get(who,'-')}|\n"]
    out+=[f"\n来源：`runs/{name}/backend-evidence.json`，保存了查询、时间戳和Prometheus原始响应。探针值1表示对应窗口始终健康，0表示至少一次down；健康窗口按slow至restore的实际标记时刻取整并在restore时查询；离群摘除的eligible与up是不同指标；NaN表示该窗口缺少可计算的请求样本，不能解释为延迟为0。\n"]
out+=['两轮注入对象均为8102；本次表中其业务p99明显高于8101/8103，而完整降配期的探针最小值均为1。摘除方案t=150时8102的eligible为0、up仍为1，说明探针健康与接收新请求的资格不同。全局客户端p99下降来自分流，不表示13%配额实例本身已变快；各后端桶插值p99与客户端全局p99也不能相互平均。\n',
'### C3离群摘除的业务判定记录\n\n|实验|相对负载开始 s|backend|原始判定依据|\n|---|---:|---|---|\n']
for name in ['c3-slow','c3-outlier']:
    origin=float(first_phase(name)['start_unix'])*1000
    end=float(allrow(name)['end_unix'])*1000
    for ev in rows(name,'lbd-events.csv'):
        at=float(ev['unix_ms'])
        if ev['event']=='ejected' and origin<=at<=end:
            out+=[f'|{name}|{(at-origin)/1000:.1f}|{ev["backend"]}|{ev["detail"]}|\n']
out+=['表格仅列负载期间ejected事件；未开启摘除的对照没有此类事件。判定详情中的p99与错误率是lbd当时的业务窗口，不能与上表t=150时刻的Prometheus窗口视为同一统计量。来源为各自`lbd-events.csv`；主动探针的up与业务摘除的eligible须分别判断。\n']
out+=['注入表的恢复用时从注入开始计时，包含暂停本身，不能全算作健康检查延迟。停止后应按实例生命周期识别补建进程的首次ready；同一端口可能被重用，不能把它当成原进程恢复。卡住后则看原实例up。C1的完整生命周期见附录。C2两次仅改变健康检查参数，实际配置逐项保存在各自meta.txt。C3两次均重建同样的3实例池再对同一端口降配，使比较对象、配额和进程起点一致。\n',
'## 5. 发布与自愈\n','### 5.1 D1滚动发布\n',quote(pred('d-predictions'))+'\n',
'|做法|原始目录|首次发布标记至最终就绪/旧实例停止 s|错误数|缺口秒数|\n|---|---|---:|---:|---:|\n']
for n,v in [('d1-naive','v2'),('d1-graceful','v3')]:
    a=allrow(n)
    out+=[f'|{n}|`runs/{n}/`|{rollout_duration(n,v):.1f}|{sum(int(a[k]) for k in ("http_err","timeout","net_err"))}|{metric(n)[0]}|\n']
out+=['\n时长按业务真正可用的完成点计算，不把HTTP接口立即返回“已接受”当作发布完成。直接替换的下发循环很短，但新进程尚需预热；逐个替换时的具体created、started、ready、draining、stopped均见对应instances.csv及附录。\n',
'### 5.2 D2自愈\n',
'参数：fixed3、Restart=on-failure、MemoryMax=64M、MemorySwapMax=0、warmup10s、work1000000、每读请求泄漏16KiB。\n',
'```text\n'+read('d2-heal','restarts-before-stop.txt')+'\n```\n',
'上方systemctl取样在负载第470秒，完整480秒内重启时刻和次数以instances.csv、summary.md为准。\n',
'|实例|负载期间重启次数|负载开始后的重启时刻 s|\n|---|---:|---|\n']
restart_times={}
d2_start=float(first_phase('d2-heal')['start_unix'])*1000
for ev in events('d2-heal'):
    if ev['event']=='restarted':restart_times.setdefault(ev['instance'],[]).append((float(ev['unix_ms'])-d2_start)/1000)
for who,ts in sorted(restart_times.items()):
    out+=[f'|{who}|{len(ts)}|'+', '.join(f'{t:.1f}' for t in ts)+'|\n']
first_restarts=[ts[0] for ts in restart_times.values()]
if first_restarts:
    out+=[f'首轮重启被协调器记录的时间差为{max(first_restarts)-min(first_restarts):.3f}秒；协调器每秒轮询，这不是毫秒级真实重启差异。上表可与附录D2缺口区间对照；不能把相邻记录当作完全同步，也不能推广到其他负载。\n']
d2=allrow('d2-heal')
if (R/'d2-heal/oom-evidence.txt').exists():out+=['D2逐实例OOM与自动重启的原始systemd日志见 `runs/d2-heal/oom-evidence.txt`。重启后当前Result可重新为success，不能据此否认此前OOM；日志中的oom-kill、退出状态9和restart counter构成补充证据。测前碰限估计与restarted日志也有口径差别：后者包含RestartSec=2s及协调器每秒轮询。\n']
if (ROOT/'figures/rollout-healing.png').exists():out+=['![发布与自愈的实测时间线](figures/rollout-healing.png)\n']
out+=[f'D2共发出{d2["sent"]}个请求，成功{d2["ok"]}个，成功率{100*int(d2["ok"])/int(d2["sent"]):.2f}%，错误{errors("d2-heal")}个，缺口{metric("d2-heal")[0]}秒。来源：`runs/d2-heal/steps.csv`、`summary.md`。\n',
'告警查询及本次结果：\n```json\n'+read('d2-heal','restart-alert.json')+'\n```\n',
'这条表达式统计最近10分钟已观测到的启动时间变化，不包含一条新序列的初始样本，也可能漏掉两次抓取之间的重启。同端口的滚动替换或实验间重建也会改变启动时间，窗口可能覆盖前一任务，因此其数值不能直接等同于本轮systemd NRestarts；生产环境应结合实例身份和进程管理器计数。\n',
'## 6. 分析问题\n']
q100,q50,q60,q1=(allrow(n)['p99_ms'] for n in ['a2-q100','a2-q50','a2-limit60','a2-gmp1'])
out+=[f'''### 问题1：配额

证据来自A1两份burn输出，以及A2、A3各目录的steps.csv和red.csv。A1被停实测50.8/74.9 ms，与算术50/75 ms仅相差+0.8/−0.1 ms，调度、采样边界和多核累计口径可解释微小偏差。A2同一95请求/秒下，100%配额p99为{q100} ms，50%为{q50} ms：平均约0.4核不能保证每个100 ms内不耗尽0.5核预算。60%配额将p99降至{q60} ms，代价是给其他租户留下的CPU更少；GOMAXPROCS=1时为{q1} ms，说明减少并行并不保证降低端到端尾延迟，本次结果可能包含单线程排队与突发耗尽预算的共同影响，不能把机制建议写成无条件性能保证。A3在20请求/秒阶段被杀，后续空白是缺测。RSS除活跃请求内存外，还受GC尚未回收对象、保留页、栈和运行时影响，按均值推“基线+在途×8MiB”不是峰值上界。初次192M失败进一步证明采样漏峰风险；校准后352M在目标20请求/秒下无错误，但30请求/秒仍被杀，说明负载边界需要验证。MemorySwapMax=0排除了换出导致的变慢。加内存适合需保留目标吞吐且有预算的场景，限制并发适合资源固定且允许503背压的场景，都须计入拒绝率和负载变化。
\n''']
bm={n:metric(n) for n in ['b1-fixed','b2-cpu','b2-qps','b3-sched']}
out+=[f'''### 问题2：控制环

第3节和对应summary.md给出同一曲线的可复核结果：常驻、CPU反应式、QPS反应式、定时方案的缺口分别为{bm['b1-fixed'][0]}、{bm['b2-cpu'][0]}、{bm['b2-qps'][0]}、{bm['b3-sched'][0]}秒，实例·分钟分别为{bm['b1-fixed'][1]}、{bm['b2-cpu'][1]}、{bm['b2-qps'][1]}、{bm['b3-sched'][1]}。两种信号的缺口相差{abs(bm['b2-cpu'][0]-bm['b2-qps'][0])}秒，单次对照不足以认定普遍优劣。控制环须先由5秒抓取和15秒速率窗口形成信号，再等待15秒决策；执行还有约20秒模拟拉镜像、60秒预热及就绪检查。最长的固定单段是预热，缩短它需有可服务性依据，不能仅把ready提前。预拉镜像可节省pull，增大常驻余量可消除部分冷启动，但都消耗资源。CPU饱和后不能表达额外到达量，尚未就绪实例还会拉低平均值；QPS更直接，但本模板按已分配backend的请求统计，无可用后端时可能漏掉入口需求，不能当成完美信号。过载占用CPU和调度时间，也可让很便宜的健康检查超时并产生down；全部摘除会导致503，恢复又需要连续成功，使缺口反馈更复杂。开放日已知时刻，优先按实测冷启动时间预热；未知突发则结合余量、限流与降级。结论只适用于本机、该曲线和该SLO，若负载下降更快或启动更短，预热收益会变。
\n''']
out+=[f'''### 问题3：健康检查

C2默认/灵敏方案错误数分别为{errors('c2-default')}/{errors('c2-sensitive')}，缺口{metric('c2-default')[0]}/{metric('c2-sensitive')[0]}秒；C3未摘除/离群摘除的p99为{allrow('c3-slow')['p99_ms']}/{allrow('c3-outlier')['p99_ms']}毫秒，错误{errors('c3-slow')}/{errors('c3-outlier')}（各自steps.csv与summary.md）。

C1停止在{injection_delay('c1-stop','kill')}秒被scaler移除，卡住在{injection_delay('c1-stop','pause')}秒由lbd判down（c1-stop/summary.md），恢复及错误数见第4节。停止是进程退出，scaler检查systemd状态后可移除并补建，因此不一定等到三次探针失败；卡住时进程仍active，须由/readyz超时发现，进程管理不能等价替代应用探针。默认1秒间隔、500毫秒超时、连续3次失败，实际等待还受注入相位影响。2秒全站暂停是暂时抖动：灵敏参数更快摘除，也更容易把很快恢复的服务判down，恢复还需连续成功，故错误持续时间可能超过暂停本身；阈值宽松则更迟发现真正故障。C3降低单实例CPU后，业务计算变慢，但/readyz不做同量计算，所以探针可一直成功。应结合lbd按backend的真实请求延迟及错误率定位，不可只看全站均值。离群摘除用业务证据补足探针盲区，但移走一台会把请求转给剩下两台；若剩余容量不足，会诱发级联摘除，噪声和窗口内样本少也会误判。本实验最多摘除约三分之一，防止所有实例同时被判差。选择参数须结合容错时限、剩余容量和抖动分布，并保留主机级故障的共同失败条件。

''', f'''### 问题4：发布与自愈

D1直接/优雅发布实际耗时{rollout_duration('d1-naive','v2'):.1f}/{rollout_duration('d1-graceful','v3'):.1f}秒，错误数{errors('d1-naive')}/{errors('d1-graceful')}；D2错误{errors('d2-heal')}个、缺口{metric('d2-heal')[0]}秒（第5节及对应summary.md）。

第5节发布时长、错误数及附录实例表来自D1两次真实恒定负载。naive直接SIGKILL时会中断旧实例在途请求，同端口重启前有连接错误，进程开始后预热期间又返回503；假定up会把业务过早发给新版本，因此“进程已启动”不等于“服务已可用”。graceful先增加一个新实例，等就绪再排空旧实例，停止分新请求后等在途完成并SIGTERM，消除的是中断请求和向未就绪新进程分流这两类窗口，代价是更长发布时间和临时第四实例的资源。本机第四实例仍与原三台共用核1，发布余量不是额外物理CPU。D2按instances.csv重启事件与timeline.csv缺口对照；相近启动、近似均匀流量和同样16KiB泄漏会让内存阈值接近同时到达，所以多个副本可能在邻近时刻OOM，冗余不能自动防共同软件故障。systemd重启恢复了进程，却没有修复泄漏，也会反复引入10秒预热。应在实例层对启动时间变化、OOM和重启次数告警，并在服务入口对错误率、可用实例数和延迟告警；仅看重启后内存回落或进程active会掩盖根因。结论以本次故障模式、重启策略和流量分配成立，不能推广为任意故障均可无损自愈。

''', '## 7. 选做\n\nO1～O7均未做。\n',
'## 8. 成员复核与现场讲解安排\n\n实验执行与初稿使用自动化协助；下表是提交前复核及现场讲解安排，不将自动化执行虚构为成员独立实施。\n\n|GitHub用户名|复核与讲解职责|\n|---|---|\n|eternalhonor|实验完整性、配额与伸缩数据复核|\n|HleTopZeus|主机环境、健康检查与故障注入复核|\n|Blg-Top-Bin|发布、自愈与报告证据复核|\n',
'## 9. 测量局限与数据完整性\n\n单机共用内核、内存带宽和缓存，绑核只隔离CPU时间；A2实例与压测机共用核0；服务器保留的实验2 Prometheus属于额外背景开销，当前系列全程保持其状态不变，进程记录见 `runs/environment/background-monitor.txt`。小样本逐秒p99取决于最慢几个请求，Prometheus桶插值的server_p99和客户端分位数口径不同，不能互换或平均。实例指标5秒抓取、信号15秒窗口，故包含采样延迟。云CPU邻居干扰可能使结果跨时段波动。拉镜像和预热为模拟，无节点伸缩或真实共享下游。初测B0未在100请求/秒以内观察到错误，因此补测至200请求/秒以夹定饱和区间，并按首次出错前最大无错误吞吐确定C；若C与曲线未变则复用同条件的完整对照，否则四组按新曲线重跑；选择记录在 `runs/b-predictions/selection.json`。加-initial后缀的目录为原始初测归档，文件内容未改，正式比较使用无后缀目录。容量来自有限20秒阶段，后续方案若仍出现缺口，要按实测解释，不能把0.7当无条件保证。OOM后服务端空值保留为缺测。raw CSV未被改写；SHA256清单见根目录 `MEASUREMENTS.sha256`。\n',
'## 附录：B/C/D课程汇总原文\n\n以下均复制自对应 `runs/<名字>/summary.md`，原始timeline、事件及实例CSV保留供逐项抽查。\n']
for n in names[names.index('b0-one'):]:
    out += [f'### 来源 `runs/{n}/summary.md`\n\n',summary(n).replace('# ','#### ')+'\n']
text='\n'.join(out)
# Markdown tables require adjacent rows; paragraph spacing must not split them.
text=re.sub(r'(?m)(^\|[^\n]*\n)\n+(?=\|)',r'\1',text)
(ROOT/'LAB3.md').write_text(text)
(R/'environment/final-state.json').write_text(json.dumps(state,indent=2)+'\n')
manifest=[]
for p in sorted(R.rglob('*')):
    if p.is_file():manifest.append(hashlib.sha256(p.read_bytes()).hexdigest()+'  '+str(p.relative_to(ROOT)))
(ROOT/'MEASUREMENTS.sha256').write_text('\n'.join(manifest)+'\n')
print('Report generated; raw files unchanged:',len(manifest))
