# 품종 아이콘 만들기: assets/fruits/<품목>.png 색을 품종 실제 색에 맞게 바꿔 assets/fruits/v/ 에 저장 (저장소 맨 위에서 실행)
import colorsys, json
from PIL import Image, ImageDraw
LEAF={"apple":(60,170),"pear":(70,170),"grape":(55,170),"peach":(57,170),"mandarin":(55,170),"sweetpers":(60,170)}
# slug: (keywords, target_hue or None(keep), spread, sat, val)
V={
 "apple":{"fuji":(["후지","부사"],352,.8,.95,1.0),"hongro":(["홍로"],356,.5,1.1,.97),"tsugaru":(["쓰가루","아오리"],72,.35,.72,1.12),
          "shinano":(["시나노골드","골드"],48,.3,.85,1.12),"gamhong":(["감홍"],336,.6,1.0,.68)},
 "pear":{"singo":(["신고"],None,1,1,1),"wonhwang":(["원황"],42,.6,.8,1.1),"hwasan":(["화산"],22,.8,1.0,.9),"chuhwang":(["추황"],17,.6,1.05,.75)},
 "grape":{"shine":(["샤인","머스캣","마스캇"],78,.25,.78,1.18),"campbell":(["캠벨"],272,.5,.9,.52),"kyoho":(["거봉"],287,.6,.95,.8),
          "mba":(["MBA","베일리"],245,.5,.85,.6),"delaware":(["델라웨어"],335,.5,.75,.95)},
 "peach":{"baekdo":(["백도"],None,1,.42,1.1),"hwangdo":(["황도"],40,.3,1.0,1.06),"cheondo":(["천도"],355,.3,1.1,.82),"daeguk":(["대극천"],None,1,1.05,1)},
 "mandarin":{"noji":(["노지","온주"],None,1,1,1),"house":(["하우스"],30,.6,1.1,1.06),"hallabong":(["한라봉"],22,.6,1.15,.93),
             "redhyang":(["레드향"],8,.5,1.15,.9),"cheonhye":(["천혜향"],40,.5,1.0,1.08),"hwanggeum":(["황금향"],34,.5,1.05,1.05)},
 "sweetpers":{"buyu":(["부유"],18,.6,1,1),"charang":(["차랑"],27,.6,.95,1.05),"taechu":(["태추"],34,.5,.85,1.08),"seochon":(["서촌"],42,.5,.85,1.05)},
}
def cd(a,b): return (a-b+180)%360-180
def inleaf(h,f): lo,hi=LEAF[f]; return lo<=h<=hi
out={}
for f,vs in V.items():
    base=Image.open(f"assets/fruits/{f}.png").convert("RGBA");px=list(base.getdata())
    # circular mean body hue
    import math
    sx=sy=0
    for r,g,b,a in px:
        if a<128:continue
        h,s,v=colorsys.rgb_to_hsv(r/255,g/255,b/255);H=h*360
        if s>.2 and not inleaf(H,f): sx+=math.cos(math.radians(H))*s;sy+=math.sin(math.radians(H))*s
    mh=math.degrees(math.atan2(sy,sx))%360
    for slug,(kw,th,spread,sm,vm) in vs.items():
        new=[]
        for r,g,b,a in px:
            h,s,v=colorsys.rgb_to_hsv(r/255,g/255,b/255);H=h*360
            if a==0 or s<.12 or inleaf(H,f): new.append((r,g,b,a));continue
            if th is not None: H=(th+cd(H,mh)*spread)%360
            s=min(1,s*sm);v=min(1,v*vm)
            R,G,B=colorsys.hsv_to_rgb(H/360,s,v);new.append((round(R*255),round(G*255),round(B*255),a))
        im=Image.new("RGBA",base.size);im.putdata(new);im.save(f"assets/fruits/v/{f}-{slug}.png",optimize=True)
        out.setdefault(f,[]).append([slug,kw])
json.dump(out,open("assets/fruits/v/variety_icons.json","w"),ensure_ascii=False)
# contact sheet
rows=[(f,[f"assets/fruits/{f}.png"]+[f"assets/fruits/v/{f}-{s}.png" for s in V[f]]) for f in V]
W=max(len(r[1]) for r in rows)*120;sheet=Image.new("RGB",(W,len(rows)*120),"white")
for y,(f,ps) in enumerate(rows):
    for x,p in enumerate(ps):
        im=Image.open(p).convert("RGBA").resize((110,110));sheet.paste(im,(x*120+5,y*120+5),im)
sheet.save("assets/fruits/v/_sheet.png") if False else None
print(json.dumps(out,ensure_ascii=False))
