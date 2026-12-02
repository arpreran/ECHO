import sys, glob
from PIL import Image, ImageDraw
files = sorted(glob.glob(sys.argv[1] + "/slide-*.png")); cols = int(sys.argv[3]) if len(sys.argv) > 3 else 3
ims = [Image.open(f) for f in files]; w, h = 600, int(600 * ims[0].height / ims[0].width)
rows = (len(ims) + cols - 1) // cols
sheet = Image.new("RGB", (cols * (w + 10) + 10, rows * (h + 30) + 10), "white"); d = ImageDraw.Draw(sheet)
for i, im in enumerate(ims):
    x, y = 10 + (i % cols) * (w + 10), 10 + (i // cols) * (h + 30)
    sheet.paste(im.resize((w, h)), (x, y + 20)); d.text((x, y + 2), files[i].split("\\")[-1].split("/")[-1], fill="black")
sheet.save(sys.argv[2]); print(sys.argv[2])
