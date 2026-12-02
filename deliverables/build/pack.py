import os, sys, zipfile
src, out = sys.argv[1], sys.argv[2]
files = []
for root, _, names in os.walk(src):
    for n in names:
        full = os.path.join(root, n); files.append((os.path.relpath(full, src).replace(os.sep, "/"), full))
files.sort(key=lambda x: (x[0] != "[Content_Types].xml", x[0]))
with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
    for arc, full in files: z.write(full, arc)
print(out, len(files), "parts")
