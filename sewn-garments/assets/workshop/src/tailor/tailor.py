# 打版：原画比例 × 身体尺寸 → 版型参数。tailor.py 原画尺寸.json 量身.json 款 [sp_x] → 打印 key=val
import json,sys,math
c=json.load(open(sys.argv[1]))[sys.argv[3]]; b=json.load(open(sys.argv[2])); sp=float(sys.argv[4]) if len(sys.argv)>4 else .19; k=float(sys.argv[5]) if len(sys.argv)>5 else 1.
o={}; hip=b["臀"]["宽"]; w=b["腰"]["宽"]+.012; d=b["腰"]["厚"]+.012      # 身材已经改成人台比例（fit_body.py），不用再单圈垫腰
o["pad_w"]=w; o["pad_d"]=d; L=b["腰到脚底"]
if "裙长_比腰到脚底" in c:
    drop=c["裙长_比腰到脚底"]*L; s=c["裙侧斜率"]; W=w+.02; hem=W+2*s*drop
    o["sash"]=c["腰带高_比腰宽"]*W; o["skirt_len"]=drop*math.hypot(1,s)*1.03; o["flare"]=math.degrees(math.atan(s))*k
    if "裙门上宽_比腰宽" in c: o["panel_top"]=2*math.degrees(math.asin(c["裙门上宽_比腰宽"])); o["panel_deg"]=2*math.degrees(math.asin(min(.8,c["裙门下宽_比腰宽"]*W/hem)))
    print("目标 腰宽 %.3f 裙长 %.3f 下摆 %.3f"%(W,drop,hem),file=sys.stderr)
else: o["sash"]=c["裤腰高_比腰宽"]*(w+.02)
o["sleeve_len"]=c["袖长_比臂长"]*b["臂长"]-(sp-b["肩关节x"])
if "袖口宽_比臂长" in c: o["cuff_w"]=max(1.3*c["袖口宽_比臂长"]*b["臂长"],float(sys.argv[6]) if len(sys.argv)>6 else .19)
print(" ".join(f"{k}={v:.4f}" for k,v in o.items()))
