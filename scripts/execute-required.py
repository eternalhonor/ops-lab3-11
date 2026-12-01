#!/usr/bin/env python3
"""Run only required lab tasks on the designated ECS; keep course outputs intact."""
import csv, json, math, os, pathlib, signal, subprocess, time, urllib.request, urllib.parse

ROOT = pathlib.Path(__file__).resolve().parents[1]
os.chdir(ROOT)
os.environ['PATH'] = '/usr/local/go/bin:' + os.environ['PATH']
os.environ.update(GEN_CPUS='0', PROM='http://127.0.0.1:19090')
DATA = ROOT / 'data'
DATA.mkdir(exist_ok=True)
RUNS = ROOT / 'runs'
RUNS.mkdir(exist_ok=True)
STATE = DATA / 'required-state.json'
params = {}
lb = sc = None

def status(stage, **values):
    params.update(values)
    STATE.write_text(json.dumps(dict(stage=stage, time=time.strftime('%FT%T%z'), **params), indent=2))
    print(time.strftime('%FT%T%z'), stage, values, flush=True)

def run(args, check=True, capture=False):
    print('+', ' '.join(map(str,args)), flush=True)
    return subprocess.run(list(map(str,args)), check=check, text=True,
                          stdout=subprocess.PIPE if capture else None,
                          stderr=subprocess.STDOUT if capture else None)

def url(path):
    with urllib.request.urlopen(path, timeout=5) as r:
        return json.load(r)

def prom(query, at=None):
    q = {'query':query}
    if at is not None: q['time']=at
    return url(os.environ['PROM']+'/api/v1/query?'+urllib.parse.urlencode(q))['data']['result']

def evidence(name, text):
    p=RUNS/name
    p.mkdir(exist_ok=True)
    (p/'prediction.txt').write_text(time.strftime('%FT%T%z')+'\n'+text+'\n')

def stop(proc):
    if proc is not None and proc.poll() is None:
        proc.send_signal(signal.SIGINT)
        try: proc.wait(timeout=45)
        except subprocess.TimeoutExpired:
            proc.terminate(); proc.wait(timeout=15)

def start_lb(extra=()):
    global lb
    stop(lb)
    lb=subprocess.Popen(['taskset','-c','0','bin/lbd',*extra], stdout=open(DATA/'lbd.log','a'),stderr=subprocess.STDOUT)
    time.sleep(2)

def wait_ready(n):
    deadline=time.monotonic()+200
    while time.monotonic()<deadline:
        if sc.poll() is not None: raise RuntimeError('scaler exited; see data/scaler.log')
        try:
            back=url('http://127.0.0.1:8090/backends')
            if sum(bool(x.get('up')) for x in back)>=n: return
        except Exception: pass
        time.sleep(2)
    raise TimeoutError('instances did not become ready')

def start_sc(n, extra=()):
    global sc
    stop(sc)
    # A previous run-start must not apply a schedule before the next load starts.
    (DATA/'run-start').unlink(missing_ok=True)
    sc=subprocess.Popen(['taskset','-c','0','bin/scaler','-prom',os.environ['PROM'],
        '-cpus','1',*extra],stdout=open(DATA/'scaler.log','a'),stderr=subprocess.STDOUT)
    wait_ready(n)
    time.sleep(20)  # full 15 s metric window before applying load

def start_a(quota=None, memory='256M', extra=(), env=()):
    run(['systemctl','stop','lab3-a'],False)
    run(['systemctl','reset-failed','lab3-a'],False)
    args=['systemd-run','--unit=lab3-a','-p','MemoryMax='+memory,'-p','MemorySwapMax=0']
    if quota is not None: args+=['-p','CPUQuota='+str(quota)+'%']
    args += ['--setenv='+v for v in env]
    run(args+[str(ROOT/'bin/enrolld'),'-addr','127.0.0.1:8081','-data',str(DATA/'a'),*extra])
    for _ in range(30):
        try:
            with urllib.request.urlopen('http://127.0.0.1:8081/readyz',timeout=2) as r:
                if r.status==200: break
        except Exception: time.sleep(1)
    time.sleep(7)

def a_load(name, rates, report=False):
    run(['bash','scripts/run.sh',name,'-url','http://127.0.0.1:8081/'+
         ('api/report?mb=8&ms=500' if report else 'api/courses/1'),
         '-rates',rates,'-step','20s','-stop-below','0'])

def rows(name,file='red.csv'):
    with open(RUNS/name/file) as f: return list(csv.DictReader(f))

def number(value):
    try:
        x=float(value)
        return x if math.isfinite(x) else None
    except (ValueError,TypeError): return None

def bcd(name, plan, actions=(), snapshot_restarts=False):
    status(name)
    proc=subprocess.Popen(['bash','scripts/run3.sh',name,'-url',
                           'http://127.0.0.1:8080/api/courses/1','-plan',plan])
    timers=[]
    # run3 writes run-start immediately before loadgen; time injections from that marker.
    before=time.time()
    for _ in range(100):
        if (DATA/'run-start').exists() and (DATA/'run-start').stat().st_mtime>=before-1: break
        time.sleep(.1)
    started=time.monotonic()
    for at,args in actions:
        delay=at-(time.monotonic()-started)
        if delay>0: time.sleep(delay)
        if args[0]=='rollout':
            run(['bash','scripts/inject.sh','mark',args[1].split('mode=')[-1]+'-rollout'])
            timers.append(subprocess.Popen(['curl','-fsS','-X','POST',args[1]]))
        else: run(['bash','scripts/inject.sh',*args])
    if snapshot_restarts:
        time.sleep(max(0,470-(time.monotonic()-started)))
        output=run(['systemctl','show','-p','NRestarts,Result,ExecMainStatus',
                    'lab3-inst-8101','lab3-inst-8102','lab3-inst-8103'],capture=True).stdout
        (RUNS/name/'restarts-before-stop.txt').write_text(output)
        query='sum(changes(process_start_time_seconds{job="instances"}[10m]))'
        (RUNS/name/'restart-alert.json').write_text(json.dumps({'query':query,'result':prom(query)},indent=2))
    if proc.wait()!=0: raise RuntimeError(name+' run failed')
    for p in timers:
        if p.wait()!=0: raise RuntimeError('rollout failed')

try:
    assert not any(RUNS.iterdir()), 'Full driver requires an empty runs directory in a separate fresh workspace; preserve submitted measurements.'
    status('build-and-environment')
    run(['make','build','test'])
    evidence('environment','All measurements on a single Huawei ECS; optional O1-O7 excluded.')
    env=run(['bash','-c','lscpu; free -m; swapon --show; uname -r; cat /etc/os-release; systemctl --version | head -n 1; stat -fc %T /sys/fs/cgroup; cat /sys/fs/cgroup/cgroup.controllers; go version; tools/prometheus --version; tools/node_exporter --version'],capture=True).stdout
    (RUNS/'environment'/'host.txt').write_text(env)
    for unit,cmd in [('lab3-node-exporter',['tools/node_exporter','--web.listen-address=127.0.0.1:9100']),
                     ('lab3-prometheus',['tools/prometheus','--config.file=deploy/prometheus.yml','--storage.tsdb.path=/dev/shm/lab3-prom','--web.listen-address=127.0.0.1:19090'])]:
        run(['systemd-run','--unit='+unit,'--working-directory='+str(ROOT),'-p','AllowedCPUs=0',str(ROOT/cmd[0]),*cmd[1:]])
    time.sleep(8)
    status('a1-burn')
    evidence('a1-burn','100 ms cycle, CPUQuota=50%: 1 thread runs 50 ms/stops 50 ms; 2 threads each run 25 ms/stop 75 ms; predict GOMAXPROCS=2 on this 2-vCPU host.')
    for n in (1,2):
        out=run(['systemd-run','--quiet','--scope','-p','CPUQuota=50%','bin/enrolld','-burn',n,'-for','10s'],capture=True).stdout
        (RUNS/'a1-burn'/f'burn-{n}.txt').write_text(out)
    status('a2-baseline')
    start_a(100,extra=['-work','2000000'])
    a_load('a2-base','30,60')
    vals=[number(r.get('cpu_ms_per_req')) for r in rows('a2-base')]
    vals=[v for v in vals if v and v>0]
    if not vals: raise RuntimeError('missing CPU baseline')
    cpu_ms=sum(vals)/len(vals)
    rate=max(1,round(400/cpu_ms))
    status('a2-q100',cpu_ms=cpu_ms,R=rate)
    evidence('a2-predictions',f'Before changing quota: baseline CPU {cpu_ms} ms/request; R={rate} aims at 0.4 core. At 50% expect nonzero throttled cycles and elevated p99 due to burst parallelism despite average < limit. Limit remedy estimates 0.4/0.7=0.572 core, rounded up to 60%; concurrency remedy GOMAXPROCS=1. Exact ratios must be measured.')
    a_load('a2-q100',f'{rate},{rate}')
    run(['systemctl','set-property','--runtime','lab3-a','CPUQuota=50%'])
    status('a2-q50'); a_load('a2-q50',f'{rate},{rate}')
    run(['systemctl','set-property','--runtime','lab3-a','CPUQuota=60%'])
    status('a2-limit60'); a_load('a2-limit60',f'{rate},{rate}')
    start_a(50,extra=['-work','2000000'],env=['GOMAXPROCS=1'])
    status('a2-gmp1'); a_load('a2-gmp1',f'{rate},{rate}')
    evidence('a3-predictions','W=0.5 s gives mean inflight 5,10,15 at 10,20,30 rps; active report payload 40,80,120 MiB plus baseline. GC may retain ~2x live payload; predict 30 rps most likely OOM at 200 MiB, possibly 20 depending runtime/baseline. RSS is not simply live heap. Swap disabled.')
    start_a(memory='200M')
    cfg=url('http://127.0.0.1:8081/config')
    metrics=urllib.request.urlopen('http://127.0.0.1:8081/metrics').read().decode()
    (RUNS/'a3-predictions'/'baseline-metrics.txt').write_text(metrics)
    baseline=next(float(x.split()[-1])/1048576 for x in metrics.splitlines() if x.startswith('process_resident_memory_bytes '))
    status('a3-oom',baseline_rss_mib=baseline)
    a_load('a3-oom','10,20,30',True)
    out=run(['bash','-c','systemctl show -p ActiveState,Result,ExecMainStatus lab3-a; journalctl -u lab3-a --no-pager -n 25; dmesg | grep -i oom-kill | tail -n 4'],capture=True).stdout
    (RUNS/'a3-oom'/'oom-evidence.txt').write_text(out)
    r20=[r for r in rows('a3-oom') if number(r.get('report_inflight_max'))]
    max_inflight=max([10]+[math.ceil(float(r['report_inflight_max'])) for r in r20])
    limit=math.ceil((baseline+max_inflight*8*2)*1.1/16)*16
    concurrent=max(1,math.floor((200-baseline-16)/16))
    evidence('a3-remedies',f'Baseline RSS={baseline:.3f} MiB; observed report inflight max={max_inflight}; MemoryMax=ceil((baseline+max_inflight*8*2)*1.1/16)*16={limit}M. Concurrency floor((200-baseline-16)/16)={concurrent}; extra 16 MiB reserved.')
    start_a(memory=f'{limit}M'); status('a3-limit'); a_load('a3-limit','10,20,30',True)
    start_a(memory='200M',extra=['-report-max',str(concurrent)]); status('a3-bounded'); a_load('a3-bounded','10,20,30',True)
    evidence('a3-recalibration', 'Initial 192M remedy underestimated peak because OOM removed samples. Before retest: measure target 20 rps at 512M, use observed maximum memory and GC-adjusted peak inflight, then add 10% and round upward. Finite test does not establish an unbounded Poisson worst case.')
    start_a(memory='512M')
    a_load('a3-calibrate20','20,20',True)
    r=rows('a3-calibrate20')
    peak=max(float(x['report_inflight_max']) for x in r if number(x.get('report_inflight_max')) is not None)
    current=max(float(x['mem_current_max_mb']) for x in r if number(x.get('mem_current_max_mb')) is not None)
    limit=math.ceil(max(current,baseline+peak*8*2)*1.1/16)*16
    evidence('a3-limit-retest-parameters', f'Observed peak inflight={peak}; observed cgroup memory peak={current} MiB; baseline={baseline} MiB. Limit=ceil(max(observed memory,baseline+peak*8*2)*1.1/16)*16={limit}M. Objective is 20 rps; 30 rps is boundary validation, not an unconditional guarantee.')
    start_a(memory=f'{limit}M')
    a_load('a3-limit-retest','10,20,30',True)
    (RUNS/'a3-limit-retest'/'final-service-state.txt').write_text(run(['systemctl','show','-p','ActiveState,Result,ExecMainStatus','lab3-a'],capture=True).stdout)
    run(['systemctl','stop','lab3-a'],False)
    run(['systemctl','stop','lab3-a']); run(['systemctl','reset-failed','lab3-a'],False)
    start_lb(); start_sc(1,['-mode','fixed','-replicas','1'])
    bcd('b0-one','20@20s,40@20s,60@20s,80@20s,100@20s,120@20s,140@20s,160@20s,200@20s')
    capacity=[]
    for r in rows('b0-one','steps.csv'):
        if r.get('step')=='all': continue
        ok=number(r.get('ok_rps'))
        errors=number(r.get('error_rate'))
        if errors is None or errors>0: break
        if ok: capacity.append(ok)
    if not capacity: raise RuntimeError('no error-free B0 stage')
    if not any(float(r['error_rate'])>0 for r in rows('b0-one','steps.csv') if r['step']!='all'): raise RuntimeError('capacity not bracketed; extend rates')
    upper=max(capacity); C=.7*upper; peak=max(10,round(4*C/10)*10); base=max(1,round(peak/10))
    plan=run(['bash','scripts/plan.sh',base,peak],capture=True).stdout.strip().splitlines()[-1]
    status('b-predictions',upper=upper,C=C,P=peak,base=base,plan=plan,B_repeated=True)
    evidence('b-predictions',f'B0 upper={upper}; C=0.7*upper={C}; P={peak}, base={base}, plan={plan}. Four replicas expected at peak. Cold path ~20+60+2 health-check seconds plus 5 s scrape/15 s rate window/15 s decision alignment. Reactive deficit likely lasts ~100-130 seconds after ramp starts; schedule +20s=4 should be ready before t=120. Downscale min restored at +480s.')
    (RUNS/'b-predictions'/'selection.json').write_text(json.dumps({'C':C,'peak':peak,'repeated':True},indent=2))
    (RUNS/'b-predictions'/'rounding-prediction.txt').write_text(time.strftime('%FT%T%z')+f'\nRounding P to 10 gives P={peak}, 4C={4*C:.3f}; strict ceil(P/C)={math.ceil(peak/C)}, max replicas=4. Verify fixed baseline empirically; rounding and the controller tolerance prevent a strict capacity guarantee.\n')
    (RUNS/'cd-extra-prediction.txt').write_text(time.strftime('%FT%T%z')+f'\nBefore C/D: load={round(2*C)}, approximately {round(2*C)/3:.1f} rps per replica. Default 2-4.5 s detection exposes approximately {round(2*C)/3*2:.0f}-{round(2*C)/3*4.5:.0f} requests. Naive rollout warming can fail approximately {round(2*C)*60} requests in a first-order 3*(load/3)*60 calculation; health checks can change the routing and result. Graceful expected around 255 s, near-zero transition errors with sufficient spare capacity.\n')
    cpu='avg(rate(cgroup_cpu_usage_seconds_total{job="instances"}[15s])) / ${quota}'
    qps='sum(rate(lb_requests_total{backend!="none"}[15s])) / count(up{job="instances"} == 1)'
    for name,n,args in [('b1-fixed',4,['-mode','fixed','-replicas','4']),
        ('b2-cpu',2,['-mode','reactive','-min','2','-max','4','-signal',cpu]),
        ('b2-qps',2,['-mode','reactive','-min','2','-max','4','-signal',qps,'-target',str(C)]),
        ('b3-sched',2,['-mode','reactive','-min','2','-max','4','-signal',cpu,'-schedule','+20s=4,+480s=2'])]:
        start_sc(n,args); bcd(name,plan)
    evidence('c-predictions',f'Load=2C={2*C:.3f}; default check 1s/timeout 0.5s/fall3: exit detected by scaler polling or checks (~2-4.5s), pause by checks (~3-4.5s). Errors before detection approximately load/3*delay, stopped target may be removed sooner. Sensitive fall1 detects 2s pause more readily, may falsely eject recovering services. Slow CPU affects business compute while cheap /readyz can remain healthy.')
    start_sc(3,['-mode','fixed','-replicas','3'])
    cplan=f'{round(2*C)}@240s'
    bcd('c1-stop',cplan,[(60,['kill','8102']),(160,['pause','8103','20'])])
    # Query C1's pre-injection steady state, using the first phase's actual start timestamp.
    steps=rows('c1-stop','steps.csv')
    (RUNS/'c1-stop'/'cpu-query-source.json').write_text(json.dumps({'steps':steps[:1]},indent=2))
    # Measure U strictly before the first C1 injection, as required by the handout.
    used=prom('rate(cgroup_cpu_usage_seconds_total{job="instances"}[30s])',
              float(steps[0]['start_unix'])+55)
    (RUNS/'c1-stop'/'cpu-usage-query.json').write_text(json.dumps(used,indent=2))
    uvals=[float(x['value'][1]) for x in used if number(x['value'][1]) is not None]
    if not uvals: raise RuntimeError('C3 requires measured CPU U')
    U=sum(uvals)/len(uvals); slowq=max(1,min(24,round(U/.85*100)))
    status('c3-quota-selected',U=U,slow_percent=slowq)
    for name,opts in [('c2-default',[]),('c2-sensitive',['-check-interval','500ms','-check-timeout','200ms','-fall','1'])]:
        start_lb(opts); wait_ready(3); time.sleep(5)
        bcd(name,f'{round(2*C)}@120s',[(40,['pause','all','2'])])
    for name,opts in [('c3-slow',[]),('c3-outlier',['-outlier'])]:
        start_lb(opts)
        # C1 replaced a process and may reuse its port. Reset the fixed pool
        # before each slow comparison so both runs inject the same live port.
        start_sc(3,['-mode','fixed','-replicas','3'])
        bcd(name,cplan,[(60,['slow','8102',str(slowq)]),(180,['restore','8102','25'])])
    evidence('d-predictions',f'Load={round(2*C)} rps. Naive: 3 replacements separated 5 s, new process warms 60s, expect 503/connection errors during missing/unready backends. Graceful: 3*(20s pull+60s warmup+~2-5s checks+~2s drain), ~250-270s total. D2 each replica ~{round(2*C)/3:.3f} rps; leak 16KiB/request => ~{round(2*C)/3*16/1024:.3f}MiB/s. Using measured baseline RSS {params["baseline_rss_mib"]:.3f} MiB as a rough proxy, (64-baseline)/leak_rate predicts {(64-params["baseline_rss_mib"])/(round(2*C)/3*16/1024):.1f}s to first OOM without extra GC retention, or about half that with 2x memory allowance. These are bounds for a prediction, not measured OOM times; runtime pages and allocation bursts can change them. Similar workloads may correlate restarts and reduce all capacity together.')
    start_lb(); wait_ready(3)
    bcd('d1-naive',f'{round(2*C)}@180s',[(30,['rollout','http://127.0.0.1:8091/rollout?version=v2&mode=naive'])])
    wait_ready(3)
    bcd('d1-graceful',f'{round(2*C)}@420s',[(30,['rollout','http://127.0.0.1:8091/rollout?version=v3&mode=graceful'])])
    start_sc(3,['-mode','fixed','-replicas','3','-restart','on-failure','-memory','64M','-args','-warmup 10s -work 1000000 -leak-kb 16'])
    bcd('d2-heal',f'{round(2*C)}@480s',snapshot_restarts=True)
    status('measurements-complete')
except Exception as e:
    status('FAILED',error=repr(e))
    raise
finally:
    stop(sc); stop(lb)
