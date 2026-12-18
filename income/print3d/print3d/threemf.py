"""Minimal 3MF core writer and reader (stdlib zipfile + xml), one object per body.

Package parts: [Content_Types].xml, _rels/.rels, 3D/3dmodel.model; unit millimeter.
Zip entries carry a fixed date so two builds give the same bytes.
"""
import io
import xml.etree.ElementTree as ET
import zipfile

import numpy as np

NS = "http://schemas.microsoft.com/3dmanufacturing/core/2015/02"
FIXED_TIME = (1980, 1, 1, 0, 0, 0)

CONTENT_TYPES = (
    '<?xml version="1.0" encoding="UTF-8"?>\n'
    '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
    '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
    '<Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>'
    "</Types>\n")

RELS = (
    '<?xml version="1.0" encoding="UTF-8"?>\n'
    '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
    '<Relationship Target="/3D/3dmodel.model" Id="rel0" '
    'Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>'
    "</Relationships>\n")


def _esc(s):
    return (s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            .replace('"', "&quot;"))


def model_xml(objects, title):
    """objects: [(name, V, F), ...] with vertices already placed."""
    out = ['<?xml version="1.0" encoding="UTF-8"?>\n',
           '<model unit="millimeter" xml:lang="en-US" xmlns="%s">\n' % NS,
           ' <metadata name="Title">%s</metadata>\n' % _esc(title),
           " <resources>\n"]
    for i, (name, v, f) in enumerate(objects, start=1):
        out.append('  <object id="%d" type="model" name="%s">\n   <mesh>\n    <vertices>\n'
                   % (i, _esc(name)))
        v = np.asarray(v, dtype=np.float32).astype(np.float64)
        # 9 significant digits give back the exact float32 value of the STL twin
        out.extend('     <vertex x="%.9g" y="%.9g" z="%.9g"/>\n' % tuple(p) for p in v)
        out.append("    </vertices>\n    <triangles>\n")
        out.extend('     <triangle v1="%d" v2="%d" v3="%d"/>\n' % tuple(t) for t in f)
        out.append("    </triangles>\n   </mesh>\n  </object>\n")
    out.append(" </resources>\n <build>\n")
    for i in range(1, len(objects) + 1):
        out.append('  <item objectid="%d"/>\n' % i)
    out.append(" </build>\n</model>\n")
    return "".join(out)


def encode(objects, title):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for name, text in (("[Content_Types].xml", CONTENT_TYPES), ("_rels/.rels", RELS),
                           ("3D/3dmodel.model", model_xml(objects, title))):
            info = zipfile.ZipInfo(name, date_time=FIXED_TIME)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            z.writestr(info, text.encode("utf-8"), compresslevel=9)
    return buf.getvalue()


def write(path, objects, title):
    data = encode(objects, title)
    with open(path, "wb") as fh:
        fh.write(data)
    return len(data)


def read(path):
    """[(name, V float64, F int64)] plus the unit, from a 3MF file."""
    with zipfile.ZipFile(path) as z:
        names = set(z.namelist())
        for need in ("[Content_Types].xml", "_rels/.rels", "3D/3dmodel.model"):
            if need not in names:
                raise ValueError("3MF part missing: " + need)
        parts = [z.read(n) for n in ("[Content_Types].xml", "_rels/.rels", "3D/3dmodel.model")]
    for data in parts:
        if b"<!DOCTYPE" in data or b"<!ENTITY" in data:
            raise ValueError("3MF part holds a DTD; refused")
    ET.fromstring(parts[0])
    ET.fromstring(parts[1])
    root = ET.fromstring(parts[2])
    unit = root.get("unit")
    out = []
    for obj in root.iter("{%s}object" % NS):
        mesh = obj.find("{%s}mesh" % NS)
        verts = [(float(e.get("x")), float(e.get("y")), float(e.get("z")))
                 for e in mesh.iter("{%s}vertex" % NS)]
        tris = [(int(e.get("v1")), int(e.get("v2")), int(e.get("v3")))
                for e in mesh.iter("{%s}triangle" % NS)]
        out.append((obj.get("name"), np.array(verts, dtype=np.float64),
                    np.array(tris, dtype=np.int64).reshape(-1, 3)))
    return out, unit
