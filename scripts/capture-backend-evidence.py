#!/usr/bin/env python3
import csv,json,math,pathlib,urllib.parse,urllib.request
root=pathlib.Path(__file__).resolve().parents[1]
for name in ['c3-slow','c3-outlier']:
    directory=root/'runs'/name
    if (directory/'backend-evidence.json').exists():
        print(name,'existing backend evidence preserved')
        continue
    with (directory/'steps.csv').open() as f:
        row=next(csv.DictReader(f))
    at=float(row['start_unix'])+150
    with (directory/'marks.csv').open() as f:
        marks=[r for r in csv.DictReader(f) if float(row['start_unix'])*1000<=float(r['unix_ms'])<=float(row['end_unix'])*1000]
    slow=next(float(r['unix_ms'])/1000 for r in marks if r['action']=='slow')
    restored=next(float(r['unix_ms'])/1000 for r in marks if r['action']=='restore')
    health_window=math.ceil(restored-slow)
    queries={
      'backend_p99_ms':'1000 * histogram_quantile(0.99, sum by (backend, le) (rate(lb_request_duration_seconds_bucket{job="lbd"}[30s])))',
      'health_min_during_slow':f'min_over_time(lb_backend_up{{job="lbd"}}[{health_window}s])',
      'eligible':'lb_backend_eligible{job="lbd"}'
    }
    data={'time_unix':at,'relative_seconds':150,'queries':{}}
    for key,query in queries.items():
        query_at=restored if key=='health_min_during_slow' else at
        path='http://127.0.0.1:19090/api/v1/query?'+urllib.parse.urlencode({'query':query,'time':query_at})
        with urllib.request.urlopen(path,timeout=10) as r: answer=json.load(r)
        assert answer['status']=='success',answer
        data['queries'][key]={'query':query,'time_unix':query_at,'response':answer}
    (directory/'backend-evidence.json').write_text(json.dumps(data,indent=2))
    print(name,'backend evidence captured')
