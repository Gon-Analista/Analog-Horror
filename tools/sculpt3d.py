"""Sculpting helpers shared by gen_visita_3d.py and gen_presenter_3d.py.

A piece is described as a pile of simple volumes that melt into each other
(`Clay`), turned into a dense mesh, given its skin detail, and reduced to
the game's low-poly version. The dense mesh stays beside it so Blender can
bake its relief (normals), its folds (occlusion) and its ridges (curvature)
onto the light one.

Everything here is in the game's own axes: metres, y up, facing -z.

Needs Blender as a Python module: pip install bpy pillow scipy scikit-image
"""
import math
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector
from PIL import Image
from scipy.ndimage import gaussian_filter, map_coordinates
from skimage.measure import marching_cubes

ROOT = Path(__file__).resolve().parent.parent
TEX = ROOT / "game" / "assets" / "textures"
MODELS = ROOT / "game" / "assets" / "models"


def smooth(a, b, x):
    t = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def to_blender(v):
    v = np.asarray(v, float)
    return np.stack([v[..., 0], -v[..., 2], v[..., 1]], -1)


def from_blender(v):
    v = np.asarray(v, float)
    return np.stack([v[..., 0], v[..., 2], -v[..., 1]], -1)


# --- volumes ---------------------------------------------------------------------

class Clay:
    """Volumes added (or cut) one after another, each melting into what is
    already there over `k` metres."""

    def __init__(self):
        self.ops = []

    def _add(self, fn, lo, hi, k, cut):
        self.ops.append((fn, np.asarray(lo, float), np.asarray(hi, float), k, cut))
        return self

    def bone(self, a, b, ra, rb=None, k=0.012, cut=False, squash=(1, 1, 1)):
        """A tapered capsule from a to b; `squash` flattens it along x, y, z."""
        rb = ra if rb is None else rb
        s = np.asarray(squash, float)
        a, b = np.asarray(a, float), np.asarray(b, float)
        m = max(ra, rb) * s.max()
        a2, b2 = a / s, b / s
        ab = b2 - a2
        ll = max(ab @ ab, 1e-12)

        def fn(p):
            q = p / s
            t = np.clip(((q - a2) @ ab) / ll, 0, 1)
            d = np.linalg.norm(q - a2 - t[..., None] * ab, axis=-1)
            return (d - (ra + (rb - ra) * t)) * s.min()
        return self._add(fn, np.minimum(a, b) - m, np.maximum(a, b) + m, k, cut)

    def ball(self, c, r, k=0.012, cut=False, turn=None):
        c, r = np.asarray(c, float), np.broadcast_to(np.asarray(r, float), (3,))
        m = r.max()

        def fn(p):
            q = p - c
            if turn is not None:
                q = q @ turn
            n = np.linalg.norm(q / r, axis=-1)
            g = np.linalg.norm(q / (r * r), axis=-1)
            return n * (n - 1) / np.maximum(g, 1e-6)
        return self._add(fn, c - m, c + m, k, cut)

    def chain(self, pts, radii, k=0.012, cut=False, squash=(1, 1, 1)):
        radii = np.broadcast_to(np.asarray(radii, float), (len(pts),))
        for i in range(len(pts) - 1):
            self.bone(pts[i], pts[i + 1], radii[i], radii[i + 1], k, cut, squash)
        return self

    def loft(self, rows, k=0.012, power=2.0):
        """A closed trunk: rows of (y, half width, front, back[, z])."""
        r = np.array([tuple(q) + (0.0,) * (5 - len(q)) for q in rows], float)
        w = r[:, 1].max()

        def fn(p):
            y = np.clip(p[..., 1], r[0, 0], r[-1, 0])
            hw, f, b, z0 = (_pchip(r[:, 0], r[:, i], y) for i in (1, 2, 3, 4))
            z = p[..., 2] - z0
            d = np.where(z < 0, f, b)
            n = (np.abs(p[..., 0] / hw) ** power + np.abs(z / d) ** power) ** (1 / power)
            side = (n - 1) * np.minimum(hw, d)
            over = np.abs(p[..., 1] - y)
            return np.where(over > 0, np.hypot(np.maximum(side, 0), over), side)
        depth = max(r[:, 2].max(), r[:, 3].max()) + abs(r[:, 4]).max()
        return self._add(fn, (-w, r[0, 0], -depth), (w, r[-1, 0], depth), k, False)

    def at(self, p):
        """How far outside the clay each point is (roughly, metres)."""
        p = np.asarray(p, float)
        f = np.full(p.shape[:-1], 1.0)
        for fn, _lo, _hi, k, cut in self.ops:
            d = fn(p)
            h = np.maximum(k - np.abs(f + d if cut else f - d), 0) / k if k > 0 else 0
            f = np.maximum(f, -d) + h * h * k * 0.25 if cut else np.minimum(f, d) - h * h * k * 0.25
        return f

    def front(self, x, y, far=-0.3, near=0.1):
        """z of the first clay met at (x, y) coming from the front."""
        z = np.linspace(far, near, 400)
        x, y = np.atleast_1d(x), np.atleast_1d(y)
        p = np.stack([np.repeat(x[:, None], 400, 1), np.repeat(y[:, None], 400, 1), np.tile(z, (len(x), 1))], -1)
        return z[np.argmax(self.at(p) < 0, 1)]

    def mesh(self, voxel):
        """Dense surface: vertices, faces, normals."""
        adds = [o for o in self.ops if not o[4]]
        lo = np.min([o[1] for o in adds], 0) - voxel * 5
        hi = np.max([o[2] for o in adds], 0) + voxel * 5
        n = np.ceil((hi - lo) / voxel).astype(int) + 1
        axes = [lo[i] + np.arange(n[i]) * voxel for i in range(3)]
        field = np.full(n, 1.0, np.float32)
        for fn, a, b, k, cut in self.ops:
            pad = max(k * 1.5, voxel * 4)
            i0 = np.clip(((a - pad - lo) / voxel).astype(int), 0, n)
            i1 = np.clip(np.ceil((b + pad - lo) / voxel).astype(int) + 1, 0, n)
            if (i1 <= i0).any():
                continue
            box = tuple(slice(p, q) for p, q in zip(i0, i1))
            p = np.stack(np.meshgrid(*[axes[i][box[i]] for i in range(3)], indexing="ij"), -1)
            d = fn(p)
            old = field[box]
            if cut:
                h = np.maximum(k - np.abs(old + d), 0) / k if k > 0 else 0
                field[box] = np.maximum(old, -d) + h * h * k * 0.25
            else:
                h = np.maximum(k - np.abs(old - d), 0) / k if k > 0 else 0
                field[box] = np.minimum(old, d) - h * h * k * 0.25
        v, f, nrm, _ = marching_cubes(field, 0.0, spacing=(voxel,) * 3)
        g = np.stack([map_coordinates(np.gradient(field, axis=i), (v / voxel).T, order=1) for i in range(3)], -1)
        g /= np.maximum(np.linalg.norm(g, axis=1), 1e-9)[:, None]
        v = v + lo
        # Wound outwards.
        t = v[f[:2000]]
        if np.einsum("ij,ij->i", np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]), g[f[:2000, 0]]).sum() < 0:
            f = f[:, ::-1]
        return v, f, g


def _pchip(x, y, q):
    from scipy.interpolate import PchipInterpolator
    return PchipInterpolator(x, y)(q)


class Noise3:
    """Smooth noise in space, tiling every `size` metres."""

    def __init__(self, seed, size=1.0, res=64, octaves=(3.0,)):
        rng = np.random.default_rng(seed)
        self.size, self.res = size, res
        a = sum(gaussian_filter(rng.standard_normal((res,) * 3), s, mode="wrap") * s ** 1.5 for s in octaves)
        self.a = a / a.std()

    def __call__(self, p, stretch=(1, 1, 1)):
        q = (np.asarray(p) * np.asarray(stretch) / self.size * self.res).reshape(-1, 3).T
        return map_coordinates(self.a, q, order=1, mode="grid-wrap").reshape(np.shape(p)[:-1])


# --- pieces ------------------------------------------------------------------------

class Model:
    """The pieces of one creature: a light mesh, its dense twin, a chart
    number per face (for the UV seams), a tag per face (what it is made of)
    and bone weights per vertex."""

    def __init__(self, bones):
        self.bones = list(bones)
        self.low, self.high = [], []
        self.n = 0

    def weights(self, n, name=None):
        w = np.zeros((n, len(self.bones)))
        if name:
            w[:, self.bones.index(name)] = 1
        return w

    def sculpt(self, clay, voxel, tris, tag, weigh, displace=None, chart=None, front=(0, 0, -1)):
        """`weigh(v)` -> weights; `displace(v, n)` -> metres along the
        normal; `chart(centres, normals)` -> int per face; `tag` may be a
        function of the same."""
        v, f, n = clay.mesh(voxel)
        if displace is not None:
            v = v + n * displace(v, n)[:, None]
        hi = make_object("hi", v, f)
        lo = hi.copy()
        lo.data = hi.data.copy()
        bpy.context.scene.collection.objects.link(lo)
        m = lo.modifiers.new("d", "DECIMATE")
        m.ratio = min(1.0, tris / len(f))
        m.use_collapse_triangulate = True
        activate(lo)
        bpy.ops.object.modifier_apply(modifier="d")
        lv, lf = read_mesh(lo)
        bpy.data.objects.remove(lo)
        c, fn = face_frames(lv, lf)
        ch = (fn @ np.asarray(front, float) > 0).astype(int)
        if chart is not None:
            ch = ch + 2 * chart(c, fn)
        self.high.append((hi, tag))
        self._keep(lv, lf, tag(c, fn) if callable(tag) else tag, weigh(lv), ch)
        return lv, lf

    def raw(self, v, f, tag, weigh, chart=0):
        """A hand-made light piece (its own dense twin)."""
        self.high.append((make_object("hi", v, f), tag))
        self._keep(np.asarray(v, float), [tuple(q) for q in f], tag, weigh if isinstance(weigh, np.ndarray) else self.weights(len(v), weigh), np.full(len(f), chart))

    def _keep(self, v, f, tag, w, ch):
        self.low.append((v, f, np.broadcast_to(np.asarray(tag), (len(f),)), w, np.asarray(ch) + 1000 * len(self.low)))
        self.n += len(v)

    def join(self):
        v, f, t, w, c, base = [], [], [], [], [], 0
        for a, b, tag, ww, ch in self.low:
            v.append(a)
            f += [tuple(int(i) + base for i in q) for q in b]
            t.append(tag)
            w.append(ww)
            c.append(ch)
            base += len(a)
        w = np.concatenate(w)
        # Four bones a vertex at most.
        cut = np.sort(w, 1)[:, -5:-4] if w.shape[1] > 4 else 0
        w = np.where(w > cut, w, 0)
        return np.concatenate(v), f, np.concatenate(t), w / w.sum(1, keepdims=True), np.concatenate(c)


def face_frames(v, f):
    f3 = np.array([q[:3] for q in f])
    c = np.array([v[list(q)].mean(0) for q in f]) if len({len(q) for q in f}) > 1 else v[np.array(f)].mean(1)
    n = np.cross(v[f3[:, 1]] - v[f3[:, 0]], v[f3[:, 2]] - v[f3[:, 0]])
    return c, n / np.maximum(np.linalg.norm(n, axis=1), 1e-12)[:, None]


# --- Blender -----------------------------------------------------------------------

def start():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene
    s.render.engine = "CYCLES"
    s.cycles.device = "CPU"
    s.cycles.use_denoising = False
    s.render.bake.margin = 6
    s.render.bake.margin_type = "EXTEND"
    s.world = bpy.data.worlds.new("w")
    s.world.light_settings.distance = 0.12


def make_object(name, verts, faces):
    me = bpy.data.meshes.new(name)
    v = to_blender(verts).astype(np.float32)
    if isinstance(faces, np.ndarray):
        me.vertices.add(len(v))
        me.vertices.foreach_set("co", v.ravel())
        me.loops.add(faces.size)
        me.loops.foreach_set("vertex_index", faces.astype(np.int32).ravel())
        me.polygons.add(len(faces))
        me.polygons.foreach_set("loop_start", np.arange(0, faces.size, faces.shape[1], dtype=np.int32))
    else:
        me.from_pydata(v.tolist(), [], [list(q) for q in faces])
    me.update(calc_edges=True)
    me.polygons.foreach_set("use_smooth", np.ones(len(me.polygons), bool))
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def read_mesh(ob):
    v = np.empty(len(ob.data.vertices) * 3)
    ob.data.vertices.foreach_get("co", v)
    return from_blender(v.reshape(-1, 3)), [tuple(p.vertices) for p in ob.data.polygons]


def activate(*obs):
    bpy.ops.object.select_all(action="DESELECT")
    for o in obs:
        o.hide_set(False)
        o.select_set(True)
    bpy.context.view_layer.objects.active = obs[0]


def unwrap(ob, chart, scale=None):
    """Seams where the chart number changes; packed into the square.
    `scale`: per face, islands to give more (or less) room."""
    me = ob.data
    edges = {}
    for i, q in enumerate(me.polygons):
        for k in q.edge_keys:
            edges.setdefault(k, []).append(chart[i])
    for e in me.edges:
        e.use_seam = len(set(edges.get(tuple(sorted(e.vertices)), [0]))) > 1
    me.uv_layers.new(name="UVMap")
    activate(ob)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.unwrap(method="ANGLE_BASED", margin=0.0)
    bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.average_islands_scale()
    bpy.ops.object.mode_set(mode="OBJECT")
    if scale is not None:
        uv = np.empty(len(me.loops) * 2)
        me.uv_layers.active.data.foreach_get("uv", uv)
        k = np.repeat(scale, [len(q.vertices) for q in me.polygons])
        me.uv_layers.active.data.foreach_set("uv", (uv.reshape(-1, 2) * k[:, None]).ravel())
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.pack_islands(margin=0.006, rotate=True)
    bpy.ops.object.mode_set(mode="OBJECT")


def _curvature(ob):
    """-1 (a crease) .. 1 (a ridge) for each vertex."""
    me = ob.data
    v = np.empty(len(me.vertices) * 3)
    me.vertices.foreach_get("co", v)
    v = v.reshape(-1, 3)
    n = np.empty(len(v) * 3)
    me.vertices.foreach_get("normal", n)
    n = n.reshape(-1, 3)
    e = np.empty(len(me.edges) * 2, np.int32)
    me.edges.foreach_get("vertices", e)
    e = e.reshape(-1, 2)
    val = np.zeros(len(v))
    cnt = np.bincount(e.ravel(), minlength=len(v)).clip(1)
    d = v[e[:, 1]] - v[e[:, 0]]
    ln = np.linalg.norm(d, axis=1).clip(1e-9)
    np.add.at(val, e[:, 0], -np.einsum("ij,ij->i", d, n[e[:, 0]]) / ln)
    np.add.at(val, e[:, 1], np.einsum("ij,ij->i", d, n[e[:, 1]]) / ln)
    val /= cnt
    for _ in range(6):
        s = np.zeros(len(v))
        np.add.at(s, e[:, 0], val[e[:, 1]])
        np.add.at(s, e[:, 1], val[e[:, 0]])
        val = 0.4 * val + 0.6 * s / cnt
    return np.clip(val * 6, -1, 1)


class Baker:
    def __init__(self, low, model, size, reach=0.008):
        self.low, self.size, self.reach = low, size, reach
        highs = []
        for i, (ob, _tag) in enumerate(model.high):
            a = ob.data.attributes.new("curve", "FLOAT", "POINT")
            a.data.foreach_set("value", _curvature(ob).astype(np.float32))
            highs.append(ob)
        activate(*highs)
        if len(highs) > 1:
            bpy.ops.object.join()
        self.high = bpy.context.view_layer.objects.active

    def _material(self, kind, img):
        m = bpy.data.materials.new("bake")
        m.use_nodes = True
        nt = m.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        if img:
            t = nt.nodes.new("ShaderNodeTexImage")
            t.image = img
            nt.nodes.active = t
        if kind in ("pos", "curve", "tag"):
            em = nt.nodes.new("ShaderNodeEmission")
            if kind == "pos":
                add = nt.nodes.new("ShaderNodeVectorMath")
                add.operation = "ADD"
                add.inputs[1].default_value = (4, 4, 4)
                nt.links.new(nt.nodes.new("ShaderNodeNewGeometry").outputs["Position"], add.inputs[0])
                src = add.outputs[0]
            else:
                a = nt.nodes.new("ShaderNodeAttribute")
                a.attribute_name = kind
                add = nt.nodes.new("ShaderNodeMath")
                add.operation = "ADD"
                add.inputs[1].default_value = 2.0
                nt.links.new(a.outputs["Fac"], add.inputs[0])
                src = add.outputs[0]
            nt.links.new(src, em.inputs["Color"])
            nt.links.new(em.outputs[0], out.inputs["Surface"])
        else:
            nt.links.new(nt.nodes.new("ShaderNodeBsdfDiffuse").outputs[0], out.inputs["Surface"])
        return m

    def __call__(self, kind, samples=1):
        """pos, tag (of the light mesh); NORMAL, AO, curve (of the dense one)."""
        size = self.size
        img = bpy.data.images.new("bake", size, size, float_buffer=True, alpha=True)
        img.colorspace_settings.name = "Non-Color"
        dense = kind in ("NORMAL", "AO", "curve")
        bpy.context.scene.cycles.samples = samples
        self.low.data.materials.clear()
        self.low.data.materials.append(self._material(kind, img))
        self.high.data.materials.clear()
        self.high.data.materials.append(self._material(kind, None))
        self.high.hide_render = not dense
        activate(self.low)
        if dense:
            self.high.hide_set(False)
            self.high.select_set(True)
        bpy.ops.object.bake(type=kind if kind in ("NORMAL", "AO") else "EMIT", use_clear=True, use_selected_to_active=dense,
                            cage_extrusion=self.reach if dense else 0.0, max_ray_distance=self.reach * 2.5 if dense else 0.0)
        px = np.empty(size * size * 4, np.float32)
        img.pixels.foreach_get(px)
        bpy.data.images.remove(img)
        px = px.reshape(size, size, 4)[..., :3].astype(float)
        if kind == "pos":
            return from_blender(px - 4)
        if kind in ("tag", "curve"):
            return px[..., 0] - 2.0
        return px[..., 0] if kind == "AO" else px


def split(ob, v, f, w, parts, bones, rig):
    """One skinned mesh per name in `parts` (name -> which faces)."""
    uv = np.empty(len(ob.data.loops) * 2, np.float32)
    ob.data.uv_layers.active.data.foreach_get("uv", uv)
    uv = uv.reshape(-1, 2)
    start = np.cumsum([0] + [len(q) for q in f])
    n = np.empty(len(v) * 3)
    ob.data.vertices.foreach_get("normal", n)
    n = n.reshape(-1, 3)
    out = []
    for name, keep in parts.items():
        ids = np.nonzero(keep)[0]
        used = np.unique(np.concatenate([f[i] for i in ids]))
        back = np.full(len(v), -1)
        back[used] = np.arange(len(used))
        o = make_object(name, v[used], [tuple(back[k] for k in f[i]) for i in ids])
        o.data.uv_layers.new(name="UVMap").data.foreach_set("uv", np.concatenate([uv[start[i]:start[i + 1]] for i in ids]).ravel())
        o.data.normals_split_custom_set_from_vertices(n[used].tolist())  # (no seam where it is cut)
        skin(o, w[used], bones, rig)
        out.append(o)
    bpy.data.objects.remove(ob)
    return out


def flat_noise(rng, sigma, size):
    a = gaussian_filter(rng.standard_normal((size, size)), sigma, mode="wrap")
    return a / a.std()


def save_png(a, path, flip=True):
    a = np.clip(a, 0, 255).astype(np.uint8)
    Image.fromarray(a[::-1] if flip else a).save(path)


def armature(joints):
    """Loose bones at their joints, all pointing up: in the game each rests
    unturned, and is put where its joint is every frame."""
    arm = bpy.data.armatures.new("Rig")
    ob = bpy.data.objects.new("Rig", arm)
    bpy.context.scene.collection.objects.link(ob)
    activate(ob)
    bpy.ops.object.mode_set(mode="EDIT")
    for name, at in joints.items():
        b = arm.edit_bones.new(name)
        b.head = Vector(to_blender(at))
        b.tail = b.head + Vector((0, 0, 0.05))
        b.roll = 0.0
    bpy.ops.object.mode_set(mode="OBJECT")
    return ob


def skin(ob, w, bones, rig):
    for b, name in enumerate(bones):
        idx = np.nonzero(w[:, b] > 0.004)[0]
        if len(idx):
            g = ob.vertex_groups.new(name=name)
            for i in idx:
                g.add([int(i)], float(w[i, b]), "REPLACE")
    ob.parent = rig
    ob.modifiers.new("Armature", "ARMATURE").object = rig


def show(ob, color=None, normal=None, rough=0.8, alpha=False):
    """A plain material with the painted textures (for the .blend and the
    previews; the game sets its own)."""
    m = bpy.data.materials.new(ob.name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Roughness"].default_value = rough
    if color:
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = bpy.data.images.load(str(color), check_existing=True)
        nt.links.new(t.outputs["Color"], b.inputs["Base Color"])
        if alpha:
            nt.links.new(t.outputs["Alpha"], b.inputs["Alpha"])
    if normal:
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = bpy.data.images.load(str(normal), check_existing=True)
        t.image.colorspace_settings.name = "Non-Color"
        n = nt.nodes.new("ShaderNodeNormalMap")
        nt.links.new(t.outputs["Color"], n.inputs["Color"])
        nt.links.new(n.outputs[0], b.inputs["Normal"])
    ob.data.materials.clear()
    ob.data.materials.append(m)


def export(path, *obs):
    path.parent.mkdir(exist_ok=True)
    activate(*obs)
    bpy.ops.export_scene.gltf(filepath=str(path), export_format="GLB", use_selection=True, export_yup=True, export_materials="NONE",
                              export_animations=False, export_morph=True, export_morph_normal=True, export_tangents=False, export_skins=True,
                              export_def_bones=False, export_apply=False)
    tris = {o.name: sum(len(q.vertices) - 2 for q in o.data.polygons) for o in obs if o.type == "MESH"}
    print(f"{path.name} {path.stat().st_size // 1024} KB, {sum(tris.values())} triangles {tris}")


def save_blend(path):
    """The finished model with its textures inside, to open in Blender."""
    for o in list(bpy.data.objects):
        if o.name.startswith("hi"):
            bpy.data.objects.remove(o)
    bpy.ops.outliner.orphans_purge(do_recursive=True)
    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=str(path), compress=True)
