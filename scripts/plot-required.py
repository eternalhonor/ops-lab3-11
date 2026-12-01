#!/usr/bin/env python3
"""Render figures from unchanged course CSVs; requires matplotlib."""
import csv, pathlib, sys, math
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
root=pathlib.Path(sys.argv[1]) if len(sys.argv)>1 else pathlib.Path(__file__).resolve().parents[1]
dest=pathlib.Path(sys.argv[2]) if len(sys.argv)>2 else root/'figures'
dest.mkdir(exist_ok=True,parents=True)
def rows(name,file):
    with (root/'runs'/name/file).open(encoding='utf-8') as f:return list(csv.DictReader(f))
def num(s):
    try:return float(s)
    except (ValueError,TypeError):return float('nan')
def timeline(name):
    r=rows(name,'timeline.csv')
    return r,[int(x['sec']) for x in r]
plt.rcParams.update({'font.size':9,'axes.spines.top':False,'axes.spines.right':False})
names=['b1-fixed','b2-cpu','b2-qps','b3-sched']
fig,axes=plt.subplots(4,3,figsize=(14,10),sharex=True,layout='constrained')
for i,name in enumerate(names):
    rs,ts=timeline(name)
    start=int(rs[0]['unix'])*1000
    axes[i,0].plot(ts,[num(x['p99_ms']) if int(x['ok']) else math.nan for x in rs],color='#2251c9',lw=1)
    axes[i,0].axhline(200,color='#bb3333',ls='--',lw=.8,label='SLO 200 ms')
    axes[i,0].set_yscale('symlog',linthresh=10)
    axes[i,0].set_ylim(bottom=0)
    axes[i,0].set_ylabel(name+'\np99 (ms)')
    axes[i,1].plot(ts,[int(x['errors']) for x in rs],color='#bd402f',lw=1)
    axes[i,1].set_ylabel('Errors / second')
    axes[i,1].set_ylim(bottom=0)
    if not any(int(x['errors']) for x in rs):
        axes[i,1].set_ylim(0,1)
        axes[i,1].text(.5,.5,'No errors',transform=axes[i,1].transAxes,ha='center',color='#666')
    ev=rows(name,'lbd-events.csv')
    ev.sort(key=lambda x: int(x['unix_ms']))
    alive=set();counts=[];j=0
    for sec in ts:
        while j<len(ev) and int(ev[j]['unix_ms'])<=start+sec*1000:
            e=ev[j];key=e['backend']
            if e['event']=='up' or (e['event']=='added' and 'init=up' in e['detail']):alive.add(key)
            elif e['event'] in ('down','removed','draining','added'):alive.discard(key)
            j+=1
        counts.append(len(alive))
    axes[i,2].step(ts,counts,where='post',color='#19845b',lw=1.2)
    axes[i,2].set_ylabel('Healthy backends')
    axes[i,2].set_ylim(-.2,4.5); axes[i,2].set_yticks(range(5))
    for ax in axes[i]:
        ax.axvspan(120,150,color='#aaa',alpha=.12)
        ax.grid(alpha=.18);ax.set_xlim(0,630)
for ax in axes[-1]:ax.set_xlabel('Seconds since load start')
axes[0,0].legend(loc='upper left',fontsize=8)
fig.suptitle('Lab 3 / Group 11 — measured scaling timelines\nGray band: demand ramp; p99 includes successful requests only; source: runs/*/timeline.csv and lbd-events.csv')
fig.savefig(dest/'scaling.png',dpi=150);plt.close(fig)
names=['d1-naive','d1-graceful','d2-heal']
fig,axes=plt.subplots(3,2,figsize=(12,8),layout='constrained')
for i,name in enumerate(names):
    rs,ts=timeline(name);start=int(rs[0]['unix'])*1000
    axes[i,0].plot(ts,[num(x['p99_ms']) if int(x['ok']) else math.nan for x in rs],color='#2251c9',lw=1)
    axes[i,0].axhline(200,color='#bb3333',ls='--',lw=.8)
    axes[i,0].set_yscale('symlog',linthresh=10)
    axes[i,0].set_ylim(bottom=0)
    axes[i,0].set_ylabel(name+'\np99 (ms)')
    axes[i,1].plot(ts,[int(x['errors']) for x in rs],color='#bd402f',lw=1)
    axes[i,1].set_ylabel('Errors / second')
    axes[i,1].set_ylim(bottom=0)
    if not any(int(x['errors']) for x in rs):
        axes[i,1].set_ylim(0,1)
        axes[i,1].text(.5,.5,'No errors',transform=axes[i,1].transAxes,ha='center',color='#666')
    ports={}
    for e in rows(name,'instances.csv'):
        at=(int(e['unix_ms'])-start)/1000
        if e['event']!='restarted' or not 0<=at<=max(ts):continue
        key=e['instance']
        ports.setdefault(key,len(ports))
        for ax in axes[i]:ax.axvline(at,color=plt.cm.Set2(ports[key]%8),alpha=.6,lw=.7)
    for ax in axes[i]:
        ax.grid(alpha=.18);ax.set_xlim(0,max(ts)+1);ax.set_xlabel('Seconds since load start')
fig.suptitle('Lab 3 / Group 11 — rollout and healing\nVertical lines in healing panel: observed systemd restarts (colors distinguish instances)')
fig.savefig(dest/'rollout-healing.png',dpi=150);plt.close(fig)
print('Plots generated from original CSVs')
