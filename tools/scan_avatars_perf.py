#!/usr/bin/env python3
"""Scan installed avatar bundles for static performance metrics. Read-only.

Usage: python scan_avatars_perf.py > avatar_perf_scan.jsonl
Units: sizes MiB (1 MiB = 1048576 B); texture bytes estimated from w*h*bpp.
"""
import json, os, sys
import UnityPy
try:
    from UnityPy.enums import TextureFormat as TF
except Exception:
    TF = None

ROOT = os.environ.get("BONELAB_MODS", os.path.expanduser(r"~\AppData\LocalLow\Stress Level Zero\BONELAB\Mods"))
BPP = {1: 1, 2: 1, 3: 1, 4: 1, 5: 1, 7: 1, 9: 2, 10: 4, 12: 2, 13: 2, 14: 1,
       15: 2, 17: 1, 18: 2, 19: 2, 20: 2, 21: 2, 22: 2, 23: 2, 24: 2, 25: 2,
       26: 2, 27: 2, 28: 2, 29: 2, 30: 1, 31: 1, 32: 4, 33: 4, 34: 4, 35: 8,
       36: 4, 41: 2, 42: 2, 43: 2, 44: 4, 45: 4, 47: 4, 48: 4, 49: 4, 50: 4,
       51: 8, 52: 8}
FMT = {1: "Alpha8", 2: "ARGB4444", 3: "RGB24", 4: "RGBA32", 5: "ARGB32",
       7: "RGB565", 9: "R16", 10: "DXT1", 12: "DXT5", 13: "RGBA4444",
       14: "BGRA32", 15: "RHalf", 17: "RHalf", 18: "RGBAHalf", 19: "RGB565",
       20: "R8", 21: "RG16", 22: "RGB48", 23: "RGBA64", 24: "R8", 25: "RG16",
       26: "RGB48", 27: "RGBA64", 28: "RGBA64", 29: "R8", 30: "BC4", 31: "BC5",
       32: "BC6H", 33: "BC7", 34: "BC6H", 35: "BC7", 36: "RGBA32", 41: "ASTC4x4",
       42: "ASTC5x5", 43: "ASTC6x6", 44: "ASTC8x8", 45: "ASTC10x10",
       46: "ASTC12x12", 47: "ETC2_RGB", 48: "ETC2_RGBA1", 49: "ETC2_RGBA8",
       50: "ETC_RGB4", 51: "RGBA_ASTC4x4", 52: "RGBA_ASTC8x8"}


def scan(path, rel):
    row = {"bundle": rel, "size_mib": round(os.path.getsize(path) / 1048576, 2)}
    env = UnityPy.load(path)
    tex = []; meshes = []; mats = []; shaders = set()
    anims = 0; audio = 0; smrs = 0; bones = 0; blends = 0
    lods = 0; transforms = 0; renderers = 0; colliders = 0
    tex_bytes = 0; verts = 0; tris = 0; max_verts = 0
    mesh_subs = 0; tex_fmt = set(); tex_dims = []
    for o in env.objects:
        t = o.type.name
        try:
            if t == "Texture2D":
                d = o.read()
                w, h = int(d.m_Width), int(d.m_Height)
                fmt = int(d.m_TextureFormat)
                csz = int(getattr(d, "m_CompleteImageSize", 0) or 0)
                tex_bytes += csz if csz > 0 else max(w * h * BPP.get(fmt, 4), 0)
                tex.append((d.m_Name, w, h, fmt))
                nm = TF(fmt).name if TF else FMT.get(fmt, str(fmt))
                tex_fmt.add(nm)
                tex_dims.append((w, h))
            elif t == "Mesh":
                d = o.read()
                vc = int(d.m_VertexData.m_VertexCount or 0)
                tri = sum(int(s.indexCount) for s in d.m_SubMeshes) // 3
                verts += vc; tris += tri; max_verts = max(max_verts, vc)
                mesh_subs += len(d.m_SubMeshes)
                meshes.append((d.m_Name, vc, tri, len(d.m_SubMeshes)))
                sh = getattr(d, "m_Shapes", None)
                if sh is not None and getattr(sh, "shapes", None):
                    blends += len(sh.shapes)
            elif t == "SkinnedMeshRenderer":
                d = o.read()
                smrs += 1; bones = max(bones, len(d.m_Bones))
                renderers += 1
            elif t == "MeshRenderer":
                renderers += 1
            elif t == "Material":
                d = o.read()
                sn = ""
                try:
                    s = d.m_Shader.read()
                    pf = getattr(s, "m_ParsedForm", None)
                    sn = getattr(pf, "m_Name", None) or getattr(s, "m_Name", "")
                except Exception:
                    sn = "UNRESOLVED"
                mats.append(d.m_Name); shaders.add(sn)
            elif t == "AnimationClip":
                anims += 1
            elif t == "AudioClip":
                audio += 1
            elif t == "LODGroup":
                lods += 1
            elif t == "Transform":
                transforms += 1
            elif t in ("BoxCollider", "SphereCollider", "CapsuleCollider", "MeshCollider"):
                colliders += 1
        except Exception as e:
            row.setdefault("errors", 0)
            row["errors"] += 1
    row.update({
        "textures": len(tex), "tex_mib": round(tex_bytes / 1048576, 2),
        "tex_formats": sorted(tex_fmt), "tex_max_dim": max([max(w, h) for w, h in tex_dims], default=0),
        "tex_dims": tex_dims[:40],
        "meshes": len(meshes), "verts": verts, "tris": tris,
        "max_mesh_verts": max_verts, "mesh_submeshes": mesh_subs,
        "skinned_meshes": smrs, "max_bones": bones, "transforms": transforms,
        "materials": len(mats), "shaders": sorted(s for s in shaders if s),
        "renderers": renderers, "blendshapes": blends,
        "anim_clips": anims, "audio_clips": audio, "lod_groups": lods,
        "colliders": colliders,
    })
    return row


def work(args):
    p, rel = args
    try:
        return scan(p, rel)
    except Exception as e:
        return {"bundle": rel, "fatal": str(e)[:200]}


def main():
    import multiprocessing as mp
    jobs = []
    for dirpath, dirs, files in os.walk(ROOT):
        if not dirpath.endswith("_avatars_assets_avatar"):
            continue
        for f in files:
            if f.endswith(".bundle"):
                p = os.path.join(dirpath, f)
                jobs.append((p, os.path.relpath(p, ROOT).replace("\\", "/")))
    with mp.Pool(6) as pool:
        for row in pool.imap_unordered(work, jobs):
            print(json.dumps(row, ensure_ascii=False), flush=True)
    print(json.dumps({"_done": len(jobs)}), flush=True)


if __name__ == "__main__":
    main()
