"""Track callout anchors on the bag footage (optical flow, median of features around each anchor).
usage: python3 track_beg.py SRCDIR OUT.json      SRCDIR holds A.mp4 (IMG_6364) and B.mp4 (IMG_6365), upright 1080x1920."""
import json, sys, cv2, numpy as np
SRC, OUT = sys.argv[1:3]
# clip: (ref time, {anchor: (x, y)})  coordinates in the upright 1080x1920 source
ANCH = {
    "A": (4.0, {"zip1": (400, 1062), "zip2": (290, 1150), "zip3": (248, 1040), "body": (520, 1000)}),
    "B": (0.3, {"quilt": (500, 860), "side": (845, 1160), "logo": (490, 1522), "body": (500, 1050)}),
}
def frames(path):
    cap = cv2.VideoCapture(path); out = []
    while True:
        ok, f = cap.read()
        if not ok: break
        out.append(cv2.cvtColor(f, cv2.COLOR_BGR2GRAY))
    return out
def run(gray, i0, pt, step):
    x, y = pt; path = {i0: (x, y)}; i = i0
    def seed(g, x, y):
        m = np.zeros_like(g); cv2.circle(m, (int(x), int(y)), 70, 255, -1)
        p = cv2.goodFeaturesToTrack(g, 40, 0.01, 6, mask=m)
        return p if p is not None else np.array([[[x, y]]], np.float32)
    p0 = seed(gray[i], x, y)
    while 0 <= i + step < len(gray):
        p1, st, _ = cv2.calcOpticalFlowPyrLK(gray[i], gray[i + step], p0, None, winSize=(31, 31), maxLevel=4)
        good = st.ravel() == 1
        if good.sum() >= 3:
            d = np.median((p1 - p0)[good].reshape(-1, 2), axis=0); x, y = x + d[0], y + d[1]
        i += step; path[i] = (float(x), float(y))
        p0 = p1[good].reshape(-1, 1, 2) if good.sum() >= 12 else seed(gray[i], x, y)
    return path
res = {}
for clip, (t0, pts) in ANCH.items():
    g = frames(f"{SRC}/{clip}.mp4"); i0 = int(round(t0 * 30)); res[clip] = {}
    for name, pt in pts.items():
        a = run(g, i0, pt, 1); b = run(g, i0, pt, -1); a.update(b)
        res[clip][name] = [[round(a[i][0], 1), round(a[i][1], 1)] for i in range(len(g))]
    print(clip, len(g), {k: (v[0], v[-1]) for k, v in res[clip].items()})
json.dump(res, open(OUT, "w"))
