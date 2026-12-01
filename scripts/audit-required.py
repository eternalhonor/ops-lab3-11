#!/usr/bin/env python3
import csv, hashlib, json, pathlib, re
root=pathlib.Path(__file__).resolve().parents[1]
runs=root/'runs'
result=[]
report=(root/'LAB3.md').read_text()
assert '<填写>' not in report and '<粘贴>' not in report
assert not re.search(r'(?m)^\|[^\n]*\n\n+\|',report),'Blank lines must not split Markdown tables'
for name in re.findall(r'\]\((figures/[^)]+)\)',report):assert (root/name).is_file(),name
analysis_lengths={}
for i in range(1,5):
    section=report.split('### 问题'+str(i)+'：',1)[1].split('\n### ',1)[0].split('\n## ',1)[0]
    count=len(re.findall('[\u4e00-\u9fff]',section))
    assert 300<=count<=600,(i,count)
    analysis_lengths[str(i)]=count
alert=json.loads((runs/'d2-heal/restart-alert.json').read_text())
assert sum(float(x['value'][1]) for x in alert['result'])>0,'D2 restart query must be nonzero'
for d in sorted(runs.iterdir()):
    if d.is_dir() and d.name.endswith('-failed'):
        assert (d/'failure-state.json').exists()
        result.append({'run':d.name,'status':'aborted attempt preserved; excluded from completed-run accounting'})
        continue
    if not (d/'steps.csv').exists(): continue
    with (d/'steps.csv').open() as f: rows=list(csv.DictReader(f))
    total=next(r for r in rows if r['step']=='all')
    stages=[r for r in rows if r['step']!='all']
    for key in ['sent','ok','http_err','timeout','net_err','dropped']:
        assert sum(int(r[key]) for r in stages)==int(total[key]),(d.name,key)
    for r in rows:
        assert int(r['sent'])==sum(int(r[k]) for k in ['ok','http_err','timeout','net_err']),(d.name,r['step'])
    if d.name in ['b1-fixed','b2-cpu','b2-qps','b3-sched']:
        assert int(total['end_unix'])-int(total['start_unix'])==630
    if (d/'timeline.csv').exists():
        for name in ['summary.md','lbd-events.csv','instances.csv','decisions.csv','marks.csv','meta.txt']:
            # No injection before C; marks may legitimately not exist for B.
            if name=='marks.csv' and d.name.startswith('b'): continue
            assert (d/name).exists(),(d.name,name)
        text=(d/'summary.md').read_text()
        m=re.search(r'全程发出 (\d+) 个请求，错误 (\d+) 个',text)
        assert m and int(m[1])==int(total['sent']),d.name
        assert int(m[2])==sum(int(total[k]) for k in ['http_err','timeout','net_err']),d.name
    result.append({'run':d.name,'sent':int(total['sent']),
                   'errors':sum(int(total[k]) for k in ['http_err','timeout','net_err']),
                   'warnings':sum(bool(r['warn']) for r in stages)})
for p in [root/'LAB3.md',*runs.rglob('*')]:
    if not p.is_file(): continue
    b=p.read_bytes()
    # Known sensitive values are never embedded in this script or report.
    assert b'PRIVATE KEY-----' not in b and b'ghp_' not in b and b'github_pat_' not in b,p
    ipv4=re.findall(rb'(?<![\d.])(?:\d{1,3}\.){3}\d{1,3}(?![\d.])',b)
    for ip in ipv4:
        assert ip in [b'127.0.0.1',b'0.0.0.0'],(p,str(ip))
for line in (root/'MEASUREMENTS.sha256').read_text().splitlines():
    digest,name=line.split('  ',1)
    assert hashlib.sha256((root/name).read_bytes()).hexdigest()==digest,name
(root/'DATA-AUDIT.json').write_text(json.dumps({'checks':'passed','analysis_chinese_characters':analysis_lengths,'runs':result},indent=2))
print('PASS:',sum('sent' in r for r in result),'completed runs;',sum('status' in r for r in result),'aborted attempts preserved; phase totals, client accounting, summaries, 630-second plans, analysis lengths, source checksums and public-IP/key scan')
