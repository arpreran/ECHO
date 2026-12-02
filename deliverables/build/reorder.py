import re
p = "unpacked/ppt/presentation.xml"; s = open(p, encoding="utf-8").read()
order = ["rId2", "rId13", "rId14", "rId8", "rId10", "rId9", "rId11", "rId12", "rId7", "rId6", "rId4", "rId28"]
ids = dict(re.findall(r'<p:sldId id="(\d+)" r:id="(rId\d+)"/>', s)[i][::-1] for i in range(13))
new = "<p:sldIdLst>" + "".join(f'<p:sldId id="{ids[r]}" r:id="{r}"/>' for r in order) + "</p:sldIdLst>"
s = re.sub(r"<p:sldIdLst>.*?</p:sldIdLst>", new, s, flags=re.S)
open(p, "w", encoding="utf-8").write(s); print(new)
