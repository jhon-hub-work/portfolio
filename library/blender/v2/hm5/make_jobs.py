"""make_jobs.py : build prev/next pose files (linear extrapolation of the fit-to-fit velocity) + hm5/jobs.json for v2_reach_hm5.py"""
import json, os, sys
B = 'D:/Work/Claude/portfolio/library/blender/v2/'
FIN = {'i1x','i1z','i2','i3','m1','m2','m3','r1','r2','r3','p1','p2','p3','t1x','t1z','t2','t3','m1z','r1z','p1z'}
P = {fr: json.load(open(B + 'hand_track/fit_%02d_L_hm5.json' % fr)) for fr in (5, 14, 28)}
def shifted(fr, other, n, sgn):
    a, b = P[fr]['p'], P[other]['p']
    q = {}
    for k, v in a.items():
        d = (b[k] - v) / n * (1 if other > fr else -1)      # per-frame velocity in forward time
        q[k] = v + sgn * d * (0.5 if k in FIN else 1.0)
        if k in FIN: q[k] = max(-10.0, min(95.0, q[k]))
    return q
CFG = {5:  dict(other=14, n=9,  shutter=0.45, fstop=1.4, focus=1.6, sfstop=1.8, sfocus=1.25),
       14: dict(other=28, n=14, shutter=0.45, fstop=1.8, focus=1.0, sfstop=1.8, sfocus=0.88),
       28: dict(other=14, n=14, shutter=0.40, fstop=1.8, focus=0.95, sfstop=1.8, sfocus=0.88)}
jobs = []
for fr, c in CFG.items():
    prev = shifted(fr, c['other'], c['n'], -1); nxt = shifted(fr, c['other'], c['n'], +1)
    json.dump({'p': prev}, open(B + 'hm5/p%02d_prev.json' % fr, 'w'), indent=1)
    json.dump({'p': nxt}, open(B + 'hm5/p%02d_next.json' % fr, 'w'), indent=1)
    jobs.append(dict(name='f%02d' % fr, cur=B + 'hand_track/fit_%02d_L_hm5.json' % fr, prev=B + 'hm5/p%02d_prev.json' % fr, next=B + 'hm5/p%02d_next.json' % fr,
                     shutter=c['shutter'], fstop=c['fstop'], focus=c['focus'], sfstop=c['sfstop'], sfocus=c['sfocus'], out=B + 'hm5/s%02d' % fr))
json.dump(jobs, open(B + 'hm5/jobs.json', 'w'), indent=1)
print('jobs', len(jobs))
