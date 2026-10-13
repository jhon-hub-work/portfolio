import json, sys
sys.path.insert(0, '.')
import refdata as R
t={str(f):dict(tips=R.TIPS[f] if isinstance(R.TIPS[f],list) else list(R.TIPS[f].values()), sleeve_polygon=R.SLEEVE[f], skin_mask='skin_%02d.png'%f) for f in (5,14,28)}
t['14']['wrist_cuff_end_centre']=[219,238]; t['28']['wrist_cuff_end_centre']=[241.5,186.5]
t['_note']='3 key frames only (f05,f14,f28). Skin masks = GrabCut of hand-drawn rough polygons (rough.json). Left hand. Full 30-frame tracking is stage B.'
json.dump(t,open('track.json','w'),indent=1)
