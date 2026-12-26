import sys,json,struct
for p in sys.argv[1:]:
    b=open(p,"rb").read(); n=struct.unpack("<I",b[12:16])[0]; J=json.loads(b[20:20+n]); rest=b[20+n:]
    for m in J["materials"]:
        m.pop("extensions",None); cut=m["name"].startswith("cut_")
        for k in("alphaMode","alphaCutoff"): m.pop(k,None)
        if cut: m["alphaMode"]="MASK"; m["alphaCutoff"]=.35; m["doubleSided"]=True
        if "eyebrow" in m["name"]: m["alphaMode"]="BLEND"; m.pop("alphaCutoff",None); m["pbrMetallicRoughness"]["baseColorFactor"]=[1.6,1.3,1.1,.72] if 0 else [1,1,1,.72]
        q=m["pbrMetallicRoughness"]; q["metallicFactor"]=0; q.pop("metallicRoughnessTexture",None); q["roughnessFactor"]=.55 if "hair" in m["name"].lower() else .62
    J.pop("extensionsUsed",None); J.pop("extensionsRequired",None); js=json.dumps(J,separators=(",",":")).encode(); js+=b" "*(-len(js)%4)
    open(p,"wb").write(struct.pack("<III",0x46546C67,2,20+len(js)+len(rest))+struct.pack("<II",len(js),0x4E4F534A)+js+rest)
    print(p.split("/")[-1],"skins",len(J["skins"]),"joints",[len(s["joints"]) for s in J["skins"]],[(m["name"],m.get("alphaMode")) for m in J["materials"]],{k for q in J["meshes"] for r in q["primitives"] for k in r["attributes"]},[n["name"] for n in J["nodes"] if "mesh" in n],"scene",J["scenes"][0]["nodes"],J["nodes"][J["scenes"][0]["nodes"][0]]["name"])
