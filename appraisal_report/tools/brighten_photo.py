# 야간·어두운 현장사진 밝기 보정 (노이즈 감소, 색 보정, 국소 대비, 노출 보정, 1600px 축소)
#   python3 tools/brighten_photo.py <원본.jpg> <결과.jpg>   (opencv-python-headless 필요)
import cv2, numpy as np, sys
src, dst = sys.argv[1], sys.argv[2]
img = cv2.imread(src)
img = cv2.fastNlMeansDenoisingColored(img, None, 3, 3, 7, 21)
f = img.astype(np.float32)
# gray-world white balance (remove orange/sodium cast), partial
m = f.reshape(-1,3).mean(0); g = m.mean()
f = f * (0.6 + 0.4 * g / m)
f = np.clip(f,0,255).astype(np.uint8)
# local contrast on luminance
lab = cv2.cvtColor(f, cv2.COLOR_BGR2LAB); L,a,b = cv2.split(lab)
L = cv2.createCLAHE(clipLimit=1.3, tileGridSize=(4,4)).apply(L)
# lift exposure with gamma toward mean ~ 140
mean = L.mean()/255.0
gamma = np.log(0.50)/np.log(max(mean,0.05))
lut = np.array([((i/255.0)**gamma)*255 for i in range(256)]).clip(0,255).astype(np.uint8)
L = cv2.LUT(L, lut)
# slightly desaturate color noise
a = cv2.addWeighted(a,0.85,np.full_like(a,128),0.15,0); b = cv2.addWeighted(b,0.85,np.full_like(b,128),0.15,0)
out = cv2.cvtColor(cv2.merge([L,a,b]), cv2.COLOR_LAB2BGR)
h,w = out.shape[:2]; s = 1600/max(h,w)
if s<1: out = cv2.resize(out,(int(w*s),int(h*s)),interpolation=cv2.INTER_AREA)
cv2.imwrite(dst, out, [cv2.IMWRITE_JPEG_QUALITY, 88])
