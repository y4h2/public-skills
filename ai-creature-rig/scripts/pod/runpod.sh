#!/bin/bash
# Runpod REST v2 helper. Needs RUNPOD_API_KEY (scoped "Developer API" key; it is NOT accepted by GraphQL,
# and rest.runpod.io does not resolve -- the base is https://api.runpod.io/v2).
# usage: runpod.sh list | runpod.sh stop|start|restart|terminate <podId>
: "${RUNPOD_API_KEY:?set RUNPOD_API_KEY}"
H="Authorization: Bearer $RUNPOD_API_KEY"
case "$1" in
  list) curl -s -H "$H" https://api.runpod.io/v2/pods | python3 -c "
import json,sys;d=json.load(sys.stdin)
for p in (d if isinstance(d,list) else d.get('data',[d])):
  if p.get('id'): print(p['id'],p.get('status'),p.get('cloud'),'\$'+str(p.get('cost')),'/h',p.get('gpu',{}).get('id'),'ssh:',(p.get('ssh') or {}).get('proxy',{}).get('command'))";;
  stop|start|restart|terminate) curl -s -X POST -H "$H" -H "Content-Type: application/json" -d "{\"action\":\"$1\"}" -w "HTTP %{http_code}\n" https://api.runpod.io/v2/pods/$2/action;;
  *) echo "usage: $0 list | stop|start|restart|terminate <podId>";;
esac
