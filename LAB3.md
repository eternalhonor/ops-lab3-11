# 实验3记录：第11组

## 1. 基本信息

仓库：https://github.com/eternalhonor/ops-lab3-11 。实验在华为云 ECS 上实际执行，日期以 `runs/` 的时间戳为准，未回填题面截止日期。仅完成必做 A～E。

第11组成员：524031910736 陈婧雯；523031910720 谭菁；524031910690 傅意超。

主机：2 vCPU、1775 MiB内存、无swap；Ubuntu 24.04.4 LTS、内核6.8.0-136-generic；cgroup v2，含cpu/memory/cpuset；Go1.26.9、Prometheus3.13.4、node_exporter1.12.1。完整原始信息见 `runs/environment/host.txt`。

分核：loadgen、lbd、scaler、Prometheus、node_exporter用核0，B/C/D实例用核1且CPUQuota=25%。A2按指导书允许实例使用0、1核，因此与压测机共享核0。Lab3使用独立Prometheus端口19090、独立TSDB `/dev/shm/lab3-prom`，不混用Lab2历史数据。

所有负载及汇总由原版 `scripts/run.sh`、`scripts/run3.sh`、`bin/lab3sum` 生成，预测在对应测量前写入 `runs/*/prediction.txt`；新增自动化脚本仅协调启动、注入与读取，不修改课程Go程序或测试。注入脚本仅增加 `--kill-whom=main`，原因及失败记录见第4节。数据采用MiB，1 MiB=1048576字节；比例列保持原始CSV口径。

主机完整输出（便于复核CPU型号、systemd和控制器）：
```text
Architecture:                            x86_64
CPU op-mode(s):                          32-bit, 64-bit
Address sizes:                           42 bits physical, 48 bits virtual
Byte Order:                              Little Endian
CPU(s):                                  2
On-line CPU(s) list:                     0,1
Vendor ID:                               GenuineIntel
BIOS Vendor ID:                          QEMU
Model name:                              General Purpose Processor
BIOS Model name:                         pc-i440fx-4.1  CPU @ 2.0GHz
BIOS CPU family:                         1
CPU family:                              6
Model:                                   106
Thread(s) per core:                      2
Core(s) per socket:                      1
Socket(s):                               1
Stepping:                                6
BogoMIPS:                                5999.99
Flags:                                   fpu vme de pse tsc msr pae mce cx8 apic sep mtrr pge mca cmov pat pse36 clflush mmx fxsr sse sse2 ss ht syscall nx pdpe1gb rdtscp lm constant_tsc rep_good nopl xtopology nonstop_tsc cpuid tsc_known_freq pni pclmulqdq ssse3 fma cx16 pcid sse4_1 sse4_2 x2apic movbe popcnt tsc_deadline_timer aes xsave avx f16c rdrand hypervisor lahf_lm abm 3dnowprefetch cpuid_fault ssbd ibrs ibpb stibp ibrs_enhanced fsgsbase tsc_adjust bmi1 avx2 smep bmi2 erms invpcid avx512f avx512dq rdseed adx smap avx512ifma clflushopt clwb avx512cd sha_ni avx512bw avx512vl xsaveopt xsavec xgetbv1 xsaves wbnoinvd arat avx512vbmi umip avx512_vbmi2 gfni vaes vpclmulqdq avx512_vnni avx512_bitalg avx512_vpopcntdq fsrm md_clear arch_capabilities
Hypervisor vendor:                       KVM
Virtualization type:                     full
L1d cache:                               48 KiB (1 instance)
L1i cache:                               32 KiB (1 instance)
L2 cache:                                1.3 MiB (1 instance)
L3 cache:                                48 MiB (1 instance)
NUMA node(s):                            1
NUMA node0 CPU(s):                       0,1
Vulnerability Gather data sampling:      Unknown: Dependent on hypervisor status
Vulnerability Indirect target selection: Mitigation; Aligned branch/return thunks
Vulnerability Itlb multihit:             Not affected
Vulnerability L1tf:                      Not affected
Vulnerability Mds:                       Not affected
Vulnerability Meltdown:                  Not affected
Vulnerability Mmio stale data:           Vulnerable: Clear CPU buffers attempted, no microcode; SMT Host state unknown
Vulnerability Reg file data sampling:    Not affected
Vulnerability Retbleed:                  Not affected
Vulnerability Spec rstack overflow:      Not affected
Vulnerability Spec store bypass:         Mitigation; Speculative Store Bypass disabled via prctl
Vulnerability Spectre v1:                Mitigation; usercopy/swapgs barriers and __user pointer sanitization
Vulnerability Spectre v2:                Mitigation; Enhanced / Automatic IBRS; IBPB conditional; PBRSB-eIBRS SW sequence; BHI SW loop, KVM SW loop
Vulnerability Srbds:                     Not affected
Vulnerability Tsa:                       Not affected
Vulnerability Tsx async abort:           Not affected
Vulnerability Vmscape:                   Not affected
               total        used        free      shared  buff/cache   available
Mem:            1775         524         328          18        1127        1251
Swap:              0           0           0
6.8.0-136-generic
PRETTY_NAME="Ubuntu 24.04.4 LTS"
NAME="Ubuntu"
VERSION_ID="24.04"
VERSION="24.04.4 LTS (Noble Numbat)"
VERSION_CODENAME=noble
ID=ubuntu
ID_LIKE=debian
HOME_URL="https://www.ubuntu.com/"
SUPPORT_URL="https://help.ubuntu.com/"
BUG_REPORT_URL="https://bugs.launchpad.net/ubuntu/"
PRIVACY_POLICY_URL="https://www.ubuntu.com/legal/terms-and-policies/privacy-policy"
UBUNTU_CODENAME=noble
LOGO=ubuntu-logo
systemd 255 (255.4-1ubuntu8.16)
cgroup2fs
cpuset cpu io memory hugetlb pids rdma misc
go version go1.26.9 linux/amd64
prometheus, version 3.13.4 (branch: HEAD, revision: 007a9e9ba628f815ce83e1ba9f29b97981996c3c)
  build user:       root@f73b5a01ed25
  build date:       20260929-13:32:05
  go version:       go1.26.8
  platform:         linux/amd64
  tags:             netgo,builtinassets
node_exporter, version 1.12.1 (branch: HEAD, revision: 6044da783597cc3b57aef7580ddcdcff58a4ee99)
  build user:       root@3a6b59999579
  build date:       20260714-12:05:11
  go version:       go1.26.5
  platform:         linux/amd64
  tags:             unknown
```

## 2. 配额、节流与OOM

### 2.1 A1 配额算术

> 2026-12-02T00:09:50+0800
> 100 ms cycle, CPUQuota=50%: 1 thread runs 50 ms/stops 50 ms; 2 threads each run 25 ms/stop 75 ms; predict GOMAXPROCS=2 on this 2-vCPU host.

```text
cgroup：/sys/fs/cgroup/system.slice/run-r3b2af1e9c0cc416488e2b4da7b39d5bb.scope
cpu.max：配额 0.50 核，周期 100ms（每个周期最多 50 ms CPU 时间）
GOMAXPROCS=2，忙线程 1 个，计数 10.0 秒
实际用核 0.50；周期 100 个，被节流 100 个（100%）；被停共 5.08 秒（按 CPU 累计）
每个线程每个周期被停：实测 50.8 ms，算术 50.0 ms
```

```text
cgroup：/sys/fs/cgroup/system.slice/run-r0e724cc405af4279ab8cc58197c69609.scope
cpu.max：配额 0.50 核，周期 100ms（每个周期最多 50 ms CPU 时间）
GOMAXPROCS=2，忙线程 2 个，计数 10.1 秒
实际用核 0.50；周期 101 个，被节流 101 个（100%）；被停共 15.12 秒（按 CPU 累计）
每个线程每个周期被停：实测 74.9 ms，算术 75.0 ms
```

1线程理论运行50 ms、被停50 ms，实测被停50.8 ms（偏差+0.8 ms）；2线程理论各运行25 ms、被停75 ms，实测74.9 ms（偏差−0.1 ms）。这里的实测来自上方burn输出，并不是从平均CPU利用率反推。

### 2.2 A2 节流与p99

> 2026-12-02T00:10:59+0800
> Before changing quota: baseline CPU 4.19956 ms/request; R=95 aims at 0.4 core. At 50% expect nonzero throttled cycles and elevated p99 due to burst parallelism despite average < limit. Limit remedy estimates 0.4/0.7=0.572 core, rounded up to 60%; concurrency remedy GOMAXPROCS=1. Exact ratios must be measured.

基线每请求CPU 4.19956 ms，据此选择R=95请求/秒，估计平均用量0.3990核。来源：`runs/a2-base/red.csv` 的cpu_ms_per_req两阶段算术平均；最终参数另存 `runs/environment/final-state.json`。

节流比例（与 `deploy/queries-red.txt` 一致）：
```promql
sum(rate(cgroup_cpu_throttled_periods_total{job="enrolld"}[${window}])) / sum(rate(cgroup_cpu_periods_total{job="enrolld"}[${window}]))
```

**a2-base**：`runs/a2-base/steps.csv`、`red.csv`。

| step | target_rps | ok_rps | p50_ms | p99_ms | server_p99_ms | gomaxprocs | cg_limit_cores | cg_cpu_cores | throttle_ratio | throttled_s_per_s |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 30 | 28.8 | 6.77 | 8.43 | 9.96204 | 2 | 1 | 0.124689 | 0 | 0 |
| 2 | 60 | 63.5 | 6.80 | 10.19 | 9.95 | 2 | 1 | 0.263053 | 0 | 0 |
| all | - | 46.1 | 6.79 | 9.96 | - | - | - | - | - | - |


**a2-q100**：`runs/a2-q100/steps.csv`、`red.csv`。

| step | target_rps | ok_rps | p50_ms | p99_ms | server_p99_ms | gomaxprocs | cg_limit_cores | cg_cpu_cores | throttle_ratio | throttled_s_per_s |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 95 | 98.0 | 6.84 | 11.88 | 9.97849 | 2 | 1 | 0.408934 | 0 | 0 |
| 2 | 95 | 91.6 | 6.86 | 10.36 | 9.95784 | 2 | 1 | 0.372656 | 0 | 0 |
| all | - | 94.8 | 6.84 | 11.09 | - | - | - | - | - | - |


**a2-q50**：`runs/a2-q50/steps.csv`、`red.csv`。

| step | target_rps | ok_rps | p50_ms | p99_ms | server_p99_ms | gomaxprocs | cg_limit_cores | cg_cpu_cores | throttle_ratio | throttled_s_per_s |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 95 | 98.0 | 6.87 | 31.67 | 33.5955 | 2 | 0.5 | 0.409593 | 0.228571 | 0.0463861 |
| 2 | 95 | 91.6 | 6.88 | 38.81 | 28.2125 | 2 | 0.5 | 0.369628 | 0.128571 | 0.0337122 |
| all | - | 94.8 | 6.88 | 36.43 | - | - | - | - | - | - |


**a2-limit60**：`runs/a2-limit60/steps.csv`、`red.csv`。

| step | target_rps | ok_rps | p50_ms | p99_ms | server_p99_ms | gomaxprocs | cg_limit_cores | cg_cpu_cores | throttle_ratio | throttled_s_per_s |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 95 | 98.0 | 6.86 | 14.75 | 9.99629 | 2 | 0.6 | 0.409845 | 0.05 | 0.0100446 |
| 2 | 95 | 91.6 | 6.86 | 14.41 | 13.4077 | 2 | 0.6 | 0.369724 | 0.05 | 0.00734657 |
| all | - | 94.8 | 6.86 | 14.51 | - | - | - | - | - | - |


**a2-gmp1**：`runs/a2-gmp1/steps.csv`、`red.csv`。

| step | target_rps | ok_rps | p50_ms | p99_ms | server_p99_ms | gomaxprocs | cg_limit_cores | cg_cpu_cores | throttle_ratio | throttled_s_per_s |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 95 | 98.0 | 8.40 | 49.03 | 42.4583 | 1 | 0.5 | 0.402579 | 0.285714 | 0.0524601 |
| 2 | 95 | 91.6 | 8.32 | 42.62 | 32.4846 | 1 | 0.5 | 0.361869 | 0.171429 | 0.0245016 |
| all | - | 94.8 | 8.37 | 47.01 | - | - | - | - | - | - |


基线每请求CPU为两个基线阶段的算术平均，仅用于选择到达率，不用于平均分位数。100%与50%的正式对照均使用同一95请求/秒和相同到达过程；各次p99均直接取客户端聚合行，没有对分位数求平均。

### 2.3 A3 OOM与两种改法

> 2026-12-02T00:13:54+0800
> W=0.5 s gives mean inflight 5,10,15 at 10,20,30 rps; active report payload 40,80,120 MiB plus baseline. GC may retain ~2x live payload; predict 30 rps most likely OOM at 200 MiB, possibly 20 depending runtime/baseline. RSS is not simply live heap. Swap disabled.

**a3-oom**：`runs/a3-oom/steps.csv`、`red.csv`。

| step | target_rps | ok_rps | error_rate | p99_ms | inflight_avg | report_inflight_max | rss_max_mb | heap_max_mb | mem_current_max_mb | mem_limit_mb |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 10 | 9.1 | 0.0000 | 505.18 | 4.86667 | 9 | 137.781 | 113.382 | 132.727 | 200 |
| 2 | 20 | 1.8 | 0.9091 | 505.63 | - | - | - | - | - | - |
| 3 | 30 | 0.0 | 1.0000 | - | - | - | - | - | - | - |
| all | - | 3.6 | 0.8185 | 505.28 | - | - | - | - | - | - |


**a3-limit**：`runs/a3-limit/steps.csv`、`red.csv`。

| step | target_rps | ok_rps | error_rate | p99_ms | inflight_avg | report_inflight_max | rss_max_mb | heap_max_mb | mem_current_max_mb | mem_limit_mb |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 10 | 9.1 | 0.0000 | 505.28 | 4.2 | 7 | 137.742 | 97.3686 | 132.84 | 192 |
| 2 | 20 | 1.9 | 0.9066 | 505.05 | - | - | - | - | - | - |
| 3 | 30 | 0.0 | 1.0000 | - | - | - | - | - | - | - |
| all | - | 3.6 | 0.8177 | 505.09 | - | - | - | - | - | - |


**a3-bounded**：`runs/a3-bounded/steps.csv`、`red.csv`。

| step | target_rps | ok_rps | error_rate | p99_ms | inflight_avg | report_inflight_max | rss_max_mb | heap_max_mb | mem_current_max_mb | mem_limit_mb |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 10 | 9.1 | 0.0000 | 504.94 | 3.8 | 9 | 137.922 | 113.359 | 132.879 | 200 |
| 2 | 20 | 15.4 | 0.2222 | 504.95 | 7.73333 | 10 | 170.094 | 153.409 | 165.102 | 200 |
| 3 | 30 | 17.9 | 0.4254 | 504.39 | 8.73333 | 10 | 170.281 | 153.431 | 165.227 | 200 |
| all | - | 14.1 | 0.2939 | 504.89 | - | - | - | - | - | - |


**a3-calibrate20**：`runs/a3-calibrate20/steps.csv`、`red.csv`。

| step | target_rps | ok_rps | error_rate | p99_ms | inflight_avg | report_inflight_max | rss_max_mb | heap_max_mb | mem_current_max_mb | mem_limit_mb |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 20 | 18.6 | 0.0000 | 505.22 | 9.73333 | 19 | 314.461 | 305.529 | 309.746 | 512 |
| 2 | 20 | 21.1 | 0.0000 | 505.20 | 9.8 | 18 | 316.27 | 273.542 | 311.383 | 512 |
| all | - | 19.9 | 0.0000 | 505.22 | - | - | - | - | - | - |


**a3-limit-retest**：`runs/a3-limit-retest/steps.csv`、`red.csv`。

| step | target_rps | ok_rps | error_rate | p99_ms | inflight_avg | report_inflight_max | rss_max_mb | heap_max_mb | mem_current_max_mb | mem_limit_mb |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 10 | 9.1 | 0.0000 | 505.18 | 4.06667 | 8 | 136.797 | 89.3494 | 131.766 | 352 |
| 2 | 20 | 19.8 | 0.0000 | 504.96 | 10.1333 | 17 | 298.336 | 249.52 | 293.637 | 352 |
| 3 | 30 | 1.9 | 0.9390 | 506.14 | - | - | - | - | - | - |
| all | - | 10.3 | 0.4871 | 505.17 | - | - | - | - | - | - |


OOM实验各阶段主机可用内存最低值为1082.13, 1207.12, 1216.99 MiB，来源 `runs/a3-oom/use.csv` 的mem_available_min_mb；这些是阶段查询窗口而非OOM瞬间采样。结合下方内存cgroup的内核记录和Result=oom-kill，说明本次不能解释为整机内存耗尽。

OOM证据：
```text
Result=oom-kill
ExecMainStatus=9
ActiveState=failed
Dec 02 00:10:11 ecs-6c05 systemd[1]: Started lab3-a.service - /root/lab3/bin/enrolld -addr 127.0.0.1:8081 -data /root/lab3/data/a -work 2000000.
Dec 02 00:10:11 ecs-6c05 enrolld[1899527]: 2026/12/02 00:10:11 enrolld v1 监听 127.0.0.1:8081；GOMAXPROCS=2；cgroup /sys/fs/cgroup/system.slice/lab3-a.service；预热 0s；读：work=2000000、pool=32、db-ms=2；写：sync=each
Dec 02 00:13:02 ecs-6c05 enrolld[1899527]: 2026/12/02 00:13:02 收到停止信号：/readyz 改为 503，2s 后停止接收新请求
Dec 02 00:13:02 ecs-6c05 systemd[1]: Stopping lab3-a.service - /root/lab3/bin/enrolld -addr 127.0.0.1:8081 -data /root/lab3/data/a -work 2000000...
Dec 02 00:13:04 ecs-6c05 enrolld[1899527]: 2026/12/02 00:13:04 已停止
Dec 02 00:13:04 ecs-6c05 systemd[1]: lab3-a.service: Deactivated successfully.
Dec 02 00:13:04 ecs-6c05 systemd[1]: Stopped lab3-a.service - /root/lab3/bin/enrolld -addr 127.0.0.1:8081 -data /root/lab3/data/a -work 2000000.
Dec 02 00:13:04 ecs-6c05 systemd[1]: lab3-a.service: Consumed 54.399s CPU time.
Dec 02 00:13:04 ecs-6c05 systemd[1]: Started lab3-a.service - /root/lab3/bin/enrolld -addr 127.0.0.1:8081 -data /root/lab3/data/a -work 2000000.
Dec 02 00:13:05 ecs-6c05 enrolld[1900489]: 2026/12/02 00:13:05 enrolld v1 监听 127.0.0.1:8081；GOMAXPROCS=1；cgroup /sys/fs/cgroup/system.slice/lab3-a.service；预热 0s；读：work=2000000、pool=32、db-ms=2；写：sync=each
Dec 02 00:13:54 ecs-6c05 enrolld[1900489]: 2026/12/02 00:13:54 收到停止信号：/readyz 改为 503，2s 后停止接收新请求
Dec 02 00:13:54 ecs-6c05 systemd[1]: Stopping lab3-a.service - /root/lab3/bin/enrolld -addr 127.0.0.1:8081 -data /root/lab3/data/a -work 2000000...
Dec 02 00:13:56 ecs-6c05 enrolld[1900489]: 2026/12/02 00:13:56 已停止
Dec 02 00:13:56 ecs-6c05 systemd[1]: lab3-a.service: Deactivated successfully.
Dec 02 00:13:56 ecs-6c05 systemd[1]: Stopped lab3-a.service - /root/lab3/bin/enrolld -addr 127.0.0.1:8081 -data /root/lab3/data/a -work 2000000.
Dec 02 00:13:56 ecs-6c05 systemd[1]: lab3-a.service: Consumed 15.253s CPU time.
Dec 02 00:13:56 ecs-6c05 systemd[1]: Started lab3-a.service - /root/lab3/bin/enrolld -addr 127.0.0.1:8081 -data /root/lab3/data/a.
Dec 02 00:13:56 ecs-6c05 enrolld[1900724]: 2026/12/02 00:13:56 enrolld v1 监听 127.0.0.1:8081；GOMAXPROCS=2；cgroup /sys/fs/cgroup/system.slice/lab3-a.service；预热 0s；读：work=200000、pool=32、db-ms=2；写：sync=each
Dec 02 00:14:26 ecs-6c05 systemd[1]: lab3-a.service: A process of this unit has been killed by the OOM killer.
Dec 02 00:14:26 ecs-6c05 systemd[1]: lab3-a.service: Main process exited, code=killed, status=9/KILL
Dec 02 00:14:26 ecs-6c05 systemd[1]: lab3-a.service: Failed with result 'oom-kill'.
[3208265.565398] enrolld invoked oom-killer: gfp_mask=0xcc0(GFP_KERNEL), order=0, oom_score_adj=0
[3208265.565536] oom-kill:constraint=CONSTRAINT_MEMCG,nodemask=(null),cpuset=lab3-a.service,mems_allowed=0,oom_memcg=/system.slice/lab3-a.service,task_memcg=/system.slice/lab3-a.service,task=enrolld,pid=1900724,uid=0

```

初次上限估计及校准：

> 2026-12-02T00:15:05+0800
> Baseline RSS=8.742 MiB; observed report inflight max=10; MemoryMax=ceil((baseline+max_inflight*8*2)*1.1/16)*16=192M. Concurrency floor((200-baseline-16)/16)=10; extra 16 MiB reserved.

> 2026-12-02T00:18:01+0800
> Initial 192M remedy underestimated peak because OOM removed samples. Before retest: measure target 20 rps at 512M, use observed maximum memory and GC-adjusted peak inflight, then add 10% and round upward. Finite test does not establish an unbounded Poisson worst case.

> 2026-12-02T00:18:51+0800
> Observed peak inflight=19.0; observed cgroup memory peak=311.383 MiB; baseline=8.7421875 MiB. Limit=ceil(max(observed memory,baseline+peak*8*2)*1.1/16)*16=352M. Objective is 20 rps; 30 rps is boundary validation, not an unconditional guarantee.

初次192M估计低于原200M，实测仍失败，因此保留 `a3-limit` 作为估计失效证据，不把它报告成成功改进。OOM后Prometheus抓不到被杀进程，所以20/30阶段服务端空值表示缺测，绝不表示RSS为0。随后用512M只对20请求/秒重新校准，按实际峰值与GC修正值取大者、加10%余量后复测。并发改法保持200M、report-max=10，超出立即503；拒绝属于明确的背压成本。

## 3. 伸缩控制环

### 3.1 B0能力与测前预测

| step | target_rps | ok_rps | error_rate | p99_ms |
|---|---|---|---|---|
| 1 | 20 | 18.6 | 0.0000 | 7.26 |
| 2 | 40 | 41.5 | 0.0000 | 7.53 |
| 3 | 60 | 63.3 | 0.0000 | 9.50 |
| 4 | 80 | 76.3 | 0.0000 | 21.47 |
| 5 | 100 | 99.8 | 0.0000 | 63.02 |
| 6 | 120 | 119.9 | 0.0000 | 360.69 |
| 7 | 140 | 117.8 | 0.1485 | 1456.44 |
| 8 | 160 | 101.7 | 0.3691 | 1948.06 |
| 9 | 200 | 93.3 | 0.5501 | 1962.06 |
| all | - | 81.4 | 0.2096 | 1750.99 |


> 2026-12-02T01:17:34+0800
> Extended B0 measured overload. Largest error-free throughput before first failing stage=119.9; C=0.7*upper=83.92999999999999; P=340, base=34, plan=34@120s,34~340@30s,340@300s,340~34@60s,34@120s. Four replicas needed at the chosen capacity line. Predict cold path 20+60+~2-5 seconds plus scrape/rate/decision lag; reactive gap order 100-130 s. Schedule +20s=4 should be ready before ramp t=120; restore minimum at +480s. All four final comparisons use this same curve. Repeat all comparisons=True; if the capacity/curve are unchanged, reuse the existing complete comparisons without changing raw data; otherwise archive initial comparisons with -initial suffix and rerun all four.
测前预测来源：`runs/b-predictions/prediction.txt`；容量补测与是否重跑的记录见 `runs/b-predictions/selection.json`。

> 2026-12-02T01:19:18.637272+08:00
> Before the final comparisons: upper=119.9, C=83.93, 4C=335.72. Nearest-10 plan gives P=340, 1.275% above 4C. Nominal four replicas under the requested scaling ratio; strictly ceil(P/C)=5 if 0.7 is an inviolable threshold. This lab keeps the required maximum of four and the controller has 10% tolerance. Therefore verify the rounded plan using the measured fixed baseline, rather than claiming a mathematical guarantee of no SLO gaps.

### 3.2 同一630秒曲线的方案比较

|方案|原始目录|缺口秒数|全程错误数|峰值阶段p99 ms|实例·分钟|
|---|---|---:|---:|---:|---:|
|常驻4实例|`runs/b1-fixed/`|0|0|29.57|42.0|
|反应式CPU|`runs/b2-cpu/`|109|19674|1643.83|36.7|
|反应式QPS|`runs/b2-qps/`|107|18893|1723.63|36.7|
|定时+反应式|`runs/b3-sched/`|0|0|29.62|41.0|

![四种伸缩方案的实测时间线](figures/scaling.png)


缺口按每秒有错误或成功请求p99>200 ms计算，与理论需求超过容量的定义有差别；实例·分钟按课程工具从创建时刻计算，只裁剪负载期间。成功请求p99不包含失败请求，必须同时看错误数。

### 3.3 CPU控制环实测

#### 实例

实例·分钟（从创建算起，只计负载期间）：36.7；同时存在的实例最多 4 个。

| 实例 | 版本 | 创建 | 启动 | 就绪 | 结束 | 拉镜像 s | 启动到就绪 s | 创建到就绪 s | 重启 |
|---|---|---|---|---|---|---|---|---|---|
| 127.0.0.1:8101 | v1 | -103.9 | -82.9 | -19.9 | - | 21.0 | 63.0 | 84.0 | 0 |
| 127.0.0.1:8102 | v1 | -103.9 | -82.9 | -19.9 | - | 21.0 | 63.0 | 84.0 | 0 |
| 127.0.0.1:8103 | v1 | 151.1 | 172.1 | 235.1 | - | 21.0 | 63.0 | 84.0 | 0 |
| 127.0.0.1:8104 | v1 | 166.1 | 187.1 | 250.1 | - | 21.0 | 63.0 | 84.0 | 0 |

#### 伸缩决策（有动作的）

| 时刻 | 信号 | 当前 | 就绪 | 最少 | 计算 | 期望 | 动作 |
|---|---|---|---|---|---|---|---|
| 151 | 0.957 | 2 | 0 | 2 | 3 | 3 | create 1 |
| 166 | 0.907 | 3 | 0 | 2 | 4 | 4 | create 1 |



爬升从t=120秒开始，首个扩容决策在t=151.1秒，指标与决策合计延迟约31.1秒，来源 `runs/b2-cpu/decisions.csv`。拉镜像、启动到就绪以及总耗时直接见上方实例表；启动到就绪包含60秒预热和连续成功的健康检查，不能将其全部称为进程启动。

|控制环段|实测秒数|时间依据|
|---|---:|---|
|指标与等待决策|31.1|t=120至首个created|
|拉镜像|21.0|首个新增实例created至started|
|启动、预热与就绪检查|63.0|started至首次ready|
|合计|115.1|爬升开始至首个新增实例首次ready|


首次ready之后仍可能发生down/up，不能把首次就绪等同于稳定恢复。拉镜像实测含协调器轮询对20秒模拟延迟的取整；若预拉并去掉这段等待，理论可省约该段耗时，但本实验没有把模拟结果宣称为真实镜像下载性能。

定时方案首个新增实例在t=31.5秒创建、t=115.5秒首次就绪。按这次冷启动84.0秒和最多15秒决策等待估算，定时阈值应不晚于t=120−84.0−15=21.0秒，另应保留调度抖动余量；本组采用+20秒。来源为 `runs/b3-sched/instances.csv` 与meta.txt。

B2-CPU全程客户端超时8008个，HTTP错误11666个，状态码分布`502:1854 503:9812`；完整缺口与down/up事件见附录及 `lbd-events.csv`。

## 4. 故障注入

> 2026-12-02T02:06:41+0800
> Load=2C=167.860; default check 1s/timeout 0.5s/fall3: exit detected by scaler polling or checks (~2-4.5s), pause by checks (~3-4.5s). Errors before detection approximately load/3*delay, stopped target may be removed sooner. Sensitive fall1 detects 2s pause more readily, may falsely eject recovering services. Slow CPU affects business compute while cheap /readyz can remain healthy.

首次C1在systemctl向主进程发信号后，因向辅助进程发信号返回EINVAL而中止，原始记录保留在 `runs/c1-stop-failed/`。本机每个实例为单一Go进程，因此仅在inject.sh的SIGKILL、SIGSTOP、SIGCONT命令增加 `--kill-whom=main`；先用独立sleep服务验证暂停、恢复、停止，再从全新3实例池完整重跑C1及后续任务。信号种类、负载、判定程序均保持原要求。失败尝试不参与正式比较，未删改其输出。

> 2026-12-02T02:30:44+0800
> Load=2C=167.860; default check 1s/timeout 0.5s/fall3: exit detected by scaler polling or checks (~2-4.5s), pause by checks (~3-4.5s). Errors before detection approximately load/3*delay, stopped target may be removed sooner. Sensitive fall1 detects 2s pause more readily, may falsely eject recovering services. Slow CPU affects business compute while cheap /readyz can remain healthy.

> 2026-12-02T01:33:26.102401+08:00
> Before C/D measurements, using final load round(2C)=168 rps: one of three replicas receives about 56 rps. Default detection 2-4.5 s gives about 112-252 affected requests before detection, not a guarantee of all failures.
> D1 naive premeasurement error prediction: each of 3 replicas is forced up while warming for 60 s, so 3*(168/3)*60 = about 10080 failed requests, plus connection-transition effects. Health checks can reduce routing to unready replicas and alter this count, so this is a rough first-order estimate, not a measured value. Graceful expected ~3*(20+60+3+2)=255 s with enough spare capacity; expect near-zero transition errors.

C任务恒定到达率为2C，按实测取整。C3用C1开始后55秒时的30秒CPU速率窗口，即第一次注入前的数据：U=0.114734核，按round(U/0.85×100)并夹在1%～24%得到13%；来源 `runs/c1-stop/cpu-usage-query.json`。

### c1-stop

| step | target_rps | ok_rps | error_rate | p50_ms | p99_ms |
|---|---|---|---|---|---|
| 1 | 168 | 167.8 | 0.0058 | 5.32 | 13.33 |
| all | - | 167.8 | 0.0058 | 5.32 | 13.33 |




负载共 240 秒；时间都是负载开始后的秒数。

## 缺口（出错，或 p99 > 200 ms 的秒）

| 起 | 止 | 秒数 | 发出 | 错误 | 慢（成功但超过阈值） |
|---|---|---|---|---|---|
| 60 | 61 | 1 | 167 | 46 | 0 |
| 160 | 164 | 4 | 686 | 190 | 0 |

缺口共 5 秒；第一段从第 60 秒到第 61 秒。
全程发出 40501 个请求，错误 236 个（0.58%），成功但超过阈值 0 个（0.00%）。



#### 注入与检出


| 时刻 | 注入 | 对象 | lbd 判定 | 判定用时 s | 恢复 | 恢复用时 s | 注入到判定之间的错误 |
|---|---|---|---|---|---|---|---|
| 60.8 | kill | 127.0.0.1:8102 | removed 127.0.0.1:8102 | 0.9 | up 127.0.0.1:8102 | 83.9 | 46 |
| 160.9 | pause | 127.0.0.1:8103 | down 127.0.0.1:8103 | 3.4 | up 127.0.0.1:8103 | 22.9 | 190 |
| 180.9 | resume | 127.0.0.1:8103 | - | - | - | - | - |



### c2-default

| step | target_rps | ok_rps | error_rate | p50_ms | p99_ms |
|---|---|---|---|---|---|
| 1 | 168 | 169.5 | 0.0012 | 5.38 | 1324.39 |
| all | - | 169.5 | 0.0012 | 5.38 | 1324.39 |




负载共 120 秒；时间都是负载开始后的秒数。

## 缺口（出错，或 p99 > 200 ms 的秒）

| 起 | 止 | 秒数 | 发出 | 错误 | 慢（成功但超过阈值） |
|---|---|---|---|---|---|
| 40 | 46 | 6 | 1027 | 25 | 757 |

缺口共 6 秒；第一段从第 40 秒到第 46 秒。
全程发出 20360 个请求，错误 25 个（0.12%），成功但超过阈值 757 个（3.72%）。



#### 注入与检出


| 时刻 | 注入 | 对象 | lbd 判定 | 判定用时 s | 恢复 | 恢复用时 s | 注入到判定之间的错误 |
|---|---|---|---|---|---|---|---|
| 40.9 | pause | * | down 等 2 台 | 3.3 | 2 台都恢复 | 4.8 | 25 |
| 42.9 | resume | * | - | - | - | - | - |



### c2-sensitive

| step | target_rps | ok_rps | error_rate | p50_ms | p99_ms |
|---|---|---|---|---|---|
| 1 | 168 | 166.0 | 0.0214 | 5.33 | 14.51 |
| all | - | 166.0 | 0.0214 | 5.33 | 14.51 |




负载共 120 秒；时间都是负载开始后的秒数。

## 缺口（出错，或 p99 > 200 ms 的秒）

| 起 | 止 | 秒数 | 发出 | 错误 | 慢（成功但超过阈值） |
|---|---|---|---|---|---|
| 40 | 43 | 3 | 538 | 435 | 59 |

缺口共 3 秒；第一段从第 40 秒到第 43 秒。
全程发出 20360 个请求，错误 435 个（2.14%），成功但超过阈值 59 个（0.29%）。



#### 注入与检出


| 时刻 | 注入 | 对象 | lbd 判定 | 判定用时 s | 恢复 | 恢复用时 s | 注入到判定之间的错误 |
|---|---|---|---|---|---|---|---|
| 41.0 | pause | * | down 等 3 台 | 0.4 | 3 台都恢复 | 2.7 | 287 |
| 43.0 | resume | * | - | - | - | - | - |



### c3-slow

| step | target_rps | ok_rps | error_rate | p50_ms | p99_ms |
|---|---|---|---|---|---|
| 1 | 168 | 168.8 | 0.0000 | 5.34 | 41.65 |
| all | - | 168.8 | 0.0000 | 5.34 | 41.65 |




负载共 240 秒；时间都是负载开始后的秒数。

## 缺口（出错，或 p99 > 200 ms 的秒）

没有缺口。
全程发出 40501 个请求，错误 0 个（0.00%），成功但超过阈值 0 个（0.00%）。



#### 注入与检出


| 时刻 | 注入 | 对象 | lbd 判定 | 判定用时 s | 恢复 | 恢复用时 s | 注入到判定之间的错误 |
|---|---|---|---|---|---|---|---|
| 60.2 | slow | 127.0.0.1:8102 | - | - | - | - | 0 |
| 180.2 | restore | 127.0.0.1:8102 | - | - | - | - | - |



### c3-outlier

| step | target_rps | ok_rps | error_rate | p50_ms | p99_ms |
|---|---|---|---|---|---|
| 1 | 168 | 168.8 | 0.0000 | 5.33 | 14.58 |
| all | - | 168.8 | 0.0000 | 5.33 | 14.58 |




负载共 240 秒；时间都是负载开始后的秒数。

## 缺口（出错，或 p99 > 200 ms 的秒）

没有缺口。
全程发出 40501 个请求，错误 0 个（0.00%），成功但超过阈值 0 个（0.00%）。



#### 注入与检出


| 时刻 | 注入 | 对象 | lbd 判定 | 判定用时 s | 恢复 | 恢复用时 s | 注入到判定之间的错误 |
|---|---|---|---|---|---|---|---|
| 60.3 | slow | 127.0.0.1:8102 | ejected 127.0.0.1:8102，共 3 次 | 20.8 | restored 127.0.0.1:8102 | 51.8 | 0 |
| 180.3 | restore | 127.0.0.1:8102 | - | - | - | - | - |



### C3按后端的业务与健康证据

|实验|backend|业务p99 ms（t=150的30秒窗口）|探针最小值（完整降配时段）|eligible（t=150）|
|---|---|---:|---:|---:|
|c3-slow|127.0.0.1:8103|17.52|1|1|
|c3-slow|127.0.0.1:8101|17.44|1|1|
|c3-slow|127.0.0.1:8102|88.74|1|1|


来源：`runs/c3-slow/backend-evidence.json`，保存了查询、时间戳和Prometheus原始响应。探针值1表示对应窗口始终健康，0表示至少一次down；健康窗口按slow至restore的实际标记时刻取整并在restore时查询；离群摘除的eligible与up是不同指标；NaN表示该窗口缺少可计算的请求样本，不能解释为延迟为0。

|c3-outlier|127.0.0.1:8101|17.29|1|1|
|c3-outlier|127.0.0.1:8102|95.04|1|0|
|c3-outlier|127.0.0.1:8103|16.86|1|1|


来源：`runs/c3-outlier/backend-evidence.json`，保存了查询、时间戳和Prometheus原始响应。探针值1表示对应窗口始终健康，0表示至少一次down；健康窗口按slow至restore的实际标记时刻取整并在restore时查询；离群摘除的eligible与up是不同指标；NaN表示该窗口缺少可计算的请求样本，不能解释为延迟为0。

两轮注入对象均为8102；本次表中其业务p99明显高于8101/8103，而完整降配期的探针最小值均为1。摘除方案t=150时8102的eligible为0、up仍为1，说明探针健康与接收新请求的资格不同。全局客户端p99下降来自分流，不表示13%配额实例本身已变快；各后端桶插值p99与客户端全局p99也不能相互平均。

### C3离群摘除的业务判定记录

|实验|相对负载开始 s|backend|原始判定依据|
|---|---:|---|---|
|c3-outlier|81.1|127.0.0.1:8102|p99=69.1ms err=0.000，摘除 30s|
|c3-outlier|112.1|127.0.0.1:8102|p99=68.4ms err=0.000，摘除 30s|
|c3-outlier|144.1|127.0.0.1:8102|p99=68.8ms err=0.000，摘除 30s|

表格仅列负载期间ejected事件；未开启摘除的对照没有此类事件。判定详情中的p99与错误率是lbd当时的业务窗口，不能与上表t=150时刻的Prometheus窗口视为同一统计量。来源为各自`lbd-events.csv`；主动探针的up与业务摘除的eligible须分别判断。

注入表的恢复用时从注入开始计时，包含暂停本身，不能全算作健康检查延迟。停止后应按实例生命周期识别补建进程的首次ready；同一端口可能被重用，不能把它当成原进程恢复。卡住后则看原实例up。C1的完整生命周期见附录。C2两次仅改变健康检查参数，实际配置逐项保存在各自meta.txt。C3两次均重建同样的3实例池再对同一端口降配，使比较对象、配额和进程起点一致。

## 5. 发布与自愈

### 5.1 D1滚动发布

> 2026-12-02T02:52:27+0800
> Load=168 rps. Naive: 3 replacements separated 5 s, new process warms 60s, expect 503/connection errors during missing/unready backends. Graceful: 3*(20s pull+60s warmup+~2-5s checks+~2s drain), ~250-270s total. D2 each replica ~56.000 rps; leak 16KiB/request => ~0.875MiB/s. Using measured baseline RSS 8.742 MiB as a rough proxy, (64-baseline)/leak_rate predicts 63.2s to first OOM without extra GC retention, or about half that with 2x memory allowance. These are bounds for a prediction, not measured OOM times; runtime pages and allocation bursts can change them. Similar workloads may correlate restarts and reduce all capacity together.

|做法|原始目录|首次发布标记至最终就绪/旧实例停止 s|错误数|缺口秒数|
|---|---|---:|---:|---:|
|d1-naive|`runs/d1-naive/`|72.8|9471|65|
|d1-graceful|`runs/d1-graceful/`|258.0|0|0|


时长按业务真正可用的完成点计算，不把HTTP接口立即返回“已接受”当作发布完成。直接替换的下发循环很短，但新进程尚需预热；逐个替换时的具体created、started、ready、draining、stopped均见对应instances.csv及附录。

### 5.2 D2自愈

参数：fixed3、Restart=on-failure、MemoryMax=64M、MemorySwapMax=0、warmup10s、work1000000、每读请求泄漏16KiB。

```text
Result=success
NRestarts=6
ExecMainStatus=0

Result=success
NRestarts=6
ExecMainStatus=0

Result=success
NRestarts=6
ExecMainStatus=0

```

上方systemctl取样在负载第470秒，完整480秒内重启时刻和次数以instances.csv、summary.md为准。

|实例|负载期间重启次数|负载开始后的重启时刻 s|
|---|---:|---|
|127.0.0.1:8101|6|66.5, 142.5, 219.5, 296.5, 373.5, 449.5|
|127.0.0.1:8102|6|66.5, 142.5, 219.5, 296.5, 373.5, 449.5|
|127.0.0.1:8103|6|66.5, 142.5, 219.5, 296.5, 374.5, 451.5|

首轮重启被协调器记录的时间差为0.010秒；协调器每秒轮询，这不是毫秒级真实重启差异。上表可与附录D2缺口区间对照；不能把相邻记录当作完全同步，也不能推广到其他负载。

D2逐实例OOM与自动重启的原始systemd日志见 `runs/d2-heal/oom-evidence.txt`。重启后当前Result可重新为success，不能据此否认此前OOM；日志中的oom-kill、退出状态9和restart counter构成补充证据。测前碰限估计与restarted日志也有口径差别：后者包含RestartSec=2s及协调器每秒轮询。

![发布与自愈的实测时间线](figures/rollout-healing.png)

D2共发出80799个请求，成功67101个，成功率83.05%，错误13698个，缺口84秒。来源：`runs/d2-heal/steps.csv`、`summary.md`。

告警查询及本次结果：
```json
{
  "query": "sum(changes(process_start_time_seconds{job=\"instances\"}[10m]))",
  "result": [
    {
      "metric": {},
      "value": [
        1796152279.56,
        "20"
      ]
    }
  ]
}
```

这条表达式统计最近10分钟已观测到的启动时间变化，不包含一条新序列的初始样本，也可能漏掉两次抓取之间的重启。同端口的滚动替换或实验间重建也会改变启动时间，窗口可能覆盖前一任务，因此其数值不能直接等同于本轮systemd NRestarts；生产环境应结合实例身份和进程管理器计数。

## 6. 分析问题

### 问题1：配额

证据来自A1两份burn输出，以及A2、A3各目录的steps.csv和red.csv。A1被停实测50.8/74.9 ms，与算术50/75 ms仅相差+0.8/−0.1 ms，调度、采样边界和多核累计口径可解释微小偏差。A2同一95请求/秒下，100%配额p99为11.09 ms，50%为36.43 ms：平均约0.4核不能保证每个100 ms内不耗尽0.5核预算。60%配额将p99降至14.51 ms，代价是给其他租户留下的CPU更少；GOMAXPROCS=1时为47.01 ms，说明减少并行并不保证降低端到端尾延迟，本次结果可能包含单线程排队与突发耗尽预算的共同影响，不能把机制建议写成无条件性能保证。A3在20请求/秒阶段被杀，后续空白是缺测。RSS除活跃请求内存外，还受GC尚未回收对象、保留页、栈和运行时影响，按均值推“基线+在途×8MiB”不是峰值上界。初次192M失败进一步证明采样漏峰风险；校准后352M在目标20请求/秒下无错误，但30请求/秒仍被杀，说明负载边界需要验证。MemorySwapMax=0排除了换出导致的变慢。加内存适合需保留目标吞吐且有预算的场景，限制并发适合资源固定且允许503背压的场景，都须计入拒绝率和负载变化。


### 问题2：控制环

第3节和对应summary.md给出同一曲线的可复核结果：常驻、CPU反应式、QPS反应式、定时方案的缺口分别为0、109、107、0秒，实例·分钟分别为42.0、36.7、36.7、41.0。两种信号的缺口相差2秒，单次对照不足以认定普遍优劣。控制环须先由5秒抓取和15秒速率窗口形成信号，再等待15秒决策；执行还有约20秒模拟拉镜像、60秒预热及就绪检查。最长的固定单段是预热，缩短它需有可服务性依据，不能仅把ready提前。预拉镜像可节省pull，增大常驻余量可消除部分冷启动，但都消耗资源。CPU饱和后不能表达额外到达量，尚未就绪实例还会拉低平均值；QPS更直接，但本模板按已分配backend的请求统计，无可用后端时可能漏掉入口需求，不能当成完美信号。过载占用CPU和调度时间，也可让很便宜的健康检查超时并产生down；全部摘除会导致503，恢复又需要连续成功，使缺口反馈更复杂。开放日已知时刻，优先按实测冷启动时间预热；未知突发则结合余量、限流与降级。结论只适用于本机、该曲线和该SLO，若负载下降更快或启动更短，预热收益会变。


### 问题3：健康检查

C2默认/灵敏方案错误数分别为25/435，缺口6/3秒；C3未摘除/离群摘除的p99为41.65/14.58毫秒，错误0/0（各自steps.csv与summary.md）。

C1停止在0.9秒被scaler移除，卡住在3.4秒由lbd判down（c1-stop/summary.md），恢复及错误数见第4节。停止是进程退出，scaler检查systemd状态后可移除并补建，因此不一定等到三次探针失败；卡住时进程仍active，须由/readyz超时发现，进程管理不能等价替代应用探针。默认1秒间隔、500毫秒超时、连续3次失败，实际等待还受注入相位影响。2秒全站暂停是暂时抖动：灵敏参数更快摘除，也更容易把很快恢复的服务判down，恢复还需连续成功，故错误持续时间可能超过暂停本身；阈值宽松则更迟发现真正故障。C3降低单实例CPU后，业务计算变慢，但/readyz不做同量计算，所以探针可一直成功。应结合lbd按backend的真实请求延迟及错误率定位，不可只看全站均值。离群摘除用业务证据补足探针盲区，但移走一台会把请求转给剩下两台；若剩余容量不足，会诱发级联摘除，噪声和窗口内样本少也会误判。本实验最多摘除约三分之一，防止所有实例同时被判差。选择参数须结合容错时限、剩余容量和抖动分布，并保留主机级故障的共同失败条件。


### 问题4：发布与自愈

D1直接/优雅发布实际耗时72.8/258.0秒，错误数9471/0；D2错误13698个、缺口84秒（第5节及对应summary.md）。

第5节发布时长、错误数及附录实例表来自D1两次真实恒定负载。naive直接SIGKILL时会中断旧实例在途请求，同端口重启前有连接错误，进程开始后预热期间又返回503；假定up会把业务过早发给新版本，因此“进程已启动”不等于“服务已可用”。graceful先增加一个新实例，等就绪再排空旧实例，停止分新请求后等在途完成并SIGTERM，消除的是中断请求和向未就绪新进程分流这两类窗口，代价是更长发布时间和临时第四实例的资源。本机第四实例仍与原三台共用核1，发布余量不是额外物理CPU。D2按instances.csv重启事件与timeline.csv缺口对照；相近启动、近似均匀流量和同样16KiB泄漏会让内存阈值接近同时到达，所以多个副本可能在邻近时刻OOM，冗余不能自动防共同软件故障。systemd重启恢复了进程，却没有修复泄漏，也会反复引入10秒预热。应在实例层对启动时间变化、OOM和重启次数告警，并在服务入口对错误率、可用实例数和延迟告警；仅看重启后内存回落或进程active会掩盖根因。结论以本次故障模式、重启策略和流量分配成立，不能推广为任意故障均可无损自愈。


## 7. 选做

O1～O7均未做。

## 8. 成员复核与现场讲解安排

实验执行与初稿使用自动化协助；下表是提交前复核及现场讲解安排，不将自动化执行虚构为成员独立实施。

|GitHub用户名|复核与讲解职责|
|---|---|
|eternalhonor|实验完整性、配额与伸缩数据复核|
|HleTopZeus|主机环境、健康检查与故障注入复核|
|Blg-Top-Bin|发布、自愈与报告证据复核|

## 9. 测量局限与数据完整性

单机共用内核、内存带宽和缓存，绑核只隔离CPU时间；A2实例与压测机共用核0；服务器保留的实验2 Prometheus属于额外背景开销，当前系列全程保持其状态不变，进程记录见 `runs/environment/background-monitor.txt`。小样本逐秒p99取决于最慢几个请求，Prometheus桶插值的server_p99和客户端分位数口径不同，不能互换或平均。实例指标5秒抓取、信号15秒窗口，故包含采样延迟。云CPU邻居干扰可能使结果跨时段波动。拉镜像和预热为模拟，无节点伸缩或真实共享下游。初测B0未在100请求/秒以内观察到错误，因此补测至200请求/秒以夹定饱和区间，并按首次出错前最大无错误吞吐确定C；若C与曲线未变则复用同条件的完整对照，否则四组按新曲线重跑；选择记录在 `runs/b-predictions/selection.json`。加-initial后缀的目录为原始初测归档，文件内容未改，正式比较使用无后缀目录。容量来自有限20秒阶段，后续方案若仍出现缺口，要按实测解释，不能把0.7当无条件保证。OOM后服务端空值保留为缺测。raw CSV未被改写；SHA256清单见根目录 `MEASUREMENTS.sha256`。

## 附录：B/C/D课程汇总原文

以下均复制自对应 `runs/<名字>/summary.md`，原始timeline、事件及实例CSV保留供逐项抽查。

### 来源 `runs/b0-one/summary.md`


#### b0-one

负载共 180 秒；时间都是负载开始后的秒数。

##### 缺口（出错，或 p99 > 200 ms 的秒）

| 起 | 止 | 秒数 | 发出 | 错误 | 慢（成功但超过阈值） |
|---|---|---|---|---|---|
| 102 | 103 | 1 | 124 | 0 | 7 |
| 108 | 111 | 3 | 382 | 0 | 91 |
| 122 | 135 | 13 | 1838 | 411 | 825 |
| 136 | 145 | 9 | 1347 | 307 | 695 |
| 146 | 180 | 34 | 6427 | 3165 | 2210 |

缺口共 60 秒；第一段从第 102 秒到第 103 秒。
全程发出 18530 个请求，错误 3883 个（20.96%），成功但超过阈值 3833 个（20.69%）。

##### 实例

实例·分钟（从创建算起，只计负载期间）：3.0；同时存在的实例最多 1 个。

| 实例 | 版本 | 创建 | 启动 | 就绪 | 结束 | 拉镜像 s | 启动到就绪 s | 创建到就绪 s | 重启 |
|---|---|---|---|---|---|---|---|---|---|
| 127.0.0.1:8101 | v1 | -103.1 | -82.1 | -19.1 | - | 21.0 | 63.0 | 84.0 | 0 |

##### 伸缩决策（有动作的）

| 时刻 | 信号 | 当前 | 就绪 | 最少 | 计算 | 期望 | 动作 |
|---|---|---|---|---|---|---|---|



### 来源 `runs/b1-fixed/summary.md`


#### b1-fixed

负载共 630 秒；时间都是负载开始后的秒数。

##### 缺口（出错，或 p99 > 200 ms 的秒）

没有缺口。
全程发出 127011 个请求，错误 0 个（0.00%），成功但超过阈值 0 个（0.00%）。

##### 实例

实例·分钟（从创建算起，只计负载期间）：42.0；同时存在的实例最多 4 个。

| 实例 | 版本 | 创建 | 启动 | 就绪 | 结束 | 拉镜像 s | 启动到就绪 s | 创建到就绪 s | 重启 |
|---|---|---|---|---|---|---|---|---|---|
| 127.0.0.1:8101 | v1 | -103.1 | -82.1 | -19.1 | - | 21.0 | 63.0 | 84.0 | 0 |
| 127.0.0.1:8102 | v1 | -103.1 | -82.1 | -19.1 | - | 21.0 | 63.0 | 84.0 | 0 |
| 127.0.0.1:8103 | v1 | -103.1 | -82.1 | -19.1 | - | 21.1 | 63.0 | 84.0 | 0 |
| 127.0.0.1:8104 | v1 | -103.1 | -82.1 | -19.1 | - | 21.1 | 62.9 | 84.0 | 0 |

##### 伸缩决策（有动作的）

| 时刻 | 信号 | 当前 | 就绪 | 最少 | 计算 | 期望 | 动作 |
|---|---|---|---|---|---|---|---|



### 来源 `runs/b2-cpu/summary.md`


#### b2-cpu

负载共 630 秒；时间都是负载开始后的秒数。

##### 缺口（出错，或 p99 > 200 ms 的秒）

| 起 | 止 | 秒数 | 发出 | 错误 | 慢（成功但超过阈值） |
|---|---|---|---|---|---|
| 141 | 143 | 2 | 522 | 0 | 20 |
| 144 | 251 | 107 | 36296 | 19674 | 11138 |

缺口共 109 秒；第一段从第 141 秒到第 143 秒。
全程发出 127011 个请求，错误 19674 个（15.49%），成功但超过阈值 11160 个（8.79%）。

##### 实例

实例·分钟（从创建算起，只计负载期间）：36.7；同时存在的实例最多 4 个。

| 实例 | 版本 | 创建 | 启动 | 就绪 | 结束 | 拉镜像 s | 启动到就绪 s | 创建到就绪 s | 重启 |
|---|---|---|---|---|---|---|---|---|---|
| 127.0.0.1:8101 | v1 | -103.9 | -82.9 | -19.9 | - | 21.0 | 63.0 | 84.0 | 0 |
| 127.0.0.1:8102 | v1 | -103.9 | -82.9 | -19.9 | - | 21.0 | 63.0 | 84.0 | 0 |
| 127.0.0.1:8103 | v1 | 151.1 | 172.1 | 235.1 | - | 21.0 | 63.0 | 84.0 | 0 |
| 127.0.0.1:8104 | v1 | 166.1 | 187.1 | 250.1 | - | 21.0 | 63.0 | 84.0 | 0 |

##### 伸缩决策（有动作的）

| 时刻 | 信号 | 当前 | 就绪 | 最少 | 计算 | 期望 | 动作 |
|---|---|---|---|---|---|---|---|
| 151 | 0.957 | 2 | 0 | 2 | 3 | 3 | create 1 |
| 166 | 0.907 | 3 | 0 | 2 | 4 | 4 | create 1 |



### 来源 `runs/b2-qps/summary.md`


#### b2-qps

负载共 630 秒；时间都是负载开始后的秒数。

##### 缺口（出错，或 p99 > 200 ms 的秒）

| 起 | 止 | 秒数 | 发出 | 错误 | 慢（成功但超过阈值） |
|---|---|---|---|---|---|
| 141 | 248 | 107 | 36074 | 18893 | 10907 |

缺口共 107 秒；第一段从第 141 秒到第 248 秒。
全程发出 127011 个请求，错误 18893 个（14.88%），成功但超过阈值 10908 个（8.59%）。

##### 实例

实例·分钟（从创建算起，只计负载期间）：36.7；同时存在的实例最多 4 个。

| 实例 | 版本 | 创建 | 启动 | 就绪 | 结束 | 拉镜像 s | 启动到就绪 s | 创建到就绪 s | 重启 |
|---|---|---|---|---|---|---|---|---|---|
| 127.0.0.1:8101 | v1 | -103.7 | -82.7 | -19.7 | - | 21.0 | 63.0 | 84.0 | 0 |
| 127.0.0.1:8102 | v1 | -103.7 | -82.7 | -19.7 | - | 21.0 | 63.0 | 84.0 | 0 |
| 127.0.0.1:8103 | v1 | 151.3 | 172.3 | 235.3 | - | 21.0 | 63.0 | 84.0 | 0 |
| 127.0.0.1:8104 | v1 | 166.3 | 187.3 | 250.3 | - | 21.0 | 63.0 | 84.0 | 0 |

##### 伸缩决策（有动作的）

| 时刻 | 信号 | 当前 | 就绪 | 最少 | 计算 | 期望 | 动作 |
|---|---|---|---|---|---|---|---|
| 151 | 123.286 | 2 | 0 | 2 | 3 | 3 | create 1 |
| 166 | 119.143 | 3 | 1 | 2 | 4 | 4 | create 1 |



### 来源 `runs/b3-sched/summary.md`


#### b3-sched

负载共 630 秒；时间都是负载开始后的秒数。

##### 缺口（出错，或 p99 > 200 ms 的秒）

没有缺口。
全程发出 127011 个请求，错误 0 个（0.00%），成功但超过阈值 0 个（0.00%）。

##### 实例

实例·分钟（从创建算起，只计负载期间）：41.0；同时存在的实例最多 4 个。

| 实例 | 版本 | 创建 | 启动 | 就绪 | 结束 | 拉镜像 s | 启动到就绪 s | 创建到就绪 s | 重启 |
|---|---|---|---|---|---|---|---|---|---|
| 127.0.0.1:8101 | v1 | -103.6 | -82.5 | -19.6 | - | 21.0 | 63.0 | 84.0 | 0 |
| 127.0.0.1:8102 | v1 | -103.6 | -82.5 | -19.5 | - | 21.0 | 63.0 | 84.0 | 0 |
| 127.0.0.1:8103 | v1 | 31.5 | 52.5 | 115.5 | - | 21.0 | 63.0 | 84.0 | 0 |
| 127.0.0.1:8104 | v1 | 31.5 | 52.5 | 115.5 | - | 21.0 | 63.0 | 84.0 | 0 |

##### 伸缩决策（有动作的）

| 时刻 | 信号 | 当前 | 就绪 | 最少 | 计算 | 期望 | 动作 |
|---|---|---|---|---|---|---|---|
| 31 | 0.148 | 2 | 2 | 4 | 4 | 4 | create 2 |



### 来源 `runs/c1-stop/summary.md`


#### c1-stop

负载共 240 秒；时间都是负载开始后的秒数。

##### 缺口（出错，或 p99 > 200 ms 的秒）

| 起 | 止 | 秒数 | 发出 | 错误 | 慢（成功但超过阈值） |
|---|---|---|---|---|---|
| 60 | 61 | 1 | 167 | 46 | 0 |
| 160 | 164 | 4 | 686 | 190 | 0 |

缺口共 5 秒；第一段从第 60 秒到第 61 秒。
全程发出 40501 个请求，错误 236 个（0.58%），成功但超过阈值 0 个（0.00%）。

##### 实例

实例·分钟（从创建算起，只计负载期间）：12.0；同时存在的实例最多 3 个。

| 实例 | 版本 | 创建 | 启动 | 就绪 | 结束 | 拉镜像 s | 启动到就绪 s | 创建到就绪 s | 重启 |
|---|---|---|---|---|---|---|---|---|---|
| 127.0.0.1:8101 | v1 | -103.3 | -82.3 | -19.3 | - | 21.0 | 63.0 | 84.0 | 0 |
| 127.0.0.1:8102 | v1 | -103.3 | -82.3 | -19.3 | 61.7 | 21.0 | 63.0 | 84.0 | 0 |
| 127.0.0.1:8103 | v1 | -103.3 | -82.3 | -19.3 | - | 21.1 | 63.0 | 84.0 | 0 |
| 127.0.0.1:8102 | v1 | 61.7 | 82.7 | 145.7 | - | 21.0 | 63.0 | 84.0 | 0 |

##### 注入

| 时刻 | 注入 | 对象 | lbd 判定 | 判定用时 s | 恢复 | 恢复用时 s | 注入到判定之间的错误 |
|---|---|---|---|---|---|---|---|
| 60.8 | kill | 127.0.0.1:8102 | removed 127.0.0.1:8102 | 0.9 | up 127.0.0.1:8102 | 83.9 | 46 |
| 160.9 | pause | 127.0.0.1:8103 | down 127.0.0.1:8103 | 3.4 | up 127.0.0.1:8103 | 22.9 | 190 |
| 180.9 | resume | 127.0.0.1:8103 | - | - | - | - | - |



### 来源 `runs/c2-default/summary.md`


#### c2-default

负载共 120 秒；时间都是负载开始后的秒数。

##### 缺口（出错，或 p99 > 200 ms 的秒）

| 起 | 止 | 秒数 | 发出 | 错误 | 慢（成功但超过阈值） |
|---|---|---|---|---|---|
| 40 | 46 | 6 | 1027 | 25 | 757 |

缺口共 6 秒；第一段从第 40 秒到第 46 秒。
全程发出 20360 个请求，错误 25 个（0.12%），成功但超过阈值 757 个（3.72%）。

##### 实例

实例·分钟（从创建算起，只计负载期间）：6.0；同时存在的实例最多 3 个。

| 实例 | 版本 | 创建 | 启动 | 就绪 | 结束 | 拉镜像 s | 启动到就绪 s | 创建到就绪 s | 重启 |
|---|---|---|---|---|---|---|---|---|---|
| 127.0.0.1:8101 | v1 | -354.3 | -333.3 | -270.3 | - | 21.0 | 63.0 | 84.0 | 0 |
| 127.0.0.1:8103 | v1 | -354.3 | -333.3 | -270.3 | - | 21.1 | 63.0 | 84.0 | 0 |
| 127.0.0.1:8102 | v1 | -189.3 | -168.3 | -105.3 | - | 21.0 | 63.0 | 84.0 | 0 |

##### 注入

| 时刻 | 注入 | 对象 | lbd 判定 | 判定用时 s | 恢复 | 恢复用时 s | 注入到判定之间的错误 |
|---|---|---|---|---|---|---|---|
| 40.9 | pause | * | down 等 2 台 | 3.3 | 2 台都恢复 | 4.8 | 25 |
| 42.9 | resume | * | - | - | - | - | - |



### 来源 `runs/c2-sensitive/summary.md`


#### c2-sensitive

负载共 120 秒；时间都是负载开始后的秒数。

##### 缺口（出错，或 p99 > 200 ms 的秒）

| 起 | 止 | 秒数 | 发出 | 错误 | 慢（成功但超过阈值） |
|---|---|---|---|---|---|
| 40 | 43 | 3 | 538 | 435 | 59 |

缺口共 3 秒；第一段从第 40 秒到第 43 秒。
全程发出 20360 个请求，错误 435 个（2.14%），成功但超过阈值 59 个（0.29%）。

##### 实例

实例·分钟（从创建算起，只计负载期间）：6.0；同时存在的实例最多 3 个。

| 实例 | 版本 | 创建 | 启动 | 就绪 | 结束 | 拉镜像 s | 启动到就绪 s | 创建到就绪 s | 重启 |
|---|---|---|---|---|---|---|---|---|---|
| 127.0.0.1:8101 | v1 | -483.3 | -462.3 | -399.3 | - | 21.0 | 63.0 | 84.0 | 0 |
| 127.0.0.1:8103 | v1 | -483.3 | -462.3 | -399.3 | - | 21.1 | 63.0 | 84.0 | 0 |
| 127.0.0.1:8102 | v1 | -318.3 | -297.3 | -234.3 | - | 21.0 | 63.0 | 84.0 | 0 |

##### 注入

| 时刻 | 注入 | 对象 | lbd 判定 | 判定用时 s | 恢复 | 恢复用时 s | 注入到判定之间的错误 |
|---|---|---|---|---|---|---|---|
| 41.0 | pause | * | down 等 3 台 | 0.4 | 3 台都恢复 | 2.7 | 287 |
| 43.0 | resume | * | - | - | - | - | - |



### 来源 `runs/c3-slow/summary.md`


#### c3-slow

负载共 240 秒；时间都是负载开始后的秒数。

##### 缺口（出错，或 p99 > 200 ms 的秒）

没有缺口。
全程发出 40501 个请求，错误 0 个（0.00%），成功但超过阈值 0 个（0.00%）。

##### 实例

实例·分钟（从创建算起，只计负载期间）：12.0；同时存在的实例最多 3 个。

| 实例 | 版本 | 创建 | 启动 | 就绪 | 结束 | 拉镜像 s | 启动到就绪 s | 创建到就绪 s | 重启 |
|---|---|---|---|---|---|---|---|---|---|
| 127.0.0.1:8101 | v1 | -104.0 | -83.0 | -20.0 | - | 21.0 | 63.0 | 84.0 | 0 |
| 127.0.0.1:8102 | v1 | -104.0 | -82.9 | -20.0 | - | 21.0 | 63.0 | 84.0 | 0 |
| 127.0.0.1:8103 | v1 | -104.0 | -82.9 | -20.0 | - | 21.1 | 62.9 | 84.0 | 0 |

##### 注入

| 时刻 | 注入 | 对象 | lbd 判定 | 判定用时 s | 恢复 | 恢复用时 s | 注入到判定之间的错误 |
|---|---|---|---|---|---|---|---|
| 60.2 | slow | 127.0.0.1:8102 | - | - | - | - | 0 |
| 180.2 | restore | 127.0.0.1:8102 | - | - | - | - | - |



### 来源 `runs/c3-outlier/summary.md`


#### c3-outlier

负载共 240 秒；时间都是负载开始后的秒数。

##### 缺口（出错，或 p99 > 200 ms 的秒）

没有缺口。
全程发出 40501 个请求，错误 0 个（0.00%），成功但超过阈值 0 个（0.00%）。

##### 实例

实例·分钟（从创建算起，只计负载期间）：12.0；同时存在的实例最多 3 个。

| 实例 | 版本 | 创建 | 启动 | 就绪 | 结束 | 拉镜像 s | 启动到就绪 s | 创建到就绪 s | 重启 |
|---|---|---|---|---|---|---|---|---|---|
| 127.0.0.1:8101 | v1 | -103.8 | -82.8 | -19.8 | - | 21.0 | 63.0 | 84.0 | 0 |
| 127.0.0.1:8102 | v1 | -103.8 | -82.8 | -19.8 | - | 21.0 | 63.0 | 84.0 | 0 |
| 127.0.0.1:8103 | v1 | -103.8 | -82.8 | -19.8 | - | 21.1 | 63.0 | 84.0 | 0 |

##### 注入

| 时刻 | 注入 | 对象 | lbd 判定 | 判定用时 s | 恢复 | 恢复用时 s | 注入到判定之间的错误 |
|---|---|---|---|---|---|---|---|
| 60.3 | slow | 127.0.0.1:8102 | ejected 127.0.0.1:8102，共 3 次 | 20.8 | restored 127.0.0.1:8102 | 51.8 | 0 |
| 180.3 | restore | 127.0.0.1:8102 | - | - | - | - | - |



### 来源 `runs/d1-naive/summary.md`


#### d1-naive

负载共 180 秒；时间都是负载开始后的秒数。

##### 缺口（出错，或 p99 > 200 ms 的秒）

| 起 | 止 | 秒数 | 发出 | 错误 | 慢（成功但超过阈值） |
|---|---|---|---|---|---|
| 30 | 33 | 3 | 513 | 159 | 0 |
| 35 | 97 | 62 | 10443 | 9312 | 512 |

缺口共 65 秒；第一段从第 30 秒到第 33 秒。
全程发出 30509 个请求，错误 9471 个（31.04%），成功但超过阈值 512 个（1.68%）。

##### 实例

实例·分钟（从创建算起，只计负载期间）：9.0；同时存在的实例最多 3 个。

| 实例 | 版本 | 创建 | 启动 | 就绪 | 结束 | 拉镜像 s | 启动到就绪 s | 创建到就绪 s | 重启 |
|---|---|---|---|---|---|---|---|---|---|
| 127.0.0.1:8101 | v1 | -349.8 | -328.8 | -265.8 | 30.4 | 21.0 | 63.0 | 84.0 | 0 |
| 127.0.0.1:8102 | v1 | -349.8 | -328.8 | -265.8 | 35.4 | 21.0 | 63.0 | 84.0 | 0 |
| 127.0.0.1:8103 | v1 | -349.8 | -328.8 | -265.8 | 40.5 | 21.1 | 63.0 | 84.0 | 0 |
| 127.0.0.1:8101 | v2 | 30.4 | 30.4 | 93.2 | - | 0.0 | 62.8 | 62.8 | 0 |
| 127.0.0.1:8102 | v2 | 35.4 | 35.4 | 98.2 | - | 0.0 | 62.8 | 62.8 | 0 |
| 127.0.0.1:8103 | v2 | 40.5 | 40.5 | 103.2 | - | 0.0 | 62.7 | 62.7 | 0 |

##### 注入

| 时刻 | 注入 | 对象 | lbd 判定 | 判定用时 s | 恢复 | 恢复用时 s | 注入到判定之间的错误 |
|---|---|---|---|---|---|---|---|
| 30.4 | mark | naive-rollout | - | - | - | - | - |



### 来源 `runs/d1-graceful/summary.md`


#### d1-graceful

负载共 420 秒；时间都是负载开始后的秒数。

##### 缺口（出错，或 p99 > 200 ms 的秒）

没有缺口。
全程发出 70726 个请求，错误 0 个（0.00%），成功但超过阈值 0 个（0.00%）。

##### 实例

实例·分钟（从创建算起，只计负载期间）：25.3；同时存在的实例最多 4 个。

| 实例 | 版本 | 创建 | 启动 | 就绪 | 结束 | 拉镜像 s | 启动到就绪 s | 创建到就绪 s | 重启 |
|---|---|---|---|---|---|---|---|---|---|
| 127.0.0.1:8101 | v2 | -151.6 | -151.6 | -88.8 | 116.5 | 0.0 | 62.8 | 62.8 | 0 |
| 127.0.0.1:8102 | v2 | -146.6 | -146.6 | -83.8 | 202.8 | 0.0 | 62.8 | 62.8 | 0 |
| 127.0.0.1:8103 | v2 | -141.5 | -141.5 | -78.8 | 288.4 | 0.0 | 62.7 | 62.7 | 0 |
| 127.0.0.1:8104 | v3 | 30.4 | 51.2 | 114.2 | - | 20.8 | 63.0 | 83.8 | 0 |
| 127.0.0.1:8101 | v3 | 116.5 | 137.2 | 200.2 | - | 20.7 | 63.0 | 83.7 | 0 |
| 127.0.0.1:8102 | v3 | 202.8 | 223.2 | 286.2 | - | 20.4 | 63.0 | 83.4 | 0 |

##### 注入

| 时刻 | 注入 | 对象 | lbd 判定 | 判定用时 s | 恢复 | 恢复用时 s | 注入到判定之间的错误 |
|---|---|---|---|---|---|---|---|
| 30.4 | mark | graceful-rollout | - | - | - | - | - |



### 来源 `runs/d2-heal/summary.md`


#### d2-heal

负载共 480 秒；时间都是负载开始后的秒数。

##### 缺口（出错，或 p99 > 200 ms 的秒）

| 起 | 止 | 秒数 | 发出 | 错误 | 慢（成功但超过阈值） |
|---|---|---|---|---|---|
| 63 | 77 | 14 | 2363 | 2298 | 0 |
| 139 | 153 | 14 | 2442 | 2398 | 0 |
| 216 | 230 | 14 | 2336 | 2268 | 0 |
| 293 | 307 | 14 | 2417 | 2345 | 0 |
| 370 | 384 | 14 | 2357 | 2239 | 0 |
| 446 | 460 | 14 | 2322 | 2150 | 0 |

缺口共 84 秒；第一段从第 63 秒到第 77 秒。
全程发出 80799 个请求，错误 13698 个（16.95%），成功但超过阈值 0 个（0.00%）。

##### 实例

实例·分钟（从创建算起，只计负载期间）：24.0；同时存在的实例最多 3 个。

| 实例 | 版本 | 创建 | 启动 | 就绪 | 结束 | 拉镜像 s | 启动到就绪 s | 创建到就绪 s | 重启 |
|---|---|---|---|---|---|---|---|---|---|
| 127.0.0.1:8104 | v3 | -445.6 | -424.8 | -361.8 | -53.6 | 20.8 | 63.0 | 83.8 | 0 |
| 127.0.0.1:8101 | v3 | -359.5 | -338.8 | -275.8 | -53.6 | 20.7 | 63.0 | 83.7 | 0 |
| 127.0.0.1:8102 | v3 | -273.2 | -252.8 | -189.8 | -53.6 | 20.4 | 63.0 | 83.4 | 0 |
| 127.0.0.1:8101 | v1 | -53.5 | -32.5 | -19.5 | - | 21.0 | 13.0 | 34.0 | 6 |
| 127.0.0.1:8102 | v1 | -53.5 | -32.5 | -19.5 | - | 21.0 | 13.0 | 34.0 | 6 |
| 127.0.0.1:8103 | v1 | -53.5 | -32.5 | -19.5 | - | 21.0 | 13.0 | 34.0 | 6 |


