import json, os, sys
import UnityPy
from collections import Counter
ROOT = os.environ.get("BONELAB_MODS", os.path.expanduser(r"~\AppData\LocalLow\Stress Level Zero\BONELAB\Mods"))

def work(p):
    e = UnityPy.load(p)
    out = []
    for o in e.objects:
        if o.type.name != "Texture2D":
            continue
        try:
            d = o.read()
            out.append([d.m_Name, int(d.m_Width), int(d.m_Height),
                        str(d.m_TextureFormat), int(getattr(d, "m_CompleteImageSize", 0) or 0)])
        except Exception:
            pass
    return out

if __name__ == "__main__":
    import multiprocessing as mp
    jobs = []
    for dp, ds, fs in os.walk(ROOT):
        if not dp.endswith("_avatars_assets_avatar"):
            continue
        for f in fs:
            if f.endswith(".bundle"):
                p = os.path.join(dp, f)
                jobs.append((p, os.path.relpath(p, ROOT).replace("\\", "/")))
    with mp.Pool(6) as pool:
        for (p, rel), tex in zip(jobs, pool.imap(work, [j[0] for j in jobs])):
            print(json.dumps({"bundle": rel, "textures": tex}), flush=True)
