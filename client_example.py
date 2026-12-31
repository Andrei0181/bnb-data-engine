import json,time,uuid,urllib.request
B="http://787c0hgdf5f8b85pt67g9c8h6s.ingress.froggy-servers.com"
def call(p,d=None):
 for s in (0,15,30,45):
  if s: time.sleep(s)
  try:
   r=urllib.request.Request(B+p,data=json.dumps(d).encode() if d else None,headers={"Content-Type":"application/json","X-Demo-Key":"swarm-trial-2026","X-Request-ID":uuid.uuid4().hex[:12]})
   return json.loads(urllib.request.urlopen(r,timeout=60).read())
  except Exception: pass
if __name__=="__main__": print(call("/v1/radar").get("ok"))
