import re
p = "up/ppt/presentation.xml"; s = open(p, encoding="utf-8").read()
order = ["rId2","rId3","rId4","rId5","rId6","rId7","rId9","rId8","rId23","rId24","rId25","rId26","rId27","rId10","rId28","rId11","rId12","rId13","rId29","rId30","rId31"]
ids = {r: i for i, r in re.findall(r'<p:sldId id="(\d+)" r:id="(rId\d+)"/>', s)}
assert set(ids) == set(order), (set(ids) ^ set(order))
new = "<p:sldIdLst>" + "".join(f'<p:sldId id="{ids[r]}" r:id="{r}"/>' for r in order) + "</p:sldIdLst>"
s = re.sub(r"<p:sldIdLst>.*?</p:sldIdLst>", new, s, flags=re.S)
open(p, "w", encoding="utf-8").write(s); print("reordered", len(order))
