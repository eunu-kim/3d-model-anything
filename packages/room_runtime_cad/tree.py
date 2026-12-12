"""Look-up and edits on a finished room: the port of getObjectByName, position.set, scale.set, material.clone and of vertex edits.

Labels are the upstream object names. Every edit is made in place on the build123d tree, positions are in the frame of the node's parent (room
metres, +Y up), as in three.js.
"""
import re
import sys

import build123d as bd
import numpy as np

from packages.room_runtime_cad.helpers import cad_pt, location

_PAINTS = ("xbf_face_materials", "xbf_face_colors")  # cad keeps the paints of a part here: {number of the face, from 1: paint}


# --- look-up ----------------------------------------------------------------------------------

def find(root, name):
    """First node with this label, root included. A label that is not there is reported, and None comes back."""
    for node in [root, *root.descendants] if root is not None else ():
        if node.label == name:
            return node
    print(f'tree: no "{name}" in "{root.label if root is not None else None}"', file=sys.stderr)
    return None


def leaves(root):
    """The parts that hold geometry."""
    return [n for n in [root, *root.descendants] if not n.children] if root is not None else []


def _bare(node, at=None):
    """The shape of a leaf, at another location, without the tree and the material: `moved` would copy all the parents of a node too.
    The class comes from the shape: a leaf may be an object class such as Sphere."""
    return bd.Compound.cast(node.wrapped.Located((at or bd.Location()).wrapped))


def twin(node, label=None):
    """clone(): a second node that shares the geometry and the materials."""
    if node.children:
        new = bd.Compound(children=[twin(child) for child in node.children])
        new.location = node.location
    else:
        new = _bare(node, node.location)
        if node.material is not None:
            new.material = node.material
        for key in _PAINTS:
            if node.__dict__.get(key):
                new.__dict__[key] = dict(node.__dict__[key])
    new.label = label or node.label
    return new


def remove(root, *names):
    for name in names:
        node = find(root, name)
        if node is not None:
            node.parent = None


def tidy(root):
    """Last step of a build, returns the room to export. A group that lost all its parts still holds their old shape, so it goes; the
    others are made again, because the exporter draws a group as one part without its materials after parts were taken out of it."""
    while empty := [n for n in root.descendants if not n.children and n.material is None]:
        for node in empty:
            node.parent = None
    return twin(root)


def add(parent, *children):
    """Attach nodes that are placed in the parent's frame. Two children cannot have one name: the next one gets -2, -3, ..."""
    taken = {c.label for c in parent.children}
    for node in children:
        label, n = node.label, 2
        while node.label and node.label in taken:
            node.label, n = f"{label}-{n}", n + 1
        taken.add(node.label)
    parent.children = [*parent.children, *children]


def attach(parent, node):
    """Move a node to another parent; it stays where it is in the room."""
    at = frame(node)
    node.parent = None
    node.location = frame(parent).inverse() * at
    add(parent, node)


def frame(node):
    """Location of a node in the room: the product of all its parents' and its own."""
    at = node.location
    while (node := node.parent) is not None:
        at = node.location * at
    return at


# --- position, turn, scale --------------------------------------------------------------------

def set_position(node, x, y, z):
    """position.set: the turn stays."""
    if node is not None:
        node.location = bd.Location(cad_pt(x, y, z)) * bd.Location((0, 0, 0), node.location.orientation)


def shift(node, dx, dy=0.0, dz=0.0):
    if node is not None:
        node.location = bd.Location(cad_pt(dx, dy, dz)) * node.location


def pose(node, pos, rot=(0, 0, 0), order="XYZ"):
    """position.set and rotation.set."""
    if node is not None:
        node.location = location(pos, rot, order)


def scale(node, sx, sy=None, sz=None):
    """scale.set in the node's own axes (room x, y, z). It is baked into the shapes: a Location has no scale."""
    if node is not None:
        _scale(node, np.diag([sx, sx if sz is None else sz, sx if sy is None else sy]).astype(float))


def _scale(node, S):
    if not node.children:
        _swap(node, _scaled(_bare(node), S).moved(node.location))
        return
    for child in list(node.children):  # S (t + R x) = S t + R (R' S R) x
        at = child.location
        p = bd.Plane(at)
        R = np.array([tuple(p.x_dir), tuple(p.y_dir), tuple(p.z_dir)]).T
        _scale(child, R.T @ S @ R)
        child = next(c for c in node.children if c.label == child.label)
        child.location = bd.Location(tuple(S @ np.array(tuple(at.position)))) * bd.Location((0, 0, 0), at.orientation)


def _scaled(shape, S):
    if np.allclose(S, np.eye(3) * S[0, 0]):
        return bd.scale(shape, by=float(S[0, 0]))
    return shape.transform_geometry(bd.Matrix([[*map(float, row), 0.0] for row in S]))


def _swap(node, shape, paints=None):
    """Put a shape in the place of a leaf, with the label, the material and the paints of the leaf."""
    if paints is None:
        if len(shape.faces()) != len(node.faces()):
            raise ValueError(f"{node.label}: the new shape has other faces")
        paints = {k: dict(node.__dict__.get(k) or {}) for k in _PAINTS}
    parent, label = node.parent, node.label
    if node.material is not None:
        shape.material = node.material
    for key, value in paints.items():
        shape.__dict__.pop(key, None)
        if value:
            shape.__dict__[key] = value
    shape.label = label
    if parent is not None:
        parent.children = [shape if c is node else c for c in parent.children]
    return shape


# --- pieces of a part -------------------------------------------------------------------------

def _pieces(shape):
    """Solids, shells and faces of a part, in the order of its faces."""
    if isinstance(shape, bd.Compound):
        return [p for s in shape for p in _pieces(s)]
    return [shape]


def edit_pieces(root, change):
    """Edit the single solids of every part below root: the port of loops over the vertices of a merged mesh.

    change(lo, hi, part, piece): lo, hi = the piece's bounds in the room (metres). It returns True to keep the piece, False to drop it, a
    bd.Location (a move in the room's CAD frame) or a room matrix (4 x 4, may scale).
    """
    for part in leaves(root):
        whole = frame(part)
        out, paints, first, edited = [], {k: {} for k in _PAINTS}, 1, False
        for piece in _pieces(_bare(part)):
            n = len(piece.faces())
            box = piece.moved(whole).bounding_box()
            lo = np.array([box.min.X, box.min.Z, -box.max.Y]) / 1000
            hi = np.array([box.max.X, box.max.Z, -box.min.Y]) / 1000
            todo = change(lo, hi, part, piece)
            todo = bool(todo) if isinstance(todo, np.bool_) else todo
            if todo is not False:
                for key in _PAINTS:
                    for face, value in (part.__dict__.get(key) or {}).items():
                        if first <= face < first + n:
                            paints[key][face - first + 1 + sum(len(p.faces()) for p in out)] = value
                if isinstance(todo, np.ndarray):
                    piece = piece.moved(whole).transform_geometry(_matrix(todo)).moved(whole.inverse())
                elif todo is not True:
                    piece = piece.moved(whole.inverse() * todo * whole)
                out.append(piece)
            edited |= todo is not True
            first += n
        if not edited:
            continue
        if out:
            _swap(part, (out[0] if len(out) == 1 else bd.Compound(out)).moved(part.location), paints)
        else:
            part.parent = None


def _matrix(m):
    """Room matrix (metres) as a CAD matrix (millimetres)."""
    c = np.array([[1, 0, 0, 0], [0, 0, -1, 0], [0, 1, 0, 0], [0, 0, 0, 1]], float)
    a = c @ np.asarray(m, float) @ c.T
    a[:3, 3] *= 1000
    return bd.Matrix(a[:3].tolist())


# --- materials --------------------------------------------------------------------------------

def base_name(material):
    """Name of a material without the endings of its copies for single faces."""
    return re.sub(r"-\d+(\.\d+)?(x[\d.]+)?$", "", material.pbr.name)


def restyle(root, change):
    """change(name, material) -> another material, or None to leave it. Called once per material: parts that share one go on sharing it."""
    made = {}

    def look(material):
        if id(material) not in made:
            made[id(material)] = (change(base_name(material), material) or material, material)  # keeps the key's object alive
        return made[id(material)][0]

    for node in [root, *root.descendants] if root is not None else ():
        if node.children:
            continue
        paints = node.__dict__.get("xbf_face_materials")
        if node.material is not None and look(node.material) is not node.material:
            node.material = look(node.material)
        if paints:
            node.__dict__["xbf_face_materials"] = {face: look(m) for face, m in paints.items()}


def changed(material, maps=None, repeat=None, **values):
    """Copy of a material with other values. maps: {slot: Texture, or None to take the picture away}, slots as in `pbr.maps`.
    repeat: factor on the repeat of the pictures."""
    from bd_materials import FinishedMaterial

    p, redraw = material.pbr.override(**values), getattr(material.pbr, "redraw", None)
    if redraw:  # the pictures of this face were redrawn to fit it: so is a new one
        p.redraw = redraw
    for slot, picture in (maps or {}).items():
        if slot in ("roughness", "metallic_roughness"):  # one picture in two slots
            p.maps.roughness = p.maps.metallic_roughness = None
        setattr(p.maps, slot, picture and (redraw(picture.uri) if redraw else picture.uri))
    if repeat is not None:
        p.texture_repeat = tuple(a * b for a, b in zip(p.texture_repeat or (1, 1), repeat))
    return FinishedMaterial(material.material, pbr=p)


if __name__ == "__main__":
    from packages.room_runtime_cad.helpers import group, mesh

    a = mesh(bd.Compound([bd.Pos(0, 0, 5) * bd.Solid.make_box(10, 10, 10), bd.Pos(50, 0, 5) * bd.Solid.make_box(10, 10, 10)]), None, "two")
    a.__dict__["xbf_face_materials"] = {8: "x"}
    root = group("room", [group("g", [a], location((1, 0, 0), (0, np.pi / 2, 0)))])
    edit_pieces(root, lambda lo, hi, part, piece: hi[2] < -0.03)  # the turn puts the second box at room z -0.05
    two = find(root, "two")
    assert len(two.solids()) == 1 and two.__dict__["xbf_face_materials"] == {2: "x"}
    scale(find(root, "g"), 2, 1, 1)
    size = root.bounding_box().size
    assert twin(root).children[0].children[0].parent is not find(root, "g") and np.allclose(tuple(twin(root).bounding_box().size), tuple(size))
    assert np.allclose((size.X, size.Y, size.Z), (10, 20, 10)), size
    set_position(find(root, "g"), 0, 1, 0)
    assert abs(root.bounding_box().min.Z - 1005) < 1e-6
    assert find(root, "nothing") is None
    ball = group("balls", [mesh(bd.Sphere(5), None, "ball")])
    scale(twin(ball), 2)
    edit_pieces(ball, lambda lo, hi, part, piece: bd.Location((0, 0, 7)))
    assert abs(ball.bounding_box().max.Z - 12) < 0.01
    print("tree: ok")
