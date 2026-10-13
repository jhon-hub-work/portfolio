"""comp.py <prefix> [out_graded.jpg] : <prefix>_B.png (books, hand hidden) + <prefix>_H.png (hand RGBA)  ->  <prefix>_C.png (16-bit, ungraded) + graded jpg"""
import sys, os, cv2, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, '..'))
import grade_v2 as G
pre = sys.argv[1]
B = cv2.imread(pre + '_B.png', cv2.IMREAD_UNCHANGED)[..., :3].astype(np.float32) / 65535.0
Hh = cv2.imread(pre + '_H.png', cv2.IMREAD_UNCHANGED).astype(np.float32) / 65535.0
a = Hh[..., 3:4]; rgb = Hh[..., :3]
C = B
if os.path.exists(pre + '_S.png'):      # sleeve layer (sharper) goes under the hand layer
    S = cv2.imread(pre + '_S.png', cv2.IMREAD_UNCHANGED).astype(np.float32) / 65535.0
    C = S[..., :3] * S[..., 3:4] + C * (1 - S[..., 3:4])
C = rgb * a + C * (1 - a)
cv2.imwrite(pre + '_C.png', (np.clip(C, 0, 1) * 65535 + 0.5).astype(np.uint16))
if len(sys.argv) > 2:
    x = G.grade(C[..., ::-1].copy(), 1)
    G.save_jpg(x, sys.argv[2])
    print('graded ->', sys.argv[2])
