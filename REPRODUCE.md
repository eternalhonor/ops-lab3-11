# 第11组：现场复核与复现

原始实验在同一台华为云ECS上运行。只做必做任务；不要释放主机或删除bin/、tools/、runs/。LAB3.md中的结论以本次数据和条件为限。

兼容性修正：本机systemd默认向整个服务发信号时会在辅助进程阶段返回EINVAL。每个实例只有一个Go主进程，故`inject.sh`的SIGKILL、SIGSTOP、SIGCONT明确使用`--kill-whom=main`；没有改动课程Go程序、到达过程或汇总算法。首次中断的C1保存在`runs/c1-stop-failed/`，正式C1已从新实例池重跑。

## 检查原始数据

```bash
cd /root/lab3
export PATH=/usr/local/go/bin:$PATH
export PROM=http://127.0.0.1:19090
export GEN_CPUS=0
make build test
sha256sum -c MEASUREMENTS.sha256
```

清单检验的是采集完成后保存的文件是否仍保持一致，不能独自证明实验真实性；需配合原始时间戳、指标、事件以及现场复跑。不要修改原始CSV来使结果符合预期。

## 最短的配额现场复跑

root终端、仓库根目录执行，约20秒，不需要开放任何业务端口：

```bash
for n in 1 2; do
  systemd-run --quiet --scope -p CPUQuota=50% bin/enrolld -burn "$n" -for 10s
done
```

比较每线程每周期被停时间与50/75 ms算术值，以及runs/a1-burn/中的实测；CPU邻居干扰与采样边界会产生差异。

## 检查独立的Lab3监控

```bash
systemctl status lab3-prometheus lab3-node-exporter --no-pager
curl -fsS http://127.0.0.1:19090/api/v1/targets
```

enrolld和instances在实验停止后down是正常的；复跑对应服务后才应恢复。全部服务仅监听回环地址。

## 复跑其他必做项

每次实验的准确lbd/scaler参数、到达曲线、运行命令都在对应runs目录的meta.txt。按同样参数启动，等后端健康后，给新一轮选择新的目录名，避免覆盖原始实验：

```bash
scripts/run3.sh review-new-name -url http://127.0.0.1:8080/api/courses/1 -plan '34@120s,34~340@30s,340@300s,340~34@60s,34@120s'
```

先确认旧scaler已优雅停止，再启动新的scaler；不要同时运行两个scaler。B/C/D实例固定核1、每实例25%CPU，控制和压测用核0。复跑C需按记录的相对时刻在另一终端调用本仓库scripts/inject.sh；注入前先核对实例实际端口，补建进程可能复用端口。

A2正式对照是a2-q100与a2-q50，使用同一95请求/秒。A3初次192M估计失败，a3-calibrate20用于重新校准，a3-limit-retest为352M复测；目标为20请求/秒，30请求/秒仍可OOM。200M、report-max=10的方案返回部分503，是有界并发的成本。

结束复跑后，对自己启动的scaler、lbd按Ctrl-C优雅停止。保留监控TSDB和主机以便现场检查；成绩确认后再按课程清理流程处理。

## 从停止状态亲自验证一次故障注入

下面使用原课程程序，约6分钟；先完成上面的构建和监控检查，确认没有另一轮实验在运行。打开同一台ECS的四个终端，各自先执行`cd /root/lab3`。

终端A启动负载均衡，保持运行：

```bash
taskset -c 0 bin/lbd
```

终端B启动3实例，保持运行；首次就绪约需84秒：

```bash
taskset -c 0 bin/scaler -prom http://127.0.0.1:19090 -cpus 1 -mode fixed -replicas 3
```

终端C先检查，等8101、8102、8103三个后端都显示`up:true`再加压：

```bash
curl -fsS http://127.0.0.1:8090/backends
scripts/run3.sh "review-c1-$(date +%Y%m%d-%H%M%S)" -url http://127.0.0.1:8080/api/courses/1 -plan '168@240s'
```

终端D从终端C开始加压时计时，约第60秒停止8102、约第160秒暂停8103：

```bash
sleep 60
scripts/inject.sh kill 8102
sleep 100
scripts/inject.sh pause 8103 20
```

最后查看新建`runs/review-c1-…/summary.md`，应能看到注入、判定、补建以及缺口记录。先前的正式目录`runs/c1-stop/`保持原样；复跑结果允许有合理的云主机波动。结束后在终端B、A依次按Ctrl-C。
