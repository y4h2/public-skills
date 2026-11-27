#!/bin/bash
# Download a file from the pod via proxy SSH (base64 over the PTY, sha256-checked). Fast: 25 MB in ~1 min.
# usage: POD_SSH=... pull.sh /workspace/UniRig/results/dragon_rigged.glb ~/out/dragon_rigged.glb
: "${POD_SSH:?set POD_SSH}"
REMOTE=$1; LOCAL=$2; TMP=$(mktemp)
printf 'sha256sum %s; echo __B64START__; base64 -w0 %s; echo; echo __B64END__; exit\n' "$REMOTE" "$REMOTE" \
  | ssh -tt -o LogLevel=ERROR -i ~/.ssh/id_ed25519 "$POD_SSH" > "$TMP" 2>&1
python3 - "$TMP" "$LOCAL" <<'EOF'
import re,base64,hashlib,sys
s=open(sys.argv[1],'rb').read().decode('latin1')
h=re.search(r'([0-9a-f]{64})  ',s).group(1)
b=s.rsplit('__B64START__',1)[1].split('__B64END__')[0]
b=re.sub(r'[^A-Za-z0-9+/=]','',re.sub(r'\x1b\[[0-9;?]*[a-zA-Z]','',b))
d=base64.b64decode(b); open(sys.argv[2],'wb').write(d)
print(len(d),'bytes, sha256 ok' if hashlib.sha256(d).hexdigest()==h else 'SHA MISMATCH')
EOF
rm -f "$TMP"
