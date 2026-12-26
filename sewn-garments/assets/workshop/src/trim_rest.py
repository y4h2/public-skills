import bpy,sys,numpy as np
o=bpy.data.objects.get("Trim"); s=bpy.data.objects.get("Shirt")
if o and "Belt" in bpy.data.objects:
    f=lambda a:np.array([a.matrix_world@v.co for v in a.data.vertices]); T=f(o); n=len(T)%48
    while n<len(T) and (n%10 or abs(np.ptp(T[n:n+48,0])-.0124)>1e-3): n+=48
    np.savez(sys.argv[-1]+"/trim_rest.npz",trim=T,shirt=f(s),tie_n=n); print("trim_rest",len(T),"领带点",n,"衬衫",len(s.data.vertices))
